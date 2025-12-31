"""
Base forward model interface.

Defines the unified interface that all forward models must implement.
"""

from typing import Dict, Any
from abc import ABC, abstractmethod
from ...types import ModelIdentity, ForwardInputs, ForwardOutputs, SolverConfig


class ForwardModel(ABC):
    """Base class for all forward models."""
    
    def __init__(self, identity: ModelIdentity):
        """Initialize forward model.
        
        Args:
            identity: Model identity
        """
        self.identity = identity
    
    @property
    def method(self) -> str:
        """Get method name."""
        return self.identity.method
    
    @property
    def model_name(self) -> str:
        """Get model name."""
        return self.identity.model_name
    
    @property
    def model_version(self) -> str:
        """Get model version."""
        return self.identity.model_version
    
    @abstractmethod
    def simulate(
        self,
        inputs: Dict[str, Any],
        config: Dict[str, Any] = None,
    ) -> Dict[str, Any]:
        """Pure forward simulation.
        
        Args:
            inputs: Canonical subsurface + survey geometry
                - geometry: Survey geometry (electrodes, sources, receivers, etc.)
                - subsurface: Subsurface model (resistivity, velocity, density, etc.)
                - metadata: Optional metadata
            config: Solver configuration (mesh, tolerances, etc.)
                - mesh: Mesh parameters
                - tolerance: Convergence tolerance
                - max_iterations: Maximum iterations
                - boundary_conditions: Boundary condition settings
                - solver_type: Solver type
                - other: Other configuration parameters
        
        Returns:
            Dictionary with:
                - predicted: Numeric arrays/structures (observables)
                - diagnostics: Convergence metrics, residuals (if any)
                - units: Explicit units for each predicted quantity
                - provenance: Model version, config hash, assumptions
        """
        pass
    
    def validate_inputs(self, inputs: Dict[str, Any]) -> None:
        """Validate inputs (optional override).
        
        Args:
            inputs: Input dictionary
            
        Raises:
            ValueError: If validation fails
        """
        from ...validation import validate_geometry, validate_subsurface
        
        geometry = inputs.get("geometry", {})
        subsurface = inputs.get("subsurface", {})
        
        validate_geometry(geometry, self.method)
        validate_subsurface(subsurface, self.method)
    
    def get_identity(self) -> ModelIdentity:
        """Get model identity.
        
        Returns:
            ModelIdentity object
        """
        return self.identity

