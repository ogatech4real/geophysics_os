"""
1D GPR forward model (baseline implementation).

Time-to-depth mapping and reflectivity response for layered medium.
"""

import numpy as np
from typing import Dict, Any, List
from .base import ForwardModel
from ...types import ModelIdentity
from ...validation import validate_forward_inputs


class GPR1DForwardModel(ForwardModel):
    """1D GPR forward model for synthetic radargram generation."""
    
    def __init__(self):
        identity = ModelIdentity(
            method="gpr",
            model_name="gpr_1d_reflectivity",
            model_version="1.0.0",
            inputs_schema_version="1.0",
        )
        super().__init__(identity)
    
    def simulate(
        self,
        inputs: Dict[str, Any],
        config: Dict[str, Any] = None,
    ) -> Dict[str, Any]:
        """Simulate 1D GPR response.
        
        Args:
            inputs: Dictionary with:
                - geometry: {
                    "trace_positions": List of trace positions [(x, z), ...]
                    "time_range": [t_min, t_max] in nanoseconds
                    "sample_rate": Sample rate in nanoseconds
                  }
                - subsurface: {
                    "layers": List of layers [{"thickness": float, "velocity": float, "permittivity": float}, ...]
                    "permittivity": Optional permittivity array
                  }
            config: Solver configuration (optional)
        
        Returns:
            Dictionary with predicted radargram traces
        """
        if config is None:
            config = {}
        
        # Extract inputs
        geometry = inputs.get("geometry", {})
        subsurface = inputs.get("subsurface", {})
        
        # Validate
        validate_forward_inputs(geometry, ["trace_positions", "time_range"])
        
        trace_positions = geometry["trace_positions"]
        time_range = geometry["time_range"]
        sample_rate = geometry.get("sample_rate", 0.1)  # Default 0.1 ns
        
        # Get layer model
        if "layers" in subsurface:
            layers = subsurface["layers"]
        else:
            raise ValueError("Subsurface must include 'layers'")
        
        # Generate time axis
        t_min, t_max = time_range
        time_axis = np.arange(t_min, t_max, sample_rate)
        
        # Generate synthetic traces
        traces = []
        
        for pos in trace_positions:
            trace = np.zeros(len(time_axis))
            
            # Compute two-way travel time to each layer interface
            cumulative_depth = 0.0
            for i, layer in enumerate(layers):
                thickness = layer["thickness"]
                velocity = layer.get("velocity", 0.1)  # Default 0.1 m/ns
                permittivity = layer.get("permittivity", 9.0)  # Default 9.0 (typical soil)
                
                # Two-way travel time to this interface
                two_way_time = 2.0 * (cumulative_depth + thickness) / velocity
                
                # Find time index
                time_idx = np.argmin(np.abs(time_axis - two_way_time))
                
                if time_idx < len(trace):
                    # Compute reflection coefficient (simplified)
                    if i > 0:
                        prev_permittivity = layers[i-1].get("permittivity", 9.0)
                        # Reflection coefficient: R = (sqrt(eps1) - sqrt(eps2)) / (sqrt(eps1) + sqrt(eps2))
                        R = (np.sqrt(prev_permittivity) - np.sqrt(permittivity)) / \
                            (np.sqrt(prev_permittivity) + np.sqrt(permittivity))
                        trace[time_idx] = R
            
            cumulative_depth += thickness
            
            traces.append(trace.tolist())
        
        # Build output
        return {
            "predicted": {
                "traces": traces,
                "time_axis": time_axis.tolist(),
            },
            "diagnostics": {
                "method": "1d_layered_reflectivity",
                "trace_count": len(traces),
                "sample_count": len(time_axis),
            },
            "units": {
                "traces": "amplitude",
                "time_axis": "ns",
            },
            "provenance": {
                "model": self.identity.to_key(),
                "method": "1d_layered_reflectivity",
                "assumptions": [
                    "1D layered medium",
                    "Normal incidence reflections",
                    "Simplified reflection coefficients",
                ],
                "limitations": [
                    "No antenna pattern",
                    "No attenuation",
                    "Baseline implementation",
                ],
            },
        }

