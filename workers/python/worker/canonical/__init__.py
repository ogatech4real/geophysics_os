"""Canonical schema definitions for geophysical data."""

from .ert_ip import (
    ERTCanonical,
    ERTMeasurement,
    ElectrodePair,
    to_canonical as ert_to_canonical,
    serialize_canonical as ert_serialize_canonical,
    deserialize_canonical as ert_deserialize_canonical,
)
from .seismic import (
    SeismicCanonical,
    to_canonical as seismic_to_canonical,
    serialize_canonical as seismic_serialize_canonical,
    deserialize_canonical as seismic_deserialize_canonical,
    validate_seismic_canonical,
    normalize_time_to_seconds,
    normalize_distance_to_meters,
)
from .gpr import (
    GPRCanonical,
    to_canonical as gpr_to_canonical,
    serialize_canonical as gpr_serialize_canonical,
    deserialize_canonical as gpr_deserialize_canonical,
    validate_gpr_canonical,
)
from .core.survey import SurveyGeometry, infer_dimensionality, validate_survey_geometry
from .validation import (
    validate_canonical_dimensionality,
    validate_coordinate_shapes,
    validate_units,
    validate_bounds,
)

__all__ = [
    # ERT/IP
    "ERTCanonical",
    "ERTMeasurement",
    "ElectrodePair",
    "ert_to_canonical",
    "ert_serialize_canonical",
    "ert_deserialize_canonical",
    # Seismic
    "SeismicCanonical",
    "seismic_to_canonical",
    "seismic_serialize_canonical",
    "seismic_deserialize_canonical",
    "validate_seismic_canonical",
    # GPR
    "GPRCanonical",
    "gpr_to_canonical",
    "gpr_serialize_canonical",
    "gpr_deserialize_canonical",
    "validate_gpr_canonical",
    # Core
    "SurveyGeometry",
    "infer_dimensionality",
    "validate_survey_geometry",
    # Utilities
    "normalize_time_to_seconds",
    "normalize_distance_to_meters",
    # Validation
    "validate_canonical_dimensionality",
    "validate_coordinate_shapes",
    "validate_units",
    "validate_bounds",
]
