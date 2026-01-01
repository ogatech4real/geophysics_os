"""Shared canonical core for survey geometry."""

from .survey import SurveyGeometry, infer_dimensionality, validate_survey_geometry

__all__ = [
    "SurveyGeometry",
    "infer_dimensionality",
    "validate_survey_geometry",
]

