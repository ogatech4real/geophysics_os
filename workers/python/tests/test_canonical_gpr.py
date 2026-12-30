"""
Unit tests for GPR canonical schema.
"""

import pytest
import numpy as np
from datetime import datetime, timezone
from worker.canonical.gpr import (
    GPRCanonical,
    to_canonical,
    serialize_canonical,
    deserialize_canonical,
    validate_gpr_canonical,
)
from worker.canonical.core.survey import SurveyGeometry


class TestGPRCanonical:
    """Test GPRCanonical dataclass."""
    
    def test_create_minimal_canonical(self):
        """Test creating minimal canonical structure."""
        survey = SurveyGeometry(dimensionality="2d", units="m")
        traces = np.array([[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]])  # 2 traces, 3 samples
        dt = 0.1  # seconds
        trace_positions = [
            {"trace_id": "t1", "x": 0.0, "y": 0.0, "z": 0.0},
            {"trace_id": "t2", "x": 1.0, "y": 0.0, "z": 0.0},
        ]
        
        canonical = GPRCanonical(
            survey=survey,
            traces=traces,
            dt=dt,
            trace_positions=trace_positions,
        )
        
        assert canonical.survey.dimensionality == "2d"
        assert canonical.traces.shape == (2, 3)
        assert canonical.dt == 0.1
        assert len(canonical.trace_positions) == 2
    
    def test_validate_dt_positive(self):
        """Test that dt must be positive."""
        survey = SurveyGeometry(dimensionality="2d", units="m")
        traces = np.array([[1.0, 2.0]])
        trace_positions = [{"trace_id": "t1", "x": 0.0, "y": 0.0, "z": 0.0}]
        
        with pytest.raises(ValueError, match="Invalid dt"):
            GPRCanonical(
                survey=survey,
                traces=traces,
                dt=-0.1,  # Negative
                trace_positions=trace_positions,
            )
    
    def test_validate_trace_count_match(self):
        """Test that trace count must match trace positions."""
        survey = SurveyGeometry(dimensionality="2d", units="m")
        traces = np.array([[1.0, 2.0], [3.0, 4.0]])  # 2 traces
        trace_positions = [
            {"trace_id": "t1", "x": 0.0, "y": 0.0, "z": 0.0},
            # Missing second trace position
        ]
        
        with pytest.raises(ValueError, match="Trace count mismatch"):
            GPRCanonical(
                survey=survey,
                traces=traces,
                dt=0.1,
                trace_positions=trace_positions,
            )


class TestToCanonical:
    """Test to_canonical conversion."""
    
    def test_to_canonical_with_nanoseconds(self):
        """Test that to_canonical normalizes nanoseconds to seconds."""
        parsed_data = {
            "traces": [[1.0, 2.0], [3.0, 4.0]],
            "dt": 1.0,  # 1 ns
            "trace_positions": [
                {"trace_id": "t1", "x": 0.0, "y": 0.0, "z": 0.0},
                {"trace_id": "t2", "x": 1.0, "y": 0.0, "z": 0.0},
            ],
            "time_units": "ns",
            "distance_units": "m",
        }
        
        canonical = to_canonical(parsed_data)
        
        # dt should be in seconds
        assert canonical.dt == pytest.approx(1e-9)  # 1 ns = 1e-9 s
        
        # Original units stored in metadata
        assert canonical.metadata["original_time_units"] == "ns"
    
    def test_to_canonical_with_velocity_model(self):
        """Test velocity model normalization."""
        parsed_data = {
            "traces": [[1.0, 2.0]],
            "dt": 0.1,  # seconds
            "trace_positions": [{"trace_id": "t1", "x": 0.0, "y": 0.0, "z": 0.0}],
            "velocity_model": {
                "type": "constant",
                "value": 0.1,  # 0.1 km/s
                "units": "km/s",
            },
            "time_units": "s",
            "distance_units": "m",
        }
        
        canonical = to_canonical(parsed_data)
        
        # Velocity should be converted to m/s
        assert canonical.velocity_model["value"] == 100.0  # 0.1 km/s = 100 m/s
        assert canonical.velocity_model["units"] == "m/s"


class TestSerialization:
    """Test serialization and deserialization."""
    
    def test_serialize_deserialize_roundtrip(self):
        """Test that serialization and deserialization are reversible."""
        survey = SurveyGeometry(dimensionality="2d", units="m")
        traces = np.array([[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]])
        dt = 0.1
        trace_positions = [
            {"trace_id": "t1", "x": 0.0, "y": 0.0, "z": 0.0},
            {"trace_id": "t2", "x": 1.0, "y": 0.0, "z": 0.0},
        ]
        
        canonical = GPRCanonical(
            survey=survey,
            traces=traces,
            dt=dt,
            trace_positions=trace_positions,
        )
        
        # Serialize
        serialized = serialize_canonical(canonical)
        
        # Deserialize
        deserialized = deserialize_canonical(serialized)
        
        # Check roundtrip
        assert deserialized.survey.dimensionality == canonical.survey.dimensionality
        assert np.array_equal(deserialized.traces, canonical.traces)
        assert deserialized.dt == canonical.dt
        assert len(deserialized.trace_positions) == len(canonical.trace_positions)
    
    def test_serialization_compact_json(self):
        """Test that serialization produces compact JSON (no indent)."""
        survey = SurveyGeometry(dimensionality="2d", units="m")
        traces = np.array([[1.0, 2.0]])
        trace_positions = [{"trace_id": "t1", "x": 0.0, "y": 0.0, "z": 0.0}]
        
        canonical = GPRCanonical(
            survey=survey,
            traces=traces,
            dt=0.1,
            trace_positions=trace_positions,
        )
        
        serialized = serialize_canonical(canonical)
        json_str = serialized.decode("utf-8")
        
        # Check that JSON is compact (no newlines except in strings)
        # For large arrays, we use base64, so JSON should still be compact
        lines = json_str.split("\n")
        # Should be mostly one line or minimal lines
        assert len(lines) <= 10  # Allow some lines for base64 string


class TestValidation:
    """Test validation functions."""
    
    def test_validate_gpr_canonical_valid(self):
        """Test validation of valid canonical data."""
        survey = SurveyGeometry(dimensionality="2d", units="m")
        traces = np.array([[1.0, 2.0]])
        trace_positions = [{"trace_id": "t1", "x": 0.0, "y": 0.0, "z": 0.0}]
        
        canonical = GPRCanonical(
            survey=survey,
            traces=traces,
            dt=0.1,
            trace_positions=trace_positions,
        )
        
        errors = validate_gpr_canonical(canonical)
        assert len(errors) == 0
    
    def test_validate_gpr_canonical_negative_dt(self):
        """Test revalidation catches negative dt introduced after construction."""
        survey = SurveyGeometry(dimensionality="2d", units="m")
        traces = np.array([[1.0, 2.0]])
        trace_positions = [{"trace_id": "t1", "x": 0.0, "y": 0.0, "z": 0.0}]

        canonical = GPRCanonical(
            survey=survey,
            traces=traces,
            dt=0.1,
            trace_positions=trace_positions,
        )

        # Constructor rejection is covered by test_validate_dt_positive.
        # Exercise the explicit validator on a subsequently corrupted object.
        canonical.dt = -0.1
        errors = validate_gpr_canonical(canonical)
        assert len(errors) > 0
        assert any("Invalid dt" in err for err in errors)

