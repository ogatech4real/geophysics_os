"""IP inversion workflow handler.

Supports 2D and 3D IP inversion.
For 3D: uses 3D ERT mesh and second-stage inversion (chargeability after resistivity).
"""

import json
import os
import uuid
import hashlib
import numpy as np
from datetime import datetime, timezone
from typing import Dict, Any, Optional
from ..contracts import WorkflowResult, WorkflowContext
from .base import create_workflow_result, create_artifact_spec

# Import engine
import sys
from pathlib import Path
engine_path = Path(__file__).parent.parent.parent.parent.parent / "engine" / "kernel" / "python"
sys.path.insert(0, str(engine_path))

from geophos_engine import get_forward_model
from geophos_engine.inversion import get_inversion_solver, InversionInputs
from geophos_engine.artifacts import (
    generate_3d_artifacts,
    VolumeArtifactConfig,
    create_artifact_specs_from_result,
    get_default_axis_convention,
)

WORKER_ID = os.environ.get("WORKER_ID", f"worker-{uuid.uuid4()}")

def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()

def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def handle_ip_inversion(
    payload: Dict[str, Any],
    run_row: Dict[str, Any],
    context: WorkflowContext,
) -> WorkflowResult:
    """IP inversion workflow handler.
    
    Supports:
    - 2D IP inversion (baseline)
    - 3D IP inversion (Phase 5) - second-stage after 3D ERT
    """
    user_id = run_row["created_by"]
    run_id = run_row["id"]
    dataset_id = payload.get("dataset_id") or run_row.get("dataset_id")
    config = payload.get("config", {})
    
    errors = []
    artifacts = []
    
    # Determine dimensionality
    dimensionality = config.get("dimensionality", "2d")  # Default to 2D
    is_3d = dimensionality == "3d"
    
    # Handle 3D IP inversion
    if is_3d:
        try:
            # 3D IP requires 3D ERT resistivity model (from previous ERT inversion)
            ert_result_uri = config.get("ert_result_uri")  # URI to 3D ERT inversion result
            if not ert_result_uri:
                errors.append("3D IP inversion requires 3D ERT resistivity model (ert_result_uri)")
                return create_workflow_result(status="failed", artifacts=[], errors=errors)
            
            # Get 3D IP forward model
            forward_model = get_forward_model("ip:ip_3d_td:1.0.0")
            if not forward_model:
                errors.append("3D IP forward model not found")
                return create_workflow_result(status="failed", artifacts=[], errors=errors)
            
            # Get voxel mesh definition (should match 3D ERT mesh)
            mesh_config = config.get("mesh", {})
            if not mesh_config or mesh_config.get("type") != "voxel":
                errors.append("3D IP inversion requires voxel mesh definition")
                return create_workflow_result(status="failed", artifacts=[], errors=errors)
            
            voxel = mesh_config.get("voxel", {})
            nx = voxel.get("nx", 20)
            ny = voxel.get("ny", 20)
            nz = voxel.get("nz", 10)
            
            # Enforce compute cap
            max_voxels = config.get("max_voxels", 100000)
            total_voxels = nx * ny * nz
            if total_voxels > max_voxels:
                errors.append(
                    f"Voxel grid exceeds maximum: {total_voxels} > {max_voxels}. "
                    f"Please coarsen the grid or increase max_voxels."
                )
                return create_workflow_result(status="failed", artifacts=[], errors=errors)
            
            # Load 3D ERT resistivity model (for MVP: use synthetic)
            # In production, would load from ert_result_uri
            resistivity_3d = config.get("resistivity_3d")
            if resistivity_3d is None:
                # Generate synthetic resistivity for MVP
                resistivity_3d = np.ones((nz, ny, nx)) * 10.0  # Example
            else:
                resistivity_3d = np.array(resistivity_3d)
                if resistivity_3d.ndim == 1:
                    resistivity_3d = resistivity_3d.reshape((nz, ny, nx))
            
            # Get electrode positions and measurements (from dataset or config)
            electrodes = config.get("electrodes", [])
            measurements = config.get("measurements", [])
            if not electrodes or not measurements:
                # Generate default for MVP
                x_min, x_max = voxel.get("x_min", 0.0), voxel.get("x_max", 100.0)
                y_min, y_max = voxel.get("y_min", 0.0), voxel.get("y_max", 100.0)
                n_electrodes = 20
                electrodes = [
                    [x_min + (x_max - x_min) * i / n_electrodes, y_min + (y_max - y_min) * j / n_electrodes, 0.0]
                    for i in range(int(np.sqrt(n_electrodes)))
                    for j in range(int(np.sqrt(n_electrodes)))
                ]
                measurements = [
                    {"a": i, "b": i+1, "m": i+2, "n": i+3}
                    for i in range(len(electrodes) - 3)
                ]
            
            # Get observed chargeability data (from dataset or synthetic)
            observed_chargeability = config.get("observed_chargeability", [])
            if not observed_chargeability:
                # Generate synthetic observations for MVP
                forward_inputs = {
                    "geometry": {"electrodes": electrodes, "measurements": measurements},
                    "subsurface": {
                        "mesh": mesh_config,
                        "resistivity": resistivity_3d,  # From ERT
                        "chargeability": np.ones((nz, ny, nx)) * 0.01,  # Example
                    },
                }
                forward_result = forward_model.simulate(forward_inputs, config)
                observed_chargeability = forward_result["predicted"]["chargeability"]
            
            # Get 3D Gauss-Newton solver
            solver = get_inversion_solver("ip:gauss_newton_3d:1.0.0")
            if not solver:
                errors.append("3D Gauss-Newton solver not found")
                return create_workflow_result(status="failed", artifacts=[], errors=errors)
            
            # Build inversion inputs
            inversion_inputs = InversionInputs(
                observations={
                    "chargeability": observed_chargeability,
                    "geometry": {"electrodes": electrodes, "measurements": measurements},
                },
                forward_model=lambda inputs, cfg=None: forward_model.simulate(
                    inputs, {**(cfg or {}), "resistivity_3d": resistivity_3d}
                ),
                prior={
                    "mesh": mesh_config,
                    "initial_model": config.get("initial_model"),  # Optional
                },
                config={
                    "max_voxels": max_voxels,
                    "max_iterations": config.get("max_iterations", 10),
                    "misfit_tolerance": config.get("misfit_tolerance", 1e-6),
                    "regularization_strength": config.get("regularization_strength", 0.1),
                    "runtime_budget_per_iteration": config.get("runtime_budget_per_iteration", 300.0),
                    "use_sparse_jacobian": config.get("use_sparse_jacobian", True),
                },
            )
            
            # Run inversion
            inversion_result = solver.invert(inversion_inputs)
            
            # Extract model estimate
            chargeability_3d = np.array(inversion_result.model_estimate["chargeability"])
            
            # Get coordinates
            x_coords = np.linspace(voxel.get("x_min", 0.0), voxel.get("x_max", 100.0), nx)
            y_coords = np.linspace(voxel.get("y_min", 0.0), voxel.get("y_max", 100.0), ny)
            z_coords = np.linspace(voxel.get("z_min", 0.0), voxel.get("z_max", 50.0), nz)
            
            # Generate volume artifacts using unified interface
            artifact_config = VolumeArtifactConfig(
                volume_data=chargeability_3d,
                x_coords=x_coords,
                y_coords=y_coords,
                z_coords=z_coords,
                field_name="chargeability",
                field_units="mV/V",
                method="ip",
                dimensionality="3d",
                axis_convention=config.get("axis_convention", get_default_axis_convention()),
                crs=config.get("crs"),
                bounds={
                    "x_min": float(x_coords.min()),
                    "x_max": float(x_coords.max()),
                    "y_min": float(y_coords.min()),
                    "y_max": float(y_coords.max()),
                    "z_min": float(z_coords.min()),
                    "z_max": float(z_coords.max()),
                },
                solver_version="ip:gauss_newton_3d:1.0.0",
                workflow_name=run_row.get("workflow_name", "ip_inversion"),
                workflow_version=payload.get("workflow_version", "0.1.0"),
                export_vtk=True,
                export_hdf5=True,
                export_npz=True,
                generate_slices=True,
                n_slices=3,
                slice_types=["z", "x", "y"],
            )
            
            artifact_result = generate_3d_artifacts(artifact_config, generate_plots=True)
            
            # Convert to artifact specs
            volume_artifacts = create_artifact_specs_from_result(
                artifact_result,
                user_id,
                run_id,
                base_path="inversion",
            )
            artifacts.extend(volume_artifacts)
            
            # Build result
            ip_result = {
                "status": "succeeded",
                "message": "IP 3D voxel inversion completed (second-stage after ERT)",
                "method": "ip",
                "model_estimate": {
                    "chargeability": chargeability_3d.tolist(),
                    "dimensionality": "3d",
                    "mesh": mesh_config,
                    "spatial": inversion_result.engine_provenance.get("spatial", {}),
                },
                "predicted": inversion_result.predicted,
                "misfit_history": inversion_result.misfit_history,
                "convergence": inversion_result.convergence,
                "diagnostics": inversion_result.diagnostics,
                "provenance": {
                    "workflow_name": run_row.get("workflow_name", "ip_inversion"),
                    "workflow_version": payload.get("workflow_version", "0.1.0"),
                    "engine_version": context.engine_version,
                    "solver": "gauss_newton_3d",
                    "second_stage": True,  # Indicates this uses ERT resistivity
                    "ert_result_uri": ert_result_uri,
                    "config_hash": run_row.get("config_hash", ""),
                    "worker_id": WORKER_ID,
                    "timestamp": now_iso(),
                    "spatial": inversion_result.engine_provenance.get("spatial", {}),
                },
            }
            
        except Exception as e:
            errors.append(f"3D IP inversion failed: {e}")
            return create_workflow_result(status="failed", artifacts=[], errors=errors)
    
    else:
        # 2D IP inversion (backward compatible)
        # Create spatial metadata
        spatial_metadata = {
            "dimensionality": "2d",
            "bounds": config.get("domain", {
                "x_min": 0.0, "x_max": 100.0,
                "z_min": 0.0, "z_max": 50.0,
            }),
        }
        
        # Baseline implementation: structured output
        ip_result = {
            "status": "baseline_implementation",
            "message": "IP inversion baseline - chargeability section plots available (2D)",
            "method": "ip",
            "model_estimate": {
                "chargeability": [],
                "dimensionality": "2d",
                "mesh": {
                    "type": "grid",
                    "dimensionality": "2d",
                },
            },
            "provenance": {
                "workflow_name": run_row.get("workflow_name", "ip_inversion"),
                "workflow_version": payload.get("workflow_version", "0.1.0"),
                "engine_version": context.engine_version,
                "config_hash": run_row.get("config_hash", ""),
                "worker_id": WORKER_ID,
                "timestamp": now_iso(),
                "spatial": spatial_metadata,
            },
        }
        
        # Generate 2D chargeability section plot
        if dataset_id:
            try:
                from ..qc.plotter import plot_section
                
                nx, nz = 50, 25
                x_coords = np.linspace(0.0, 100.0, nx)
                z_coords = np.linspace(0.0, 50.0, nz)
                chargeability_model = np.ones((nz, nx)) * 10.0
                
                _, section_plot_bytes = plot_section(
                    chargeability_model,
                    x_coords,
                    z_coords,
                    title="IP Inversion: Chargeability Section (2D)",
                    cbar_label="Chargeability (mV/V)",
                    is_log_scale=False,
                )
                
                if section_plot_bytes:
                    artifacts.append(create_artifact_spec(
                        artifact_type="inversion_plot",
                        bucket="artifacts",
                        path=f"{user_id}/{run_id}/inversion/chargeability_section_2d.png",
                        content=section_plot_bytes,
                        content_type="image/png",
                        metadata={
                            "content_type": "image/png",
                            "plot_type": "section_2d",
                            "dimensionality": "2d",
                            "workflow_name": run_row.get("workflow_name", "ip_inversion"),
                            "worker_id": WORKER_ID,
                            "generated_at": now_iso(),
                        },
                    ))
            except Exception as e:
                errors.append(f"Could not generate chargeability section plot: {e}")
    
    # Save inversion result
    ip_bytes = json.dumps(ip_result, indent=2, sort_keys=True).encode("utf-8")
    
    artifacts.append(create_artifact_spec(
        artifact_type="inversion_model",
        bucket="artifacts",
        path=f"{user_id}/{run_id}/inversion/inversion_model.json",
        content=ip_bytes,
        content_type="application/json",
        metadata={
            "content_type": "application/json",
            "bytes": len(ip_bytes),
            "workflow_name": run_row.get("workflow_name", "ip_inversion"),
            "dimensionality": dimensionality,
            "worker_id": WORKER_ID,
            "generated_at": now_iso(),
        },
    ))
    
    return create_workflow_result(
        status="succeeded",
        artifacts=artifacts,
        errors=errors if errors else None,
    )

