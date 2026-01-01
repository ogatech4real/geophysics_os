"""GPR inversion workflow handler (baseline stub)."""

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


def handle_gpr_inversion(
    payload: Dict[str, Any],
    run_row: Dict[str, Any],
    context: WorkflowContext,
) -> WorkflowResult:
    """GPR inversion workflow handler.
    
    For Phase 2, this produces a baseline implementation with radargram and depth section plots.
    In production, this would implement radargram processing + time-to-depth conversion.
    """
    user_id = run_row["created_by"]
    run_id = run_row["id"]
    dataset_id = payload.get("dataset_id") or run_row.get("dataset_id")
    
    errors = []
    artifacts = []
    dimensionality = "2d"  # GPR inversion is 2D
    
    # Create spatial metadata
    spatial_metadata = {
        "dimensionality": "2d",
        "bounds": payload.get("config", {}).get("domain", {
            "x_min": 0.0, "x_max": 100.0,
            "z_min": 0.0, "z_max": 10.0,  # GPR typically shallow
        }),
    }
    
    # Baseline implementation: structured output
    gpr_result = {
        "status": "baseline_implementation",
        "message": "GPR inversion baseline - radargram and depth section plots available (2D)",
        "method": "gpr",
        "model_estimate": {
            "reflectivity": [],  # Would contain reflectivity model
            "dimensionality": "2d",  # NEW: Explicit dimensionality
            "mesh": {
                "type": "grid",
                "dimensionality": "2d",
            },
        },
        "provenance": {
            "workflow_name": run_row.get("workflow_name", "gpr_inversion"),
            "workflow_version": payload.get("workflow_version", "0.1.0"),
            "engine_version": context.engine_version,
            "config_hash": run_row.get("config_hash", ""),
            "worker_id": WORKER_ID,
            "timestamp": now_iso(),
            "spatial": spatial_metadata,  # NEW: Explicit spatial metadata
        },
    }
    
    # If dataset_id provided, try to generate plots
    if dataset_id:
        try:
            import numpy as np
            from ..qc.plotter import plot_radargram, plot_depth_section
            
            # Create example 2D radargram (time domain)
            n_traces = 50
            n_samples = 200
            positions = np.linspace(0.0, 100.0, n_traces)
            time_axis = np.linspace(0.0, 100.0, n_samples)  # nanoseconds
            
            # Example traces (would come from actual data)
            traces = []
            for i in range(n_traces):
                trace = np.sin(2 * np.pi * i / 10.0 + np.linspace(0, 4*np.pi, n_samples))
                traces.append(trace.tolist())
            
            # Generate radargram plot
            _, radargram_plot_bytes = plot_radargram(
                traces,
                positions=positions.tolist(),
                time_axis=time_axis.tolist(),
                title="GPR Radargram (2D)",
            )
            
            if radargram_plot_bytes:
                artifacts.append(create_artifact_spec(
                    artifact_type="inversion_plot",
                    bucket="artifacts",
                    path=f"{user_id}/{run_id}/inversion/radargram_2d.png",
                    content=radargram_plot_bytes,
                    content_type="image/png",
                    metadata={
                        "content_type": "image/png",
                        "bytes": len(radargram_plot_bytes),
                        "plot_type": "radargram_2d",
                        "plot_title": "GPR Radargram (2D)",
                        "dimensionality": "2d",  # NEW: Explicit dimensionality
                        "workflow_name": run_row.get("workflow_name", "gpr_inversion"),
                        "worker_id": WORKER_ID,
                        "generated_at": now_iso(),
                    },
                ))
            
            # Create example depth section (after time-to-depth conversion)
            nx, nz = 50, 25
            x_coords = np.linspace(0.0, 100.0, nx)
            z_coords = np.linspace(0.0, 10.0, nz)  # Shallow for GPR
            
            # Example reflectivity model
            reflectivity_model = np.ones((nz, nx)) * 0.1
            reflectivity_model[nz//3:2*nz//3, :] = 0.5  # Higher reflectivity layer
            
            # Generate depth section plot
            _, depth_plot_bytes = plot_depth_section(
                reflectivity_model,
                x_coords,
                z_coords,
                title="GPR Depth Section (2D)",
            )
            
            if depth_plot_bytes:
                artifacts.append(create_artifact_spec(
                    artifact_type="inversion_plot",
                    bucket="artifacts",
                    path=f"{user_id}/{run_id}/inversion/depth_section_2d.png",
                    content=depth_plot_bytes,
                    content_type="image/png",
                    metadata={
                        "content_type": "image/png",
                        "bytes": len(depth_plot_bytes),
                        "plot_type": "section_2d",
                        "plot_title": "GPR Depth Section (2D)",
                        "dimensionality": "2d",  # NEW: Explicit dimensionality
                        "workflow_name": run_row.get("workflow_name", "gpr_inversion"),
                        "worker_id": WORKER_ID,
                        "generated_at": now_iso(),
                    },
                ))
        except Exception as e:
            # Non-fatal: continue without plots
            errors.append(f"Could not generate GPR plots: {e}")
    
    gpr_bytes = json.dumps(gpr_result, indent=2, sort_keys=True).encode("utf-8")
    
    artifacts.append(create_artifact_spec(
        artifact_type="inversion_model",
        bucket="artifacts",
        path=f"{user_id}/{run_id}/inversion/inversion_model.json",
        content=gpr_bytes,
        content_type="application/json",
        metadata={
            "content_type": "application/json",
            "bytes": len(gpr_bytes),
            "workflow_name": run_row.get("workflow_name", "gpr_inversion"),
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

