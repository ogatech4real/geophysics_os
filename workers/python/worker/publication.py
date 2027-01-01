"""R09B.2B: leased attempt staging and atomic database publication.

Storage is external to PostgreSQL. Create-only uploads are scoped to an
attempt and hash, and read back before inclusion in the publication manifest.
Only the subsequent fenced RPC creates visible database references.
"""
import re
import threading
from urllib.parse import quote
from uuid import UUID

import requests

from .config import SUPABASE_URL, SERVICE_ROLE_KEY, WORKER_ID, WORKER_VERSION, ENGINE_VERSION
from .supabase_headers import service_headers
from .contracts import validate_artifact_spec
from .errors import PermanentError, TransientError, classify_error
from .logging import get_logger
from .retry import retry_with_backoff
from .utils import sha256_bytes

RPC = SUPABASE_URL + "/rest/v1/rpc"
STORAGE = SUPABASE_URL + "/storage/v1"
HEADERS = service_headers(SERVICE_ROLE_KEY)
logger = get_logger()
HEARTBEAT_SECONDS = 30


class LeaseLost(PermanentError):
    """Do not finalize, requeue, or publish from a possibly lost lease."""


def _rpc(name, body, timeout=30):
    try:
        response = requests.post(f"{RPC}/{name}", headers=HEADERS, json=body, timeout=timeout)
        response.raise_for_status()
        if response.json() is not True:
            raise LeaseLost("Workflow lease or result is no longer current")
    except requests.RequestException as error:
        transient, _ = classify_error(error)
        if transient:
            raise TransientError(f"{name} request failed") from error
        raise PermanentError(f"{name} rejected") from error


def renew_workflow_lease(job_id, attempt):
    _rpc("renew_workflow_lease", {
        "p_job_id": job_id, "p_worker_id": WORKER_ID, "p_attempt": attempt,
    }, timeout=10)


class JobLease:
    """Renew in a background thread while synchronous scientific work runs.

    A failed or ambiguous heartbeat loses local authority conservatively.
    The database expiry/reclaimer is authoritative; staged bytes are harmless.
    """
    def __init__(self, job_id, attempt, interval=HEARTBEAT_SECONDS):
        self.job_id, self.attempt, self.interval = job_id, attempt, interval
        self.stop = threading.Event()
        self.lost = threading.Event()
        self.thread = threading.Thread(target=self._heartbeat, daemon=True)

    def _heartbeat(self):
        while not self.stop.wait(self.interval):
            try:
                renew_workflow_lease(self.job_id, self.attempt)
            except Exception as error:
                if not self.stop.is_set():
                    self.lost.set()
                    logger.warning("workflow_lease_unconfirmed", job_id=self.job_id,
                                   attempts=self.attempt, error_type=type(error).__name__)
                return

    def ensure_current(self):
        if self.lost.is_set():
            raise LeaseLost("Worker lease renewal was not confirmed")

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *_):
        self.stop.set()
        self.thread.join(timeout=12)


def put_immutable(bucket, path, content, content_type):
    """Never overwrite a staged object. Accept an existing object iff bytes match."""
    if bucket not in ("artifacts", "datasets-norm"):
        raise PermanentError("Invalid publication bucket")
    url = f"{STORAGE}/object/{bucket}/{quote(path, safe='/')}"
    try:
        response = requests.post(url, headers={**HEADERS, "Content-Type": content_type,
                                                "x-upsert": "false"}, data=content, timeout=60)
        # Storage versions report duplicate objects as 400 or 409.
        # Do not overwrite or accept an existing object's identity blindly.
        if response.status_code not in (400, 409):
            response.raise_for_status()
        readback = requests.get(url, headers=HEADERS, timeout=60)
        readback.raise_for_status()
        if readback.content != content:
            raise PermanentError("Staged object readback differs from intended bytes")
    except requests.RequestException as error:
        transient, _ = classify_error(error)
        if transient:
            raise TransientError("Immutable Storage staging failed") from error
        raise PermanentError("Immutable Storage staging rejected") from error


def stage_outputs(result, run, attempt, lease):
    """Return JSON-only manifests. Never insert artifacts or patch datasets."""
    owner, run_id = str(UUID(run["created_by"])), str(UUID(run["id"]))
    if not 1 <= attempt <= 3:
        raise PermanentError("Invalid staging attempt")
    prefix = f"{owner}/{run_id}/"
    manifest = []
    paths = set()
    for raw in result["artifacts"]:
        lease.ensure_current()
        spec = validate_artifact_spec(raw)
        if spec["bucket"] != "artifacts" or not spec["path"].startswith(prefix):
            raise PermanentError("Artifact is outside the claimed run scope")
        relative = spec["path"][len(prefix):]
        if not re.fullmatch(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*", relative) or any(
            part == "." or ".." in part for part in relative.split("/")
        ):
            raise PermanentError("Invalid artifact relative path")
        digest = sha256_bytes(spec["bytes"])
        path = f"{prefix}attempt-{attempt}/{digest}/{relative}"
        if path in paths or len(path) > 500:
            raise PermanentError("Duplicate or oversized artifact location")
        paths.add(path)
        put_immutable("artifacts", path, spec["bytes"], spec["content_type"])
        manifest.append({"type": spec["type"], "path": path, "content_sha256": digest,
                         "metadata": {**spec["metadata"], "bytes": len(spec["bytes"]),
                                      "content_type": spec["content_type"]}})
    update = result.get("updates", {}).get("dataset")
    dataset = None
    if run["workflow_name"] == "ert_qc":
        if not update or update.get("id") != run.get("dataset_id"):
            raise PermanentError("Dataset update does not match the run")
        dataset_id = str(UUID(update["id"]))
        content = update.get("normalized_bytes")
        digest = update.get("normalized_dataset_sha256")
        raw_digest = update.get("raw_dataset_sha256")
        if not isinstance(content, bytes) or sha256_bytes(content) != digest or not (
            isinstance(raw_digest, str) and re.fullmatch(r"[a-f0-9]{64}", raw_digest)
        ):
            raise PermanentError("Normalized dataset bytes or hashes are invalid")
        lease.ensure_current()
        path = f"{owner}/{dataset_id}/{run_id}/attempt-{attempt}/{digest}/normalized.json"
        put_immutable("datasets-norm", path, content, "application/json")
        dataset = {"id": dataset_id, "normalized_uri": "supabase://datasets-norm/" + path,
                   "normalized_dataset_sha256": digest, "raw_dataset_sha256": raw_digest}
    elif update is not None:
        raise PermanentError("Unexpected dataset update")
    lease.ensure_current()
    return manifest, dataset


def publish_workflow_outputs(job_id, attempt, artifacts, dataset):
    """Retry only the identical atomic RPC, never re-execute scientific work."""
    body = {"p_job_id": job_id, "p_worker_id": WORKER_ID, "p_attempt": attempt,
            "p_artifacts": artifacts, "p_dataset": dataset,
            "p_worker_version": WORKER_VERSION, "p_engine_version": ENGINE_VERSION}
    retry_with_backoff(lambda: _rpc("publish_workflow_outputs", body), max_attempts=3, base_delay=1.0)
