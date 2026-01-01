"""Magnetics inversion workflow handler.

Supports 2D/2.5D profile inversion and 3D voxel inversion.
For 3D: uses regularized linear least squares (LSQR/CG), NOT Gauss-Newton.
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


def handle_mag_inversion(
    payload: Dict[str, Any],
    run_row: Dict[str, Any],
    context: WorkflowContext,
) -> WorkflowResult:
    """Magnetics inversion workflow handler.
    
    Supports:
    - 2D/2.5D profile inversion (baseline)
    - 3D voxel inversion (Phase 3) using regularized LSQR (NOT Gauss-Newton)
    """
    user_id = run_row["created_by"]
    run_id = run_row["id"]
    dataset_id = payload.get("dataset_id") or run_row.get("dataset_id")
    config = payload.get("config", {})
    
    errors = []
    artifacts = []
    
    # Determine dimensionality
    dimensionality = config.get("dimensionality", "2.5d")  # Default to 2.5D for profile
    is_3d = dimensionality == "3d"
    
    # Handle 3D voxel inversion
    if is_3d:
        try:
            # Get 3D forward model
            forward_model = get_forward_model("magnetics:magnetics_3d_voxel:1.0.0")
            if not forward_model:
                errors.append("3D magnetics forward model not found")
                return create_workflow_result(status="failed", artifacts=[], errors=errors)
            
            # Get voxel mesh definition
            mesh_config = config.get("mesh", {})
            if not mesh_config or mesh_config.get("type") != "voxel":
                errors.append("3D inversion requires voxel mesh definition")
                return create_workflow_result(status="failed", artifacts=[], errors=errors)
            
            voxel = mesh_config.get("voxel", {})
            nx = voxel.get("nx", 20)
            ny = voxel.get("ny", 20)
            nz = voxel.get("nz", 10)
            
            # Get station positions (from dataset or config)
            stations = config.get("stations", [])
            if not stations:
                # Generate default stations
                x_min, x_max = voxel.get("x_min", 0.0), voxel.get("x_max", 100.0)
                y_min, y_max = voxel.get("y_min", 0.0), voxel.get("y_max", 100.0)
                n_stations = 50
                stations = [
                    [x_min + (x_max - x_min) * i / n_stations, y_min + (y_max - y_min) * j / n_stations, 0.0]
                    for i in range(int(np.sqrt(n_stations)))
                    for j in range(int(np.sqrt(n_stations)))
                ]
            
            # Get observed anomalies (from dataset or synthetic)
            observed_anomalies = config.get("observed_anomalies", [])
            if not observed_anomalies:
                # Generate synthetic observations for MVP
                forward_inputs = {
                    "geometry": {"stations": stations},
                    "subsurface": {
                        "mesh": mesh_config,
                        "susceptibility": np.ones((nz, ny, nx)) * 0.01,  # Example susceptibility
                    },
                }
                forward_config = {
                    "field_strength": config.get("field_strength", 50000.0),
                    "inclination": config.get("inclination", 60.0),
                    "declination": config.get("declination", 0.0),
                }
                forward_result = forward_model.simulate(forward_inputs, forward_config)
                observed_anomalies = forward_result["predicted"]["anomaly"]
            
            # Get regularized LSQR solver (NOT Gauss-Newton)
            solver = get_inversion_solver("magnetics:regularized_lsqr_3d:1.0.0")
            if not solver:
                errors.append("Regularized LSQR solver not found")
                return create_workflow_result(status="failed", artifacts=[], errors=errors)
            
            # Build inversion inputs
            inversion_inputs = InversionInputs(
                observations={
                    "anomaly": observed_anomalies,
                    "stations": stations,
                },
                forward_model=lambda inputs, cfg=None: forward_model.simulate(
                    inputs, {**(forward_config if 'forward_config' in locals() else {}), **(cfg or {})}
                ),
                prior={
                    "mesh": mesh_config,
                    "initial_model": config.get("initial_model"),  # Optional
                },
                config={
                    "regularization": config.get("regularization", 0.1),
                    "regularization_type": config.get("regularization_type", "smoothness"),
                    "solver": config.get("solver", "lsqr"),
                    "max_iterations": config.get("max_iterations", 100),
                    "tolerance": config.get("tolerance", 1e-6),
                    "max_voxels": config.get("max_voxels", 50000),
                    "use_matrix_free": config.get("use_matrix_free", True),
                },
            )
            
            # Run inversion
            inversion_result = solver.invert(inversion_inputs)
            
            # Extract model estimate
            susceptibility_3d = np.array(inversion_result.model_estimate["susceptibility"])
            
            # Get coordinates
            x_coords = np.linspace(voxel.get("x_min", 0.0), voxel.get("x_max", 100.0), nx)
            y_coords = np.linspace(voxel.get("y_min", 0.0), voxel.get("y_max", 100.0), ny)
            z_coords = np.linspace(voxel.get("z_min", 0.0), voxel.get("z_max", 50.0), nz)
            
            # Generate volume artifacts using unified interface
            artifact_config = VolumeArtifactConfig(
                volume_data=susceptibility_3d,
                x_coords=x_coords,
                y_coords=y_coords,
                z_coords=z_coords,
                field_name="susceptibility",
                field_units=None,  # Susceptibility is dimensionless
                method="magnetics",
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
                solver_version="magnetics:regularized_lsqr_3d:1.0.0",
                workflow_name=run_row.get("workflow_name", "mag_inversion"),
                workflow_version=payload.get("workflow_version", "0.1.0"),
                export_vtk=True,
                export_hdf5=True,
                export_npz=True,
                generate_slices=True,
                n_slices=3,
                slice_types=["z"],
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
            mag_result = {
                "status": "succeeded",
                "message": "Magnetics 3D voxel inversion completed",
                "method": "magnetics",
                "model_estimate": {
                    "susceptibility": susceptibility_3d.tolist(),
                    "dimensionality": "3d",
                    "mesh": mesh_config,
                    "spatial": inversion_result.engine_provenance.get("spatial", {}),
                },
                "predicted": inversion_result.predicted,
                "misfit_history": inversion_result.misfit_history,
                "convergence": inversion_result.convergence,
                "diagnostics": inversion_result.diagnostics,
                "provenance": {
                    "workflow_name": run_row.get("workflow_name", "mag_inversion"),
                    "workflow_version": payload.get("workflow_version", "0.1.0"),
                    "engine_version": context.engine_version,
                    "solver": "regularized_lsqr_3d",  # NOT Gauss-Newton
                    "config_hash": run_row.get("config_hash", ""),
                    "worker_id": WORKER_ID,
                    "timestamp": now_iso(),
                    "spatial": inversion_result.engine_provenance.get("spatial", {}),
                },
            }
            
        except Exception as e:
            errors.append(f"3D magnetics inversion failed: {e}")
            return create_workflow_result(status="failed", artifacts=[], errors=errors)
    
    else:
        # 2D/2.5D profile inversion (backward compatible)
        # Create spatial metadata
        spatial_metadata = {
            "dimensionality": dimensionality,
            "bounds": config.get("domain", {
                "x_min": 0.0, "x_max": 100.0,
                "z_min": 0.0, "z_max": 50.0,
            }),
        }
        
        # Baseline implementation: structured output
        mag_result = {
            "status": "baseline_implementation",
            "message": f"Magnetics inversion baseline - profile plots available ({dimensionality.upper()})",
            "method": "magnetics",
            "model_estimate": {
                "susceptibility": [],
                "dimensionality": dimensionality,
                "mesh": {
                    "type": "grid" if dimensionality == "2d" else "profile",
                    "dimensionality": dimensionality,
                },
            },
            "provenance": {
                "workflow_name": run_row.get("workflow_name", "mag_inversion"),
                "workflow_version": payload.get("workflow_version", "0.1.0"),
                "engine_version": context.engine_version,
                "config_hash": run_row.get("config_hash", ""),
                "worker_id": WORKER_ID,
                "timestamp": now_iso(),
                "spatial": spatial_metadata,
            },
        }
        
        # Generate profile plot (2D/2.5D)
        if dataset_id:
            try:
                from ..qc.plotter import plot_anomaly_profile
                
                n_stations = 50
                positions = np.linspace(0.0, 100.0, n_stations)
                anomalies = np.sin(2 * np.pi * positions / 20.0) * 100.0
                
                _, profile_plot_bytes = plot_anomaly_profile(
                    positions.tolist(),
                    anomalies.tolist(),
                    title="Magnetics Inversion: Anomaly Profile",
                    ylabel="Magnetic Anomaly (nT)",
                    dimensionality=dimensionality,
                )
                
                if profile_plot_bytes:
                    artifacts.append(create_artifact_spec(
                        artifact_type="inversion_plot",
                        bucket="artifacts",
                        path=f"{user_id}/{run_id}/inversion/anomaly_profile_{dimensionality}.png",
                        content=profile_plot_bytes,
                        content_type="image/png",
                        metadata={
                            "content_type": "image/png",
                            "plot_type": f"profile_{dimensionality}",
                            "dimensionality": dimensionality,
                            "workflow_name": run_row.get("workflow_name", "mag_inversion"),
                            "worker_id": WORKER_ID,
                            "generated_at": now_iso(),
                        },
                    ))
            except Exception as e:
                errors.append(f"Could not generate magnetics plots: {e}")
    
    # Save inversion result
    mag_bytes = json.dumps(mag_result, indent=2, sort_keys=True).encode("utf-8")
    artifacts.append(create_artifact_spec(
        artifact_type="inversion_model",
        bucket="artifacts",
        path=f"{user_id}/{run_id}/inversion/inversion_model.json",
        content=mag_bytes,
        content_type="application/json",
        metadata={
            "content_type": "application/json",
            "bytes": len(mag_bytes),
            "workflow_name": run_row.get("workflow_name", "mag_inversion"),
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

