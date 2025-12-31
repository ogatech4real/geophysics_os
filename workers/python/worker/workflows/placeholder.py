"""
Placeholder workflow handlers.

These handlers maintain backward compatibility while the real implementations
are being developed.
"""

import json
import os
import uuid
import hashlib
from datetime import datetime, timezone
from typing import Dict, Any
from ..contracts import WorkflowResult, WorkflowContext
from .base import create_workflow_result, create_artifact_spec

WORKER_ID = os.environ.get("WORKER_ID", f"worker-{uuid.uuid4()}")

def now_iso() -> str:
    """Get current UTC timestamp as ISO string."""
    return datetime.now(timezone.utc).isoformat()

def sha256_bytes(b: bytes) -> str:
    """Compute SHA-256 hash of bytes."""
    return hashlib.sha256(b).hexdigest()


def handle_qc_placeholder(
    payload: Dict[str, Any],
    run_row: Dict[str, Any],
    context: WorkflowContext,
) -> WorkflowResult:
    """Placeholder QC workflow handler.
    
    Args:
        payload: Job payload
        run_row: Run row from database
        context: Workflow context
        
    Returns:
        WorkflowResult with placeholder QC artifact
    """
    user_id = run_row["created_by"]
    run_id = run_row["id"]
    
    # Create placeholder QC summary
    qc_data = {
        "type": "qc_summary",
        "generated_at": now_iso(),
        "worker_id": WORKER_ID,
        "payload_preview": payload,
        "notes": "placeholder QC summary (replace with real QC metrics)",
    }
    
    qc_bytes = json.dumps(qc_data, indent=2, sort_keys=True).encode("utf-8")
    content_hash = sha256_bytes(qc_bytes)
    
    artifact = create_artifact_spec(
        artifact_type="qc_summary",
        bucket="artifacts",
        path=f"{user_id}/{run_id}/qc_summary/qc_summary.json",
        content=qc_bytes,
        content_type="application/json",
        metadata={
            "content_type": "application/json",
            "bytes": len(qc_bytes),
            "workflow_name": run_row.get("workflow_name"),
            "workflow_version": payload.get("workflow_version", "0.1.0"),
            "engine_version": context.engine_version,
            "config_hash": run_row.get("config_hash", ""),
            "worker_id": WORKER_ID,
            "generated_at": now_iso(),
        },
    )
    
    return create_workflow_result(
        status="succeeded",
        artifacts=[artifact],
    )


def handle_ert_ip_placeholder(
    payload: Dict[str, Any],
    run_row: Dict[str, Any],
    context: WorkflowContext,
) -> WorkflowResult:
    """Placeholder ERT/IP workflow handler.
    
    Args:
        payload: Job payload
        run_row: Run row from database
        context: Workflow context
        
    Returns:
        WorkflowResult with placeholder artifacts
    """
    # For now, same as QC placeholder
    return handle_qc_placeholder(payload, run_row, context)

