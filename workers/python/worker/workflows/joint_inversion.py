"""
Joint inversion workflow handler (multi-physics placeholder).

Creates structured joint inversion plans and optionally runs sequential inversions.
"""

import os
import json
import hashlib
import requests
from datetime import datetime, timezone
from typing import Dict, Any, List
from ..contracts import WorkflowResult, WorkflowContext
from .base import create_workflow_result, create_artifact_spec

# Import engine
import sys
from pathlib import Path
engine_path = Path(__file__).parent.parent.parent.parent.parent / "engine" / "kernel" / "python"
sys.path.insert(0, str(engine_path))

from geophos_engine.joint.base import JointInversionInput, JointInversionSolver
from geophos_engine.types import ModelIdentity

WORKER_ID = os.environ.get("WORKER_ID", "worker-unknown")

def now_iso() -> str:
    """Get current UTC timestamp as ISO string."""
    return datetime.now(timezone.utc).isoformat()

def sha256_bytes(b: bytes) -> str:
    """Compute SHA-256 hash of bytes."""
    return hashlib.sha256(b).hexdigest()


def handle_joint_inversion(
    payload: Dict[str, Any],
    run_row: Dict[str, Any],
    context: WorkflowContext,
) -> WorkflowResult:
    """Joint inversion workflow handler.
    
    This handler:
    1. Validates input datasets
    2. Creates joint inversion plan
    3. Optionally runs sequential inversions (MVP)
    4. Generates joint_plan.json artifact
    
    Args:
        payload: Job payload (must include dataset_ids list)
        run_row: Run row from database
        context: Workflow context
        
    Returns:
        WorkflowResult with joint inversion artifacts
    """
    user_id = run_row["created_by"]
    run_id = run_row["id"]
    
    errors = []
    artifacts = []
    
    try:
        # Extract dataset IDs from payload
        dataset_ids = payload.get("dataset_ids", [])
        if not dataset_ids or not isinstance(dataset_ids, list):
            errors.append("dataset_ids (list) is required")
            return create_workflow_result(status="failed", artifacts=[], errors=errors)
        
        # Fetch dataset rows
        from ..config import SUPABASE_URL, SERVICE_ROLE_KEY
        from ..supabase_headers import service_headers
        REST = f"{SUPABASE_URL}/rest/v1"
        HEADERS = {
            **service_headers(SERVICE_ROLE_KEY),
            "Content-Type": "application/json",
        }
        
        # Query datasets
        dataset_ids_str = ",".join([f"'{did}'" for did in dataset_ids])
        params = f"id=in.({dataset_ids_str})&select=id,method,format,normalized_uri,raw_sha256,normalized_dataset_sha256"
        r = requests.get(f"{REST}/datasets?{params}", headers=HEADERS, timeout=30)
        r.raise_for_status()
        dataset_rows = r.json()
        
        if len(dataset_rows) != len(dataset_ids):
            errors.append(f"Expected {len(dataset_ids)} datasets, found {len(dataset_rows)}")
            return create_workflow_result(status="failed", artifacts=[], errors=errors)
        
        # Prepare joint inversion input
        joint_input = JointInversionInput(
            datasets=[
                {
                    "method": d.get("method", "unknown"),
                    "dataset_id": d.get("id"),
                    "normalized_uri": d.get("normalized_uri", ""),
                    "raw_sha256": d.get("raw_sha256", ""),
                    "normalized_sha256": d.get("normalized_dataset_sha256", ""),
                }
                for d in dataset_rows
            ],
            shared_geometry=payload.get("config", {}).get("shared_geometry"),
            coupling_parameters=payload.get("config", {}).get("coupling_parameters"),
            method_configs=payload.get("config", {}).get("method_configs", {}),
        )
        
        # Create joint inversion solver (placeholder)
        solver_identity = ModelIdentity(
            method="joint",
            model_name="sequential_placeholder",
            model_version="0.1.0",
        )
        solver = JointInversionSolver(solver_identity)
        
        # Create plan
        plan = solver.create_plan(joint_input)
        
        # Optionally run sequential inversions (MVP)
        # For now, just create the plan artifact
        
        # Create joint plan artifact
        joint_plan_dict = {
            "methods": plan.methods,
            "coupling_strategy": plan.coupling_strategy,
            "shared_geometry": plan.shared_geometry,
            "coupling_parameters": plan.coupling_parameters,
            "execution_plan": plan.execution_plan,
            "assumptions": plan.assumptions,
            "limitations": plan.limitations,
            "provenance": {
                "workflow_name": run_row.get("workflow_name", "joint_inversion"),
                "workflow_version": payload.get("workflow_version", "0.1.0"),
                "engine_version": context.engine_version,
                "config_hash": run_row.get("config_hash", ""),
                "dataset_ids": dataset_ids,
                "worker_id": WORKER_ID,
                "timestamp": now_iso(),
            },
        }
        
        plan_bytes = json.dumps(joint_plan_dict, indent=2, sort_keys=True).encode("utf-8")
        plan_hash = sha256_bytes(plan_bytes)
        
        artifacts.append(create_artifact_spec(
            artifact_type="joint_plan",
            bucket="artifacts",
            path=f"{user_id}/{run_id}/joint/joint_plan.json",
            content=plan_bytes,
            content_type="application/json",
            metadata={
                "content_type": "application/json",
                "bytes": len(plan_bytes),
                "workflow_name": run_row.get("workflow_name", "joint_inversion"),
                "worker_id": WORKER_ID,
                "generated_at": now_iso(),
                "methods": plan.methods,
                "coupling_strategy": plan.coupling_strategy,
            },
        ))
        
    except Exception as e:
        errors.append(f"Joint inversion planning failed: {e}")
        return create_workflow_result(status="failed", artifacts=artifacts, errors=errors)
    
    return create_workflow_result(
        status="succeeded" if not errors else "failed",
        artifacts=artifacts,
        errors=errors,
    )

