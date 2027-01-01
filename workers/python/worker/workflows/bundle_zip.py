"""
ZIP bundle generation workflow.

Creates a deterministic ZIP bundle containing all artifacts for a run.
"""

import os
import json
import hashlib
import requests
from datetime import datetime, timezone
from typing import Dict, Any
from ..contracts import WorkflowResult, WorkflowContext
from ..bundling import create_deterministic_zip, compute_bundle_hash
from .base import create_workflow_result, create_artifact_spec

WORKER_ID = os.environ.get("WORKER_ID", "worker-unknown")

def now_iso() -> str:
    """Get current UTC timestamp as ISO string."""
    return datetime.now(timezone.utc).isoformat()

def sha256_bytes(b: bytes) -> str:
    """Compute SHA-256 hash of bytes."""
    return hashlib.sha256(b).hexdigest()


def handle_bundle_zip(
    payload: Dict[str, Any],
    run_row: Dict[str, Any],
    context: WorkflowContext,
) -> WorkflowResult:
    """ZIP bundle generation workflow handler.
    
    This handler:
    1. Fetches all artifacts for the run
    2. Downloads each artifact from storage
    3. Creates a deterministic ZIP bundle
    4. Uploads ZIP to storage
    5. Returns bundle artifact spec
    
    Args:
        payload: Job payload
        run_row: Run row from database
        context: Workflow context
        
    Returns:
        WorkflowResult with bundle artifact
    """
    user_id = run_row["created_by"]
    run_id = run_row["id"]
    workspace_id = run_row["workspace_id"]
    
    errors = []
    artifacts = []
    
    try:
        # Fetch all artifacts for this run
        from ..config import SUPABASE_URL, SERVICE_ROLE_KEY
        from ..supabase_headers import service_headers
        REST = f"{SUPABASE_URL}/rest/v1"
        HEADERS = {
            **service_headers(SERVICE_ROLE_KEY),
            "Content-Type": "application/json",
        }
        
        # Query artifacts
        params = f"run_id=eq.{run_id}&select=*&order=type.asc,path.asc"
        r = requests.get(f"{REST}/artifacts?{params}", headers=HEADERS, timeout=60)
        r.raise_for_status()
        artifact_rows = r.json()
        
        if not artifact_rows:
            errors.append("No artifacts found for this run")
            return create_workflow_result(status="failed", artifacts=[], errors=errors)
        
        # Prepare workflow info
        workflow_info = {
            "workflow_name": run_row.get("workflow_name", "unknown"),
            "workflow_version": payload.get("workflow_version", "0.1.0"),
            "engine_version": context.engine_version,
        }
        
        # Create deterministic ZIP
        zip_bytes = create_deterministic_zip(
            artifacts=artifact_rows,
            run_metadata=run_row,
            workflow_info=workflow_info,
            user_id=user_id,
        )
        
        # Compute hash
        zip_hash = compute_bundle_hash(zip_bytes)
        
        # Create bundle artifact
        bundle_path = f"{user_id}/{run_id}/bundle/results.zip"
        
        bundle_metadata = {
            "content_type": "application/zip",
            "bytes": len(zip_bytes),
            "workflow_name": run_row.get("workflow_name", "bundle_zip"),
            "workflow_version": payload.get("workflow_version", "0.1.0"),
            "engine_version": context.engine_version,
            "config_hash": run_row.get("config_hash", ""),
            "raw_sha256": run_row.get("raw_sha256", ""),
            "normalized_sha256": run_row.get("normalized_sha256", ""),
            "worker_id": WORKER_ID,
            "generated_at": now_iso(),
            "artifact_count": len(artifact_rows),
        }
        
        artifacts.append(create_artifact_spec(
            artifact_type="bundle_zip",
            bucket="artifacts",
            path=bundle_path,
            content=zip_bytes,
            content_type="application/zip",
            metadata=bundle_metadata,
        ))
        
    except Exception as e:
        errors.append(f"Bundle generation failed: {e}")
        return create_workflow_result(status="failed", artifacts=artifacts, errors=errors)
    
    return create_workflow_result(
        status="succeeded" if not errors else "failed",
        artifacts=artifacts,
        errors=errors,
    )

