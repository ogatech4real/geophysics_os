"""
Validation utilities for canonical schemas.

Provides functions to validate dimensionality consistency, coordinate shapes,
and unit sanity checks across all canonical schemas.
"""

from typing import List, Dict, Any, Optional
from .core.survey import (
    SurveyGeometry,
    validate_survey_geometry,
    validate_sensor_coordinates,
    validate_spatial_bounds,
)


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
    return validate_sensor_coordinates(sensors, dimensionality)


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
    return validate_spatial_bounds(bounds, dimensionality)
