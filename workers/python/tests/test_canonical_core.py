"""
Tests for canonical core survey geometry.

Tests Phase 0: Canonical Foundation - shared survey geometry core.
"""

import pytest
from worker.canonical.core.survey import (
    SurveyGeometry,
    infer_dimensionality,
    validate_survey_geometry,
)


class TestSurveyGeometry:
    """Test SurveyGeometry dataclass."""
    
    def test_default_2d_geometry(self):
        """Test default 2D geometry creation."""
        geom = SurveyGeometry()
        assert geom.dimensionality == "2d"
        assert geom.units == "m"
        assert geom.topology is None
    
    def test_3d_geometry_with_sensors(self):
        """Test 3D geometry with sensor positions."""
        sensors = [
            {"x": 0.0, "y": 0.0, "z": 0.0, "id": 0, "type": "electrode"},
            {"x": 10.0, "y": 5.0, "z": 0.0, "id": 1, "type": "electrode"},
            {"x": 20.0, "y": 10.0, "z": 0.0, "id": 2, "type": "electrode"},
        ]
        geom = SurveyGeometry(
            dimensionality="3d",
            sensors=sensors,
            topology="array",
        )
        assert geom.dimensionality == "3d"
        assert geom.sensors == sensors
        assert geom.bounds is not None
        assert geom.bounds["x_min"] == 0.0
        assert geom.bounds["x_max"] == 20.0
        assert geom.bounds["y_min"] == 0.0
        assert geom.bounds["y_max"] == 10.0
    
    def test_bounds_inference(self):
        """Test automatic bounds inference from sensors."""
        sensors = [
            {"x": 0.0, "y": 0.0, "z": -5.0, "id": 0},
            {"x": 50.0, "y": 0.0, "z": -10.0, "id": 1},
        ]
        geom = SurveyGeometry(sensors=sensors)
        assert geom.bounds is not None
        assert geom.bounds["x_min"] == 0.0
        assert geom.bounds["x_max"] == 50.0
        assert geom.bounds["z_min"] == -10.0
        assert geom.bounds["z_max"] == -5.0
    
    def test_invalid_dimensionality(self):
        """Test that invalid dimensionality raises error."""
        with pytest.raises(ValueError, match="Invalid dimensionality"):
            SurveyGeometry(dimensionality="4d")
    
    def test_invalid_units(self):
        """Test that invalid units raises error."""
        with pytest.raises(ValueError, match="Invalid units"):
            SurveyGeometry(units="yards")


class TestInferDimensionality:
    """Test dimensionality inference."""
    
    def test_infer_2d_from_sensors(self):
        """Test inferring 2D from sensors with y=0."""
        sensors = [
            {"x": 0.0, "y": 0.0, "z": 0.0},
            {"x": 10.0, "y": 0.0, "z": -5.0},
        ]
        dim = infer_dimensionality(sensors)
        assert dim == "2d"
    
    def test_infer_3d_from_sensors(self):
        """Test inferring 3D from sensors with non-zero y."""
        sensors = [
            {"x": 0.0, "y": 0.0, "z": 0.0},
            {"x": 10.0, "y": 5.0, "z": 0.0},
        ]
        dim = infer_dimensionality(sensors)
        assert dim == "3d"
    
    def test_infer_1d_from_sensors(self):
        """Test inferring 1D from sensors with no depth variation."""
        sensors = [
            {"x": 0.0, "z": 0.0},
            {"x": 10.0, "z": 0.0},
        ]
        dim = infer_dimensionality(sensors)
        assert dim == "1d"
    
    def test_infer_default_2d(self):
        """Test default 2D inference for empty sensors."""
        dim = infer_dimensionality([])
        assert dim == "2d"


class TestValidateSurveyGeometry:
    """Test survey geometry validation."""
    
    def test_valid_2d_geometry(self):
        """Test validation of valid 2D geometry."""
        geom = SurveyGeometry(
            dimensionality="2d",
            sensors=[
                {"x": 0.0, "y": 0.0, "z": 0.0},
                {"x": 10.0, "y": 0.0, "z": -5.0},
            ],
        )
        errors = validate_survey_geometry(geom)
        assert len(errors) == 0
    
    def test_valid_3d_geometry(self):
        """Test validation of valid 3D geometry."""
        geom = SurveyGeometry(
            dimensionality="3d",
            sensors=[
                {"x": 0.0, "y": 0.0, "z": 0.0},
                {"x": 10.0, "y": 5.0, "z": 0.0},
            ],
            bounds={
                "x_min": 0.0, "x_max": 10.0,
                "y_min": 0.0, "y_max": 5.0,
                "z_min": 0.0, "z_max": 0.0,
            },
        )
        errors = validate_survey_geometry(geom)
        assert len(errors) == 0
    
    def test_invalid_3d_missing_y(self):
        """Test validation catches missing y for 3D."""
        geom = SurveyGeometry(
            dimensionality="3d",
            sensors=[
                {"x": 0.0, "z": 0.0},  # Missing y
                {"x": 10.0, "z": 0.0},
            ],
        )
        errors = validate_survey_geometry(geom)
        assert len(errors) > 0
        assert any("missing y coordinate" in err.lower() for err in errors)
    
    def test_invalid_bounds_ordering(self):
        """Test validation catches invalid bounds."""
        geom = SurveyGeometry(
            dimensionality="2d",
            bounds={
                "x_min": 10.0, "x_max": 0.0,  # Invalid: min > max
                "z_min": 0.0, "z_max": -5.0,  # Invalid: min > max
            },
        )
        errors = validate_survey_geometry(geom)
        assert len(errors) > 0
        assert any("x_min must be less" in err for err in errors)
        assert any("z_min must be less" in err for err in errors)
    
    def test_crs_validation(self):
        """Test CRS validation."""
        geom = SurveyGeometry(
            crs={"type": "invalid_type"},  # Invalid type
        )
        errors = validate_survey_geometry(geom)
        assert len(errors) > 0
        assert any("invalid crs type" in err.lower() for err in errors)

