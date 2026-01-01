"""
Shared survey geometry core used by all geophysical methods.

This module provides a unified data model for spatial metadata, coordinate
reference systems, and survey topology that all method-specific canonical
schemas can reference.
"""

from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field


@dataclass
class SurveyGeometry:
    """Shared survey geometry core used by all methods.
    
    This class standardizes spatial metadata across all geophysical methods,
    enabling 2D projection, 3D workflows, and cross-method integration.
    
    Attributes:
        dimensionality: Spatial dimensionality ("1d", "2d", "2.5d", "3d")
        crs: Coordinate Reference System metadata
        bounds: Spatial extent bounds
        sensors: Sensor/station definitions with (x, y, z) coordinates
        topology: Survey topology type
        units: Distance units
        datum: Geodetic datum (if applicable)
        acquisition: Acquisition metadata
    """
    
    # Spatial dimensionality (required)
    dimensionality: str = "2d"  # "1d" | "2d" | "2.5d" | "3d"
    
    # Coordinate Reference System (optional)
    crs: Optional[Dict[str, Any]] = None
    # Format: {"type": "epsg" | "proj" | "local", "code": "EPSG:32633", "units": "m", "origin": [x0, y0, z0]}
    
    # Spatial bounds (optional, inferred from sensors if not provided)
    bounds: Optional[Dict[str, float]] = None
    # Format: {"x_min": float, "x_max": float, "y_min": float | None, "y_max": float | None, "z_min": float, "z_max": float}
    
    # Sensor/station definitions (optional, method-specific)
    sensors: Optional[List[Dict[str, Any]]] = None
    # Format: [{"x": float, "y": float | None, "z": float, "id": int | str, "type": str}, ...]
    # For 2D: y can be None or 0.0, but should be explicit
    
    # Survey topology (optional)
    topology: Optional[str] = None  # "line" | "grid" | "array" | "profile" | None
    
    # Distance units (default: meters)
    units: str = "m"  # "m" | "ft" | "km"
    
    # Geodetic datum (optional)
    datum: Optional[str] = None  # "WGS84" | "NAD83" | etc.
    
    # Acquisition metadata (optional)
    acquisition: Optional[Dict[str, Any]] = None
    # Format: {"date": str, "instrument": str, "operator": str, "conditions": str}
    
    def __post_init__(self):
        """Post-initialization validation and defaults."""
        # Validate dimensionality
        valid_dims = ["1d", "2d", "2.5d", "3d"]
        if self.dimensionality not in valid_dims:
            raise ValueError(f"Invalid dimensionality: {self.dimensionality}. Must be one of {valid_dims}")
        
        # Validate units
        valid_units = ["m", "ft", "km"]
        if self.units not in valid_units:
            raise ValueError(f"Invalid units: {self.units}. Must be one of {valid_units}")
        
        # Infer bounds from sensors if not provided
        if self.bounds is None and self.sensors:
            self.bounds = self._infer_bounds()
        
        # Infer dimensionality from sensors if not explicitly set
        if self.dimensionality == "2d" and self.sensors:
            inferred = infer_dimensionality(self.sensors)
            if inferred != "2d":
                self.dimensionality = inferred
    
    def _infer_bounds(self) -> Dict[str, float]:
        """Infer spatial bounds from sensor positions."""
        if not self.sensors:
            return None
        
        x_coords = [s["x"] for s in self.sensors if "x" in s]
        y_coords = [s["y"] for s in self.sensors if "y" in s and s["y"] is not None]
        z_coords = [s["z"] for s in self.sensors if "z" in s]
        
        if not x_coords or not z_coords:
            return None
        
        bounds = {
            "x_min": min(x_coords),
            "x_max": max(x_coords),
            "z_min": min(z_coords),
            "z_max": max(z_coords),
        }
        
        if y_coords:
            bounds["y_min"] = min(y_coords)
            bounds["y_max"] = max(y_coords)
        else:
            bounds["y_min"] = None
            bounds["y_max"] = None
        
        return bounds


def infer_dimensionality(sensors: List[Dict[str, Any]]) -> str:
    """Infer spatial dimensionality from sensor positions.
    
    Args:
        sensors: List of sensor dictionaries with x, y, z coordinates
        
    Returns:
        Inferred dimensionality: "1d", "2d", "2.5d", or "3d"
    """
    if not sensors:
        return "2d"  # Default assumption
    
    # Check if y coordinates are present and non-zero
    has_y = False
    has_nonzero_y = False
    
    for sensor in sensors:
        if "y" in sensor and sensor["y"] is not None:
            has_y = True
            if abs(sensor["y"]) > 1e-6:  # Non-zero threshold
                has_nonzero_y = True
                break
    
    # Check if z coordinates vary (for 1D vs 2D/3D)
    z_coords = [s.get("z", 0.0) for s in sensors if "z" in s]
    z_variance = max(z_coords) - min(z_coords) if z_coords else 0.0
    
    # Determine dimensionality
    if has_nonzero_y:
        return "3d"
    elif has_y and not has_nonzero_y:
        # All y are zero or None - could be 2D or 2.5D
        return "2d"  # Default to 2D, can be upgraded to 2.5D if needed
    elif z_variance < 1e-6:
        return "1d"  # No depth variation
    else:
        return "2d"  # x-z plane


def validate_survey_geometry(geometry: SurveyGeometry) -> List[str]:
    """Validate survey geometry and return list of errors (empty if valid).
    
    Args:
        geometry: SurveyGeometry instance to validate
        
    Returns:
        List of error messages (empty if valid)
    """
    errors = []
    
    # Validate dimensionality
    if geometry.dimensionality not in ["1d", "2d", "2.5d", "3d"]:
        errors.append(f"Invalid dimensionality: {geometry.dimensionality}")
    
    # Validate units
    if geometry.units not in ["m", "ft", "km"]:
        errors.append(f"Invalid units: {geometry.units}")
    
    # Validate sensors if present
    if geometry.sensors:
        for i, sensor in enumerate(geometry.sensors):
            if "x" not in sensor or "z" not in sensor:
                errors.append(f"Sensor {i} missing required x or z coordinate")
            
            # For 3D, y should be present and non-zero
            if geometry.dimensionality == "3d":
                if "y" not in sensor or sensor.get("y") is None:
                    errors.append(f"Sensor {i} missing y coordinate for 3D geometry")
                elif abs(sensor.get("y", 0.0)) < 1e-6:
                    errors.append(f"Sensor {i} has zero y coordinate for 3D geometry")
            
            # For 2D, y can be None or 0, but should be explicit
            if geometry.dimensionality == "2d" and "y" in sensor:
                y_val = sensor.get("y")
                if y_val is not None and abs(y_val) > 1e-6:
                    errors.append(f"Sensor {i} has non-zero y coordinate for 2D geometry")
    
    # Validate bounds if present
    if geometry.bounds:
        required_bounds = ["x_min", "x_max", "z_min", "z_max"]
        for bound in required_bounds:
            if bound not in geometry.bounds:
                errors.append(f"Missing required bound: {bound}")
        
        # Check bounds consistency
        if "x_min" in geometry.bounds and "x_max" in geometry.bounds:
            if geometry.bounds["x_min"] >= geometry.bounds["x_max"]:
                errors.append("x_min must be less than x_max")
        
        if "z_min" in geometry.bounds and "z_max" in geometry.bounds:
            if geometry.bounds["z_min"] >= geometry.bounds["z_max"]:
                errors.append("z_min must be less than z_max")
        
        # For 3D, y bounds should be present
        if geometry.dimensionality == "3d":
            if "y_min" not in geometry.bounds or "y_max" not in geometry.bounds:
                errors.append("Missing y_min or y_max bounds for 3D geometry")
            elif geometry.bounds.get("y_min") is not None and geometry.bounds.get("y_max") is not None:
                if geometry.bounds["y_min"] >= geometry.bounds["y_max"]:
                    errors.append("y_min must be less than y_max")
    
    # Validate CRS if present
    if geometry.crs:
        if "type" not in geometry.crs:
            errors.append("CRS missing 'type' field")
        elif geometry.crs["type"] not in ["epsg", "proj", "local"]:
            errors.append(f"Invalid CRS type: {geometry.crs['type']}")
    
    return errors

