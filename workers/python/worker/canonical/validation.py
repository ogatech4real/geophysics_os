"""
Validation utilities for canonical schemas.

Provides functions to validate dimensionality consistency, coordinate shapes,
and unit sanity checks across all canonical schemas.
"""

from typing import List, Dict, Any, Optional
from .core.survey import SurveyGeometry, validate_survey_geometry


def validate_canonical_dimensionality(
    canonical: Any,
    expected_dimensionality: Optional[str] = None
) -> List[str]:
    """Validate dimensionality consistency in canonical data.
    
    Args:
        canonical: Canonical schema instance (ERTCanonical, etc.)
        expected_dimensionality: Expected dimensionality (optional)
        
    Returns:
        List of error messages (empty if valid)
    """
    errors = []
    
    # Check if canonical has survey geometry
    if not hasattr(canonical, "survey") or canonical.survey is None:
        errors.append("Canonical data missing survey geometry")
        return errors
    
    survey = canonical.survey
    
    # Validate survey geometry
    survey_errors = validate_survey_geometry(survey)
    errors.extend(survey_errors)
    
    # Check expected dimensionality if provided
    if expected_dimensionality and survey.dimensionality != expected_dimensionality:
        errors.append(
            f"Dimensionality mismatch: expected {expected_dimensionality}, "
            f"got {survey.dimensionality}"
        )
    
    return errors


def validate_coordinate_shapes(
    sensors: List[Dict[str, Any]],
    dimensionality: str
) -> List[str]:
    """Validate coordinate shapes match expected dimensionality.
    
    Args:
        sensors: List of sensor dictionaries with coordinates
        dimensionality: Expected dimensionality ("1d", "2d", "2.5d", "3d")
        
    Returns:
        List of error messages (empty if valid)
    """
    errors = []
    
    if not sensors:
        return errors
    
    for i, sensor in enumerate(sensors):
        # All sensors must have x and z
        if "x" not in sensor:
            errors.append(f"Sensor {i} missing x coordinate")
        if "z" not in sensor:
            errors.append(f"Sensor {i} missing z coordinate")
        
        # For 3D, y must be present and non-zero
        if dimensionality == "3d":
            if "y" not in sensor or sensor.get("y") is None:
                errors.append(f"Sensor {i} missing y coordinate for 3D")
            elif abs(sensor.get("y", 0.0)) < 1e-6:
                errors.append(f"Sensor {i} has zero y coordinate for 3D")
        
        # For 2D, y should be None or 0 (but explicit)
        if dimensionality == "2d":
            y_val = sensor.get("y")
            if y_val is not None and abs(y_val) > 1e-6:
                errors.append(f"Sensor {i} has non-zero y coordinate for 2D")
    
    return errors


def validate_units(units: str, expected_units: Optional[str] = None) -> List[str]:
    """Validate units are sane and optionally match expected.
    
    Args:
        units: Units string to validate
        expected_units: Expected units (optional)
        
    Returns:
        List of error messages (empty if valid)
    """
    errors = []
    
    valid_units = ["m", "ft", "km"]
    if units not in valid_units:
        errors.append(f"Invalid units: {units}. Must be one of {valid_units}")
    
    if expected_units and units != expected_units:
        errors.append(f"Units mismatch: expected {expected_units}, got {units}")
    
    return errors


def validate_bounds(
    bounds: Dict[str, float],
    dimensionality: str
) -> List[str]:
    """Validate spatial bounds are consistent with dimensionality.
    
    Args:
        bounds: Bounds dictionary
        dimensionality: Expected dimensionality
        
    Returns:
        List of error messages (empty if valid)
    """
    errors = []
    
    required_2d = ["x_min", "x_max", "z_min", "z_max"]
    required_3d = required_2d + ["y_min", "y_max"]
    
    if dimensionality == "3d":
        required = required_3d
    else:
        required = required_2d
    
    for bound in required:
        if bound not in bounds:
            errors.append(f"Missing required bound: {bound}")
        elif bounds[bound] is None and bound in ["y_min", "y_max"] and dimensionality == "3d":
            errors.append(f"Bound {bound} cannot be None for 3D")
    
    # Check bounds ordering
    if "x_min" in bounds and "x_max" in bounds:
        if bounds["x_min"] >= bounds["x_max"]:
            errors.append("x_min must be less than x_max")
    
    if "z_min" in bounds and "z_max" in bounds:
        if bounds["z_min"] >= bounds["z_max"]:
            errors.append("z_min must be less than z_max")
    
    if dimensionality == "3d" and "y_min" in bounds and "y_max" in bounds:
        if bounds["y_min"] is not None and bounds["y_max"] is not None:
            if bounds["y_min"] >= bounds["y_max"]:
                errors.append("y_min must be less than y_max")
    
    return errors

