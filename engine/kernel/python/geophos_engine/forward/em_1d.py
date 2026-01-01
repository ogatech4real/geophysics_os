"""
1D EM forward model (baseline implementation).

1D layered apparent conductivity/resistivity response approximation.

**IMPORTANT: 3D EM Limitation**
- This is a 1D forward model only (layered medium)
- 3D EM requires a real 3D Maxwell solver (full electromagnetic wave propagation)
- No 3D EM forward model exists in Geophysics OS
- Do NOT claim 3D EM capability unless a real 3D Maxwell solver is implemented
"""

import numpy as np
from typing import Dict, Any, List
from .base import ForwardModel
from ...types import ModelIdentity
from ...validation import validate_forward_inputs


class EM1DForwardModel(ForwardModel):
    """1D EM forward model for frequency-domain response."""
    
    def __init__(self):
        identity = ModelIdentity(
            method="em",
            model_name="em_1d_layered",
            model_version="1.0.0",
            inputs_schema_version="1.0",
        )
        super().__init__(identity)
    
    def simulate(
        self,
        inputs: Dict[str, Any],
        config: Dict[str, Any] = None,
    ) -> Dict[str, Any]:
        """Simulate 1D EM response.
        
        Args:
            inputs: Dictionary with:
                - geometry: {
                    "frequencies": List of frequencies in Hz
                    "coil_separation": Coil separation in meters
                    "coil_configuration": "horizontal_coplanar" or "vertical_coplanar"
                  }
                - subsurface: {
                    "layers": List of layers [{"thickness": float, "conductivity": float}, ...]
                    "conductivity": Optional conductivity array
                  }
            config: Solver configuration (optional)
        
        Returns:
            Dictionary with predicted apparent conductivity/resistivity
        """
        if config is None:
            config = {}
        
        # Extract inputs
        geometry = inputs.get("geometry", {})
        subsurface = inputs.get("subsurface", {})
        
        # Validate
        validate_forward_inputs(geometry, ["frequencies"])
        
        frequencies = geometry["frequencies"]
        coil_separation = geometry.get("coil_separation", 10.0)  # Default 10m
        coil_config = geometry.get("coil_configuration", "horizontal_coplanar")
        
        # Get layer model
        if "layers" in subsurface:
            layers = subsurface["layers"]
        elif "conductivity" in subsurface:
            conductivities = np.array(subsurface["conductivity"])
            if conductivities.ndim == 0:
                conductivities = [float(conductivities)]
            else:
                conductivities = conductivities.tolist()
            layers = [{"thickness": 10.0, "conductivity": c} for c in conductivities]
        else:
            raise ValueError("Subsurface must include 'layers' or 'conductivity'")
        
        # Compute apparent conductivity for each frequency
        apparent_conductivities = []
        apparent_resistivities = []
        
        for freq in frequencies:
            # Simplified: use effective conductivity (weighted average)
            # Full implementation would solve 1D EM induction equations
            
            total_thickness = sum(l["thickness"] for l in layers)
            weighted_conductivity = sum(
                l["thickness"] * l["conductivity"] for l in layers
            ) / total_thickness if total_thickness > 0 else layers[0]["conductivity"]
            
            # Apply frequency-dependent skin depth effect (simplified)
            # Skin depth: delta = sqrt(2 / (omega * mu * sigma))
            mu0 = 4 * np.pi * 1e-7  # H/m
            omega = 2 * np.pi * freq
            skin_depth = np.sqrt(2.0 / (omega * mu0 * weighted_conductivity + 1e-10))
            
            # Effective conductivity decreases with frequency (simplified model)
            # Higher frequency -> shallower penetration -> more influenced by top layers
            if len(layers) > 1:
                # Weight by skin depth
                top_weight = np.exp(-coil_separation / (skin_depth + 1e-10))
                effective_conductivity = (
                    top_weight * layers[0]["conductivity"] +
                    (1 - top_weight) * weighted_conductivity
                )
            else:
                effective_conductivity = weighted_conductivity
            
            apparent_conductivities.append(float(effective_conductivity))
            apparent_resistivities.append(float(1.0 / (effective_conductivity + 1e-10)))
        
        # Build output
        return {
            "predicted": {
                "apparent_conductivity": apparent_conductivities,
                "apparent_resistivity": apparent_resistivities,
                "frequencies": frequencies,
            },
            "diagnostics": {
                "method": "1d_layered_effective_conductivity",
                "layer_count": len(layers),
            },
            "units": {
                "apparent_conductivity": "S/m",
                "apparent_resistivity": "ohm_m",
                "frequencies": "Hz",
            },
            "provenance": {
                "model": self.identity.to_key(),
                "method": "1d_layered_effective",
                "assumptions": [
                    "1D layered medium",
                    "Effective conductivity approximation",
                    "Simplified skin depth effect",
                ],
                "limitations": [
                    "1D layered model only (NOT 2D or 3D)",
                    "No full EM induction solution",
                    "Simplified frequency response",
                    "Baseline implementation",
                    "3D EM requires real 3D Maxwell solver (NOT implemented)",
                ],
            },
        }

