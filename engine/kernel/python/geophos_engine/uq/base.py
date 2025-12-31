"""
Uncertainty quantification (UQ) base framework.

Defines interfaces and data structures for UQ computations.
"""

from typing import Dict, Any, List, Optional
from dataclasses import dataclass
from ..types import ModelIdentity


@dataclass
class UQResult:
    """Uncertainty quantification result."""
    
    # Parameter uncertainties
    parameter_uncertainties: Dict[str, Any]  # e.g., {"resistivity": {"mean": [...], "std": [...], "covariance": [...]}}
    
    # Prediction uncertainties
    prediction_uncertainties: Optional[Dict[str, Any]] = None  # Uncertainties in predicted observables
    
    # Sensitivity information
    sensitivities: Optional[Dict[str, Any]] = None  # Parameter sensitivity matrices
    
    # Method metadata
    method: str  # e.g., "linearized", "bootstrap", "monte_carlo"
    method_version: str
    seed: Optional[int] = None  # Random seed if stochastic method used
    
    # Diagnostics
    diagnostics: Dict[str, Any] = None  # Convergence, conditioning, etc.


@dataclass
class UQConfig:
    """Configuration for UQ computations."""
    
    method: str  # "linearized", "bootstrap", "monte_carlo", etc.
    seed: Optional[int] = None  # Required for stochastic methods
    n_samples: Optional[int] = None  # For bootstrap/MC
    confidence_level: float = 0.95  # Confidence interval level
    compute_covariance: bool = True  # Whether to compute full covariance
    compute_sensitivity: bool = True  # Whether to compute sensitivity matrices
    regularization_strength: float = 0.1  # Regularization strength for linearized UQ


class UQMethod:
    """Base class for UQ methods."""
    
    def __init__(self, identity: ModelIdentity):
        self.identity = identity
    
    def compute_uncertainty(
        self,
        model_estimate: Dict[str, Any],
        forward_model: callable,
        observations: Dict[str, Any],
        jacobian: Optional[Any] = None,
        config: UQConfig = None,
    ) -> UQResult:
        """Compute uncertainty quantification.
        
        Args:
            model_estimate: Estimated model parameters
            forward_model: Forward model function
            observations: Observed data
            jacobian: Jacobian matrix (if available)
            config: UQ configuration
            
        Returns:
            UQResult with uncertainties
        """
        raise NotImplementedError("Subclasses must implement compute_uncertainty")

