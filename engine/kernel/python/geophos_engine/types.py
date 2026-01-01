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
    """Input structure for forward models.
    
    Geometry supports both legacy 2D format and new 3D-ready format with spatial metadata.
    """
    method: str
    geometry: Dict[str, Any]  # Survey geometry (electrodes, sources, receivers, etc.)
    subsurface: Dict[str, Any]  # Subsurface model (resistivity, velocity, density, etc.)
    metadata: Dict[str, Any] = None  # Optional metadata
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}
    
    def get_spatial_metadata(self) -> Optional[Dict[str, Any]]:
        """Get spatial metadata from geometry if present.
        
        Returns:
            Spatial metadata dict with dimensionality, crs, bounds, etc., or None
        """
        return self.geometry.get("spatial")
    
    def get_dimensionality(self) -> str:
        """Get dimensionality from spatial metadata or infer from geometry.
        
        Returns:
            Dimensionality string: "1d", "2d", "2.5d", or "3d" (default: "2d")
        """
        spatial = self.get_spatial_metadata()
        if spatial and "dimensionality" in spatial:
            return spatial["dimensionality"]
        
        # Infer from geometry (backward compatibility)
        # Check if electrodes/stations have y coordinates
        electrodes = self.geometry.get("electrodes", [])
        if electrodes:
            # Check first electrode for y coordinate
            first_electrode = electrodes[0] if isinstance(electrodes[0], (list, tuple)) else electrodes[0]
            if isinstance(first_electrode, (list, tuple)) and len(first_electrode) == 3:
                # Has (x, y, z) - check if y is non-zero
                if abs(first_electrode[1]) > 1e-6:
                    return "3d"
            elif isinstance(first_electrode, dict) and "y" in first_electrode:
                y_val = first_electrode.get("y")
                if y_val is not None and abs(y_val) > 1e-6:
                    return "3d"
        
        return "2d"  # Default assumption


@dataclass
class ForwardOutputs:
    """Output structure from forward models.
    
    Provenance now includes spatial metadata: dimensionality, bounds, approximations.
    """
    predicted: Dict[str, Any]  # Predicted observables (potentials, travel times, anomalies, etc.)
    diagnostics: Dict[str, Any] = None  # Convergence metrics, residuals, etc.
    units: Dict[str, str] = None  # Units for each predicted quantity
    provenance: Dict[str, Any] = None  # Model version, config hash, assumptions, spatial metadata
    
    def __post_init__(self):
        if self.diagnostics is None:
            self.diagnostics = {}
        if self.units is None:
            self.units = {}
        if self.provenance is None:
            self.provenance = {}
        
        # Ensure spatial metadata in provenance (backward compatible)
        if "spatial" not in self.provenance:
            self.provenance["spatial"] = {
                "dimensionality": self.provenance.get("dimensionality", "2d"),
                "approximation": self.provenance.get("approximation", None),
            }
    
    def get_dimensionality(self) -> str:
        """Get dimensionality from provenance.
        
        Returns:
            Dimensionality string: "1d", "2d", "2.5d", or "3d" (default: "2d")
        """
        spatial = self.provenance.get("spatial", {})
        return spatial.get("dimensionality", "2d")
    
    def get_bounds(self) -> Optional[Dict[str, float]]:
        """Get spatial bounds from provenance.
        
        Returns:
            Bounds dict with x_min, x_max, y_min, y_max, z_min, z_max, or None
        """
        spatial = self.provenance.get("spatial", {})
        return spatial.get("bounds")
    
    def get_axis_convention(self) -> Dict[str, Any]:
        """Get axis convention metadata.
        
        Returns:
            Axis convention dict with z_direction, array_order, units
        """
        spatial = self.provenance.get("spatial", {})
        return spatial.get("axis_convention", {
            "x": "east-positive",
            "y": "north-positive",
            "z": "down-positive",
            "array_order": "(z, y, x)",
            "units": "m",
        })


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

