"""
Tests for engine spatial contracts (Phase 1).

Tests backward compatibility and contract validation for 3D-ready engine contracts.
"""

import pytest
import numpy as np
from geophos_engine.types import ForwardInputs, ForwardOutputs
from geophos_engine.inversion import InversionOutputs
from geophos_engine.spatial import (
    create_spatial_metadata,
    infer_bounds_from_geometry,
    infer_bounds_from_subsurface,
    get_default_axis_convention,
    validate_axis_convention,
)


class TestForwardInputsBackwardCompatibility:
    """Test ForwardInputs backward compatibility with old 2D callers."""
    
    def test_old_2d_geometry_format(self):
        """Test that old 2D geometry format (x, z) still works."""
        inputs = ForwardInputs(
            method="ert",
            geometry={
                "electrodes": [
                    (0.0, 0.0),  # (x, z) - old format
                    (5.0, 0.0),
                    (10.0, 0.0),
                ],
                "measurements": [
                    {"a": 0, "b": 1, "m": 2, "n": 3},
                ],
            },
            subsurface={
                "resistivity": 100.0,
                "domain": {"x_min": 0.0, "x_max": 10.0, "z_min": 0.0, "z_max": 5.0},
            },
        )
        
        # Should infer 2D from geometry
        assert inputs.get_dimensionality() == "2d"
        
        # Should not have spatial metadata
        assert inputs.get_spatial_metadata() is None
    
    def test_new_3d_geometry_format(self):
        """Test new 3D geometry format with spatial metadata."""
        inputs = ForwardInputs(
            method="ert",
            geometry={
                "electrodes": [
                    (0.0, 0.0, 0.0),  # (x, y, z) - new format
                    (5.0, 0.0, 0.0),
                    (10.0, 5.0, 0.0),
                ],
                "measurements": [
                    {"a": 0, "b": 1, "m": 2, "n": 3},
                ],
                "spatial": {
                    "dimensionality": "3d",
                    "crs": {"type": "epsg", "code": "EPSG:32633", "units": "m"},
                    "bounds": {
                        "x_min": 0.0, "x_max": 10.0,
                        "y_min": 0.0, "y_max": 5.0,
                        "z_min": 0.0, "z_max": 0.0,
                    },
                },
            },
            subsurface={
                "resistivity": 100.0,
                "domain": {"x_min": 0.0, "x_max": 10.0, "y_min": 0.0, "y_max": 5.0, "z_min": 0.0, "z_max": 5.0},
            },
        )
        
        # Should detect 3D from spatial metadata
        assert inputs.get_dimensionality() == "3d"
        
        # Should have spatial metadata
        spatial = inputs.get_spatial_metadata()
        assert spatial is not None
        assert spatial["dimensionality"] == "3d"
    
    def test_old_2d_subsurface_format(self):
        """Test that old 2D subsurface format still works."""
        inputs = ForwardInputs(
            method="ert",
            geometry={
                "electrodes": [(0.0, 0.0), (5.0, 0.0)],
                "measurements": [{"a": 0, "b": 1, "m": 2, "n": 3}],
            },
            subsurface={
                "resistivity": [[10.0, 20.0], [30.0, 40.0]],  # 2D array
                "domain": {"x_min": 0.0, "x_max": 10.0, "z_min": 0.0, "z_max": 5.0},
            },
        )
        
        # Should work without errors
        assert inputs.get_dimensionality() == "2d"


class TestForwardOutputsSpatialMetadata:
    """Test ForwardOutputs spatial metadata."""
    
    def test_forward_outputs_with_spatial_metadata(self):
        """Test ForwardOutputs includes spatial metadata in provenance."""
        outputs = ForwardOutputs(
            predicted={"apparent_resistivity": [100.0, 200.0]},
            provenance={
                "model": "ert:ert_2d_fdm:1.0.0",
                "spatial": {
                    "dimensionality": "2d",
                    "bounds": {
                        "x_min": 0.0, "x_max": 10.0,
                        "z_min": 0.0, "z_max": 5.0,
                    },
                },
            },
        )
        
        assert outputs.get_dimensionality() == "2d"
        bounds = outputs.get_bounds()
        assert bounds is not None
        assert bounds["x_min"] == 0.0
        assert bounds["x_max"] == 10.0
    
    def test_forward_outputs_backward_compatible(self):
        """Test ForwardOutputs without spatial metadata (backward compatible)."""
        outputs = ForwardOutputs(
            predicted={"apparent_resistivity": [100.0, 200.0]},
            provenance={
                "model": "ert:ert_2d_fdm:1.0.0",
            },
        )
        
        # Should default to 2D
        assert outputs.get_dimensionality() == "2d"
        
        # Should have default axis convention
        axis_conv = outputs.get_axis_convention()
        assert axis_conv is not None
        assert axis_conv["z"] == "down-positive"


class TestInversionOutputsSpatialMetadata:
    """Test InversionOutputs spatial metadata."""
    
    def test_inversion_outputs_with_mesh_definition(self):
        """Test InversionOutputs includes mesh definition."""
        outputs = InversionOutputs(
            model_estimate={
                "resistivity": [[10.0, 20.0], [30.0, 40.0]],
                "mesh": {
                    "type": "grid",
                    "dimensionality": "2d",
                    "shape": [2, 2],
                },
                "dimensionality": "2d",
            },
            predicted={"apparent_resistivity": [100.0, 200.0]},
            engine_provenance={
                "solver": "ert:gauss_newton:1.0.0",
                "spatial": {
                    "dimensionality": "2d",
                    "mesh_definition": {
                        "type": "grid",
                        "dimensionality": "2d",
                        "shape": [2, 2],
                    },
                },
            },
        )
        
        assert outputs.get_dimensionality() == "2d"
        mesh = outputs.get_mesh_definition()
        assert mesh is not None
        assert mesh["type"] == "grid"
    
    def test_inversion_outputs_backward_compatible(self):
        """Test InversionOutputs without spatial metadata (backward compatible)."""
        outputs = InversionOutputs(
            model_estimate={
                "resistivity": [10.0, 20.0, 30.0],
            },
            predicted={"apparent_resistivity": [100.0, 200.0]},
            engine_provenance={
                "solver": "ert:gauss_newton:1.0.0",
            },
        )
        
        # Should default to 2D
        assert outputs.get_dimensionality() == "2d"
        
        # Mesh should be None if not provided
        mesh = outputs.get_mesh_definition()
        assert mesh is None


class TestSpatialMetadataHelpers:
    """Test spatial metadata helper functions."""
    
    def test_create_spatial_metadata_2d(self):
        """Test creating 2D spatial metadata."""
        spatial = create_spatial_metadata(
            dimensionality="2d",
            bounds={
                "x_min": 0.0, "x_max": 10.0,
                "z_min": 0.0, "z_max": 5.0,
            },
        )
        
        assert spatial["dimensionality"] == "2d"
        assert "bounds" in spatial
        assert spatial["bounds"]["x_min"] == 0.0
    
    def test_create_spatial_metadata_3d(self):
        """Test creating 3D spatial metadata with axis convention."""
        spatial = create_spatial_metadata(
            dimensionality="3d",
            bounds={
                "x_min": 0.0, "x_max": 10.0,
                "y_min": 0.0, "y_max": 5.0,
                "z_min": 0.0, "z_max": 5.0,
            },
        )
        
        assert spatial["dimensionality"] == "3d"
        assert "axis_convention" in spatial
        assert spatial["axis_convention"]["z"] == "down-positive"
        assert spatial["axis_convention"]["array_order"] == "(z, y, x)"
    
    def test_infer_bounds_from_geometry(self):
        """Test inferring bounds from geometry."""
        geometry = {
            "electrodes": [
                (0.0, 0.0),  # (x, z)
                (5.0, -2.0),
                (10.0, 0.0),
            ],
        }
        
        bounds = infer_bounds_from_geometry(geometry, "2d")
        assert bounds is not None
        assert bounds["x_min"] == 0.0
        assert bounds["x_max"] == 10.0
        assert bounds["z_min"] == -2.0
        assert bounds["z_max"] == 0.0
    
    def test_infer_bounds_from_subsurface(self):
        """Test inferring bounds from subsurface."""
        subsurface = {
            "domain": {
                "x_min": 0.0, "x_max": 10.0,
                "z_min": 0.0, "z_max": 5.0,
            },
        }
        
        bounds = infer_bounds_from_subsurface(subsurface, "2d")
        assert bounds is not None
        assert bounds["x_min"] == 0.0
        assert bounds["x_max"] == 10.0
    
    def test_get_default_axis_convention(self):
        """Test default axis convention."""
        convention = get_default_axis_convention()
        assert convention["x"] == "east-positive"
        assert convention["y"] == "north-positive"
        assert convention["z"] == "down-positive"
        assert convention["array_order"] == "(z, y, x)"
        assert convention["units"] == "m"
    
    def test_validate_axis_convention(self):
        """Test axis convention validation."""
        # Valid convention
        convention = get_default_axis_convention()
        errors = validate_axis_convention(convention)
        assert len(errors) == 0
        
        # Invalid convention (missing field)
        invalid = {"x": "east-positive"}
        errors = validate_axis_convention(invalid)
        assert len(errors) > 0
        
        # Invalid units
        invalid_units = get_default_axis_convention()
        invalid_units["units"] = "invalid"
        errors = validate_axis_convention(invalid_units)
        assert len(errors) > 0


class TestContractRoundTrip:
    """Test contract round-trip serialization."""
    
    def test_forward_inputs_roundtrip(self):
        """Test ForwardInputs can be serialized and deserialized."""
        inputs = ForwardInputs(
            method="ert",
            geometry={
                "electrodes": [(0.0, 0.0), (5.0, 0.0)],
                "measurements": [{"a": 0, "b": 1, "m": 2, "n": 3}],
                "spatial": {
                    "dimensionality": "2d",
                    "bounds": {"x_min": 0.0, "x_max": 10.0, "z_min": 0.0, "z_max": 5.0},
                },
            },
            subsurface={
                "resistivity": 100.0,
                "domain": {"x_min": 0.0, "x_max": 10.0, "z_min": 0.0, "z_max": 5.0},
            },
        )
        
        # Convert to dict
        inputs_dict = {
            "method": inputs.method,
            "geometry": inputs.geometry,
            "subsurface": inputs.subsurface,
            "metadata": inputs.metadata,
        }
        
        # Reconstruct
        inputs_reconstructed = ForwardInputs(**inputs_dict)
        
        # Should have same dimensionality
        assert inputs_reconstructed.get_dimensionality() == inputs.get_dimensionality()
        assert inputs_reconstructed.get_spatial_metadata() == inputs.get_spatial_metadata()
    
    def test_forward_outputs_roundtrip(self):
        """Test ForwardOutputs can be serialized and deserialized."""
        outputs = ForwardOutputs(
            predicted={"apparent_resistivity": [100.0, 200.0]},
            provenance={
                "model": "ert:ert_2d_fdm:1.0.0",
                "spatial": {
                    "dimensionality": "2d",
                    "bounds": {"x_min": 0.0, "x_max": 10.0, "z_min": 0.0, "z_max": 5.0},
                },
            },
        )
        
        # Convert to dict
        outputs_dict = {
            "predicted": outputs.predicted,
            "diagnostics": outputs.diagnostics,
            "units": outputs.units,
            "provenance": outputs.provenance,
        }
        
        # Reconstruct
        outputs_reconstructed = ForwardOutputs(**outputs_dict)
        
        # Should have same dimensionality
        assert outputs_reconstructed.get_dimensionality() == outputs.get_dimensionality()
        assert outputs_reconstructed.get_bounds() == outputs.get_bounds()

