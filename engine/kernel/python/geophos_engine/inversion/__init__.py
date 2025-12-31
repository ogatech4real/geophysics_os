"""
Inversion framework for Geophysics OS engine.
"""

from .base import InversionSolver, InversionInputs, InversionOutputs
from .gauss_newton import GaussNewtonSolver
from .registry import (
    InversionSolverRegistry,
    register_inversion_solver,
    get_inversion_solver,
    list_inversion_solvers,
)

# Register default solvers
register_inversion_solver(GaussNewtonSolver(method="ert"))
register_inversion_solver(GaussNewtonSolver(method="ip"))
register_inversion_solver(GaussNewtonSolver(method="seismic"))
register_inversion_solver(GaussNewtonSolver(method="gpr"))
register_inversion_solver(GaussNewtonSolver(method="magnetics"))
register_inversion_solver(GaussNewtonSolver(method="gravity"))
register_inversion_solver(GaussNewtonSolver(method="em"))

__all__ = [
    "InversionSolver",
    "InversionInputs",
    "InversionOutputs",
    "GaussNewtonSolver",
    "InversionSolverRegistry",
    "register_inversion_solver",
    "get_inversion_solver",
    "list_inversion_solvers",
]

