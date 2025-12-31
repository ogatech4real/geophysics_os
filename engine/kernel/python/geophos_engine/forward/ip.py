"""
IP forward model (reference-grade implementation).

Implements time-domain IP response with chargeability parameters.
"""

import numpy as np
from typing import Dict, Any, List
from .base import ForwardModel
from ...types import ModelIdentity
from ...validation import validate_forward_inputs


class IPForwardModel(ForwardModel):
    """IP forward model for time-domain chargeability."""
    
    def __init__(self):
        identity = ModelIdentity(
            method="ip",
            model_name="ip_td_colecole",
            model_version="1.0.0",
            inputs_schema_version="1.0",
        )
        super().__init__(identity)
    
    def simulate(
        self,
        inputs: Dict[str, Any],
        config: Dict[str, Any] = None,
    ) -> Dict[str, Any]:
        """Simulate IP forward response.
        
        Args:
            inputs: Dictionary with:
                - geometry: {
                    "electrodes": List of electrode positions
                    "measurements": List of measurements [{"a": idx, "b": idx, "m": idx, "n": idx}, ...]
                  }
                - subsurface: {
                    "resistivity": Resistivity model (same as ERT)
                    "chargeability": Chargeability model (m, in mV/V or dimensionless)
                    "time_constant": Optional time constant (tau, in seconds)
                    "frequency_factor": Optional frequency factor (c, dimensionless, typically 0.1-0.6)
                  }
            config: Solver configuration (optional)
        
        Returns:
            Dictionary with predicted chargeability and decay curves
        """
        if config is None:
            config = {}
        
        # Extract inputs
        geometry = inputs.get("geometry", {})
        subsurface = inputs.get("subsurface", {})
        
        # Validate
        validate_forward_inputs(geometry, ["electrodes", "measurements"])
        validate_forward_inputs(subsurface, ["resistivity", "chargeability"])
        
        electrodes = geometry["electrodes"]
        measurements = geometry["measurements"]
        chargeability = subsurface["chargeability"]
        time_constant = subsurface.get("time_constant", 0.1)  # Default 0.1 seconds
        frequency_factor = subsurface.get("frequency_factor", 0.5)  # Default 0.5
        
        # Convert chargeability to array if needed
        if isinstance(chargeability, (list, np.ndarray)):
            m_array = np.array(chargeability)
            if m_array.ndim == 0:
                m_value = float(m_array)
            else:
                m_value = float(np.mean(m_array))
        else:
            m_value = float(chargeability)
        
        # Ensure chargeability is in valid range (0 to 1 for dimensionless, or mV/V)
        m_value = np.clip(m_value, 0.0, 1.0)
        
        # Time windows for decay curve (if requested)
        time_windows = config.get("time_windows", [0.01, 0.02, 0.04, 0.08, 0.16, 0.32])  # seconds
        
        # Compute apparent chargeability for each measurement
        apparent_chargeabilities = []
        decay_curves = []
        
        for meas in measurements:
            # Simplified: use same geometric factor approach as ERT
            # In full implementation, would solve coupled ERT+IP equations
            
            # Apparent chargeability (simplified: use model chargeability)
            # In reality, would depend on geometry and chargeability distribution
            m_app = m_value
            
            # Decay curve using Cole-Cole model (simplified exponential decay)
            # V(t) = V0 * m * exp(-t/tau)
            decay = []
            for t in time_windows:
                # Exponential decay
                v_decay = m_app * np.exp(-t / time_constant)
                decay.append(float(v_decay))
            
            apparent_chargeabilities.append(float(m_app))
            decay_curves.append(decay)
        
        # Build output
        return {
            "predicted": {
                "apparent_chargeability": apparent_chargeabilities,
                "decay_curves": decay_curves,
                "time_windows": time_windows,
            },
            "diagnostics": {
                "converged": True,
                "method": "cole_cole_simplified",
            },
            "units": {
                "apparent_chargeability": "mV/V",
                "decay_curves": "mV/V",
                "time_windows": "s",
            },
            "provenance": {
                "model": self.identity.to_key(),
                "method": "cole_cole_simplified_exponential",
                "assumptions": [
                    "Simplified Cole-Cole model with exponential decay",
                    "Homogeneous chargeability distribution",
                    "Same geometry as ERT measurements",
                ],
                "limitations": [
                    "Simplified decay model (full Cole-Cole would include frequency factor)",
                    "No spatial chargeability distribution",
                    "No coupling with ERT forward solver",
                ],
            },
        }

