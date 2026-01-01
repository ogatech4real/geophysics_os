"""
Spatial metadata utilities for engine contracts.

Provides helpers for axis conventions, dimensionality inference, and spatial metadata
standardization across forward models and inversion solvers.
"""

from typing import Dict, Any, Optional, List, Tuple


def get_default_axis_convention() -> Dict[str, Any]:
    """Get default axis convention metadata.
    
    Standard convention:
    - x: east-positive
    - y: north-positive
    - z: down-positive (geophysics convention)
    - array_order: (z, y, x) for 3D arrays (z-fastest)
    - units: meters
    
    Returns:
        Default axis convention dictionary
    """
    return {
        "x": "east-positive",
        "y": "north-positive",
        "z": "down-positive",
        "array_order": "(z, y, x)",
        "units": "m",
    }


def create_spatial_metadata(
    dimensionality: str,
    bounds: Optional[Dict[str, float]] = None,
    crs: Optional[Dict[str, Any]] = None,
    approximation: Optional[str] = None,
    axis_convention: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Create standardized spatial metadata dictionary.
    
    Args:
        dimensionality: "1d", "2d", "2.5d", or "3d"
        bounds: Spatial bounds dict (x_min, x_max, y_min, y_max, z_min, z_max)
        crs: Coordinate Reference System dict
        approximation: Approximation type (e.g., "2.5d_aggregated", "fdm_2d")
        axis_convention: Axis convention dict (defaults to standard)
        
    Returns:
        Spatial metadata dictionary
    """
    spatial = {
        "dimensionality": dimensionality,
    }
    
    if bounds:
        spatial["bounds"] = bounds
    
    if crs:
        spatial["crs"] = crs
    
    if approximation:
        spatial["approximation"] = approximation
    
    # Axis convention (required for 3D, optional for 2D)
    if axis_convention:
        spatial["axis_convention"] = axis_convention
    elif dimensionality == "3d":
        # Default axis convention for 3D
        spatial["axis_convention"] = get_default_axis_convention()
    
    return spatial


def infer_bounds_from_geometry(
    geometry: Dict[str, Any],
    dimensionality: str = "2d"
) -> Optional[Dict[str, float]]:
    """Infer spatial bounds from geometry.
    
    Args:
        geometry: Geometry dictionary with electrodes/stations/sensors
        dimensionality: Expected dimensionality
        
    Returns:
        Bounds dictionary or None if cannot infer
    """
    # Try to get sensors/electrodes
    sensors = geometry.get("electrodes") or geometry.get("stations") or geometry.get("sensors")
    if not sensors:
        return None
    
    x_coords = []
    y_coords = []
    z_coords = []
    
    for sensor in sensors:
        if isinstance(sensor, (list, tuple)):
            if len(sensor) >= 2:
                x_coords.append(float(sensor[0]))
                z_coords.append(float(sensor[2] if len(sensor) > 2 else sensor[1]))
                if len(sensor) >= 3:
                    y_coords.append(float(sensor[1]))
        elif isinstance(sensor, dict):
            if "x" in sensor:
                x_coords.append(float(sensor["x"]))
            if "y" in sensor and sensor["y"] is not None:
                y_coords.append(float(sensor["y"]))
            if "z" in sensor:
                z_coords.append(float(sensor["z"]))
    
    if not x_coords or not z_coords:
        return None
    
    bounds = {
        "x_min": min(x_coords),
        "x_max": max(x_coords),
        "z_min": min(z_coords),
        "z_max": max(z_coords),
    }
    
    if y_coords and dimensionality == "3d":
        bounds["y_min"] = min(y_coords)
        bounds["y_max"] = max(y_coords)
    else:
        bounds["y_min"] = None
        bounds["y_max"] = None
    
    return bounds


def infer_bounds_from_subsurface(
    subsurface: Dict[str, Any],
    dimensionality: str = "2d"
) -> Optional[Dict[str, float]]:
    """Infer spatial bounds from subsurface model.
    
    Args:
        subsurface: Subsurface model dictionary
        dimensionality: Expected dimensionality
        
    Returns:
        Bounds dictionary or None if cannot infer
    """
    # Check for domain
    domain = subsurface.get("domain")
    if domain:
        bounds = {
            "x_min": float(domain.get("x_min", 0.0)),
            "x_max": float(domain.get("x_max", 100.0)),
            "z_min": float(domain.get("z_min", 0.0)),
            "z_max": float(domain.get("z_max", 50.0)),
        }
        
        if dimensionality == "3d":
            bounds["y_min"] = float(domain.get("y_min", 0.0))
            bounds["y_max"] = float(domain.get("y_max", 100.0))
        else:
            bounds["y_min"] = None
            bounds["y_max"] = None
        
        return bounds
    
    # Check for mesh
    mesh = subsurface.get("mesh")
    if mesh and isinstance(mesh, dict):
        if mesh.get("type") == "voxel":
            voxel = mesh.get("voxel", {})
            return {
                "x_min": float(voxel.get("x_min", 0.0)),
                "x_max": float(voxel.get("x_max", 100.0)),
                "y_min": float(voxel.get("y_min", 0.0)),
                "y_max": float(voxel.get("y_max", 100.0)),
                "z_min": float(voxel.get("z_min", 0.0)),
                "z_max": float(voxel.get("z_max", 50.0)),
            }
    
    return None


def validate_axis_convention(axis_convention: Dict[str, Any]) -> List[str]:
    """Validate axis convention dictionary.
    
    Args:
        axis_convention: Axis convention dict
        
    Returns:
        List of error messages (empty if valid)
    """
    errors = []
    
    required_fields = ["x", "y", "z", "array_order", "units"]
    for field in required_fields:
        if field not in axis_convention:
            errors.append(f"Missing required axis convention field: {field}")
    
    # Validate array_order format
    if "array_order" in axis_convention:
        order = axis_convention["array_order"]
        if not isinstance(order, str) or not order.startswith("(") or not order.endswith(")"):
            errors.append("array_order must be a string like '(z, y, x)'")
    
    # Validate units
    if "units" in axis_convention:
        valid_units = ["m", "ft", "km"]
        if axis_convention["units"] not in valid_units:
            errors.append(f"Invalid units: {axis_convention['units']}. Must be one of {valid_units}")
    
    return errors

