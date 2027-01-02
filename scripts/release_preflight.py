"""Offline release configuration check and R10C3 CI evidence index.

This program does not contact services, deploy, read secret files or grant
release clearance. Configuration checks are structural, not authentication.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from release_security import build_disposition
from release_credentials import finding_paths

REVISION = re.compile(r"[0-9a-f]{40}")
IMAGE_ID = re.compile(r"sha256:[0-9a-f]{64}")
BASE_DIGEST = re.compile(r"[A-Za-z0-9._:/-]+@sha256:[0-9a-f]{64}")
HOSTED_ORIGIN = re.compile(r"https://[a-z0-9][a-z0-9-]*\.supabase\.co")
LOCAL_ORIGIN = "http://127.0.0.1:54321"
SOURCE_FILES = (
    ".dockerignore",
    "vercel.json",
    "apps/web/nextjs-app/vercel.json",
    "scripts/tests/test_release_r10da_deployment_guard.py",
    ".github/workflows/integration-r09a-ci.yml",
    "deploy/worker-contract.json",
    "scripts/release_credentials.py",
    "scripts/tests/test_release_credentials.py",
    "workers/python/worker/main.py",
    "workers/python/worker/batch.py",
    "workers/python/worker/supabase_headers.py",
    "workers/python/tests/test_batch_execution.py",
    "workers/python/Dockerfile",
    "workers/python/requirements-runtime-py312.lock",
    "workers/python/image_security_report.py",
    "engine/kernel/python/requirements.txt",
    "apps/web/nextjs-app/.env.example",
    "apps/web/nextjs-app/package.json",
    "apps/web/nextjs-app/package-lock.json",
    "apps/web/nextjs-app/next.config.mjs",
    "scripts/release_preflight.py",
    "scripts/release_security.py",
    "scripts/release_runtime_eligibility.py",
    "scripts/tests/test_release_runtime_eligibility.py",
    "docs/recovery/R10C36_wolfi_runtime_review.json",
    "scripts/tests/test_release_security.py",
    "scripts/tests/test_release_preflight.py",
    "docs/recovery/R10C2_security_baseline.json",
    "docs/recovery/R10C31_security_baseline.json",
    "docs/recovery/R10C32_ubuntu_vendor_review.json",
    "workers/python/runtime_qualification.py",
    "workers/python/runtime_inventory.py",
    "scripts/tests/test_release_runtime_inventory.py",
    "supabase/tests/r10da_execution_gate_contract.sql",
    "supabase/tests/r10da_database_advisor_contract.sql",
    "apps/web/nextjs-app/src/lib/workflows/execution-gate.ts",
    "apps/web/nextjs-app/src/app/api/runs/route.ts",
    "apps/web/nextjs-app/src/app/projects/[id]/page.tsx",
    "apps/web/nextjs-app/src/app/projects/[id]/ProjectHubClient.tsx",
    "apps/web/nextjs-app/tests/r10da-execution-gate.test.mjs",
    "apps/web/nextjs-app/tests/r09a-auth-storage.mjs",
    "apps/web/nextjs-app/tests/r09b-ert-workflow.mjs",
    "apps/web/nextjs-app/tests/r10b-browser-workbench.mjs",
    "workers/python/tests/test_image_security_report.py",
    "apps/web/nextjs-app/tests/r10c2-worker-proxy.mjs",
    "apps/web/nextjs-app/tests/r10c2-operational.mjs",
    "apps/web/nextjs-app/tests/r10c2-operational.test.mjs",
    "workers/python/tests/fixtures/syscal_sample.csv",
    "apps/web/nextjs-app/public/examples/ert-observation-package-v1.json",
)
EVIDENCE_FILES = (
    "release-preflight.json",
    "base-image-digest.txt",
    "worker-image-inspect.json",
    "worker-runtime-identity.json",
    "runtime-qualification.json",
    "worker-os.txt",
    "runtime-dependencies.txt",
    "image-vulnerabilities.json",
    "image-scan-summary.json",
    "migration-versions.txt",
    "web-build-id.txt",
    "operational-readiness.json",
    "batch-readiness.json",
    "base-os-packages.tsv",
    "worker-os-packages.tsv",
    "worker-os-source-packages.tsv",
    "worker-image-archive.sha256",
    "web-audit.json",
    "security-disposition.json",
)


class ContractError(ValueError):
    """Safe error message: never interpolate URL or credential values."""


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ContractError(message)


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def git(root: Path, *args: str) -> str:
    return subprocess.check_output(
        ["git", "-C", str(root), *args], stderr=subprocess.DEVNULL, text=True,
    )


def checkout_revision(root: Path, expected: str | None = None) -> str:
    revision = git(root, "rev-parse", "HEAD").strip()
    require(bool(REVISION.fullmatch(revision)), "Invalid checkout revision")
    require(expected is None or revision == expected, "Checkout is not the requested source revision")
    return revision


def validate_tracked_paths(paths: list[str]) -> None:
    require(not any(".idea" in (part.casefold() for part in Path(p).parts)
                    or p.casefold().endswith(".iml") for p in paths),
            "Machine-specific IDE metadata is tracked")
    names = [Path(p).name.casefold() for p in paths]
    require(not any((name == ".env" or name.startswith(".env.")) and
                    name != ".env.example" for name in names),
            "An environment file other than an example is tracked")
    require([p for p in paths if Path(p).name.casefold() == "fly.toml"] in ([], ["fly.toml"]),
            "Unexpected duplicate Fly rollback configuration")


def validate_fly(config: dict) -> dict:
    require(config.get("build") == {"dockerfile": "workers/python/Dockerfile"},
            "Worker must build using the root-context Dockerfile")
    require(config.get("env") == {"HEALTH_PORT": "8080"},
            "Fly environment must contain only the documented health port")
    require(config.get("processes") == {"app": "python -m worker.main"},
            "Unexpected worker process command")
    services = config.get("services", [])
    require(isinstance(services, list) and len(services) == 1,
            "Expected exactly one worker health service")
    service = services[0]
    require(service.get("processes") == ["app"] and service.get("internal_port") == 8080
            and service.get("protocol") == "tcp", "Worker health service port mismatch")
    require(service.get("auto_stop_machines") is False
            and service.get("auto_start_machines") is True
            and type(service.get("min_machines_running")) is int
            and service["min_machines_running"] >= 1,
            "Queue polling must not scale to zero")
    checks = service.get("http_checks", [])
    require(isinstance(checks, list) and len(checks) == 1
            and checks[0].get("path") == "/ready" and checks[0].get("method") == "GET",
            "Readiness must use /ready, not liveness")
    require(config.get("deploy", {}).get("strategy") == "rolling",
            "Unexpected worker deployment strategy")
    require(config.get("vm") == [{"cpu_kind": "shared", "cpus": 1, "memory_mb": 512}],
            "Worker VM profile differs from operational acceptance")
    return {"resource_profile": {"memory_bytes": 512 * 1024 * 1024, "cpu_count": 1},
            "dockerfile": config["build"]["dockerfile"], "build_context": ".",
            "health_port": 8080, "readiness_path": "/ready", "scale_to_zero": False}


def validate_worker_configuration(config: dict) -> dict:
    """Provider-neutral resource and lifecycle contract, not a live config."""
    expected = {
        "schema": "geophysics-os/worker-deployment/v1",
        "dockerfile": "workers/python/Dockerfile", "build_context": ".",
        "platform": "linux/amd64",
        "resource_profile": {"memory_bytes": 512 * 1024 * 1024, "cpu_count": 1},
        "runtime_qualification": {"profile": "ubuntu24-candidate", "base_tag": "ubuntu:24.04",
                                  "python": "3.12", "uid": 10001, "gid": 10001,
                                  "docker_disposable": {"root_read_only": True, "tmpfs_bytes": 134217728,
                                                        "tmp_mount_flags": ["nodev", "noexec", "nosuid", "rw"],
                                                        "capabilities": "none", "no_new_privileges": True,
                                                        "seccomp_filter": True},
                                  "hosted_equivalence_qualified": False},
        "continuous": {"command": ["python", "-m", "worker.main"], "health_port": 8080,
                       "readiness_path": "/ready", "min_instances": 1, "public_ingress": False,
                       "provider_candidate": "google-cloud-run-worker-pool"},
        "batch": {"command": ["python", "-m", "worker.main", "--mode", "batch", "--max-jobs", "4",
                              "--claim-window-seconds", "120"],
                  "provider_candidate": "google-cloud-run-job", "tasks": 1, "parallelism": 1,
                  "max_retries": 0, "task_timeout_seconds": 240, "scheduler_interval_minutes": 5,
                  "public_ingress": False},
        "deployment_authorized": False,
    }
    require(json.dumps(config, sort_keys=True) == json.dumps(expected, sort_keys=True),
            "Worker deployment contract differs from reviewed candidate profile")
    return config


def source_hashes(root: Path) -> dict:
    # Retain the legacy Fly manifest as an optional, checksummed rollback
    # reference, not a requirement for the new provider-neutral runtime.
    paths = SOURCE_FILES + (("fly.toml",) if (root / "fly.toml").is_file() else ())
    return {name: sha256(root / name) for name in paths}


def worker_configuration(root: Path) -> dict:
    return validate_worker_configuration(load_json(root / "deploy/worker-contract.json"))


def validate_web_template(text: str) -> None:
    required = {"NEXT_PUBLIC_SUPABASE_URL", "NEXT_PUBLIC_SUPABASE_ANON_KEY",
                "SUPABASE_SERVICE_ROLE_KEY"}
    seen = set()
    for line in text.splitlines():
        key, sep, value = line.partition("=")
        if sep and key in required:
            require(key not in seen and not value.strip(), "Web environment example must not contain credentials or origins")
            seen.add(key)
    require(seen == required, "Web environment example is incomplete")


def migration_index(root: Path, paths: list[str]) -> list[dict]:
    migrations = sorted(p for p in paths if p.startswith("supabase/migrations/")
                        and p.endswith(".sql"))
    require(len(migrations) >= 27, "Incomplete migration chain")
    indexed = []
    for i, path in enumerate(migrations, 1):
        match = re.fullmatch(r"supabase/migrations/(\d{4})_[^/]+\.sql", path)
        require(bool(match and match[1] == f"{i:04d}"), "Migration versions are not contiguous and unique")
        indexed.append({"version": match[1], "file": path, "sha256": sha256(root / path)})
    return indexed


def key_role_sanity(value: str, expected: str) -> None:
    # A legacy JWT role is an unverified structural hint, never an auth check.
    require(len(value) >= 16 and not any(c.isspace() for c in value)
            and value not in {"your-anon-key-here", "your-service-role-key-here"},
            "Missing, placeholder or malformed Supabase key")
    require(not (expected == "anon" and value.startswith("sb_secret_"))
            and not (expected == "service_role" and value.startswith("sb_publishable_")),
            "Supabase public and privileged keys are reversed")
    if value.count(".") == 2:
        try:
            payload = value.split(".")[1]
            decoded = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
            matches = isinstance(decoded, dict) and decoded.get("role") == expected
        except (ValueError, UnicodeError):
            matches = False
        require(matches, "Unexpected role in Supabase JWT configuration")


def validate_environment(env: dict, mode: str) -> dict:
    if mode == "repository":
        return {"mode": mode, "environment_checked": False}
    web = env.get("NEXT_PUBLIC_SUPABASE_URL", "")
    worker = env.get("SUPABASE_URL", "")
    require(web == worker, "Web and worker Supabase origins differ")
    if mode == "disposable":
        require(web == LOCAL_ORIGIN and env.get("GEO_R09A_QA") == "1",
                "Disposable preflight requires the exact guarded loopback origin")
    else:
        require(mode == "hosted-plan" and bool(HOSTED_ORIGIN.fullmatch(web))
                and not any(env.get(name) for name in
                            ("GEO_R09A_QA", "GEO_R09B_QA", "GEO_R10B_BROWSER_QA", "GEO_R10C2_QA")),
                "Hosted planning needs an HTTPS Supabase origin with all QA modes disabled")
    if mode == "hosted-plan":
        expected = env.get("GEO_EXPECTED_STAGING_SUPABASE_REF", "")
        legacy = env.get("GEO_LEGACY_SUPABASE_REF", "")
        require(bool(re.fullmatch(r"[a-z0-9]{20}", expected))
                and bool(re.fullmatch(r"[a-z0-9]{20}", legacy))
                and expected != legacy and web == f"https://{expected}.supabase.co",
                "Hosted plan must name a distinct new staging project and match its exact origin")
    anon = env.get("NEXT_PUBLIC_SUPABASE_ANON_KEY", "")
    service = env.get("SUPABASE_SERVICE_ROLE_KEY", "")
    require(anon != service, "Public and privileged Supabase keys must differ")
    key_role_sanity(anon, "anon")
    key_role_sanity(service, "service_role")
    if mode == "hosted-plan":
        require(bool(re.fullmatch(r"sb_publishable_[A-Za-z0-9_-]{20,}", anon))
                and bool(re.fullmatch(r"sb_secret_[A-Za-z0-9_-]{20,}", service)),
                "Fresh hosted staging requires publishable and secret API keys")
    require(not any(name.startswith("NEXT_PUBLIC_") and value == service
                    for name, value in env.items())
            and not any(env.get(name) for name in ("NEXT_PUBLIC_SUPABASE_SERVICE_ROLE_KEY",
                                                    "NEXT_PUBLIC_SUPABASE_SECRET_KEY",
                                                    "NEXT_PUBLIC_OPENAI_API_KEY")),
            "A privileged key is configured in the web public environment")
    require(not env.get("OPENAI_API_KEY"), "AI is not an enabled release workflow")
    require(env.get("HEALTH_PORT", "8080") == "8080", "Worker health port differs from continuous runtime configuration")
    return {"mode": mode, "environment_checked": True, "matching_supabase_origins": True,
            "credentials_authenticated": False, "ai_enabled": False}


def preflight(root: Path, env: dict, mode: str, expected: str | None = None) -> dict:
    revision = checkout_revision(root, expected)
    require(not git(root, "status", "--porcelain", "--untracked-files=all").strip(),
            "Release preflight requires a clean committed checkout")
    paths = git(root, "ls-files", "-z").rstrip("\0").split("\0")
    validate_tracked_paths(paths)
    require(all(name in paths for name in SOURCE_FILES), "Release source file is not tracked")
    require(not finding_paths(root, paths), "Potential privileged Supabase credential in tracked source; run credential hygiene check")
    config = worker_configuration(root)
    validate_web_template((root / "apps/web/nextjs-app/.env.example").read_text(encoding="utf-8"))
    return {
        "schema": "geophysics-os/release-preflight/v2", "source_revision": revision,
        "source_files": source_hashes(root),
        "migrations": migration_index(root, paths), "worker_configuration": config,
        "environment": validate_environment(env, mode),
        "scientific_scope": "ert_qc_only", "field_inversion_qualified": False,
        "deployment_authorized": False,
    }


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def validate_operational(report: dict, revision: str, image_id: str, env: dict, profile: dict,
                         require_hardening: bool = True) -> dict:
    """Reject incomplete, contradictory or foreign disposable operational evidence."""
    require(report["schema"] == "geophysics-os/operational-readiness/v2"
            and report["source_revision"] == revision and report["worker_image_id"] == image_id
            and report["ci_run_id"] == env["GITHUB_RUN_ID"]
            and report["ci_run_attempt"] == env["GITHUB_RUN_ATTEMPT"]
            and report["scope"] == "disposable_only" and report["scientific_scope"] == "ert_qc_only"
            and report["deployment_authorized"] is False and report["status"] == "passed"
            and report["profile"] == profile,
            "Operational evidence identity, profile or scope mismatch")
    cap = profile["memory_bytes"]
    uuid = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
    digest = re.compile(r"[0-9a-f]{64}")
    all_runs: set[str] = set()
    all_jobs: set[str] = set()

    def number(n, minimum=0, maximum=None):
        return type(n) is int and n >= minimum and (maximum is None or n <= maximum)

    def identity(run_id, job_id):
        require(bool(uuid.fullmatch(run_id) and uuid.fullmatch(job_id))
                and run_id not in all_runs and job_id not in all_jobs,
                "Duplicate or invalid operational run/job identity")
        all_runs.add(run_id)
        all_jobs.add(job_id)

    def worker_id(value):
        return isinstance(value, str) and value.startswith("r10c2-") and bool(uuid.fullmatch(value[6:]))

    def resources(w):
        if require_hardening:
            require(w.get("security") == {"cap_eff": 0, "cap_bnd": 0, "no_new_privs": 1, "seccomp": 2},
                    "Worker process hardening missing or incorrect")
            require(w.get("filesystem") == {"root_read_only": True, "tmpfs": True, "tmp_capacity_bytes": 128 * 1024 * 1024,
                                            "tmp_mount_flags": ["nodev", "noexec", "nosuid", "rw"]},
                    "Worker filesystem hardening missing or incorrect")
        require(worker_id(w["worker_id"]) and w["memory_limit_bytes"] == cap
                and number(w["memory_peak_bytes"], 1, cap - 1) and w["oom_kill"] == 0
                and number(w["cpu_usage_usec"], 1) and number(w["elapsed_ms"], 1),
                "Worker resource accounting exceeds or omits the candidate profile")
        cpu = w["cpu_max"].split()
        require(len(cpu) == 2 and cpu[0].isdigit() and cpu[1].isdigit()
                and int(cpu[0]) == int(cpu[1]) > 0, "Worker CPU quota is not one CPU")
        return w["worker_id"]

    def run(r, attempt, expected_worker=None):
        identity(r["run_id"], r["job_id"])
        require(bool(uuid.fullmatch(r["tenant"])) and worker_id(r["worker_id"])
                and (expected_worker is None or r["worker_id"] == expected_worker)
                and type(r["attempt"]) is int and r["attempt"] == attempt
                and number(r["rows"], 1) and number(r["bytes"], 1, 20 * 1024 * 1024)
                and number(r["queue_ms"]) and number(r["run_ms"])
                and bool(digest.fullmatch(r["raw_sha256"]) and digest.fullmatch(r["manifest_sha256"]))
                and ((r["format"] == "csv" and r["verified_files"] == 6)
                     or (r["format"] == "ert-observation-package/v1" and r["verified_files"] == 3)),
                "Incomplete or invalid verified operational publication")

    capacity = report["capacity"]
    require(capacity["jobs"] == 8 and capacity["tenants"] == 2 and capacity["simultaneous_claims"] == 2
            and number(capacity["wall_ms"], 1, 360000)
            and len(capacity["workers"]) == 2 and len(capacity["runs"]) == 8,
            "Incomplete bounded capacity acceptance")
    workers = {resources(w) for w in capacity["workers"]}
    require(len(workers) == 2, "Capacity requires two distinct workers")
    tenants: dict[str, list] = {}
    for r in capacity["runs"]:
        run(r, 1)
        tenants.setdefault(r["tenant"], []).append(r)
    require({r["worker_id"] for r in capacity["runs"]} == workers and len(tenants) == 2,
            "Capacity requires both workers and both tenants")
    for rows in tenants.values():
        require(len(rows) == 4 and sorted(r["rows"] for r in rows if r["format"] == "csv") == [5, 500, 5000]
                and sum(r["format"] == "ert-observation-package/v1" for r in rows) == 1,
                "Capacity fixture mix does not match the bounded acceptance profile")

    dependencies = report["dependencies"]
    active = resources(dependencies["worker"])
    require(active in workers, "Dependency recovery did not use a surviving capacity worker")
    for kind in ("database", "storage"):
        drill = dependencies[kind]
        require(drill["health"] == 200 and drill["not_ready"] == 503 and drill["recovered_ready"] == 200
                and number(drill["observed_failure_ms"], 1, 180000)
                and number(drill["recovery_ms"], 1, 90000)
                and number(drill["rejected_requests"], 1),
                "Dependency outage/readiness recovery was not observed")
        run(drill["run"], 1 if kind == "database" else 2, active)
    require(dependencies["database"]["queued_attempts_during_fault"] == 0
            and number(dependencies["database"]["rejected_claims"], 1)
            and dependencies["storage"]["retry_observed"] is True
            and number(dependencies["storage"]["rejected_input_downloads"], 4),
            "Dependency drill lacks real claim or storage retry evidence")
    exhausted = dependencies["storage"]["exhaustion"]
    identity(exhausted["run_id"], exhausted["job_id"])
    require(exhausted["attempts"] == 3 and exhausted["status"] == "failed"
            and exhausted["revision_count"] == 0 and exhausted["artifact_count"] == 0
            and exhausted["export_status"] == 409 and number(exhausted["elapsed_ms"], 25000, 200000),
            "Persistent fault did not exhaust the bounded retry budget cleanly")

    interrupted = report["interruption"]
    old = interrupted["interrupted_worker_id"]
    require(worker_id(old) and old not in workers and interrupted["signal"] == "KILL"
            and interrupted["exit_code"] == 137 and interrupted["claim_attempt"] == 1
            and interrupted["uncommitted_publications"] == 0
            and interrupted["lease_deadline_accelerated"] is True
            and interrupted["real_backoff_observed"] is True
            and interrupted["stale_renewal_rejected"] is True and interrupted["stale_publication_rejected"] is True
            and number(interrupted["recovery_ms"], 1, 360000),
            "Worker interruption or fenced lease recovery not proven")
    run(interrupted["run"], 2)
    replacement = interrupted["run"]["worker_id"]
    require(replacement not in workers | {old}, "Interrupted worker was not replaced")
    rollback = report["rollback"]
    require(rollback["kind"] == "same_image_direct_route_single_replica" and rollback["replicas"] == 1
            and rollback["previous_manifest_sha256"] == capacity["runs"][0]["manifest_sha256"]
            and rollback["retained_manifest_sha256"] == rollback["previous_manifest_sha256"]
            and rollback["version_rollback_tested"] is False and rollback["database_restore_tested"] is False
            and resources(rollback["worker"]) == replacement,
            "Operational rollback evidence is incomplete or overclaims scope")
    run(rollback["run"], 1, replacement)
    return {"status": "passed", "capacity_jobs": 8, "failed_retry_exhaustion_jobs": 1,
            "verified_successful_jobs": len(all_runs) - 1, "capacity_workers": 2,
            "capacity_wall_ms": capacity["wall_ms"],
            "capacity_jobs_per_minute": round(8 * 60000 / capacity["wall_ms"], 2),
            "capacity_max_queue_ms": max(r["queue_ms"] for r in capacity["runs"]),
            "capacity_max_run_ms": max(r["run_ms"] for r in capacity["runs"]),
            "capacity_peak_memory_bytes": max(w["memory_peak_bytes"] for w in capacity["workers"]),
            "resource_profile": profile, "lease_deadline_accelerated": True,
            "worker_no_capabilities_no_new_privileges": require_hardening,
            "worker_read_only_root_restricted_tmpfs": require_hardening,
            "version_rollback_tested": False, "database_restore_tested": False}



def validate_batch(report: dict, revision: str, image_id: str, env: dict, profile: dict) -> dict:
    require(report["schema"] == "geophysics-os/batch-readiness/v2"
            and report["source_revision"] == revision and report["worker_image_id"] == image_id
            and report["ci_run_id"] == env["GITHUB_RUN_ID"] and report["ci_run_attempt"] == env["GITHUB_RUN_ATTEMPT"]
            and report["scope"] == "disposable_only" and report["deployment_authorized"] is False
            and report["profile"] == profile, "Wrong batch evidence source, image or scope")
    require(report["idle_exit"] == 0 and report["dependency_failure_exit"] == 1
            and report["attempts_preserved_during_fault"] is True
            and report["claim_limit"] == 1 and report["limit_exit"] == 0
            and report["queued_after_limit"] == 1 and report["simultaneous_distinct_claims"] == 2
            and report["overlap_exits"] == [0, 0] and report["queue_empty"] is True,
            "Incomplete finite execution evidence")
    runs = report["runs"]
    uid = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
    require(len(runs) == 3 and len({r["run_id"] for r in runs}) == 3
            and len({r["job_id"] for r in runs}) == 3
            and len({r["worker_id"] for r in runs}) == 3 and len({r["tenant"] for r in runs}) == 2
            and sorted(r["format"] for r in runs) == ["csv", "csv", "ert-observation-package/v1"]
            and all(uid.fullmatch(r["run_id"]) and uid.fullmatch(r["job_id"]) and uid.fullmatch(r["tenant"])
                    and r["worker_id"].startswith("r10c2-") and uid.fullmatch(r["worker_id"][6:])
                    and type(r["attempt"]) is int and r["attempt"] == 1
                    and type(r["rows"]) is int and r["rows"] > 0
                    and type(r["bytes"]) is int and r["bytes"] > 0
                    and r["verified_files"] == (6 if r["format"] == "csv" else 3)
                    and re.fullmatch(r"[0-9a-f]{64}", r["raw_sha256"])
                    and re.fullmatch(r"[0-9a-f]{64}", r["manifest_sha256"])
                    and r["queue_ms"] >= 0 and r["run_ms"] >= 0 for r in runs),
            "Invalid batch publication evidence")
    resources = report["overlap_resources"]
    cpu = resources["cpu_max"].split()
    require(resources["worker_id"] in {r["worker_id"] for r in runs}
            and resources["security"] == {"cap_eff": 0, "cap_bnd": 0, "no_new_privs": 1, "seccomp": 2}
            and resources["filesystem"] == {"root_read_only": True, "tmpfs": True, "tmp_capacity_bytes": 128 * 1024 * 1024,
                                             "tmp_mount_flags": ["nodev", "noexec", "nosuid", "rw"]}
            and resources["memory_limit_bytes"] == profile["memory_bytes"]
            and 0 < resources["memory_peak_bytes"] < profile["memory_bytes"]
            and resources["oom_kill"] == 0 and resources["cpu_usage_usec"] > 0
            and len(cpu) == 2 and all(n.isdecimal() for n in cpu)
            and int(cpu[0]) == int(cpu[1]) > 0,
            "Invalid bounded worker resource or privilege evidence")
    return {"verified_jobs": 3, "idle_exit": True, "claim_limit_observed": True,
            "dependency_failure_observed": True, "overlapping_distinct_claims": True,
            "hosted_scheduler_qualified": False}


def finalize(root: Path, evidence: Path, env: dict) -> dict:
    """Index evidence only after the disposable integration step succeeded."""
    revision = checkout_revision(root, env.get("GITHUB_SHA", ""))
    require(env.get("GITHUB_ACTIONS") == "true"
            and bool(re.fullmatch(r"[1-9][0-9]*", env.get("GITHUB_RUN_ID", "")))
            and bool(re.fullmatch(r"[1-9][0-9]*", env.get("GITHUB_RUN_ATTEMPT", ""))),
            "Final evidence index requires GitHub Actions run identity")
    before = load_json(evidence / "release-preflight.json")
    require(before["schema"] == "geophysics-os/release-preflight/v2"
            and before["source_revision"] == revision
            and before["environment"] == validate_environment(env, "disposable")
            and before["deployment_authorized"] is False, "Preflight is not the current disposable candidate")
    require(before["source_files"] == source_hashes(root),
            "Release source files changed after preflight")
    require(before["worker_configuration"] == worker_configuration(root),
            "Worker configuration evidence differs from source")
    paths = git(root, "ls-files", "-z").rstrip("\0").split("\0")
    require(not finding_paths(root, paths), "Potential privileged Supabase credential in tracked source")
    require(before["migrations"] == migration_index(root, paths), "Migration sources changed after preflight")
    versions = (evidence / "migration-versions.txt").read_text().splitlines()
    require(versions == [m["version"] for m in before["migrations"]],
            "Replayed migration ledger does not match the source chain")
    images = load_json(evidence / "worker-image-inspect.json")
    require(isinstance(images, list) and len(images) == 1, "Expected one built worker image")
    image = images[0]
    image_id = image.get("Id", "")
    require(bool(IMAGE_ID.fullmatch(image_id)) and image.get("Os") == "linux"
            and image.get("Architecture") == "amd64", "Invalid built worker image identity")
    config = image.get("Config", {})
    require(config.get("User") == "10001:10001"
            and config.get("Cmd") == ["python", "-m", "worker.main"]
            and (config.get("Labels") or {}).get("org.opencontainers.image.revision") == revision,
            "Worker image configuration or source label mismatch")
    runtime = load_json(evidence / "worker-runtime-identity.json")
    require(runtime == {"release_revision": revision, "worker_version": revision,
                        "engine_version": revision, "uid": 10001},
            "Running worker identity does not match the built source")
    base = (evidence / "base-image-digest.txt").read_text().strip()
    require(bool(BASE_DIGEST.fullmatch(base)), "Base image is not digest-pinned")
    scan = load_json(evidence / "image-scan-summary.json")
    raw_scan = load_json(evidence / "image-vulnerabilities.json")
    require(scan.get("image_id") == image_id and raw_scan.get("Metadata", {}).get("ImageID") == image_id,
            "Security evidence refers to a different image")
    counts = scan["severity_counts"]
    require(set(counts) == {"UNKNOWN", "LOW", "MEDIUM", "HIGH", "CRITICAL"}
            and all(type(n) is int and n >= 0 for n in counts.values()), "Invalid security counts")
    raw_counts = dict.fromkeys(counts, 0)
    require(isinstance(raw_scan.get("Results"), list) and bool(raw_scan["Results"]),
            "Missing raw scan results")
    for group in raw_scan["Results"]:
        for finding in group.get("Vulnerabilities") or []:
            severity = finding.get("Severity")
            require(severity in raw_counts, "Invalid raw scan severity")
            raw_counts[severity] += 1
    require(raw_counts == counts, "Image security counts differ from raw scan")
    blocked = counts["HIGH"] > 0 or counts["CRITICAL"] > 0
    require(scan["public_release_blocked"] is blocked, "Inconsistent image security gate")
    build_id = (evidence / "web-build-id.txt").read_text().strip()
    require(bool(re.fullmatch(r"[A-Za-z0-9_-]{1,128}", build_id))
            and (root / "apps/web/nextjs-app/.next/BUILD_ID").read_text().strip() == build_id,
            "Production web build identity changed during integration")
    require(all((evidence / name).is_file() and (evidence / name).stat().st_size > 0
                for name in EVIDENCE_FILES), "Incomplete release evidence")
    try:
        disposition = build_disposition(root, evidence)
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        raise ContractError("R10C3 security evidence failed reconciliation") from error
    require(disposition == load_json(evidence / "security-disposition.json"),
            "Security disposition differs from recomputed evidence")
    require(sha256(evidence / "worker-image.tar") == disposition["worker_archive_sha256"],
            "Scanned worker archive changed or is absent")
    operational = validate_operational(load_json(evidence / "operational-readiness.json"),
                                       revision, image_id, env, before["worker_configuration"]["resource_profile"])
    batch = validate_batch(load_json(evidence / "batch-readiness.json"), revision, image_id, env,
                           before["worker_configuration"]["resource_profile"])
    return {
        "schema": "geophysics-os/release-evidence/v5", "source_revision": revision,
        "ci": {"run_id": env["GITHUB_RUN_ID"], "run_attempt": env["GITHUB_RUN_ATTEMPT"],
               "scope": "disposable_release_job_evidence"},
        "worker": {"local_image_id": image_id, "base_digest": base, "registry_digest": None},
        "web": {"build_id": build_id, "artifact_deployed": False},
        "database": {"migration_versions": versions, "disposable_only": True},
        "image_security": {"severity_counts": counts, "raw_high_critical_blocked": blocked,
                           "public_release_blocked": not disposition["security_candidate_clear"]},
        "operational_readiness": operational, "batch_readiness": batch,
        "security_disposition": {"status": disposition["status"],
                                 "runtime_profile": disposition["runtime_profile"],
                                 "security_candidate_clear": disposition["security_candidate_clear"],
                                 "worker_archive_sha256": disposition["worker_archive_sha256"],
                                 "vendor_review_sha256": disposition["vendor_review_sha256"],
                                 "vendor_hold_count": len(disposition["vendor_holds"]),
                                 "runtime_remediation_clear": disposition["runtime_remediation"]["remediation_gate_clear"],
                                 "risk_exceptions_applied": 0},

        "evidence_sha256": {name: sha256(evidence / name) for name in EVIDENCE_FILES},
        "scientific_scope": "ert_qc_only", "field_inversion_qualified": False,
        "external_staging_authorized": False, "deployment_authorized": False,
    }


def staging_check(root: Path, evidence: Path, archive: Path) -> dict:
    """Offline integrity/eligibility check only; never authorize hosted actions."""
    repository = preflight(root, {}, "repository")
    index = load_json(evidence / "release-evidence.json")
    require(index["schema"] == "geophysics-os/release-evidence/v5"
            and index["source_revision"] == repository["source_revision"]
            and index["scientific_scope"] == "ert_qc_only"
            and index["field_inversion_qualified"] is False
            and index["external_staging_authorized"] is False
            and index["deployment_authorized"] is False,
            "Wrong source or scope for staging input review")
    require(set(index["evidence_sha256"]) == set(EVIDENCE_FILES)
            and all(sha256(evidence / name) == index["evidence_sha256"][name] for name in EVIDENCE_FILES),
            "Retained release evidence checksum mismatch")
    before = load_json(evidence / "release-preflight.json")
    require(before["schema"] == "geophysics-os/release-preflight/v2"
            and before["source_revision"] == repository["source_revision"]
            and before["source_files"] == repository["source_files"]
            and before["migrations"] == repository["migrations"]
            and before["worker_configuration"] == repository["worker_configuration"]
            and before["environment"]["mode"] == "disposable"
            and before["deployment_authorized"] is False,
            "Retained evidence does not match clean candidate checkout")
    require(index["ci"]["scope"] == "disposable_release_job_evidence"
            and all(re.fullmatch(r"[1-9][0-9]*", index["ci"][key]) for key in ("run_id", "run_attempt")),
            "Invalid retained CI run identity")
    try:
        disposition = build_disposition(root, evidence)
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        raise ContractError("Retained security evidence is inconsistent") from error
    require(disposition == load_json(evidence / "security-disposition.json")
            and index["security_disposition"] == {
                "status": disposition["status"],
                "runtime_profile": disposition["runtime_profile"],
                "security_candidate_clear": disposition["security_candidate_clear"],
                "worker_archive_sha256": disposition["worker_archive_sha256"],
                "vendor_review_sha256": disposition["vendor_review_sha256"],
                "vendor_hold_count": len(disposition["vendor_holds"]),
                "runtime_remediation_clear": disposition["runtime_remediation"]["remediation_gate_clear"],
                "risk_exceptions_applied": 0},
            "Retained security disposition was changed")
    require(disposition["security_candidate_clear"] is True
            and index["image_security"]["public_release_blocked"] is False,
            "Technical security gate blocks worker handoff and external staging")
    age = (datetime.now(timezone.utc) - datetime.fromisoformat(disposition["scan_created_at"])).total_seconds()
    require(-300 <= age <= 72 * 3600,
            "Scan evidence is stale or future-dated; rerun current release CI before staging review")
    image_id = disposition["worker_image_id"]
    revision = repository["source_revision"]
    image = load_json(evidence / "worker-image-inspect.json")[0]
    runtime = load_json(evidence / "worker-runtime-identity.json")
    versions = [m["version"] for m in repository["migrations"]]
    build_id = (evidence / "web-build-id.txt").read_text().strip()
    base = (evidence / "base-image-digest.txt").read_text().strip()
    require(index["worker"]["local_image_id"] == image_id
            and index["worker"]["base_digest"] == base and BASE_DIGEST.fullmatch(base)
            and index["worker"]["registry_digest"] is None
            and image["Config"]["User"] == "10001:10001"
            and image["Config"]["Cmd"] == ["python", "-m", "worker.main"]
            and runtime == {"release_revision": revision, "worker_version": revision,
                            "engine_version": revision, "uid": 10001}
            and index["database"]["disposable_only"] is True
            and index["database"]["migration_versions"] == versions
            and (evidence / "migration-versions.txt").read_text().splitlines() == versions
            and index["web"]["build_id"] == build_id and re.fullmatch(r"[A-Za-z0-9_-]{1,128}", build_id)
            and index["web"]["artifact_deployed"] is False
            and index["image_security"]["severity_counts"] == disposition["image_severity_counts"]
            and index["image_security"]["raw_high_critical_blocked"] is False,
            "Retained evidence overclaims deployment or has mismatched runtime, migrations or image identity")
    run_env = {"GITHUB_RUN_ID": index["ci"]["run_id"], "GITHUB_RUN_ATTEMPT": index["ci"]["run_attempt"]}
    operational = validate_operational(load_json(evidence / "operational-readiness.json"),
                                       repository["source_revision"], disposition["worker_image_id"],
                                       run_env, repository["worker_configuration"]["resource_profile"])
    require(index["operational_readiness"] == operational, "Retained operational evidence is inconsistent")
    batch = validate_batch(load_json(evidence / "batch-readiness.json"), repository["source_revision"], image_id,
                           run_env, repository["worker_configuration"]["resource_profile"])
    require(index["batch_readiness"] == batch, "Retained batch evidence is inconsistent")
    require(sha256(archive) == disposition["worker_archive_sha256"], "Worker archive does not match tested bytes")
    return {"schema": "geophysics-os/staging-input-review/v5", "source_revision": repository["source_revision"],
            "ci": index["ci"], "worker_image_id": disposition["worker_image_id"],
            "worker_archive_sha256": disposition["worker_archive_sha256"], "technical_security_gate_clear": True,
            "disposable_operational_evidence_valid": True, "disposable_batch_evidence_valid": True, "complete_workflow_status_verified": False,
            "registry_digest": None, "hosted_web_artifact_qualified": False,
            "residual_severity_review_required": bool(disposition["image_severity_counts"]["MEDIUM"] or disposition["image_severity_counts"]["LOW"]),
            "hosted_staging_qualified": False, "version_rollback_tested": False, "database_restore_tested": False,
            "external_staging_authorized": False, "deployment_authorized": False}



def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("preflight")
    check.add_argument("--mode", choices=("repository", "disposable", "hosted-plan"), default="repository")
    check.add_argument("--expected-revision")
    check.add_argument("--output", type=Path)
    final = sub.add_parser("finalize")
    final.add_argument("--evidence", type=Path, required=True)
    stage = sub.add_parser("staging-check")
    stage.add_argument("--evidence", type=Path, required=True)
    stage.add_argument("--worker-archive", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "preflight":
            result = preflight(args.root, os.environ, args.mode, args.expected_revision)
            output = args.output
        elif args.command == "finalize":
            result = finalize(args.root, args.evidence, os.environ)
            output = args.evidence / "release-evidence.json"
        else:
            result = staging_check(args.root, args.evidence, args.worker_archive)
            output = None
        encoded = json.dumps(result, indent=2, sort_keys=True) + "\n"
        if output:
            output.write_text(encoded, encoding="utf-8")
        print(encoded, end="")
    except ContractError as error:
        print("Release contract rejected: " + str(error), file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.CalledProcessError):
        print("Release contract rejected: required Git, configuration or evidence is missing or malformed",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
