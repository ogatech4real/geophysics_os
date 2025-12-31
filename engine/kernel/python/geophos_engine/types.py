"""
Type definitions for Geophysics OS engine.

Defines input/output contracts and data structures.
"""

from typing import Dict, Any, List, Optional, Union
from dataclasses import dataclass
from enum import Enum


class Method(Enum):
    """Geophysical method enumeration."""
    ERT = "ert"
    IP = "ip"
    SEISMIC = "seismic"
    GPR = "gpr"
    MAGNETICS = "magnetics"
    GRAVITY = "gravity"
    EM = "em"


@dataclass
class ForwardInputs:
    """Input structure for forward models."""
    method: str
    geometry: Dict[str, Any]  # Survey geometry (electrodes, sources, receivers, etc.)
    subsurface: Dict[str, Any]  # Subsurface model (resistivity, velocity, density, etc.)
    metadata: Dict[str, Any] = None  # Optional metadata
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


@dataclass
class ForwardOutputs:
    """Output structure from forward models."""
    predicted: Dict[str, Any]  # Predicted observables (potentials, travel times, anomalies, etc.)
    diagnostics: Dict[str, Any] = None  # Convergence metrics, residuals, etc.
    units: Dict[str, str] = None  # Units for each predicted quantity
    provenance: Dict[str, Any] = None  # Model version, config hash, assumptions
    
    def __post_init__(self):
        if self.diagnostics is None:
            self.diagnostics = {}
        if self.units is None:
            self.units = {}
        if self.provenance is None:
            self.provenance = {}


@dataclass
class ModelIdentity:
    """Identity of a forward model."""
    method: str
    model_name: str
    model_version: str
    inputs_schema_version: Optional[str] = None
    
    def to_key(self) -> str:
        """Convert to registry key."""
        return f"{self.method}:{self.model_name}:{self.model_version}"


@dataclass
class SolverConfig:
    """Solver configuration."""
    mesh: Optional[Dict[str, Any]] = None
    tolerance: float = 1e-6
    max_iterations: int = 1000
    boundary_conditions: Optional[Dict[str, Any]] = None
    solver_type: str = "default"
    other: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.other is None:
            self.other = {}

