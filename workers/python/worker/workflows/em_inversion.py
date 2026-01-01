"""EM inversion workflow handler (baseline stub)."""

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
    return datetime.now(timezone.utc).isoformat()

def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def handle_em_inversion(
    payload: Dict[str, Any],
    run_row: Dict[str, Any],
    context: WorkflowContext,
) -> WorkflowResult:
    """EM inversion workflow handler.
    
    EM inversion is kept as 1D (layered inversion) for MVP.
    This is explicitly labeled as "1d" - not "2d" or "3d".
    """
    user_id = run_row["created_by"]
    run_id = run_row["id"]
    
    dimensionality = "1d"  # EM inversion is 1D (layered model)
    
    # Create spatial metadata
    spatial_metadata = {
        "dimensionality": dimensionality,
        "bounds": {
            "z_min": 0.0,
            "z_max": 100.0,  # Depth for 1D layered model
        },
    }
    
    em_result = {
        "status": "baseline_implementation",
        "message": "EM inversion baseline - 1D layered inversion (MVP)",
        "method": "em",
        "model_estimate": {
            "layers": [],  # Would contain layered model [{"thickness": float, "conductivity": float}, ...]
            "dimensionality": dimensionality,  # NEW: Explicit dimensionality (1d)
            "mesh": {
                "type": "layered",
                "dimensionality": "1d",
            },
        },
        "provenance": {
            "workflow_name": run_row.get("workflow_name", "em_inversion"),
            "workflow_version": payload.get("workflow_version", "0.1.0"),
            "engine_version": context.engine_version,
            "config_hash": run_row.get("config_hash", ""),
            "worker_id": WORKER_ID,
            "timestamp": now_iso(),
            "spatial": spatial_metadata,  # NEW: Explicit spatial metadata
            "note": "EM inversion is 1D layered model (MVP). 3D EM requires Maxwell solver.",
        },
    }
    
    em_bytes = json.dumps(em_result, indent=2, sort_keys=True).encode("utf-8")
    
    artifacts = [
        create_artifact_spec(
            artifact_type="inversion_model",
            bucket="artifacts",
            path=f"{user_id}/{run_id}/inversion/inversion_model.json",
            content=em_bytes,
            content_type="application/json",
            metadata={
                "content_type": "application/json",
                "bytes": len(em_bytes),
                "workflow_name": run_row.get("workflow_name", "em_inversion"),
                "dimensionality": dimensionality,  # NEW: Explicit dimensionality (1d)
                "worker_id": WORKER_ID,
                "generated_at": now_iso(),
            },
        )
    ]
    
    return create_workflow_result(status="succeeded", artifacts=artifacts)

