"""
Generic UQ workflow handler.

Computes uncertainty quantification for inversion results.
"""

import os
import json
import hashlib
import requests
import numpy as np
from datetime import datetime, timezone
from typing import Dict, Any
from ..contracts import WorkflowResult, WorkflowContext
from .base import create_workflow_result, create_artifact_spec

# Import engine
import sys
from pathlib import Path
engine_path = Path(__file__).parent.parent.parent.parent.parent / "engine" / "kernel" / "python"
sys.path.insert(0, str(engine_path))

from geophos_engine.uq import get_uq_method, UQConfig

WORKER_ID = os.environ.get("WORKER_ID", "worker-unknown")

def now_iso() -> str:
    """Get current UTC timestamp as ISO string."""
    return datetime.now(timezone.utc).isoformat()

def sha256_bytes(b: bytes) -> str:
    """Compute SHA-256 hash of bytes."""
    return hashlib.sha256(b).hexdigest()


def handle_uq_generic(
    payload: Dict[str, Any],
    run_row: Dict[str, Any],
    context: WorkflowContext,
) -> WorkflowResult:
    """Generic UQ workflow handler.
    
    This handler:
    1. Loads inversion model artifact
    2. Loads inversion history (for Jacobian if available)
    3. Computes UQ using selected method
    4. Generates UQ summary artifact
    
    Args:
        payload: Job payload
        run_row: Run row from database
        context: Workflow context
        
    Returns:
        WorkflowResult with UQ artifacts
    """
    user_id = run_row["created_by"]
    run_id = run_row["id"]
    
    errors = []
    artifacts = []
    
    try:
        # Fetch inversion model artifact
        from ..config import SUPABASE_URL, SERVICE_ROLE_KEY
        from ..supabase_headers import service_headers
        REST = f"{SUPABASE_URL}/rest/v1"
        HEADERS = {
            **service_headers(SERVICE_ROLE_KEY),
            "Content-Type": "application/json",
        }
        
        # Find inversion model artifact
        params = f"run_id=eq.{run_id}&type=eq.inversion_model&select=*&limit=1"
        r = requests.get(f"{REST}/artifacts?{params}", headers=HEADERS, timeout=30)
        r.raise_for_status()
        model_artifacts = r.json()
        
        if not model_artifacts:
            errors.append("inversion_model artifact not found")
            return create_workflow_result(status="failed", artifacts=[], errors=errors)
        
        model_artifact = model_artifacts[0]
        
        # Download and parse inversion model
        from ..utils.storage import download_from_storage
        model_bytes = download_from_storage(model_artifact["uri"], user_id)
        inversion_model = json.loads(model_bytes.decode("utf-8"))
        
        # Get UQ method from config
        uq_method_key = payload.get("config", {}).get("uq_method", "linearized:1.0.0")
        uq_method = get_uq_method(uq_method_key)
        
        if not uq_method:
            errors.append(f"UQ method not found: {uq_method_key}")
            return create_workflow_result(status="failed", artifacts=[], errors=errors)
        
        # Prepare UQ config
        uq_config = UQConfig(
            method=uq_method_key.split(":")[0],
            seed=payload.get("config", {}).get("uq_seed"),
            n_samples=payload.get("config", {}).get("uq_n_samples", 100),
            confidence_level=payload.get("config", {}).get("uq_confidence_level", 0.95),
        )
        
        # For MVP: use simplified observations from inversion model
        # In production, would load from dataset
        observations = {
            "data": inversion_model.get("model_estimate", {}).get("predicted", []),
            "weights": None,
        }
        
        # Get forward model (simplified - in production would load from engine)
        def dummy_forward(inputs, config):
            return {"predicted": {"apparent_resistivity": inputs.get("subsurface", {}).get("resistivity", [])}}
        
        # Compute UQ
        uq_result = uq_method.compute_uncertainty(
            model_estimate=inversion_model.get("model_estimate", {}),
            forward_model=dummy_forward,
            observations=observations,
            jacobian=None,  # Would load from inversion_history if available
            config=uq_config,
        )
        
        # Create UQ summary artifact
        uq_summary = {
            "parameter_uncertainties": uq_result.parameter_uncertainties,
            "prediction_uncertainties": uq_result.prediction_uncertainties,
            "sensitivities": uq_result.sensitivities,
            "method": uq_result.method,
            "method_version": uq_result.method_version,
            "seed": uq_result.seed,
            "diagnostics": uq_result.diagnostics,
            "provenance": {
                "workflow_name": run_row.get("workflow_name", "uq_generic"),
                "workflow_version": payload.get("workflow_version", "0.1.0"),
                "engine_version": context.engine_version,
                "config_hash": run_row.get("config_hash", ""),
                "raw_sha256": run_row.get("raw_sha256", ""),
                "normalized_sha256": run_row.get("normalized_sha256", ""),
                "worker_id": WORKER_ID,
                "timestamp": now_iso(),
            },
        }
        
        uq_bytes = json.dumps(uq_summary, indent=2, sort_keys=True).encode("utf-8")
        uq_hash = sha256_bytes(uq_bytes)
        
        artifacts.append(create_artifact_spec(
            artifact_type="uq_summary",
            bucket="artifacts",
            path=f"{user_id}/{run_id}/uq/uq_summary.json",
            content=uq_bytes,
            content_type="application/json",
            metadata={
                "content_type": "application/json",
                "bytes": len(uq_bytes),
                "workflow_name": run_row.get("workflow_name", "uq_generic"),
                "worker_id": WORKER_ID,
                "generated_at": now_iso(),
                "uq_method": uq_result.method,
                "uq_method_version": uq_result.method_version,
            },
        ))
        
    except Exception as e:
        errors.append(f"UQ computation failed: {e}")
        return create_workflow_result(status="failed", artifacts=artifacts, errors=errors)
    
    return create_workflow_result(
        status="succeeded" if not errors else "failed",
        artifacts=artifacts,
        errors=errors,
    )

