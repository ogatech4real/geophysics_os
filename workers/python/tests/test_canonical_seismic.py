"""
Unit tests for Seismic canonical schema.
"""

import pytest
import json
from datetime import datetime, timezone
from worker.canonical.seismic import (
    SeismicCanonical,
    to_canonical,
    serialize_canonical,
    deserialize_canonical,
    validate_seismic_canonical,
    normalize_time_to_seconds,
    normalize_distance_to_meters,
)
from worker.canonical.core.survey import SurveyGeometry


class TestSeismicCanonical:
    """Test SeismicCanonical dataclass."""
    
    def test_create_minimal_canonical(self):
        """Test creating minimal canonical structure."""
        survey = SurveyGeometry(dimensionality="2d", units="m")
        shots = [{"id": "s1", "x": 0.0, "y": 0.0, "z": 0.0}]
        receivers = [{"id": "r1", "x": 10.0, "y": 0.0, "z": 0.0}]
        picks = [{"shot_id": "s1", "receiver_id": "r1", "t_first_arrival": 0.1}]
        
        canonical = SeismicCanonical(
            survey=survey,
            shots=shots,
            receivers=receivers,
            picks=picks,
        )
        
        assert canonical.survey.dimensionality == "2d"
        assert len(canonical.shots) == 1
        assert len(canonical.receivers) == 1
        assert len(canonical.picks) == 1
    
    def test_validate_picks_references(self):
        """Test that picks must reference valid shot and receiver IDs."""
        survey = SurveyGeometry(dimensionality="2d", units="m")
        shots = [{"id": "s1", "x": 0.0, "y": 0.0, "z": 0.0}]
        receivers = [{"id": "r1", "x": 10.0, "y": 0.0, "z": 0.0}]
        picks = [{"shot_id": "s1", "receiver_id": "r2", "t_first_arrival": 0.1}]  # Invalid receiver
        
        with pytest.raises(ValueError, match="invalid receiver_id"):
            SeismicCanonical(
                survey=survey,
                shots=shots,
                receivers=receivers,
                picks=picks,
            )
    
    def test_validate_positive_travel_time(self):
        """Test that travel times must be positive."""
        survey = SurveyGeometry(dimensionality="2d", units="m")
        shots = [{"id": "s1", "x": 0.0, "y": 0.0, "z": 0.0}]
        receivers = [{"id": "r1", "x": 10.0, "y": 0.0, "z": 0.0}]
        picks = [{"shot_id": "s1", "receiver_id": "r1", "t_first_arrival": -0.1}]  # Negative
        
        with pytest.raises(ValueError, match="invalid travel time"):
            SeismicCanonical(
                survey=survey,
                shots=shots,
                receivers=receivers,
                picks=picks,
            )


class TestNormalization:
    """Test unit normalization functions."""
    
    def test_normalize_time_to_seconds(self):
        """Test time normalization to seconds."""
        assert normalize_time_to_seconds(1.0, "s") == 1.0
        assert normalize_time_to_seconds(1000.0, "ms") == 1.0
        assert normalize_time_to_seconds(1e9, "ns") == 1.0
        assert normalize_time_to_seconds(500.0, "ms") == 0.5
    
    def test_normalize_distance_to_meters(self):
        """Test distance normalization to meters."""
        assert normalize_distance_to_meters(1.0, "m") == 1.0
        assert normalize_distance_to_meters(1.0, "ft") == pytest.approx(0.3048)
        assert normalize_distance_to_meters(1.0, "km") == 1000.0
        assert normalize_distance_to_meters(1000.0, "m") == 1000.0


class TestToCanonical:
    """Test to_canonical conversion."""
    
    def test_to_canonical_with_units_conversion(self):
        """Test that to_canonical normalizes units to SI."""
        parsed_data = {
            "shots": [{"id": "s1", "x": 1000.0, "y": 0.0, "z": 0.0}],  # 1000 m
            "receivers": [{"id": "r1", "x": 2000.0, "y": 0.0, "z": 0.0}],  # 2000 m
            "picks": [{"shot_id": "s1", "receiver_id": "r1", "t_first_arrival": 1000.0}],  # 1000 ms
            "time_units": "ms",
            "distance_units": "m",
        }
        
        canonical = to_canonical(parsed_data)
        
        # Times should be in seconds
        assert canonical.picks[0]["t_first_arrival"] == 1.0  # 1000 ms = 1 s
        
        # Distances should be in meters (already meters, so unchanged)
        assert canonical.shots[0]["x"] == 1000.0
        assert canonical.receivers[0]["x"] == 2000.0
        
        # Original units stored in metadata
        assert canonical.metadata["original_time_units"] == "ms"
        assert canonical.metadata["original_distance_units"] == "m"
    
    def test_to_canonical_with_feet_conversion(self):
        """Test distance conversion from feet to meters."""
        parsed_data = {
            "shots": [{"id": "s1", "x": 100.0, "y": 0.0, "z": 0.0}],  # 100 ft
            "receivers": [{"id": "r1", "x": 200.0, "y": 0.0, "z": 0.0}],  # 200 ft
            "picks": [{"shot_id": "s1", "receiver_id": "r1", "t_first_arrival": 0.1}],  # 0.1 s
            "time_units": "s",
            "distance_units": "ft",
        }
        
        canonical = to_canonical(parsed_data)
        
        # Distances should be converted to meters
        assert canonical.shots[0]["x"] == pytest.approx(30.48)  # 100 ft = 30.48 m
        assert canonical.receivers[0]["x"] == pytest.approx(60.96)  # 200 ft = 60.96 m
        
        # Original units stored in metadata
        assert canonical.metadata["original_distance_units"] == "ft"


class TestSerialization:
    """Test serialization and deserialization."""
    
    def test_serialize_deserialize_roundtrip(self):
        """Test that serialization and deserialization are reversible."""
        survey = SurveyGeometry(dimensionality="2d", units="m")
        shots = [
            {"id": "s1", "x": 0.0, "y": 0.0, "z": 0.0},
            {"id": "s2", "x": 10.0, "y": 0.0, "z": 0.0},
        ]
        receivers = [
            {"id": "r1", "x": 5.0, "y": 0.0, "z": 0.0},
            {"id": "r2", "x": 15.0, "y": 0.0, "z": 0.0},
        ]
        picks = [
            {"shot_id": "s1", "receiver_id": "r1", "t_first_arrival": 0.1},
            {"shot_id": "s1", "receiver_id": "r2", "t_first_arrival": 0.2},
        ]
        
        canonical = SeismicCanonical(
            survey=survey,
            shots=shots,
            receivers=receivers,
            picks=picks,
        )
        
        # Serialize
        serialized = serialize_canonical(canonical)
        
        # Deserialize
        deserialized = deserialize_canonical(serialized)
        
        # Check roundtrip
        assert deserialized.survey.dimensionality == canonical.survey.dimensionality
        assert len(deserialized.shots) == len(canonical.shots)
        assert len(deserialized.receivers) == len(canonical.receivers)
        assert len(deserialized.picks) == len(canonical.picks)
        assert deserialized.picks[0]["t_first_arrival"] == canonical.picks[0]["t_first_arrival"]
    
    def test_serialization_compact_json(self):
        """Test that serialization produces compact JSON (no indent)."""
        survey = SurveyGeometry(dimensionality="2d", units="m")
        shots = [{"id": "s1", "x": 0.0, "y": 0.0, "z": 0.0}]
        receivers = [{"id": "r1", "x": 10.0, "y": 0.0, "z": 0.0}]
        picks = [{"shot_id": "s1", "receiver_id": "r1", "t_first_arrival": 0.1}]
        
        canonical = SeismicCanonical(
            survey=survey,
            shots=shots,
            receivers=receivers,
            picks=picks,
        )
        
        serialized = serialize_canonical(canonical)
        json_str = serialized.decode("utf-8")
        
        # Check that JSON is compact (no newlines except in strings)
        # Compact JSON should not have indentation
        lines = json_str.split("\n")
        assert len(lines) == 1 or all(not line.strip() or line.strip().startswith('"') for line in lines)
        
        # Check that separators are ", " not ", " (no spaces)
        # Actually, we use (",", ":") so no spaces
        assert ", " not in json_str or json_str.count(", ") < json_str.count(",")


class TestValidation:
    """Test validation functions."""
    
    def test_validate_seismic_canonical_valid(self):
        """Test validation of valid canonical data."""
        survey = SurveyGeometry(dimensionality="2d", units="m")
        shots = [{"id": "s1", "x": 0.0, "y": 0.0, "z": 0.0}]
        receivers = [{"id": "r1", "x": 10.0, "y": 0.0, "z": 0.0}]
        picks = [{"shot_id": "s1", "receiver_id": "r1", "t_first_arrival": 0.1}]
        
        canonical = SeismicCanonical(
            survey=survey,
            shots=shots,
            receivers=receivers,
            picks=picks,
        )
        
        errors = validate_seismic_canonical(canonical)
        assert len(errors) == 0
    
    def test_validate_seismic_canonical_missing_coordinates(self):
        """Test validation catches missing coordinates."""
        survey = SurveyGeometry(dimensionality="2d", units="m")
        shots = [{"id": "s1", "x": 0.0}]  # Missing z
        receivers = [{"id": "r1", "x": 10.0, "y": 0.0, "z": 0.0}]
        picks = [{"shot_id": "s1", "receiver_id": "r1", "t_first_arrival": 0.1}]
        
        canonical = SeismicCanonical(
            survey=survey,
            shots=shots,
            receivers=receivers,
            picks=picks,
        )
        
        errors = validate_seismic_canonical(canonical)
        assert len(errors) > 0
        assert any("missing required" in err.lower() for err in errors)

