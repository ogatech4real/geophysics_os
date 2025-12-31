"""
Base inversion interface.

Defines unified inversion interface and typed structures.
"""

from typing import Dict, Any, List, Callable, Optional
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from ..types import ModelIdentity


@dataclass
class InversionInputs:
    """Input structure for inversion."""
    observations: Dict[str, Any]  # Observed data
    forward_model: Callable  # Forward model function
    prior: Dict[str, Any]  # Prior model / initial guess
    config: Dict[str, Any]  # Inversion configuration


@dataclass
class InversionOutputs:
    """Output structure from inversion."""
    model_estimate: Dict[str, Any]  # Estimated model parameters
    predicted: Dict[str, Any]  # Forward response at final model
    misfit_history: List[float] = field(default_factory=list)  # Misfit per iteration
    regularization_history: List[float] = field(default_factory=list)  # Regularization per iteration
    convergence: Dict[str, Any] = field(default_factory=dict)  # Convergence info
    diagnostics: Dict[str, Any] = field(default_factory=dict)  # Jacobian stats, damping, etc.
    assumptions: List[str] = field(default_factory=list)  # Explicit assumptions
    engine_provenance: Dict[str, Any] = field(default_factory=dict)  # Solver key/version


class InversionSolver(ABC):
    """Base class for inversion solvers."""
    
    def __init__(self, identity: ModelIdentity):
        """Initialize inversion solver.
        
        Args:
            identity: Solver identity
        """
        self.identity = identity
    
    @property
    def method(self) -> str:
        """Get method name."""
        return self.identity.method
    
    @property
    def solver_name(self) -> str:
        """Get solver name."""
        return self.identity.model_name
    
    @property
    def solver_version(self) -> str:
        """Get solver version."""
        return self.identity.model_version
    
    @abstractmethod
    def invert(
        self,
        observations: Dict[str, Any],
        forward_model: Callable,
        prior: Dict[str, Any],
        config: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Pure deterministic inversion.
        
        Args:
            observations: Observed data dictionary
            forward_model: Forward model function (inputs: dict, config: dict) -> dict
            prior: Prior model / initial guess
            config: Inversion configuration
            
        Returns:
            Dictionary with:
                - model_estimate: Estimated model parameters
                - predicted: Forward response at final model
                - misfit_history: Misfit per iteration
                - regularization_history: Regularization per iteration
                - convergence: Convergence info (reason, iterations, tolerances)
                - diagnostics: Jacobian stats, damping, conditioning
                - assumptions: Explicit assumptions
                - engine_provenance: Solver key/version
        """
        pass
    
    def get_identity(self) -> ModelIdentity:
        """Get solver identity.
        
        Returns:
            ModelIdentity object
        """
        return self.identity

