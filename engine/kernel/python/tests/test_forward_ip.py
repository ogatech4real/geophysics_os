"""Tests for IP forward model."""

import sys
from pathlib import Path
import pytest
import numpy as np

# Add engine directory to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from geophos_engine import get_forward_model


def test_ip_forward_model_exists():
    """Test that IP model is registered."""
    model = get_forward_model("ip:ip_td_colecole:1.0.0")
    assert model is not None
    assert model.method == "ip"


def test_ip_simulate_basic():
    """Test basic IP simulation."""
    model = get_forward_model("ip:ip_td_colecole:1.0.0")
    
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
            "chargeability": 0.05,  # 5 mV/V
            "time_constant": 0.1,
        },
    }
    
    result = model.simulate(inputs)
    
    assert "predicted" in result
    assert "apparent_chargeability" in result["predicted"]
    assert len(result["predicted"]["apparent_chargeability"]) == 1
    assert 0 <= result["predicted"]["apparent_chargeability"][0] <= 1


def test_ip_deterministic():
    """Test that IP produces deterministic outputs."""
    model = get_forward_model("ip:ip_td_colecole:1.0.0")
    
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
            "chargeability": 0.05,
        },
    }
    
    result1 = model.simulate(inputs)
    result2 = model.simulate(inputs)
    
    assert result1["predicted"]["apparent_chargeability"] == \
           result2["predicted"]["apparent_chargeability"]


def test_ip_decay_curves():
    """Test IP decay curve generation."""
    model = get_forward_model("ip:ip_td_colecole:1.0.0")
    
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
            "chargeability": 0.05,
            "time_constant": 0.1,
        },
    }
    
    config = {
        "time_windows": [0.01, 0.02, 0.04, 0.08],
    }
    
    result = model.simulate(inputs, config)
    
    assert "decay_curves" in result["predicted"]
    assert len(result["predicted"]["decay_curves"]) == 1
    assert len(result["predicted"]["decay_curves"][0]) == 4
    
    # Decay should be monotonic (decreasing)
    decay = result["predicted"]["decay_curves"][0]
    assert all(decay[i] >= decay[i+1] for i in range(len(decay)-1))

