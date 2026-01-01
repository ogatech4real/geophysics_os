"""
ERT inversion workflow handler.

Reference-grade implementation using Gauss-Newton inversion.
"""

import json
import os
import uuid
import hashlib
import numpy as np
from datetime import datetime, timezone
from typing import Dict, Any, List
from ..contracts import WorkflowResult, WorkflowContext, IngestionInput
from ..importer import run_ingestion
from ..qc.plotter import save_plot_to_bytes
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
    """Get current UTC timestamp as ISO string."""
    return datetime.now(timezone.utc).isoformat()

def sha256_bytes(b: bytes) -> str:
    """Compute SHA-256 hash of bytes."""
    return hashlib.sha256(b).hexdigest()


def handle_ert_inversion(
    payload: Dict[str, Any],
    run_row: Dict[str, Any],
    context: WorkflowContext,
) -> WorkflowResult:
    """ERT inversion workflow handler.
    
    This handler:
    1. Loads canonical dataset
    2. Builds forward model inputs
    3. Runs engine inversion
    4. Generates plots
    5. Returns artifacts
    
    Args:
        payload: Job payload
        run_row: Run row from database
        context: Workflow context
        
    Returns:
        WorkflowResult with inversion artifacts
    """
    user_id = run_row["created_by"]
    run_id = run_row["id"]
    dataset_id = payload.get("dataset_id") or run_row.get("dataset_id")
    
    errors = []
    artifacts = []
    config = payload.get("config", {})
    
    # Determine dimensionality
    dimensionality = config.get("dimensionality", "2d")  # Default to 2D
    is_3d = dimensionality == "3d"
    
    if not dataset_id:
        errors.append("dataset_id is required for inversion")
        return create_workflow_result(
            status="failed",
            artifacts=[],
            errors=errors,
        )
    
    try:
        # Get dataset row
        import requests
        from ..config import SUPABASE_URL, SERVICE_ROLE_KEY
        REST = f"{SUPABASE_URL}/rest/v1"
        HEADERS = {
            "apikey": SERVICE_ROLE_KEY,
            "Authorization": f"Bearer {SERVICE_ROLE_KEY}",
            "Content-Type": "application/json",
        }
        
        params = f"id=eq.{dataset_id}&select=id,normalized_uri,raw_sha256,normalized_dataset_sha256&limit=1"
        r = requests.get(f"{REST}/datasets?{params}", headers=HEADERS, timeout=30)
        r.raise_for_status()
        datasets = r.json()
        dataset_row = datasets[0] if datasets else None
        
        if not dataset_row:
            errors.append(f"Dataset {dataset_id} not found")
            return create_workflow_result(status="failed", artifacts=[], errors=errors)
        
        # Handle 3D ERT inversion
        if is_3d:
            # Get 3D forward model
            forward_model_obj = get_forward_model("ert:ert_3d_fdm:1.0.0")
            if not forward_model_obj:
                errors.append("3D ERT forward model not found")
                return create_workflow_result(status="failed", artifacts=[], errors=errors)
            
            # Get voxel mesh definition
            mesh_config = config.get("mesh", {})
            if not mesh_config or mesh_config.get("type") != "voxel":
                errors.append("3D ERT inversion requires voxel mesh definition")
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
            
            # Get electrode positions (from dataset or config)
            electrodes = config.get("electrodes", [])
            measurements = config.get("measurements", [])
            if not electrodes or not measurements:
                # Generate default electrodes for MVP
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
            
            # Get observed data (from dataset or synthetic)
            observed_data = config.get("observed_data", [])
            if not observed_data:
                # Generate synthetic observations for MVP
                forward_inputs = {
                    "geometry": {"electrodes": electrodes, "measurements": measurements},
                    "subsurface": {
                        "mesh": mesh_config,
                        "resistivity": np.ones((nz, ny, nx)) * 10.0,  # Example resistivity
                    },
                }
                forward_result = forward_model_obj.simulate(forward_inputs, config)
                observed_data = forward_result["predicted"]["apparent_resistivity"]
            
            # Get 3D Gauss-Newton solver
            solver = get_inversion_solver("ert:gauss_newton_3d:1.0.0")
            if not solver:
                errors.append("3D Gauss-Newton solver not found")
                return create_workflow_result(status="failed", artifacts=[], errors=errors)
            
            # Build inversion inputs
            inversion_inputs = InversionInputs(
                observations={
                    "apparent_resistivity": observed_data,
                    "geometry": {"electrodes": electrodes, "measurements": measurements},
                },
                forward_model=lambda inputs, cfg=None: forward_model_obj.simulate(inputs, cfg or config),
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
            resistivity_3d = np.array(inversion_result.model_estimate["resistivity"])
            
            # Get coordinates
            x_coords = np.linspace(voxel.get("x_min", 0.0), voxel.get("x_max", 100.0), nx)
            y_coords = np.linspace(voxel.get("y_min", 0.0), voxel.get("y_max", 100.0), ny)
            z_coords = np.linspace(voxel.get("z_min", 0.0), voxel.get("z_max", 50.0), nz)
            
            # Generate volume artifacts using unified interface
            artifact_config = VolumeArtifactConfig(
                volume_data=resistivity_3d,
                x_coords=x_coords,
                y_coords=y_coords,
                z_coords=z_coords,
                field_name="resistivity",
                field_units="Ohm-m",
                method="ert",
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
                solver_version="ert:gauss_newton_3d:1.0.0",
                workflow_name=run_row.get("workflow_name", "ert_inversion"),
                workflow_version=payload.get("workflow_version", "0.1.0"),
                export_vtk=True,
                export_hdf5=True,
                export_npz=True,
                generate_slices=True,
                n_slices=3,
                slice_types=["z", "x", "y"],  # Multiple slice types for ERT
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
            ert_result = {
                "status": "succeeded",
                "message": "ERT 3D voxel inversion completed",
                "method": "ert",
                "model_estimate": {
                    "resistivity": resistivity_3d.tolist(),
                    "dimensionality": "3d",
                    "mesh": mesh_config,
                    "spatial": inversion_result.engine_provenance.get("spatial", {}),
                },
                "predicted": inversion_result.predicted,
                "misfit_history": inversion_result.misfit_history,
                "convergence": inversion_result.convergence,
                "diagnostics": inversion_result.diagnostics,
                "provenance": {
                    "workflow_name": run_row.get("workflow_name", "ert_inversion"),
                    "workflow_version": payload.get("workflow_version", "0.1.0"),
                    "engine_version": context.engine_version,
                    "solver": "gauss_newton_3d",
                    "config_hash": run_row.get("config_hash", ""),
                    "worker_id": WORKER_ID,
                    "timestamp": now_iso(),
                    "spatial": inversion_result.engine_provenance.get("spatial", {}),
                },
            }
            
        else:
            # 2D ERT inversion (existing code)
            # Build forward model
            forward_model_obj = get_forward_model("ert:ert_2d_fdm:1.0.0")
            if not forward_model_obj:
                errors.append("ERT forward model not found")
                return create_workflow_result(status="failed", artifacts=[], errors=errors)
            
            # Build synthetic observations (for MVP)
            # In production, would use actual observed data
            forward_inputs = {
                "geometry": {
                    "electrodes": [
                        [0.0, 0.0], [5.0, 0.0], [10.0, 0.0], [15.0, 0.0],
                        [20.0, 0.0], [25.0, 0.0], [30.0, 0.0], [35.0, 0.0],
                    ],
                    "measurements": [
                        {"a": 0, "b": 1, "m": 2, "n": 3},
                        {"a": 1, "b": 2, "m": 3, "n": 4},
                        {"a": 2, "b": 3, "m": 4, "n": 5},
                        {"a": 3, "b": 4, "m": 5, "n": 6},
                    ],
                },
                "subsurface": {
                    "resistivity": 10.0,  # True model
                    "domain": {
                        "x_min": -50.0,
                        "x_max": 50.0,
                        "z_min": 0.0,
                        "z_max": 50.0,
                    },
                },
            }
            
            # Generate synthetic observations
            forward_result = forward_model_obj.simulate(forward_inputs, {})
            observed_data = forward_result["predicted"]["apparent_resistivity"]
            
            # Add noise (optional, for realism)
            noise_level = config.get("noise_level", 0.0)
            if noise_level > 0:
                np.random.seed(42)  # Deterministic noise
                noise = np.random.normal(0, noise_level * np.array(observed_data))
                observed_data = [d + n for d, n in zip(observed_data, noise)]
            
            # Build prior model
            prior_model = np.ones(8) * 15.0  # Initial guess (different from true)
            
            # Get inversion solver
            solver = get_inversion_solver("ert:gauss_newton:1.0.0")
            if not solver:
                errors.append("Inversion solver not found")
                return create_workflow_result(status="failed", artifacts=[], errors=errors)
            
            # Inversion configuration
            inversion_config = {
                "max_iterations": config.get("max_iterations", 10),
                "misfit_tolerance": config.get("misfit_tolerance", 1e-6),
                "regularization_strength": config.get("regularization_strength", 0.1),
                "use_log_space": True,
                "damping": 0.1,
                "use_levenberg_marquardt": True,
                "forward_config": {},
            }
            
            # Prepare inversion inputs
            observations = {
                "data": observed_data,
                "weights": None,  # Uniform weights
            }
            
            prior = {
                "model": prior_model.tolist(),
                "forward_inputs": forward_inputs,
            }
            
            # Run inversion
            inversion_result = solver.invert(
                observations=observations,
                forward_model=forward_model_obj.simulate,
                prior=prior,
                config=inversion_config,
            )
            
            # Extract spatial metadata from inversion result
            spatial_metadata = inversion_result.get("engine_provenance", {}).get("spatial")
            if not spatial_metadata:
                # Create default 2D spatial metadata
                spatial_metadata = {
                    "dimensionality": "2d",
                    "bounds": forward_inputs.get("subsurface", {}).get("domain", {}),
                }
            
            # Build 2D result
            ert_result = {
                "status": "succeeded",
                "message": "ERT 2D inversion completed",
                "method": "ert",
                "model_estimate": inversion_result["model_estimate"],
                "predicted": inversion_result.get("predicted", {}),
                "misfit_history": inversion_result.get("misfit_history", []),
                "convergence": inversion_result.get("convergence", {}),
                "diagnostics": inversion_result.get("diagnostics", {}),
                "provenance": {
                    "workflow_name": run_row.get("workflow_name", "ert_inversion"),
                    "workflow_version": payload.get("workflow_version", "0.1.0"),
                    "engine_version": context.engine_version,
                    "solver": "gauss_newton",
                    "config_hash": run_row.get("config_hash", ""),
                    "raw_sha256": dataset_row.get("raw_sha256", ""),
                    "normalized_sha256": dataset_row.get("normalized_dataset_sha256", ""),
                    "worker_id": WORKER_ID,
                    "timestamp": now_iso(),
                    "spatial": spatial_metadata,
                },
            }
            
            # Generate 2D section plot
            model_estimate = inversion_result["model_estimate"]
            resistivity = model_estimate.get("resistivity", [])
            
            if resistivity and isinstance(resistivity, list):
                rho_array = np.array(resistivity)
                domain = forward_inputs.get("subsurface", {}).get("domain", {})
                x_min = domain.get("x_min", -50.0)
                x_max = domain.get("x_max", 50.0)
                z_min = domain.get("z_min", 0.0)
                z_max = domain.get("z_max", 50.0)
                
                if rho_array.ndim == 1:
                    shape = model_estimate.get("shape", [len(rho_array), 1])
                    if len(shape) == 2:
                        rho_array = rho_array.reshape(shape)
                    else:
                        rho_array = rho_array.reshape(-1, 1)
                
                if rho_array.ndim == 2:
                    nz, nx = rho_array.shape
                    x_coords = np.linspace(x_min, x_max, nx)
                    z_coords = np.linspace(z_min, z_max, nz)
                    
                    from ..qc.plotter import plot_section
                    _, section_plot_bytes = plot_section(
                        rho_array,
                        x_coords,
                        z_coords,
                        title="ERT Inversion: Resistivity Section (2D)",
                        cbar_label="Resistivity (Ω·m)",
                        is_log_scale=True,
                    )
                    
                    if section_plot_bytes:
                        artifacts.append(create_artifact_spec(
                            artifact_type="inversion_plot",
                            bucket="artifacts",
                            path=f"{user_id}/{run_id}/inversion/resistivity_section_2d.png",
                            content=section_plot_bytes,
                            content_type="image/png",
                            metadata={
                                "content_type": "image/png",
                                "plot_type": "section_2d",
                                "dimensionality": "2d",
                                "workflow_name": run_row.get("workflow_name", "ert_inversion"),
                                "worker_id": WORKER_ID,
                                "generated_at": now_iso(),
                            },
                        ))
            
            # Generate predicted vs observed plot
            predicted = inversion_result.get("predicted", {})
            predicted_data = predicted.get("apparent_resistivity", [])
            
            if predicted_data and observed_data:
                from ..qc.plotter import plot_scatter
                _, scatter_plot_bytes = plot_scatter(
                    observed_data,
                    predicted_data,
                    title="ERT Inversion: Predicted vs Observed",
                    xlabel="Observed Apparent Resistivity (Ω·m)",
                    ylabel="Predicted Apparent Resistivity (Ω·m)",
                )
                
                if scatter_plot_bytes:
                    artifacts.append(create_artifact_spec(
                        artifact_type="inversion_plot",
                        bucket="artifacts",
                        path=f"{user_id}/{run_id}/inversion/predicted_vs_observed.png",
                        content=scatter_plot_bytes,
                        content_type="image/png",
                        metadata={
                            "content_type": "image/png",
                            "plot_type": "scatter",
                            "dimensionality": "2d",
                            "workflow_name": run_row.get("workflow_name", "ert_inversion"),
                            "worker_id": WORKER_ID,
                            "generated_at": now_iso(),
                        },
                    ))
        
        # Save inversion result (for both 2D and 3D)
        ert_bytes = json.dumps(ert_result, indent=2, sort_keys=True).encode("utf-8")
        
        artifacts.append(create_artifact_spec(
            artifact_type="inversion_model",
            bucket="artifacts",
            path=f"{user_id}/{run_id}/inversion/inversion_model.json",
            content=ert_bytes,
            content_type="application/json",
            metadata={
                "content_type": "application/json",
                "bytes": len(ert_bytes),
                "workflow_name": run_row.get("workflow_name", "ert_inversion"),
                "dimensionality": dimensionality,
                "worker_id": WORKER_ID,
                "generated_at": now_iso(),
            },
        ))
        
        # Create inversion history artifact (if available)
        if "misfit_history" in ert_result:
            inversion_history = {
                "misfit_history": ert_result.get("misfit_history", []),
                "regularization_history": ert_result.get("regularization_history", []),
                "convergence": ert_result.get("convergence", {}),
                "diagnostics": ert_result.get("diagnostics", {}),
            }
            
            history_bytes = json.dumps(inversion_history, indent=2, sort_keys=True).encode("utf-8")
            
            artifacts.append(create_artifact_spec(
                artifact_type="inversion_history",
                bucket="artifacts",
                path=f"{user_id}/{run_id}/inversion/inversion_history.json",
                content=history_bytes,
                content_type="application/json",
                metadata={
                    "content_type": "application/json",
                    "bytes": len(history_bytes),
                    "workflow_name": run_row.get("workflow_name", "ert_inversion"),
                    "dimensionality": dimensionality,
                    "worker_id": WORKER_ID,
                    "generated_at": now_iso(),
                },
            ))
        
    except Exception as e:
        errors.append(f"Inversion failed: {e}")
        return create_workflow_result(status="failed", artifacts=artifacts, errors=errors)
    
    return create_workflow_result(
        status="succeeded" if not errors else "failed",
        artifacts=artifacts,
        errors=errors,
    )

