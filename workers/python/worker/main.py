"""
Worker main loop - orchestration only.

This module handles:
- Job polling and locking
- State transitions
- Workflow dispatch
- Artifact persistence
- Error handling and retries

It does NOT contain:
- Parsing logic
- Physics computations
- QC metrics
- Plot generation
"""

import os
import time
import json
import uuid
import requests
import hashlib
from datetime import datetime, timezone
from typing import Dict, Any, Optional, List

# Import contracts and workflow system
from .contracts import (
    WorkflowPayload,
    WorkflowResult,
    ArtifactSpec,
    WorkflowContext,
    validate_workflow_payload,
    validate_artifact_spec,
)
from .workflows import get_workflow_handler, get_required_artifacts
from .utils.security import validate_storage_operation, validate_bucket, normalize_path
from .utils import sha256_bytes
from .errors import classify_error, create_error_report, PermanentError, TransientError
from .retry import should_retry, compute_backoff_delay, compute_next_run_at
from .logging import get_logger
from .health import start_health_server

# Environment (centralized config with validation)
from .config import SUPABASE_URL, SERVICE_ROLE_KEY, WORKER_ID, WORKER_VERSION, ENGINE_VERSION, validate_environment

# Logger
logger = get_logger()

# Module-level metrics (shared across functions)
_metrics = {
    "jobs_locked_count": 0,
    "jobs_succeeded_count": 0,
    "jobs_failed_count": 0,
    "jobs_retried_count": 0,
    "artifact_upload_failures": 0,
    "artifacts_created_count": 0,
    "last_job_processed_at": None,
}

# API endpoints
REST = f"{SUPABASE_URL}/rest/v1"
RPC = f"{SUPABASE_URL}/rest/v1/rpc"
STORAGE = f"{SUPABASE_URL}/storage/v1"

HEADERS = {
    "apikey": SERVICE_ROLE_KEY,
    "Authorization": f"Bearer {SERVICE_ROLE_KEY}",
    "Content-Type": "application/json",
    "Prefer": "return=representation",
}

# ============================================================================
# Supabase Client Functions (with retry)
# ============================================================================

def rpc_lock_next_job():
    """Atomically lock and return next queued job."""
    try:
        r = requests.post(
            f"{RPC}/lock_next_job",
            headers=HEADERS,
            data=json.dumps({"worker_id": WORKER_ID}),
            timeout=30,
        )
        r.raise_for_status()
        rows = r.json()
        if rows:
            job = rows[0]
            # Ensure attempts is set
            if "attempts" not in job:
                job["attempts"] = 1
            return job
        return None
    except requests.RequestException as e:
        # Classify and potentially retry
        is_transient, _ = classify_error(e)
        if is_transient:
            raise TransientError(f"Lock job failed: {e}") from e
        else:
            raise PermanentError(f"Lock job failed: {e}") from e


def patch(table: str, match: Dict[str, Any], payload: Dict[str, Any]):
    """Update rows in a table (with retry)."""
    params = "&".join([f"{k}=eq.{v}" for k, v in match.items()])
    try:
        r = requests.patch(
            f"{REST}/{table}?{params}",
            headers=HEADERS,
            data=json.dumps(payload),
            timeout=30,
        )
        r.raise_for_status()
        return r.json()
    except requests.RequestException as e:
        is_transient, _ = classify_error(e)
        if is_transient:
            raise TransientError(f"Patch {table} failed: {e}") from e
        else:
            raise PermanentError(f"Patch {table} failed: {e}") from e


def insert(table: str, payload: Dict[str, Any]):
    """Insert row into table (with retry)."""
    try:
        r = requests.post(
            f"{REST}/{table}",
            headers=HEADERS,
            data=json.dumps(payload),
            timeout=30,
        )
        r.raise_for_status()
        return r.json()
    except requests.RequestException as e:
        is_transient, _ = classify_error(e)
        if is_transient:
            raise TransientError(f"Insert {table} failed: {e}") from e
        else:
            raise PermanentError(f"Insert {table} failed: {e}") from e


def insert_batch(table: str, payloads: List[Dict[str, Any]]):
    """Batch insert rows into table.
    
    Args:
        table: Table name
        payloads: List of row dictionaries
        
    Returns:
        List of inserted rows
    """
    try:
        r = requests.post(
            f"{REST}/{table}",
            headers=HEADERS,
            data=json.dumps(payloads),
            timeout=60,
        )
        r.raise_for_status()
        return r.json()
    except requests.RequestException as e:
        is_transient, _ = classify_error(e)
        if is_transient:
            raise TransientError(f"Batch insert {table} failed: {e}") from e
        else:
            raise PermanentError(f"Batch insert {table} failed: {e}") from e


def select_one(table: str, filters: Dict[str, Any], columns: str = "*"):
    """Select one row from table."""
    params = "&".join([f"{k}=eq.{v}" for k, v in filters.items()])
    try:
        r = requests.get(
            f"{REST}/{table}?select={columns}&{params}&limit=1",
            headers=HEADERS,
            timeout=30,
        )
        r.raise_for_status()
        rows = r.json()
        return rows[0] if rows else None
    except requests.RequestException as e:
        is_transient, _ = classify_error(e)
        if is_transient:
            raise TransientError(f"Select {table} failed: {e}") from e
        else:
            raise PermanentError(f"Select {table} failed: {e}") from e


def select(table: str, filters: Dict[str, Any], columns: str = "*"):
    """Select rows from table."""
    params = "&".join([f"{k}=eq.{v}" for k, v in filters.items()])
    try:
        r = requests.get(
            f"{REST}/{table}?select={columns}&{params}",
            headers=HEADERS,
            timeout=30,
        )
        r.raise_for_status()
        return r.json()
    except requests.RequestException as e:
        is_transient, _ = classify_error(e)
        if is_transient:
            raise TransientError(f"Select {table} failed: {e}") from e
        else:
            raise PermanentError(f"Select {table} failed: {e}") from e


def rpc_get_queue_metrics():
    """Get queue metrics (age, count) via RPC function."""
    try:
        r = requests.post(
            f"{RPC}/get_queue_age_alert",
            headers=HEADERS,
            data=json.dumps({"threshold_seconds": 86400}),  # 24 hours (just to get metrics)
            timeout=10,
        )
        r.raise_for_status()
        rows = r.json()
        if rows:
            return rows[0]
        return {"queued_jobs_count": 0, "oldest_queue_age_seconds": 0, "alert": False}
    except requests.RequestException:
        # Non-fatal - return defaults
        return {"queued_jobs_count": 0, "oldest_queue_age_seconds": 0, "alert": False}


def get_queue_metrics_direct():
    """Get queue metrics by direct query (fallback if RPC not available)."""
    try:
        # Get queued jobs count and oldest job
        r = requests.get(
            f"{REST}/jobs?select=id,created_at,status&status=eq.queued&order=created_at.asc&limit=1",
            headers=HEADERS,
            timeout=10,
        )
        r.raise_for_status()
        queued_jobs = r.json()
        
        # Count all queued jobs
        r_count = requests.get(
            f"{REST}/jobs?select=id&status=eq.queued",
            headers=HEADERS,
            timeout=10,
        )
        r_count.raise_for_status()
        queued_count = len(r_count.json())
        
        # Calculate queue age
        if queued_jobs and len(queued_jobs) > 0:
            oldest_created = datetime.fromisoformat(queued_jobs[0]["created_at"].replace("Z", "+00:00"))
            queue_age = int((datetime.now(timezone.utc) - oldest_created).total_seconds())
        else:
            queue_age = 0
        
        # Get running jobs count
        r_running = requests.get(
            f"{REST}/jobs?select=id&status=eq.running",
            headers=HEADERS,
            timeout=10,
        )
        r_running.raise_for_status()
        running_count = len(r_running.json())
        
        return {
            "queued_jobs_count": queued_count,
            "oldest_queue_age_seconds": queue_age,
            "running_jobs_count": running_count,
        }
    except requests.RequestException:
        # Non-fatal - return defaults
        return {
            "queued_jobs_count": 0,
            "oldest_queue_age_seconds": 0,
            "running_jobs_count": 0,
        }


def now_iso() -> str:
    """Get current UTC timestamp as ISO string."""
    return datetime.now(timezone.utc).isoformat()


# ============================================================================
# Storage Functions (with retry)
# ============================================================================

def storage_upload(bucket: str, path: str, content: bytes, content_type: str = "application/json") -> None:
    """Upload content to Supabase Storage (with retry).
    
    Args:
        bucket: Storage bucket name
        path: Storage path (must be normalized and validated)
        content: Content bytes
        content_type: MIME type
        
    Raises:
        ValueError: If bucket or path validation fails
        TransientError: If upload fails transiently
        PermanentError: If upload fails permanently
    """
    # Validate bucket
    validate_bucket(bucket)
    
    # Normalize path
    normalized_path = normalize_path(path)
    
    # Upload
    url = f"{STORAGE}/object/{bucket}/{normalized_path}"
    headers = {
        "apikey": SERVICE_ROLE_KEY,
        "Authorization": f"Bearer {SERVICE_ROLE_KEY}",
        "Content-Type": content_type,
        "x-upsert": "true",
    }
    
    try:
        r = requests.post(url, headers=headers, data=content, timeout=60)
        if r.status_code >= 400:
            # try PUT fallback
            r2 = requests.put(url, headers=headers, data=content, timeout=60)
            r2.raise_for_status()
    except requests.RequestException as e:
        is_transient, _ = classify_error(e)
        if is_transient:
            raise TransientError(f"Storage upload failed: {e}") from e
        else:
            raise PermanentError(f"Storage upload failed: {e}") from e


# ============================================================================
# Artifact Management (idempotent)
# ============================================================================

def create_artifact(
    artifact_spec: ArtifactSpec,
    workspace_id: str,
    created_by: str,
    run_id: str,
) -> str:
    """Create artifact in database and storage (idempotent).
    
    Args:
        artifact_spec: Artifact specification
        workspace_id: Workspace ID
        created_by: User ID
        run_id: Run ID
        
    Returns:
        Artifact ID
        
    Raises:
        ValueError: If validation fails
        PermanentError: If creation fails permanently
    """
    start_time = time.time()
    
    try:
        # Validate artifact spec
        validated = validate_artifact_spec(artifact_spec)
        
        # Validate storage operation
        validate_storage_operation(validated["bucket"], validated["path"], created_by)
        
        # Compute content hash (deterministic)
        content_hash = sha256_bytes(validated["bytes"])
        
        # Check for existing artifact (idempotency - use unique constraint)
        # Query by run_id, type, and content_sha256 for deduplication
        existing = select_one(
            "artifacts",
            {
                "run_id": run_id,
                "type": validated["type"],
                "content_sha256": content_hash,
            },
            columns="id,bucket,path",
        )
        
        if existing:
            logger.info(
                "artifact_deduplicated",
                run_id=run_id,
                artifact_id=existing["id"],
                content_hash=content_hash[:16],
            )
            return existing["id"]
        
        # Upload to storage (idempotent via x-upsert)
        storage_upload(
            bucket=validated["bucket"],
            path=validated["path"],
            content=validated["bytes"],
            content_type=validated["content_type"],
        )
        
        # Insert artifact row (DB uniqueness constraint prevents duplicates)
        # Inject worker_version and engine_version into metadata
        artifact_metadata = validated["metadata"].copy() if validated.get("metadata") else {}
        artifact_metadata.update({
            "worker_version": WORKER_VERSION,
            "engine_version": ENGINE_VERSION,
        })
        
        try:
            artifact = insert("artifacts", {
                "workspace_id": workspace_id,
                "created_by": created_by,
                "run_id": run_id,
                "type": validated["type"],
                "uri": f"supabase://{validated['bucket']}/{validated['path']}",
                "bucket": validated["bucket"],
                "path": validated["path"],
                "content_sha256": content_hash,
                "metadata": artifact_metadata,
            })
            
            artifact_id = artifact[0]["id"]
            duration_ms = (time.time() - start_time) * 1000
            
            logger.info(
                "artifact_created",
                run_id=run_id,
                artifact_id=artifact_id,
                artifact_type=validated["type"],
                duration_ms=duration_ms,
            )
            
            return artifact_id
            
        except requests.HTTPError as e:
            # Track artifact upload failures
            _metrics["artifact_upload_failures"] += 1
            # Check if it's a uniqueness violation (race condition)
            if e.response and e.response.status_code == 409:
                # Conflict - artifact already exists (concurrent worker)
                # Query again to get the existing artifact
                existing = select_one(
                    "artifacts",
                    {
                        "run_id": run_id,
                        "type": validated["type"],
                        "content_sha256": content_hash,
                    },
                    columns="id",
                )
                if existing:
                    logger.info(
                        "artifact_race_condition_resolved",
                        run_id=run_id,
                        artifact_id=existing["id"],
                    )
                    return existing["id"]
            
            raise PermanentError(f"Artifact insert failed: {e}") from e
            
    except Exception as e:
        duration_ms = (time.time() - start_time) * 1000
        logger.error(
            "artifact_creation_failed",
            error=e,
            run_id=run_id,
            duration_ms=duration_ms,
        )
        raise


def create_artifacts_batch(
    artifact_specs: List[ArtifactSpec],
    workspace_id: str,
    created_by: str,
    run_id: str,
) -> Dict[str, Any]:
    """Create multiple artifacts in batch (idempotent).
    
    Args:
        artifact_specs: List of artifact specifications
        workspace_id: Workspace ID
        created_by: User ID
        run_id: Run ID
        
    Returns:
        Dict with:
            - artifact_ids: List of successfully created artifact IDs
            - failed_types: List of artifact types that failed to create
    """
    artifact_ids = []
    failed_types = []
    
    for spec in artifact_specs:
        try:
            artifact_id = create_artifact(spec, workspace_id, created_by, run_id)
            artifact_ids.append(artifact_id)
        except Exception as e:
            failed_types.append(spec["type"])
            logger.error(
                "artifact_batch_item_failed",
                error=str(e),
                artifact_type=spec["type"],
                run_id=run_id,
            )
            # Continue with other artifacts
    
    return {
        "artifact_ids": artifact_ids,
        "failed_types": failed_types,
    }


def check_required_artifacts(run_id: str, required_types: List[str]) -> bool:
    """Check if all required artifacts exist for a run.
    
    Args:
        run_id: Run ID
        required_types: List of required artifact types
        
    Returns:
        True if all required artifacts exist
    """
    if not required_types:
        return True
    
    artifacts = select("artifacts", {"run_id": run_id}, columns="type")
    existing_types = {a["type"] for a in artifacts}
    
    return all(art_type in existing_types for art_type in required_types)


# ============================================================================
# Workflow Execution
# ============================================================================

def execute_workflow(
    payload: Dict[str, Any],
    run_row: Dict[str, Any],
) -> WorkflowResult:
    """Execute workflow handler.
    
    Args:
        payload: Job payload
        run_row: Run row from database
        
    Returns:
        WorkflowResult
        
    Raises:
        ValueError: If workflow not found or payload invalid
        RuntimeError: If workflow execution fails
    """
    start_time = time.time()
    workflow_name = run_row["workflow_name"]
    
    try:
        # Validate payload
        validated_payload = validate_workflow_payload(payload)
        
        # Get workflow handler
        try:
            handler = get_workflow_handler(workflow_name)
        except ValueError as e:
            raise PermanentError(f"Workflow dispatch failed: {e}") from e
        
        # Create context
        context = WorkflowContext(
            worker_id=WORKER_ID,
            engine_version=ENGINE_VERSION,
            timestamps={
                "created_at": run_row.get("created_at", now_iso()),
                "started_at": now_iso(),
            },
        )
        
        # Execute handler
        try:
            result = handler(validated_payload, run_row, context)
            duration_ms = (time.time() - start_time) * 1000
            
            logger.info(
                "workflow_executed",
                run_id=run_row["id"],
                workflow_name=workflow_name,
                status=result["status"],
                artifact_count=len(result.get("artifacts", [])),
                duration_ms=duration_ms,
            )
            
            return result
        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            logger.error(
                "workflow_execution_failed",
                error=e,
                run_id=run_row["id"],
                workflow_name=workflow_name,
                duration_ms=duration_ms,
            )
            raise RuntimeError(f"Workflow execution failed: {e}") from e
            
    except PermanentError:
        raise
    except Exception as e:
        # Classify unknown errors
        is_transient, _ = classify_error(e)
        if is_transient:
            raise TransientError(f"Workflow execution failed: {e}") from e
        else:
            raise PermanentError(f"Workflow execution failed: {e}") from e


# ============================================================================
# Main Worker Loop (with retry/backoff)
# ============================================================================

def process_job(job: Dict[str, Any], attempt: int) -> None:
    """Process a single job with retry logic.
    
    Args:
        job: Job dictionary
        attempt: Current attempt number
    """
    job_id = job["id"]
    run_id = job["run_id"]
    payload = job.get("payload") or {}
    max_attempts = job.get("max_attempts", 3)
    
    logger.info(
        "job_processing_started",
        job_id=job_id,
        run_id=run_id,
        attempts=attempt,
        max_attempts=max_attempts,
    )
    
    start_time = time.time()
    
    try:
        # Mark run as running and set worker version
        patch("runs", {"id": run_id}, {
            "status": "running",
            "started_at": now_iso(),
            "worker_version": WORKER_VERSION,
            "engine_version": ENGINE_VERSION,
        })
        
        # Fetch run row with ALL required fields (single query)
        run_row = select_one(
            "runs",
            {"id": run_id},
            columns="id,workspace_id,created_by,workflow_name,workflow_version,config,config_hash,project_id,created_at,dataset_id",
        )
        
        if not run_row:
            raise PermanentError(f"Run {run_id} not found")
        
        if not run_row.get("created_by"):
            raise PermanentError("Run missing created_by; cannot scope storage path safely")
        
        if not run_row.get("workspace_id"):
            raise PermanentError("Run missing workspace_id; cannot scope data safely")
        
        user_id = run_row["created_by"]
        workspace_id = run_row["workspace_id"]
        workflow_name = run_row["workflow_name"]
        
        # Execute workflow
        result = execute_workflow(payload, run_row)
        
        # Get required artifacts BEFORE persisting (for validation)
        required_artifacts = get_required_artifacts(workflow_name)
        
        # Persist artifacts (batch where possible)
        artifact_result = create_artifacts_batch(
            result["artifacts"],
            workspace_id,
            user_id,
            run_id,
        )
        artifact_ids = artifact_result["artifact_ids"]
        failed_artifact_types = artifact_result["failed_types"]
        
        # Verify required artifacts were created successfully
        if result["status"] == "succeeded" and required_artifacts:
            # Check both in-memory artifacts (from workflow) and database (after persistence)
            created_types = {a["type"] for a in result["artifacts"]}
            missing_in_memory = [art_type for art_type in required_artifacts if art_type not in created_types]
            
            if missing_in_memory:
                # Required artifacts not created by workflow
                result["status"] = "failed"
                result["errors"].append(f"Workflow did not create required artifacts: {missing_in_memory}")
            elif any(art_type in failed_artifact_types for art_type in required_artifacts):
                # Required artifacts failed to persist
                failed_required = [art_type for art_type in required_artifacts if art_type in failed_artifact_types]
                result["status"] = "failed"
                result["errors"].append(f"Required artifacts failed to persist: {failed_required}. Check artifact creation logs.")
            else:
                # Verify they were persisted to database (double-check)
                if not check_required_artifacts(run_id, required_artifacts):
                    # Artifacts created but not found in database (race condition or query issue)
                    result["status"] = "failed"
                    result["errors"].append(f"Required artifacts not found in database after creation: {required_artifacts}. This may be a timing issue.")
        
        # A successful result must have a persisted, tenant-scoped dataset
        # update; never report success with a missing normalized reference.
        if result["status"] == "succeeded" and result.get("updates") and "dataset" in result["updates"]:
            dataset_updates = dict(result["updates"]["dataset"])
            dataset_id = dataset_updates.pop("id")
            try:
                if dataset_id != run_row.get("dataset_id"):
                    raise PermanentError("Dataset update does not match the run")
                updated = patch("datasets", {
                    "id": dataset_id, "workspace_id": workspace_id, "created_by": user_id,
                }, dataset_updates)
                if not updated:
                    raise PermanentError("Dataset update affected no rows")
                logger.info("dataset_updated", dataset_id=dataset_id, run_id=run_id)
            except Exception as e:
                logger.error("dataset_update_failed", error=e, dataset_id=dataset_id, run_id=run_id)
                result["status"] = "failed"
                result["errors"].append(f"Dataset update failed: {e}")

        # Update run status
        duration_ms = (time.time() - start_time) * 1000
        
        if result["status"] == "succeeded":
            patch("jobs", {"id": job_id}, {
                "status": "succeeded",
                "last_error": None,
            })
            patch("runs", {"id": run_id}, {
                "status": "succeeded",
                "finished_at": now_iso(),
            })
            
            # Update metrics
            _metrics["jobs_succeeded_count"] += 1
            _metrics["artifacts_created_count"] += len(artifact_ids)
            
            logger.info(
                "job_completed",
                job_id=job_id,
                run_id=run_id,
                workflow_name=workflow_name,
                artifact_count=len(artifact_ids),
                duration_ms=duration_ms,
            )
        else:
            error_msg = "; ".join(result["errors"]) or "Workflow failed"
            patch("jobs", {"id": job_id}, {
                "status": "failed",
                "last_error": error_msg,
            })
            patch("runs", {"id": run_id}, {
                "status": "failed",
                "finished_at": now_iso(),
            })
            
            # Update metrics
            _metrics["jobs_failed_count"] += 1
            
            logger.error(
                "job_failed",
                error=RuntimeError(error_msg),
                job_id=job_id,
                run_id=run_id,
                workflow_name=workflow_name,
                duration_ms=duration_ms,
            )
    
    except PermanentError as e:
        # Permanent error - fail immediately
        duration_ms = (time.time() - start_time) * 1000
        error_report = create_error_report(e, {
            "workflow": run_row.get("workflow_name") if "run_row" in locals() else "unknown",
            "run_id": run_id,
            "job_id": job_id,
        })
        
        try:
            patch("jobs", {"id": job_id}, {
                "status": "failed",
                "last_error": json.dumps(error_report),
            })
            patch("runs", {"id": run_id}, {
                "status": "failed",
                "finished_at": now_iso(),
            })
        except Exception as e2:
            logger.error("failed_to_persist_error", error=e2, job_id=job_id)
        
        logger.error(
            "job_failed_permanent",
            error=e,
            job_id=job_id,
            run_id=run_id,
            attempts=attempt,
            duration_ms=duration_ms,
        )
        raise
    
    except TransientError as e:
        # Transient error - retry if within budget
        duration_ms = (time.time() - start_time) * 1000
        
        if attempt < max_attempts:
            # Schedule retry with backoff
            next_run_at = compute_next_run_at(attempt)
            _metrics["jobs_retried_count"] += 1
            try:
                patch("jobs", {"id": job_id}, {
                    "status": "queued",
                    "next_run_at": next_run_at,
                    "last_error": str(e),
                })
            except Exception as e2:
                logger.error("failed_to_schedule_retry", error=e2, job_id=job_id)
            
            logger.warning(
                "job_retry_scheduled",
                job_id=job_id,
                run_id=run_id,
                attempts=attempt,
                max_attempts=max_attempts,
                next_run_at=next_run_at,
                duration_ms=duration_ms,
            )
        else:
            # Max attempts reached - fail permanently
            error_report = create_error_report(e, {
                "workflow": run_row.get("workflow_name") if "run_row" in locals() else "unknown",
                "run_id": run_id,
                "job_id": job_id,
            })
            
            try:
                patch("jobs", {"id": job_id}, {
                    "status": "failed",
                    "last_error": json.dumps(error_report),
                })
                patch("runs", {"id": run_id}, {
                    "status": "failed",
                    "finished_at": now_iso(),
                })
            except Exception as e2:
                logger.error("failed_to_persist_error", error=e2, job_id=job_id)
            
            logger.error(
                "job_failed_max_attempts",
                error=e,
                job_id=job_id,
                run_id=run_id,
                attempts=attempt,
                max_attempts=max_attempts,
                duration_ms=duration_ms,
            )
        raise
    
    except Exception as e:
        # Unknown error - classify and handle
        is_transient, error_type = classify_error(e)
        duration_ms = (time.time() - start_time) * 1000
        
        if is_transient and attempt < max_attempts:
            # Treat as transient
            next_run_at = compute_next_run_at(attempt)
            try:
                patch("jobs", {"id": job_id}, {
                    "status": "queued",
                    "next_run_at": next_run_at,
                    "last_error": str(e),
                })
            except Exception as e2:
                logger.error("failed_to_schedule_retry", error=e2, job_id=job_id)
            
            logger.warning(
                "job_retry_scheduled_unknown",
                job_id=job_id,
                run_id=run_id,
                attempts=attempt,
                error_type=error_type,
                duration_ms=duration_ms,
            )
            raise TransientError(f"Unknown transient error: {e}") from e
        else:
            # Treat as permanent or max attempts reached
            error_report = create_error_report(e, {
                "workflow": run_row.get("workflow_name") if "run_row" in locals() else "unknown",
                "run_id": run_id,
                "job_id": job_id,
                "error_type": error_type,
            })
            
            try:
                patch("jobs", {"id": job_id}, {
                    "status": "failed",
                    "last_error": json.dumps(error_report),
                })
                patch("runs", {"id": run_id}, {
                    "status": "failed",
                    "finished_at": now_iso(),
                })
            except Exception as e2:
                logger.error("failed_to_persist_error", error=e2, job_id=job_id)
            
            logger.error(
                "job_failed_unknown",
                error=e,
                job_id=job_id,
                run_id=run_id,
                attempts=attempt,
                error_type=error_type,
                duration_ms=duration_ms,
            )
            raise PermanentError(f"Job failed: {e}") from e


def main():
    """Main worker loop - orchestration only."""
    # Validate environment at startup
    try:
        validate_environment()
        logger.info("environment_validated")
    except RuntimeError as e:
        logger.error("environment_validation_failed", error=str(e))
        raise
    
    # Start health check server
    health_port = int(os.environ.get("HEALTH_PORT", "8080"))
    try:
        health_thread = start_health_server(health_port)
        logger.info("health_server_started", port=health_port)
    except Exception as e:
        logger.warning("health_server_start_failed", error=str(e), port=health_port)
        # Continue without health server (non-fatal)
    
    logger.info("worker_started", engine_version=ENGINE_VERSION)
    
    # Metrics tracking
    heartbeat_counter = 0
    worker_start_time = time.time()
    
    # Reset module-level metrics
    _metrics.update({
        "jobs_locked_count": 0,
        "jobs_succeeded_count": 0,
        "jobs_failed_count": 0,
        "jobs_retried_count": 0,
        "artifact_upload_failures": 0,
        "artifacts_created_count": 0,
        "last_job_processed_at": None,
    })
    
    while True:
        job = None
        try:
            job = rpc_lock_next_job()
            if job:
                _metrics["jobs_locked_count"] += 1
        except Exception as e:
            logger.error("lock_next_job_failed", error=e)
            time.sleep(3)
            continue

        if not job:
            # Heartbeat every 10 iterations
            heartbeat_counter += 1
            if heartbeat_counter >= 10:
                # Collect queue metrics
                try:
                    queue_metrics = get_queue_metrics_direct()
                    
                    # Calculate worker uptime
                    uptime_seconds = int(time.time() - worker_start_time)
                    
                    # Log metrics
                    logger.info(
                        "heartbeat",
                        queue_age_seconds=queue_metrics.get("oldest_queue_age_seconds", 0),
                        queued_jobs_count=queue_metrics.get("queued_jobs_count", 0),
                        running_jobs_count=queue_metrics.get("running_jobs_count", 0),
                        jobs_locked_count=_metrics["jobs_locked_count"],
                        jobs_succeeded_count=_metrics["jobs_succeeded_count"],
                        jobs_failed_count=_metrics["jobs_failed_count"],
                        jobs_retried_count=_metrics["jobs_retried_count"],
                        artifacts_created_count=_metrics["artifacts_created_count"],
                        artifact_upload_failures=_metrics["artifact_upload_failures"],
                        worker_uptime_seconds=uptime_seconds,
                    )
                    
                    # Store metrics in database (non-blocking, don't fail if this fails)
                    try:
                        # Build details jsonb with worker_version (table doesn't have worker_version column)
                        details = {}
                        if WORKER_VERSION:
                            details["worker_version"] = WORKER_VERSION
                        
                        insert("worker_metrics", {
                            "worker_id": WORKER_ID,
                            "queue_age_seconds": queue_metrics.get("oldest_queue_age_seconds"),
                            "queued_jobs_count": queue_metrics.get("queued_jobs_count", 0),
                            "running_jobs_count": queue_metrics.get("running_jobs_count", 0),
                            "jobs_locked_count": _metrics["jobs_locked_count"],
                            "jobs_succeeded_count": _metrics["jobs_succeeded_count"],
                            "jobs_failed_count": _metrics["jobs_failed_count"],
                            "jobs_retried_count": _metrics["jobs_retried_count"],
                            "artifact_upload_failures": _metrics["artifact_upload_failures"],
                            "artifacts_created_count": _metrics["artifacts_created_count"],
                            "worker_uptime_seconds": uptime_seconds,
                            "last_job_processed_at": _metrics["last_job_processed_at"],
                            "engine_version": ENGINE_VERSION,
                            "details": details if details else None,
                        })
                    except Exception as e:
                        # Non-fatal - log but continue
                        logger.warning("metrics_store_failed", error=str(e))
                    
                    # Reset counters for next interval
                    _metrics["jobs_locked_count"] = 0
                    _metrics["jobs_succeeded_count"] = 0
                    _metrics["jobs_failed_count"] = 0
                    _metrics["jobs_retried_count"] = 0
                    _metrics["artifact_upload_failures"] = 0
                    _metrics["artifacts_created_count"] = 0
                    
                except Exception as e:
                    # Non-fatal - log but continue
                    logger.warning("heartbeat_metrics_failed", error=str(e))
                    logger.heartbeat()  # Fallback to simple heartbeat
                
                heartbeat_counter = 0
            time.sleep(2)
            continue

        job_id = job["id"]
        attempt = job.get("attempts", 1)
        
        try:
            process_job(job, attempt)
            _metrics["last_job_processed_at"] = now_iso()
        except (PermanentError, TransientError):
            # Already handled in process_job
            pass
        except Exception as e:
            # Unexpected error
            logger.error("job_processing_unexpected_error", error=e, job_id=job_id)
            _metrics["jobs_failed_count"] += 1

        time.sleep(1)


if __name__ == "__main__":
    main()
