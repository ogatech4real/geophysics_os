"""
Shared survey geometry core used by all geophysical methods.

This module provides a unified data model for spatial metadata, coordinate
reference systems, and survey topology that all method-specific canonical
schemas can reference.
"""

from typing import Dict, Any, List, Optional
from dataclasses import dataclass
from collections.abc import Mapping
from math import isfinite
from numbers import Real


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
        if self.bounds is None and isinstance(self.sensors, (list, tuple)) and self.sensors:
            self.bounds = self._infer_bounds()

        # Infer dimensionality from sensors if not explicitly set
        if self.dimensionality == "2d" and isinstance(self.sensors, (list, tuple)) and self.sensors:
            inferred = infer_dimensionality(self.sensors)
            if inferred != "2d":
                self.dimensionality = inferred

    def _infer_bounds(self) -> Dict[str, float]:
        """Infer spatial bounds from sensor positions."""
        if not self.sensors:
            return None

        # Invalid coordinates are reported by the validator, not passed to min/max.
        x_coords = [s["x"] for s in self.sensors
                    if isinstance(s, Mapping) and _is_finite_number(s.get("x"))]
        y_coords = [s["y"] for s in self.sensors
                    if isinstance(s, Mapping) and _is_finite_number(s.get("y"))]
        z_coords = [s["z"] for s in self.sensors
                    if isinstance(s, Mapping) and _is_finite_number(s.get("z"))]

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
        if isinstance(sensor, Mapping) and _is_finite_number(sensor.get("y")):
            has_y = True
            if abs(sensor["y"]) > 1e-6:  # Non-zero threshold
                has_nonzero_y = True
                break

    # Check if z coordinates vary (for 1D vs 2D/3D)
    z_coords = [s["z"] for s in sensors
                if isinstance(s, Mapping) and _is_finite_number(s.get("z"))]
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


def _is_finite_number(value: Any) -> bool:
    """Accept real, finite coordinates, but never boolean values."""
    try:
        return isinstance(value, Real) and not isinstance(value, bool) and isfinite(value)
    except (TypeError, ValueError, OverflowError):
        return False


def validate_sensor_coordinates(
    sensors: Optional[List[Dict[str, Any]]],
    dimensionality: str,
) -> List[str]:
    """Check coordinate presence and finiteness against the survey dimension.

    A zero coordinate is a valid coordinate in every axis. A 3D survey
    requires a finite y coordinate, not a nonzero y coordinate.
    """
    errors = []
    if sensors is None:
        return errors
    if not isinstance(sensors, (list, tuple)):
        return ["Sensors must be a sequence of coordinate mappings"]

    for i, sensor in enumerate(sensors):
        if not isinstance(sensor, Mapping):
            errors.append(f"Sensor {i} must be a coordinate mapping")
            continue

        for axis in ("x", "z"):
            if axis not in sensor or sensor[axis] is None:
                errors.append(f"Sensor {i} missing required {axis} coordinate")
            elif not _is_finite_number(sensor[axis]):
                errors.append(f"Sensor {i} {axis} coordinate must be a finite number")

        y = sensor.get("y")
        if y is None:
            if dimensionality == "3d":
                errors.append(f"Sensor {i} missing y coordinate for 3D geometry")
        elif not _is_finite_number(y):
            errors.append(f"Sensor {i} y coordinate must be a finite number")
        elif dimensionality == "2d" and abs(y) > 1e-6:
            errors.append(f"Sensor {i} has non-zero y coordinate for 2D geometry")

    return errors


def validate_spatial_bounds(
    bounds: Dict[str, float],
    dimensionality: str,
) -> List[str]:
    """Validate inclusive survey extents, not positive-volume mesh bounds.

    A point, profile or planar acquisition can legitimately have zero extent
    along an axis. Reject reversed, missing or non-finite required bounds.
    """
    if not isinstance(bounds, Mapping):
        return ["Bounds must be a mapping"]

    errors = []
    axes = ("x", "z", "y")
    for axis in axes:
        lo_key, hi_key = f"{axis}_min", f"{axis}_max"
        required = axis != "y" or dimensionality == "3d"

        # In non-3D surveys, absent/null y bounds are legitimate.
        lo, hi = bounds.get(lo_key), bounds.get(hi_key)
        if not required and lo is None and hi is None:
            continue

        for key in (lo_key, hi_key):
            if key not in bounds:
                errors.append(f"Missing required bound: {key}")
            elif not _is_finite_number(bounds[key]):
                errors.append(f"Bound {key} must be a finite number")

        if _is_finite_number(lo) and _is_finite_number(hi) and lo > hi:
            errors.append(f"{lo_key} must be less than or equal to {hi_key}")

    return errors


def validate_survey_geometry(geometry: SurveyGeometry) -> List[str]:
    """Validate survey geometry and return errors (empty if valid)."""
    errors = []

    if geometry.dimensionality not in ["1d", "2d", "2.5d", "3d"]:
        errors.append(f"Invalid dimensionality: {geometry.dimensionality}")

    if geometry.units not in ["m", "ft", "km"]:
        errors.append(f"Invalid units: {geometry.units}")

    errors.extend(validate_sensor_coordinates(geometry.sensors, geometry.dimensionality))

    if geometry.bounds is not None:
        errors.extend(validate_spatial_bounds(geometry.bounds, geometry.dimensionality))

    if geometry.crs:
        if "type" not in geometry.crs:
            errors.append("CRS missing 'type' field")
        elif geometry.crs["type"] not in ["epsg", "proj", "local"]:
            errors.append(f"Invalid CRS type: {geometry.crs['type']}")

    return errors
