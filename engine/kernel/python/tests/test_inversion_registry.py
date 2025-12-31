"""Tests for inversion solver registry."""

import sys
from pathlib import Path
import pytest

# Add engine directory to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from geophos_engine.inversion import (
    get_inversion_solver,
    list_inversion_solvers,
)


def test_list_inversion_solvers():
    """Test listing inversion solvers."""
    solvers = list_inversion_solvers()
    assert len(solvers) > 0
    assert all(":" in key for key in solvers)  # Format: method:name:version


def test_list_inversion_solvers_by_method():
    """Test listing solvers filtered by method."""
    ert_solvers = list_inversion_solvers(method="ert")
    assert len(ert_solvers) > 0
    assert all(key.startswith("ert:") for key in ert_solvers)


def test_get_inversion_solver():
    """Test getting inversion solver by key."""
    solvers = list_inversion_solvers()
    if solvers:
        solver = get_inversion_solver(solvers[0])
        assert solver is not None
        assert hasattr(solver, "invert")


def test_get_inversion_solver_not_found():
    """Test getting non-existent solver."""
    solver = get_inversion_solver("nonexistent:solver:1.0.0")
    assert solver is None


def test_solver_identity():
    """Test solver identity structure."""
    solver = get_inversion_solver("ert:gauss_newton:1.0.0")
    if solver:
        identity = solver.get_identity()
        assert identity.method == "ert"
        assert identity.model_name == "gauss_newton"
        assert identity.model_version == "1.0.0"


def test_registry_deterministic_ordering():
    """Test that registry returns solvers in deterministic order."""
    solvers1 = list_inversion_solvers()
    solvers2 = list_inversion_solvers()
    assert solvers1 == solvers2  # Should be identical (sorted)

