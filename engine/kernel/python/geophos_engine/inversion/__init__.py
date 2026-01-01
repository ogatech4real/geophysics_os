"""
Inversion framework for Geophysics OS engine.
"""

from .base import InversionSolver, InversionInputs, InversionOutputs
from .gauss_newton import GaussNewtonSolver
from .gauss_newton_3d import GaussNewton3DSolver
from .regularized_lsqr import RegularizedLSQRSolver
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

# Register 3D linear solvers (NOT Gauss-Newton)
register_inversion_solver(RegularizedLSQRSolver(method="gravity"))
register_inversion_solver(RegularizedLSQRSolver(method="magnetics"))

# Register 3D non-linear solvers (Gauss-Newton for ERT/IP)
register_inversion_solver(GaussNewton3DSolver(method="ert"))
register_inversion_solver(GaussNewton3DSolver(method="ip"))

__all__ = [
    "InversionSolver",
    "InversionInputs",
    "InversionOutputs",
    "GaussNewtonSolver",
    "GaussNewton3DSolver",
    "RegularizedLSQRSolver",
    "InversionSolverRegistry",
    "register_inversion_solver",
    "get_inversion_solver",
    "list_inversion_solvers",
]

