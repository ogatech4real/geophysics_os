"""
Tests for ERT canonical schema with survey geometry.

Tests Phase 0: Canonical Foundation - ERT canonical with spatial metadata.
"""

import pytest
from worker.canonical.ert_ip import (
    ERTCanonical,
    ERTMeasurement,
    ElectrodePair,
    to_canonical,
    serialize_canonical,
    deserialize_canonical,
)
from worker.canonical.core.survey import SurveyGeometry
from worker.canonical.validation import (
    validate_canonical_dimensionality,
    validate_coordinate_shapes,
)


class TestERTCanonicalWithSurvey:
    """Test ERTCanonical with survey geometry."""
    
    def test_ert_canonical_has_default_survey(self):
        """Test that ERTCanonical creates default survey if not provided."""
        canonical = ERTCanonical(
            method="ert",
            format="syscal",
            measurements=[],
        )
        assert canonical.survey is not None
        assert canonical.survey.dimensionality == "2d"
        assert canonical.survey.topology == "line"
    
    def test_ert_canonical_with_explicit_survey(self):
        """Test ERTCanonical with explicit survey geometry."""
        survey = SurveyGeometry(
            dimensionality="2d",
            topology="line",
            units="m",
        )
        canonical = ERTCanonical(
            method="ert",
            format="syscal",
            measurements=[],
            survey=survey,
        )
        assert canonical.survey == survey
    
    def test_to_canonical_creates_survey(self):
        """Test that to_canonical creates survey geometry."""
        parsed_data = {
            "format": "syscal",
            "measurements": [
                {
                    "a": 1, "b": 2, "m": 3, "n": 4,
                    "apparent_resistivity": 100.0,
                }
            ],
        }
        canonical = to_canonical(parsed_data, method="ert")
        assert canonical.survey is not None
        assert canonical.survey.dimensionality == "2d"
    
    def test_to_canonical_with_spatial_metadata(self):
        """Test to_canonical with explicit spatial metadata."""
        parsed_data = {
            "format": "syscal",
            "measurements": [
                {
                    "a": 1, "b": 2, "m": 3, "n": 4,
                    "apparent_resistivity": 100.0,
                }
            ],
            "spatial": {
                "dimensionality": "3d",
                "crs": {"type": "epsg", "code": "EPSG:32633", "units": "m"},
                "topology": "array",
                "units": "m",
            },
        }
        canonical = to_canonical(parsed_data, method="ert")
        assert canonical.survey is not None
        assert canonical.survey.dimensionality == "3d"
        assert canonical.survey.crs is not None
        assert canonical.survey.crs["code"] == "EPSG:32633"
    
    def test_to_canonical_with_electrode_positions(self):
        """Test to_canonical with electrode positions."""
        parsed_data = {
            "format": "syscal",
            "measurements": [
                {
                    "a": 0, "b": 1, "m": 2, "n": 3,
                    "apparent_resistivity": 100.0,
                }
            ],
            "electrodes": [
                (0.0, 0.0),  # (x, z) - 2D
                (5.0, 0.0),
                (10.0, 0.0),
                (15.0, 0.0),
            ],
        }
        canonical = to_canonical(parsed_data, method="ert")
        assert canonical.survey is not None
        assert canonical.survey.sensors is not None
        assert len(canonical.survey.sensors) == 4
        assert canonical.survey.sensors[0]["x"] == 0.0
        assert canonical.survey.sensors[0]["z"] == 0.0
        assert canonical.survey.sensors[0]["y"] == 0.0  # Explicit for 2D
    
    def test_serialize_deserialize_roundtrip(self):
        """Test serialization/deserialization roundtrip with survey."""
        survey = SurveyGeometry(
            dimensionality="2d",
            topology="line",
            units="m",
            crs={"type": "epsg", "code": "EPSG:32633", "units": "m"},
        )
        canonical = ERTCanonical(
            method="ert",
            format="syscal",
            measurements=[
                ERTMeasurement(
                    electrodes=ElectrodePair(a=1, b=2, m=3, n=4),
                    apparent_resistivity=100.0,
                )
            ],
            survey=survey,
        )
        
        # Serialize
        serialized = serialize_canonical(canonical)
        assert isinstance(serialized, bytes)
        
        # Deserialize
        deserialized = deserialize_canonical(serialized)
        assert deserialized.method == canonical.method
        assert deserialized.survey is not None
        assert deserialized.survey.dimensionality == "2d"
        assert deserialized.survey.crs is not None
        assert deserialized.survey.crs["code"] == "EPSG:32633"


class TestCanonicalValidation:
    """Test canonical validation utilities."""
    
    def test_validate_canonical_dimensionality(self):
        """Test dimensionality validation."""
        survey = SurveyGeometry(dimensionality="2d")
        canonical = ERTCanonical(
            method="ert",
            format="syscal",
            measurements=[],
            survey=survey,
        )
        
        # Valid
        errors = validate_canonical_dimensionality(canonical, expected_dimensionality="2d")
        assert len(errors) == 0
        
        # Invalid
        errors = validate_canonical_dimensionality(canonical, expected_dimensionality="3d")
        assert len(errors) > 0
    
    def test_validate_coordinate_shapes_2d(self):
        """Test coordinate shape validation for 2D."""
        sensors = [
            {"x": 0.0, "y": 0.0, "z": 0.0},
            {"x": 10.0, "y": 0.0, "z": -5.0},
        ]
        errors = validate_coordinate_shapes(sensors, "2d")
        assert len(errors) == 0
    
    def test_validate_coordinate_shapes_3d(self):
        """Test coordinate shape validation for 3D."""
        sensors = [
            {"x": 0.0, "y": 0.0, "z": 0.0},
            {"x": 10.0, "y": 5.0, "z": 0.0},
        ]
        errors = validate_coordinate_shapes(sensors, "3d")
        assert len(errors) == 0
        
        # Missing y for 3D
        sensors_bad = [
            {"x": 0.0, "z": 0.0},  # Missing y
        ]
        errors = validate_coordinate_shapes(sensors_bad, "3d")
        assert len(errors) > 0

