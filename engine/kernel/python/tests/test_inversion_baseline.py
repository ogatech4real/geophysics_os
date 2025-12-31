"""Tests for baseline inversion solvers."""

import sys
from pathlib import Path
import pytest

# Add engine directory to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from geophos_engine.inversion import get_inversion_solver


def test_ip_inversion_solver_exists():
    """Test that IP inversion solver is registered."""
    solver = get_inversion_solver("ip:gauss_newton:1.0.0")
    assert solver is not None
    assert solver.method == "ip"


def test_seismic_inversion_solver_exists():
    """Test that Seismic inversion solver is registered."""
    solver = get_inversion_solver("seismic:gauss_newton:1.0.0")
    assert solver is not None
    assert solver.method == "seismic"


def test_gpr_inversion_solver_exists():
    """Test that GPR inversion solver is registered."""
    solver = get_inversion_solver("gpr:gauss_newton:1.0.0")
    assert solver is not None
    assert solver.method == "gpr"


def test_magnetics_inversion_solver_exists():
    """Test that Magnetics inversion solver is registered."""
    solver = get_inversion_solver("magnetics:gauss_newton:1.0.0")
    assert solver is not None
    assert solver.method == "magnetics"


def test_gravity_inversion_solver_exists():
    """Test that Gravity inversion solver is registered."""
    solver = get_inversion_solver("gravity:gauss_newton:1.0.0")
    assert solver is not None
    assert solver.method == "gravity"


def test_em_inversion_solver_exists():
    """Test that EM inversion solver is registered."""
    solver = get_inversion_solver("em:gauss_newton:1.0.0")
    assert solver is not None
    assert solver.method == "em"

