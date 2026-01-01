"""Seismic inversion workflow handler (baseline stub)."""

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


def handle_seismic_inversion(
    payload: Dict[str, Any],
    run_row: Dict[str, Any],
    context: WorkflowContext,
) -> WorkflowResult:
    """Seismic inversion workflow handler.
    
    For Phase 2, this produces a baseline implementation with velocity section plots.
    In production, this would implement 2D ray tracing + travel-time inversion.
    """
    user_id = run_row["created_by"]
    run_id = run_row["id"]
    dataset_id = payload.get("dataset_id") or run_row.get("dataset_id")
    
    errors = []
    artifacts = []
    dimensionality = "2d"  # Seismic inversion is 2D
    
    # Create spatial metadata
    spatial_metadata = {
        "dimensionality": "2d",
        "bounds": payload.get("config", {}).get("domain", {
            "x_min": 0.0, "x_max": 100.0,
            "z_min": 0.0, "z_max": 50.0,
        }),
    }
    
    # Baseline implementation: structured output
    seismic_result = {
        "status": "baseline_implementation",
        "message": "Seismic inversion baseline - velocity section plots available (2D)",
        "method": "seismic",
        "model_estimate": {
            "velocity": [],  # Would contain velocity model
            "dimensionality": "2d",  # NEW: Explicit dimensionality
            "mesh": {
                "type": "grid",
                "dimensionality": "2d",
            },
        },
        "provenance": {
            "workflow_name": run_row.get("workflow_name", "seismic_inversion"),
            "workflow_version": payload.get("workflow_version", "0.1.0"),
            "engine_version": context.engine_version,
            "config_hash": run_row.get("config_hash", ""),
            "worker_id": WORKER_ID,
            "timestamp": now_iso(),
            "spatial": spatial_metadata,  # NEW: Explicit spatial metadata
        },
    }
    
    # If dataset_id provided, try to generate velocity section plot
    if dataset_id:
        try:
            import numpy as np
            from ..qc.plotter import plot_seismic_section, plot_ray_coverage
            
            # Create example 2D velocity model
            nx, nz = 50, 25
            x_coords = np.linspace(0.0, 100.0, nx)
            z_coords = np.linspace(0.0, 50.0, nz)
            
            # Example velocity model (would come from inversion)
            # Simple layered model: faster velocity at depth
            velocity_model = np.ones((nz, nx)) * 2000.0  # 2000 m/s base
            velocity_model[nz//2:, :] = 3000.0  # 3000 m/s at depth
            
            # Generate velocity section plot
            _, section_plot_bytes = plot_seismic_section(
                velocity_model,
                x_coords,
                z_coords,
                title="Seismic Inversion: Velocity Section (2D)",
                units="m/s",
            )
            
            if section_plot_bytes:
                artifacts.append(create_artifact_spec(
                    artifact_type="inversion_plot",
                    bucket="artifacts",
                    path=f"{user_id}/{run_id}/inversion/velocity_section_2d.png",
                    content=section_plot_bytes,
                    content_type="image/png",
                    metadata={
                        "content_type": "image/png",
                        "bytes": len(section_plot_bytes),
                        "plot_type": "section_2d",
                        "plot_title": "Seismic Inversion: Velocity Section (2D)",
                        "dimensionality": "2d",  # NEW: Explicit dimensionality
                        "workflow_name": run_row.get("workflow_name", "seismic_inversion"),
                        "worker_id": WORKER_ID,
                        "generated_at": now_iso(),
                    },
                ))
            
            # Generate ray coverage plot (example)
            sources = [(0.0, 0.0), (50.0, 0.0), (100.0, 0.0)]
            receivers = [(i*5.0, 0.0) for i in range(21)]  # Receivers every 5m
            
            _, coverage_plot_bytes = plot_ray_coverage(
                sources,
                receivers,
                title="Seismic Ray Coverage (2D)",
            )
            
            if coverage_plot_bytes:
                artifacts.append(create_artifact_spec(
                    artifact_type="inversion_plot",
                    bucket="artifacts",
                    path=f"{user_id}/{run_id}/inversion/ray_coverage_2d.png",
                    content=coverage_plot_bytes,
                    content_type="image/png",
                    metadata={
                        "content_type": "image/png",
                        "bytes": len(coverage_plot_bytes),
                        "plot_type": "coverage_2d",
                        "plot_title": "Seismic Ray Coverage (2D)",
                        "dimensionality": "2d",  # NEW: Explicit dimensionality
                        "workflow_name": run_row.get("workflow_name", "seismic_inversion"),
                        "worker_id": WORKER_ID,
                        "generated_at": now_iso(),
                    },
                ))
        except Exception as e:
            # Non-fatal: continue without plots
            errors.append(f"Could not generate seismic plots: {e}")
    
    seismic_bytes = json.dumps(seismic_result, indent=2, sort_keys=True).encode("utf-8")
    
    artifacts.append(create_artifact_spec(
        artifact_type="inversion_model",
        bucket="artifacts",
        path=f"{user_id}/{run_id}/inversion/inversion_model.json",
        content=seismic_bytes,
        content_type="application/json",
        metadata={
            "content_type": "application/json",
            "bytes": len(seismic_bytes),
            "workflow_name": run_row.get("workflow_name", "seismic_inversion"),
            "dimensionality": "2d",  # NEW: Explicit dimensionality
            "worker_id": WORKER_ID,
            "generated_at": now_iso(),
        },
    ))
    
    return create_workflow_result(
        status="succeeded",
        artifacts=artifacts,
        errors=errors if errors else None,
    )

