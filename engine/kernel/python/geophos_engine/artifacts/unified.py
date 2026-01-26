"""
Unified 3D Artifact Generation Interface.

Cross-method standardized interface for generating 3D volume artifacts.
Any 3D method (gravity, magnetics, ERT, IP, etc.) can use this interface.
"""

import numpy as np
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field
from .volume_export import (
    export_vtk_vtr,
    export_hdf5,
    export_npz,
    get_default_axis_convention,
)


@dataclass
class VolumeArtifactConfig:
    """Configuration for 3D volume artifact generation.
    
    Standardized configuration that works for any 3D method.
    """
    # Volume data (required fields - no defaults)
    volume_data: np.ndarray  # 3D array (nz, ny, nx)
    x_coords: np.ndarray  # X coordinates (1D, length nx)
    y_coords: np.ndarray  # Y coordinates (1D, length ny)
    z_coords: np.ndarray  # Z coordinates (1D, length nz)
    
    # Field information (required fields - no defaults)
    field_name: str  # e.g., "density", "susceptibility", "resistivity", "chargeability"
    method: str  # "gravity", "magnetics", "ert", "ip", etc.
    
    # Optional fields (with defaults - must come after required fields)
    field_units: Optional[str] = None  # e.g., "g/cm³", "nT", "Ohm-m", "mV/V"
    dimensionality: str = "3d"  # Always "3d" for volumes
    
    # Spatial metadata
    axis_convention: Optional[Dict[str, Any]] = None
    crs: Optional[Dict[str, Any]] = None
    bounds: Optional[Dict[str, float]] = None
    
    # Provenance
    solver_version: Optional[str] = None  # e.g., "gravity:regularized_lsqr_3d:1.0.0"
    workflow_name: Optional[str] = None
    workflow_version: Optional[str] = None
    
    # Export options
    export_vtk: bool = True
    export_hdf5: bool = True
    export_npz: bool = True
    generate_slices: bool = True
    
    # Slice options
    slice_indices: Optional[List[int]] = None  # Specific slice indices to generate
    n_slices: int = 3  # Number of slices if slice_indices not provided
    slice_types: List[str] = field(default_factory=lambda: ["z"])  # ["x", "y", "z"]
    
    def __post_init__(self):
        """Validate and set defaults."""
        # Validate volume data shape
        if self.volume_data.ndim != 3:
            raise ValueError(f"Volume data must be 3D array, got {self.volume_data.ndim}D")
        
        nz, ny, nx = self.volume_data.shape
        
        # Validate coordinate arrays
        if len(self.x_coords) != nx:
            raise ValueError(f"X coordinates length {len(self.x_coords)} does not match volume nx {nx}")
        if len(self.y_coords) != ny:
            raise ValueError(f"Y coordinates length {len(self.y_coords)} does not match volume ny {ny}")
        if len(self.z_coords) != nz:
            raise ValueError(f"Z coordinates length {len(self.z_coords)} does not match volume nz {nz}")
        
        # Set default axis convention
        if self.axis_convention is None:
            self.axis_convention = get_default_axis_convention()
        
        # Set default bounds if not provided
        if self.bounds is None:
            self.bounds = {
                "x_min": float(self.x_coords.min()),
                "x_max": float(self.x_coords.max()),
                "y_min": float(self.y_coords.min()),
                "y_max": float(self.y_coords.max()),
                "z_min": float(self.z_coords.min()),
                "z_max": float(self.z_coords.max()),
            }
        
        # Validate slice types
        valid_slice_types = ["x", "y", "z"]
        for st in self.slice_types:
            if st not in valid_slice_types:
                raise ValueError(f"Invalid slice type: {st}. Must be one of {valid_slice_types}")


def validate_3d_volume_data(
    volume_data: np.ndarray,
    x_coords: np.ndarray,
    y_coords: np.ndarray,
    z_coords: np.ndarray,
) -> Tuple[bool, Optional[str]]:
    """Validate 3D volume data consistency.
    
    Args:
        volume_data: 3D array (nz, ny, nx)
        x_coords: X coordinates (1D, length nx)
        y_coords: Y coordinates (1D, length ny)
        z_coords: Z coordinates (1D, length nz)
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    if volume_data.ndim != 3:
        return False, f"Volume data must be 3D array, got {volume_data.ndim}D"
    
    nz, ny, nx = volume_data.shape
    
    if len(x_coords) != nx:
        return False, f"X coordinates length {len(x_coords)} does not match volume nx {nx}"
    if len(y_coords) != ny:
        return False, f"Y coordinates length {len(y_coords)} does not match volume ny {ny}"
    if len(z_coords) != nz:
        return False, f"Z coordinates length {len(z_coords)} does not match volume nz {nz}"
    
    # Check for NaN or Inf
    if np.any(np.isnan(volume_data)):
        return False, "Volume data contains NaN values"
    if np.any(np.isinf(volume_data)):
        return False, "Volume data contains Inf values"
    
    return True, None


@dataclass
class VolumeArtifactResult:
    """Result from 3D artifact generation.
    
    Contains all generated artifacts and metadata.
    """
    # Volume files (bytes)
    vtk_bytes: Optional[bytes] = None
    hdf5_bytes: Optional[bytes] = None
    npz_bytes: Optional[bytes] = None
    
    # Slice plots (bytes)
    slice_plots: Dict[str, bytes] = field(default_factory=dict)  # {"z_0.png": bytes, ...}
    
    # Metadata
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    # Validation
    is_valid: bool = True
    validation_errors: List[str] = field(default_factory=list)


def generate_3d_artifacts(
    config: VolumeArtifactConfig,
    generate_plots: bool = True,
) -> VolumeArtifactResult:
    """Generate all 3D volume artifacts for any method.
    
    Unified interface for generating VTK, HDF5, NPZ, and slice plots.
    Works for gravity, magnetics, ERT, IP, or any future 3D method.
    
    Args:
        config: VolumeArtifactConfig with all required information
        generate_plots: Whether to generate slice plots (requires matplotlib)
        
    Returns:
        VolumeArtifactResult with all generated artifacts
    """
    result = VolumeArtifactResult()
    
    # Validate volume data
    is_valid, error_msg = validate_3d_volume_data(
        config.volume_data,
        config.x_coords,
        config.y_coords,
        config.z_coords,
    )
    
    if not is_valid:
        result.is_valid = False
        result.validation_errors.append(error_msg)
        return result
    
    # Build metadata
    metadata = {
        "method": config.method,
        "dimensionality": config.dimensionality,
        "field_name": config.field_name,
        "field_units": config.field_units,
        "solver_version": config.solver_version,
        "workflow_name": config.workflow_name,
        "workflow_version": config.workflow_version,
        "axis_convention": config.axis_convention,
        "crs": config.crs,
        "bounds": config.bounds,
        "shape": list(config.volume_data.shape),
    }
    result.metadata = metadata
    
    # Generate volume exports
    try:
        if config.export_vtk:
            result.vtk_bytes = export_vtk_vtr(
                config.volume_data,
                config.x_coords,
                config.y_coords,
                config.z_coords,
                field_name=config.field_name,
                axis_convention=config.axis_convention,
                crs=config.crs,
            )
        
        if config.export_hdf5:
            result.hdf5_bytes = export_hdf5(
                config.volume_data,
                config.x_coords,
                config.y_coords,
                config.z_coords,
                field_name=config.field_name,
                axis_convention=config.axis_convention,
                crs=config.crs,
            )
        
        if config.export_npz:
            result.npz_bytes = export_npz(
                config.volume_data,
                config.x_coords,
                config.y_coords,
                config.z_coords,
                field_name=config.field_name,
                axis_convention=config.axis_convention,
                crs=config.crs,
            )
    except Exception as e:
        result.validation_errors.append(f"Volume export failed: {e}")
        result.is_valid = False
    
    # Generate slice plots
    if generate_plots and config.generate_slices:
        try:
            # Import here to avoid matplotlib dependency if not needed
            import sys
            from pathlib import Path
            plotter_path = Path(__file__).parent.parent.parent.parent.parent / "workers" / "python" / "worker" / "qc"
            sys.path.insert(0, str(plotter_path))
            from plotter_3d import plot_volume_slice, plot_volume_slices_grid
            
            nz, ny, nx = config.volume_data.shape
            
            # Generate slices for each requested type
            for slice_type in config.slice_types:
                if slice_type == "z":
                    n_total = nz
                elif slice_type == "y":
                    n_total = ny
                elif slice_type == "x":
                    n_total = nx
                else:
                    continue
                
                # Determine slice indices
                if config.slice_indices:
                    slice_indices = config.slice_indices
                else:
                    # Generate evenly spaced slices
                    slice_indices = np.linspace(0, n_total - 1, config.n_slices, dtype=int).tolist()
                
                # Generate individual slices
                for slice_idx in slice_indices:
                    try:
                        _, slice_bytes = plot_volume_slice(
                            config.volume_data,
                            config.x_coords,
                            config.y_coords,
                            config.z_coords,
                            slice_type=slice_type,
                            slice_index=slice_idx,
                            title=f"{config.method.upper()} {config.field_name.capitalize()} Slice ({slice_type.upper()})",
                            cbar_label=f"{config.field_name.capitalize()}" + (f" ({config.field_units})" if config.field_units else ""),
                        )
                        result.slice_plots[f"{slice_type}_{slice_idx}.png"] = slice_bytes
                    except Exception as e:
                        result.validation_errors.append(f"Slice plot {slice_type}_{slice_idx} failed: {e}")
                
                # Generate grid of slices (if multiple slices)
                if len(slice_indices) > 1:
                    try:
                        _, grid_bytes = plot_volume_slices_grid(
                            config.volume_data,
                            config.x_coords,
                            config.y_coords,
                            config.z_coords,
                            n_slices=len(slice_indices),
                            slice_type=slice_type,
                            title=f"{config.method.upper()} {config.field_name.capitalize()} Slices (3D)",
                            cbar_label=f"{config.field_name.capitalize()}" + (f" ({config.field_units})" if config.field_units else ""),
                        )
                        result.slice_plots[f"{slice_type}_grid.png"] = grid_bytes
                    except Exception as e:
                        result.validation_errors.append(f"Slice grid {slice_type} failed: {e}")
        
        except ImportError:
            # Matplotlib not available, skip plots
            result.validation_errors.append("Matplotlib not available, skipping slice plots")
        except Exception as e:
            result.validation_errors.append(f"Slice plot generation failed: {e}")
    
    return result


def create_artifact_specs_from_result(
    result: VolumeArtifactResult,
    user_id: str,
    run_id: str,
    base_path: str = "inversion",
) -> List[Dict[str, Any]]:
    """Create artifact specifications from VolumeArtifactResult.
    
    Helper function to convert VolumeArtifactResult into artifact specs
    for workflow integration.
    
    Args:
        result: VolumeArtifactResult from generate_3d_artifacts
        user_id: User ID for path
        run_id: Run ID for path
        base_path: Base path for artifacts (default: "inversion")
        
    Returns:
        List of artifact specification dictionaries
    """
    from datetime import datetime, timezone
    
    artifacts = []
    now_iso = datetime.now(timezone.utc).isoformat()
    method = result.metadata.get("method", "unknown")
    field_name = result.metadata.get("field_name", "field")
    
    # VTK artifact
    if result.vtk_bytes:
        artifacts.append({
            "artifact_type": "inversion_volume",
            "bucket": "artifacts",
            "path": f"{user_id}/{run_id}/{base_path}/{field_name}_3d.vtr",
            "content": result.vtk_bytes,
            "content_type": "application/xml",
            "metadata": {
                "content_type": "application/xml",
                "format": "vtk_rectilinear_grid",
                "bytes": len(result.vtk_bytes),
                "dimensionality": "3d",
                "method": method,
                "field_name": field_name,
                "axis_convention": result.metadata.get("axis_convention"),
                "crs": result.metadata.get("crs"),
                "solver_version": result.metadata.get("solver_version"),
                "generated_at": now_iso,
            },
        })
    
    # HDF5 artifact
    if result.hdf5_bytes:
        artifacts.append({
            "artifact_type": "inversion_volume",
            "bucket": "artifacts",
            "path": f"{user_id}/{run_id}/{base_path}/{field_name}_3d.h5",
            "content": result.hdf5_bytes,
            "content_type": "application/json",
            "metadata": {
                "content_type": "application/json",
                "format": "hdf5",
                "bytes": len(result.hdf5_bytes),
                "dimensionality": "3d",
                "method": method,
                "field_name": field_name,
                "axis_convention": result.metadata.get("axis_convention"),
                "crs": result.metadata.get("crs"),
                "solver_version": result.metadata.get("solver_version"),
                "generated_at": now_iso,
            },
        })
    
    # NPZ artifact
    if result.npz_bytes:
        artifacts.append({
            "artifact_type": "inversion_volume",
            "bucket": "artifacts",
            "path": f"{user_id}/{run_id}/{base_path}/{field_name}_3d.npz",
            "content": result.npz_bytes,
            "content_type": "application/octet-stream",
            "metadata": {
                "content_type": "application/octet-stream",
                "format": "numpy_npz",
                "bytes": len(result.npz_bytes),
                "dimensionality": "3d",
                "method": method,
                "field_name": field_name,
                "axis_convention": result.metadata.get("axis_convention"),
                "crs": result.metadata.get("crs"),
                "solver_version": result.metadata.get("solver_version"),
                "generated_at": now_iso,
            },
        })
    
    # Slice plot artifacts
    for plot_name, plot_bytes in result.slice_plots.items():
        artifacts.append({
            "artifact_type": "inversion_plot",
            "bucket": "artifacts",
            "path": f"{user_id}/{run_id}/{base_path}/{field_name}_slice_{plot_name}",
            "content": plot_bytes,
            "content_type": "image/png",
            "metadata": {
                "content_type": "image/png",
                "plot_type": "slice_3d",
                "plot_name": plot_name,
                "dimensionality": "3d",
                "method": method,
                "field_name": field_name,
                "generated_at": now_iso,
            },
        })
    
    return artifacts

