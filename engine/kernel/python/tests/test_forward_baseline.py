"""Tests for baseline forward models."""

import sys
from pathlib import Path
import pytest
import numpy as np

# Add engine directory to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from geophos_engine import get_forward_model


def test_seismic_1d_baseline():
    """Test Seismic 1D baseline forward model."""
    model = get_forward_model("seismic:seismic_1d_traveltime:1.0.0")
    assert model is not None
    
    inputs = {
        "geometry": {
            "sources": [[0.0, 0.0], [10.0, 0.0]],
            "receivers": [[0.0, 0.0], [10.0, 0.0]],
        },
        "subsurface": {
            "layers": [
                {"thickness": 10.0, "velocity": 2000.0},
                {"thickness": 20.0, "velocity": 3000.0},
            ],
        },
    }
    
    result = model.simulate(inputs)
    
    assert "predicted" in result
    assert "travel_times" in result["predicted"]
    assert len(result["predicted"]["travel_times"]) == 2
    assert result["predicted"]["travel_times"] == [0.0, 0.0]
    assert result["predicted"]["offsets"] == [0.0, 0.0]

def test_gpr_1d_baseline():
    """Test GPR 1D baseline forward model."""
    model = get_forward_model("gpr:gpr_1d_reflectivity:1.0.0")
    assert model is not None
    
    inputs = {
        "geometry": {
            "trace_positions": [[0.0, 0.0], [1.0, 0.0]],
            "time_range": [0.0, 100.0],
            "sample_rate": 0.1,
        },
        "subsurface": {
            "layers": [
                {"thickness": 5.0, "velocity": 0.1, "permittivity": 9.0},
                {"thickness": 10.0, "velocity": 0.15, "permittivity": 16.0},
            ],
        },
    }
    
    result = model.simulate(inputs)
    
    assert "predicted" in result
    assert "traces" in result["predicted"]
    assert len(result["predicted"]["traces"]) == 2


def test_magnetics_2d_baseline():
    """Test Magnetics 2D baseline forward model."""
    model = get_forward_model("magnetics:magnetics_2d_prism:1.0.0")
    assert model is not None
    
    inputs = {
        "geometry": {
            "stations": [[0.0, 0.0], [10.0, 0.0], [20.0, 0.0]],
        },
        "subsurface": {
            "bodies": [{
                "x_min": -5.0,
                "x_max": 5.0,
                "y_min": -5.0,
                "y_max": 5.0,
                "z_min": 0.0,
                "z_max": 10.0,
                "susceptibility": 0.01,
            }],
        },
    }
    
    result = model.simulate(inputs)
    
    assert "predicted" in result
    assert "anomaly" in result["predicted"]
    assert len(result["predicted"]["anomaly"]) == 3


def test_gravity_2d_baseline():
    """Test Gravity 2D baseline forward model."""
    model = get_forward_model("gravity:gravity_2d_slab:1.0.0")
    assert model is not None
    
    inputs = {
        "geometry": {
            "stations": [[0.0, 0.0], [10.0, 0.0], [20.0, 0.0]],
        },
        "subsurface": {
            "bodies": [{
                "x_min": -5.0,
                "x_max": 5.0,
                "y_min": -5.0,
                "y_max": 5.0,
                "z_min": 0.0,
                "z_max": 10.0,
                "density": 0.1,
            }],
        },
    }
    
    result = model.simulate(inputs)
    
    assert "predicted" in result
    assert "anomaly" in result["predicted"]
    assert len(result["predicted"]["anomaly"]) == 3


def test_em_1d_baseline():
    """Test EM 1D baseline forward model."""
    model = get_forward_model("em:em_1d_layered:1.0.0")
    assert model is not None
    
    inputs = {
        "geometry": {
            "frequencies": [100, 1000, 10000],
            "coil_separation": 10.0,
        },
        "subsurface": {
            "layers": [
                {"thickness": 10.0, "conductivity": 0.01},
                {"thickness": 20.0, "conductivity": 0.05},
            ],
        },
    }
    
    result = model.simulate(inputs)
    
    assert "predicted" in result
    assert "apparent_conductivity" in result["predicted"]
    assert len(result["predicted"]["apparent_conductivity"]) == 3
    assert all(c > 0 for c in result["predicted"]["apparent_conductivity"])


def test_all_baseline_models_deterministic():
    """Test that all baseline models produce deterministic outputs."""
    models = [
        ("seismic:seismic_1d_traveltime:1.0.0", {
            "geometry": {
                "sources": [[0.0, 0.0]],
                "receivers": [[10.0, 0.0]],
            },
            "subsurface": {
                "layers": [{"thickness": 10.0, "velocity": 2000.0}],
            },
        }),
        ("gpr:gpr_1d_reflectivity:1.0.0", {
            "geometry": {
                "trace_positions": [[0.0, 0.0]],
                "time_range": [0.0, 100.0],
            },
            "subsurface": {
                "layers": [{"thickness": 5.0, "velocity": 0.1, "permittivity": 9.0}],
            },
        }),
    ]
    
    for model_key, inputs in models:
        model = get_forward_model(model_key)
        if model:
            result1 = model.simulate(inputs)
            result2 = model.simulate(inputs)
            
            # Check key predicted values match
            for key in result1["predicted"]:
                if isinstance(result1["predicted"][key], list):
                    assert result1["predicted"][key] == result2["predicted"][key]

