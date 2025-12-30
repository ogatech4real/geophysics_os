import os
import time
import json
import uuid
import requests
import hashlib
from datetime import datetime, timezone

SUPABASE_URL = os.environ["SUPABASE_URL"].rstrip("/")
SERVICE_ROLE_KEY = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
WORKER_ID = os.environ.get("WORKER_ID", f"worker-{uuid.uuid4()}")

REST = f"{SUPABASE_URL}/rest/v1"
RPC = f"{SUPABASE_URL}/rest/v1/rpc"
STORAGE = f"{SUPABASE_URL}/storage/v1"

HEADERS = {
    "apikey": SERVICE_ROLE_KEY,
    "Authorization": f"Bearer {SERVICE_ROLE_KEY}",
    "Content-Type": "application/json",
    "Prefer": "return=representation",
}

def rpc_lock_next_job():
    r = requests.post(
        f"{RPC}/lock_next_job",
        headers=HEADERS,
        data=json.dumps({"worker_id": WORKER_ID}),
        timeout=30,
    )
    r.raise_for_status()
    rows = r.json()
    return rows[0] if rows else None

def patch(table, match, payload):
    params = "&".join([f"{k}=eq.{v}" for k, v in match.items()])
    r = requests.patch(f"{REST}/{table}?{params}", headers=HEADERS, data=json.dumps(payload), timeout=30)
    r.raise_for_status()
    return r.json()

def insert(table, payload):
    r = requests.post(f"{REST}/{table}", headers=HEADERS, data=json.dumps(payload), timeout=30)
    r.raise_for_status()
    return r.json()

def select_one(table, filters, columns="*"):
    params = "&".join([f"{k}=eq.{v}" for k, v in filters.items()])
    r = requests.get(f"{REST}/{table}?select={columns}&{params}&limit=1", headers=HEADERS, timeout=30)
    r.raise_for_status()
    rows = r.json()
    return rows[0] if rows else None

def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()

def storage_upload(bucket: str, path: str, content: bytes, content_type: str = "application/json") -> None:
    # PUT object to Storage
    # Endpoint: /storage/v1/object/<bucket>/<path>
    url = f"{STORAGE}/object/{bucket}/{path}"
    headers = {
        "apikey": SERVICE_ROLE_KEY,
        "Authorization": f"Bearer {SERVICE_ROLE_KEY}",
        "Content-Type": content_type,
        "x-upsert": "true",
    }
    r = requests.post(url, headers=headers, data=content, timeout=60)
    # Supabase Storage accepts POST for object upload; some setups accept PUT as well.
    # If your project requires PUT, swap to requests.put.
    if r.status_code >= 400:
        # try PUT fallback
        r2 = requests.put(url, headers=headers, data=content, timeout=60)
        r2.raise_for_status()
        return
    return

def now_iso():
    return datetime.now(timezone.utc).isoformat()

def create_qc_summary(payload: dict) -> dict:
    # Minimal deterministic placeholder artifact content
    return {
        "type": "qc_summary",
        "generated_at": now_iso(),
        "worker_id": WORKER_ID,
        "payload_preview": payload,
        "notes": "placeholder QC summary (replace with real QC metrics)",
    }

def main():
    print(f"[{WORKER_ID}] starting worker loop")
    while True:
        job = None
        try:
            job = rpc_lock_next_job()
        except Exception as e:
            print("lock_next_job error:", str(e))
            time.sleep(3)
            continue

        if not job:
            time.sleep(2)
            continue

        job_id = job["id"]
        run_id = job["run_id"]
        payload = job.get("payload") or {}

        try:
            # mark run running
            patch("runs", {"id": run_id}, {"status": "running", "started_at": "now()"})

            # identify who owns this run (for storage path prefix)
            run_row = select_one("runs", {"id": run_id}, columns="id,created_by,workflow_name,config_hash")
            if not run_row or not run_row.get("created_by"):
                raise RuntimeError("Run missing created_by; cannot scope storage path safely")

            user_id = run_row["created_by"]

            # ---- DO WORK (placeholder QC artifact) ----
            qc = create_qc_summary(payload)
            qc_bytes = json.dumps(qc, indent=2, sort_keys=True).encode("utf-8")
            content_hash = sha256_bytes(qc_bytes)

            bucket = "artifacts"
            artifact_type = "qc_summary"
            filename = f"{artifact_type}.json"
            path = f"{user_id}/{run_id}/{artifact_type}/{filename}"

            # Idempotency: if same content already registered for this run+type, skip
            existing = select_one(
                "artifacts",
                {"run_id": run_id, "type": artifact_type, "content_sha256": content_hash},
                columns="id,bucket,path",
            )

            if not existing:
                # upload to Storage (upsert safe)
                storage_upload(bucket=bucket, path=path, content=qc_bytes, content_type="application/json")

                # record artifact row
                artifact = insert("artifacts", {
                    "workspace_id": run_row["workspace_id"],
                    "created_by": run_row["created_by"],
                    "run_id": run_id,
                    "type": artifact_type,
                    "uri": f"supabase://{bucket}/{path}",
                    "bucket": bucket,
                    "path": path,
                    "content_sha256": content_hash,
                    "metadata": {
                        "content_type": "application/json",
                        "bytes": len(qc_bytes),
                        "workflow_name": run_row.get("workflow_name"),
                        "config_hash": run_row.get("config_hash"),
                    },
                })[0]
                artifact_id = artifact.get("id")
            else:
                artifact_id = existing.get("id")

            # mark job + run succeeded
            patch("jobs", {"id": job_id}, {"status": "succeeded", "last_error": None})
            patch("runs", {"id": run_id}, {"status": "succeeded", "finished_at": "now()"})

            print(f"[{WORKER_ID}] completed job={job_id} run={run_id} artifact={artifact_id}")

        except Exception as e:
            err = str(e)
            print(f"[{WORKER_ID}] job failed job={job_id} run={run_id} err={err}")
            try:
                patch("jobs", {"id": job_id}, {"status": "failed", "last_error": err})
                patch("runs", {"id": run_id}, {"status": "failed", "finished_at": "now()"})
            except Exception as e2:
                print("failed to persist failure status:", str(e2))

        time.sleep(1)

if __name__ == "__main__":
    main()
