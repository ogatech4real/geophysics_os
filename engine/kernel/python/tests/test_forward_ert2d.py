"""Tests for ERT 2D forward model."""

import sys
from pathlib import Path
import pytest
import numpy as np

# Add engine directory to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from geophos_engine import get_forward_model


def test_ert_2d_forward_model_exists():
    """Test that ERT 2D model is registered."""
    model = get_forward_model("ert:ert_2d_fdm:1.0.0")
    assert model is not None
    assert model.method == "ert"


def test_ert_2d_simulate_basic():
    """Test basic ERT 2D simulation."""
    model = get_forward_model("ert:ert_2d_fdm:1.0.0")
    
    inputs = {
        "geometry": {
            "electrodes": [
                [0.0, 0.0],
                [1.0, 0.0],
                [2.0, 0.0],
                [3.0, 0.0],
            ],
            "measurements": [
                {"a": 0, "b": 1, "m": 2, "n": 3},
            ],
        },
        "subsurface": {
            "resistivity": 10.0,  # Homogeneous 10 ohm-m
            "domain": {
                "x_min": -10.0,
                "x_max": 10.0,
                "z_min": 0.0,
                "z_max": 10.0,
            },
        },
    }
    
    result = model.simulate(inputs)
    
    assert "predicted" in result
    assert "apparent_resistivity" in result["predicted"]
    assert len(result["predicted"]["apparent_resistivity"]) == 1
    assert result["predicted"]["apparent_resistivity"][0] > 0


def test_ert_2d_deterministic():
    """Test that ERT 2D produces deterministic outputs."""
    model = get_forward_model("ert:ert_2d_fdm:1.0.0")
    
    inputs = {
        "geometry": {
            "electrodes": [
                [0.0, 0.0],
                [1.0, 0.0],
                [2.0, 0.0],
                [3.0, 0.0],
            ],
            "measurements": [
                {"a": 0, "b": 1, "m": 2, "n": 3},
            ],
        },
        "subsurface": {
            "resistivity": 10.0,
            "domain": {
                "x_min": -10.0,
                "x_max": 10.0,
                "z_min": 0.0,
                "z_max": 10.0,
            },
        },
    }
    
    result1 = model.simulate(inputs)
    result2 = model.simulate(inputs)
    
    # Should be identical
    assert result1["predicted"]["apparent_resistivity"] == \
           result2["predicted"]["apparent_resistivity"]


def test_ert_2d_homogeneous_halfspace():
    """Test ERT 2D with homogeneous half-space (sanity check)."""
    model = get_forward_model("ert:ert_2d_fdm:1.0.0")
    
    rho_true = 50.0  # True resistivity
    
    inputs = {
        "geometry": {
            "electrodes": [
                [0.0, 0.0],
                [5.0, 0.0],
                [10.0, 0.0],
                [15.0, 0.0],
            ],
            "measurements": [
                {"a": 0, "b": 1, "m": 2, "n": 3},
            ],
        },
        "subsurface": {
            "resistivity": rho_true,
            "domain": {
                "x_min": -50.0,
                "x_max": 50.0,
                "z_min": 0.0,
                "z_max": 50.0,
            },
        },
    }
    
    result = model.simulate(inputs)
    rho_app = result["predicted"]["apparent_resistivity"][0]
    
    # For homogeneous half-space, apparent resistivity should be close to true
    # (within reasonable tolerance for simplified model)
    assert abs(rho_app - rho_true) < rho_true * 0.5  # 50% tolerance for MVP


def test_ert_2d_output_validation():
    """Test that ERT 2D outputs are valid."""
    model = get_forward_model("ert:ert_2d_fdm:1.0.0")
    
    inputs = {
        "geometry": {
            "electrodes": [
                [0.0, 0.0],
                [1.0, 0.0],
                [2.0, 0.0],
                [3.0, 0.0],
            ],
            "measurements": [
                {"a": 0, "b": 1, "m": 2, "n": 3},
            ],
        },
        "subsurface": {
            "resistivity": 10.0,
            "domain": {
                "x_min": -10.0,
                "x_max": 10.0,
                "z_min": 0.0,
                "z_max": 10.0,
            },
        },
    }
    
    result = model.simulate(inputs)
    
    # Check structure
    assert "predicted" in result
    assert "diagnostics" in result
    assert "units" in result
    assert "provenance" in result
    
    # Check predicted values are finite
    rho_app = result["predicted"]["apparent_resistivity"]
    assert all(np.isfinite(r) and r > 0 for r in rho_app)
    
    # Check units
    assert result["units"]["apparent_resistivity"] == "ohm_m"
    
    # Check provenance
    assert "model" in result["provenance"]
    assert "assumptions" in result["provenance"]

