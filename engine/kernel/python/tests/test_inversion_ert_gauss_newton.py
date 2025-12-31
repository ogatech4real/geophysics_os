"""Tests for ERT Gauss-Newton inversion."""

import sys
from pathlib import Path
import pytest
import numpy as np
import json

# Add engine directory to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from geophos_engine import get_forward_model
from geophos_engine.inversion import get_inversion_solver


def test_ert_gauss_newton_solver_exists():
    """Test that ERT Gauss-Newton solver is registered."""
    solver = get_inversion_solver("ert:gauss_newton:1.0.0")
    assert solver is not None
    assert solver.method == "ert"


def test_ert_inversion_synthetic():
    """Test ERT inversion with synthetic data."""
    # Get forward model
    forward_model = get_forward_model("ert:ert_2d_fdm:1.0.0")
    assert forward_model is not None
    
    # Get inversion solver
    solver = get_inversion_solver("ert:gauss_newton:1.0.0")
    assert solver is not None
    
    # Build forward model inputs
    forward_inputs = {
        "geometry": {
            "electrodes": [
                [0.0, 0.0], [5.0, 0.0], [10.0, 0.0], [15.0, 0.0],
            ],
            "measurements": [
                {"a": 0, "b": 1, "m": 2, "n": 3},
            ],
        },
        "subsurface": {
            "resistivity": 10.0,  # True model
            "domain": {
                "x_min": -50.0,
                "x_max": 50.0,
                "z_min": 0.0,
                "z_max": 50.0,
            },
        },
    }
    
    # Generate synthetic observations
    forward_result = forward_model.simulate(forward_inputs, {})
    observed_data = forward_result["predicted"]["apparent_resistivity"]
    
    # Build prior model (different from true)
    prior_model = np.ones(4) * 15.0
    
    # Inversion configuration
    config = {
        "max_iterations": 5,
        "misfit_tolerance": 1e-6,
        "regularization_strength": 0.1,
        "use_log_space": True,
        "damping": 0.1,
        "use_levenberg_marquardt": True,
        "forward_config": {},
    }
    
    # Prepare inversion inputs
    observations = {
        "data": observed_data,
        "weights": None,
    }
    
    prior = {
        "model": prior_model.tolist(),
        "forward_inputs": forward_inputs,
    }
    
    # Run inversion
    result = solver.invert(
        observations=observations,
        forward_model=forward_model.simulate,
        prior=prior,
        config=config,
    )
    
    # Check output structure
    assert "model_estimate" in result
    assert "predicted" in result
    assert "misfit_history" in result
    assert "regularization_history" in result
    assert "convergence" in result
    assert "diagnostics" in result
    assert "assumptions" in result
    assert "engine_provenance" in result
    
    # Check misfit decreases
    if len(result["misfit_history"]) > 1:
        assert result["misfit_history"][-1] <= result["misfit_history"][0]
    
    # Check convergence info
    assert "converged" in result["convergence"]
    assert "iterations" in result["convergence"]


def test_ert_inversion_deterministic():
    """Test that ERT inversion produces deterministic outputs."""
    forward_model = get_forward_model("ert:ert_2d_fdm:1.0.0")
    solver = get_inversion_solver("ert:gauss_newton:1.0.0")
    
    forward_inputs = {
        "geometry": {
            "electrodes": [
                [0.0, 0.0], [5.0, 0.0], [10.0, 0.0], [15.0, 0.0],
            ],
            "measurements": [
                {"a": 0, "b": 1, "m": 2, "n": 3},
            ],
        },
        "subsurface": {
            "resistivity": 10.0,
            "domain": {
                "x_min": -50.0,
                "x_max": 50.0,
                "z_min": 0.0,
                "z_max": 50.0,
            },
        },
    }
    
    forward_result = forward_model.simulate(forward_inputs, {})
    observed_data = forward_result["predicted"]["apparent_resistivity"]
    
    prior_model = np.ones(4) * 15.0
    
    config = {
        "max_iterations": 3,
        "misfit_tolerance": 1e-6,
        "regularization_strength": 0.1,
        "use_log_space": True,
        "damping": 0.1,
        "forward_config": {},
    }
    
    observations = {"data": observed_data, "weights": None}
    prior = {"model": prior_model.tolist(), "forward_inputs": forward_inputs}
    
    # Run inversion twice
    result1 = solver.invert(observations, forward_model.simulate, prior, config)
    result2 = solver.invert(observations, forward_model.simulate, prior, config)
    
    # Check deterministic outputs
    assert result1["misfit_history"] == result2["misfit_history"]
    assert len(result1["model_estimate"]["resistivity"]) == \
           len(result2["model_estimate"]["resistivity"])


def test_ert_inversion_output_validation():
    """Test that ERT inversion outputs are valid."""
    forward_model = get_forward_model("ert:ert_2d_fdm:1.0.0")
    solver = get_inversion_solver("ert:gauss_newton:1.0.0")
    
    forward_inputs = {
        "geometry": {
            "electrodes": [
                [0.0, 0.0], [5.0, 0.0], [10.0, 0.0], [15.0, 0.0],
            ],
            "measurements": [
                {"a": 0, "b": 1, "m": 2, "n": 3},
            ],
        },
        "subsurface": {
            "resistivity": 10.0,
            "domain": {
                "x_min": -50.0,
                "x_max": 50.0,
                "z_min": 0.0,
                "z_max": 50.0,
            },
        },
    }
    
    forward_result = forward_model.simulate(forward_inputs, {})
    observed_data = forward_result["predicted"]["apparent_resistivity"]
    
    prior_model = np.ones(4) * 15.0
    
    config = {
        "max_iterations": 3,
        "forward_config": {},
    }
    
    observations = {"data": observed_data, "weights": None}
    prior = {"model": prior_model.tolist(), "forward_inputs": forward_inputs}
    
    result = solver.invert(observations, forward_model.simulate, prior, config)
    
    # Check model estimate is finite and positive
    model_est = result["model_estimate"]["resistivity"]
    assert all(np.isfinite(v) and v > 0 for v in model_est)
    
    # Check predicted data
    predicted = result["predicted"].get("apparent_resistivity", [])
    assert all(np.isfinite(v) and v > 0 for v in predicted)
    
    # Check provenance
    assert "solver" in result["engine_provenance"]
    assert result["engine_provenance"]["method"] == "ert"

