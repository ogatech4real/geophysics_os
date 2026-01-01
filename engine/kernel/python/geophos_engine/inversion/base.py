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
    """Output structure from inversion.
    
    Now includes mesh definition and dimensionality in model_estimate and engine_provenance.
    """
    model_estimate: Dict[str, Any]  # Estimated model parameters (includes mesh definition)
    predicted: Dict[str, Any]  # Forward response at final model
    misfit_history: List[float] = field(default_factory=list)  # Misfit per iteration
    regularization_history: List[float] = field(default_factory=list)  # Regularization per iteration
    convergence: Dict[str, Any] = field(default_factory=dict)  # Convergence info
    diagnostics: Dict[str, Any] = field(default_factory=dict)  # Jacobian stats, damping, etc.
    assumptions: List[str] = field(default_factory=list)  # Explicit assumptions
    engine_provenance: Dict[str, Any] = field(default_factory=dict)  # Solver key/version, spatial metadata
    
    def __post_init__(self):
        """Ensure spatial metadata in engine_provenance (backward compatible)."""
        if "spatial" not in self.engine_provenance:
            # Infer from model_estimate if available
            model = self.model_estimate
            dimensionality = "2d"  # Default
            
            # Check if model has mesh definition
            if isinstance(model, dict):
                mesh = model.get("mesh", {})
                if mesh:
                    mesh_type = mesh.get("type", "")
                    if mesh_type == "voxel":
                        dimensionality = "3d"
                    elif "dimensionality" in mesh:
                        dimensionality = mesh["dimensionality"]
                
                # Check if model has explicit dimensionality
                if "dimensionality" in model:
                    dimensionality = model["dimensionality"]
            
            self.engine_provenance["spatial"] = {
                "dimensionality": dimensionality,
                "mesh_definition": model.get("mesh") if isinstance(model, dict) else None,
            }
    
    def get_dimensionality(self) -> str:
        """Get dimensionality from engine_provenance.
        
        Returns:
            Dimensionality string: "1d", "2d", "2.5d", or "3d" (default: "2d")
        """
        spatial = self.engine_provenance.get("spatial", {})
        return spatial.get("dimensionality", "2d")
    
    def get_mesh_definition(self) -> Optional[Dict[str, Any]]:
        """Get mesh definition from engine_provenance or model_estimate.
        
        Returns:
            Mesh definition dict or None
        """
        spatial = self.engine_provenance.get("spatial", {})
        mesh = spatial.get("mesh_definition")
        if mesh:
            return mesh
        
        # Fallback to model_estimate
        if isinstance(self.model_estimate, dict):
            return self.model_estimate.get("mesh")
        
        return None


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

