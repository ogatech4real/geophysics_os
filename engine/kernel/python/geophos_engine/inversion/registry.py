"""
Inversion solver registry.

Registers inversion solvers by method.
"""

from typing import Dict, Optional, List
from .base import InversionSolver
from ..types import ModelIdentity


class InversionSolverRegistry:
    """Registry for inversion solvers."""
    
    def __init__(self):
        self._solvers: Dict[str, InversionSolver] = {}
        self._solvers_by_method: Dict[str, List[str]] = {}
    
    def register(self, solver: InversionSolver) -> None:
        """Register an inversion solver.
        
        Args:
            solver: InversionSolver instance
            
        Raises:
            ValueError: If solver key already exists
        """
        key = solver.identity.to_key()
        if key in self._solvers:
            raise ValueError(f"Solver with key '{key}' already registered")
        
        self._solvers[key] = solver
        
        # Index by method
        method = solver.method
        if method not in self._solvers_by_method:
            self._solvers_by_method[method] = []
        self._solvers_by_method[method].append(key)
    
    def get_solver(self, key: str) -> Optional[InversionSolver]:
        """Get inversion solver by key.
        
        Args:
            key: Solver key (format: "method:solver_name:version")
            
        Returns:
            InversionSolver or None if not found
        """
        return self._solvers.get(key)
    
    def list_solvers(self, method: Optional[str] = None) -> List[str]:
        """List solver keys.
        
        Args:
            method: Optional method filter
            
        Returns:
            List of solver keys (sorted for determinism)
        """
        if method:
            return sorted(self._solvers_by_method.get(method, []))
        else:
            return sorted(self._solvers.keys())


# Global registry instance
_registry = InversionSolverRegistry()


def register_inversion_solver(solver: InversionSolver) -> None:
    """Register an inversion solver (convenience function).
    
    Args:
        solver: InversionSolver instance
    """
    _registry.register(solver)


def get_inversion_solver(key: str) -> Optional[InversionSolver]:
    """Get inversion solver by key (convenience function).
    
    Args:
        key: Solver key
        
    Returns:
        InversionSolver or None if not found
    """
    return _registry.get_solver(key)


def list_inversion_solvers(method: Optional[str] = None) -> List[str]:
    """List inversion solver keys (convenience function).
    
    Args:
        method: Optional method filter
        
    Returns:
        List of solver keys
    """
    return _registry.list_solvers(method)

