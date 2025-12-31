"""
1D Seismic forward model (baseline implementation).

Travel-time forward model for layered media.
"""

import numpy as np
from typing import Dict, Any, List
from .base import ForwardModel
from ...types import ModelIdentity
from ...validation import validate_forward_inputs


class Seismic1DForwardModel(ForwardModel):
    """1D Seismic forward model for travel-time computation."""
    
    def __init__(self):
        identity = ModelIdentity(
            method="seismic",
            model_name="seismic_1d_traveltime",
            model_version="1.0.0",
            inputs_schema_version="1.0",
        )
        super().__init__(identity)
    
    def simulate(
        self,
        inputs: Dict[str, Any],
        config: Dict[str, Any] = None,
    ) -> Dict[str, Any]:
        """Simulate 1D seismic travel times.
        
        Args:
            inputs: Dictionary with:
                - geometry: {
                    "sources": List of source positions [(x, z), ...]
                    "receivers": List of receiver positions [(x, z), ...]
                    "offsets": Optional list of source-receiver offsets
                  }
                - subsurface: {
                    "layers": List of layers [{"thickness": float, "velocity": float}, ...]
                    "velocity": Optional 1D velocity array (alternative to layers)
                  }
            config: Solver configuration (optional)
        
        Returns:
            Dictionary with predicted travel times
        """
        if config is None:
            config = {}
        
        # Extract inputs
        geometry = inputs.get("geometry", {})
        subsurface = inputs.get("subsurface", {})
        
        # Validate
        validate_forward_inputs(geometry, ["sources", "receivers"])
        
        sources = geometry["sources"]
        receivers = geometry["receivers"]
        offsets = geometry.get("offsets", None)
        
        # Get velocity model
        if "layers" in subsurface:
            layers = subsurface["layers"]
            # Compute cumulative thickness and velocities
            thicknesses = [l["thickness"] for l in layers]
            velocities = [l["velocity"] for l in layers]
        elif "velocity" in subsurface:
            # Assume constant layer thickness
            velocities = np.array(subsurface["velocity"])
            if velocities.ndim == 0:
                velocities = [float(velocities)]
            else:
                velocities = velocities.tolist()
            thicknesses = [10.0] * len(velocities)  # Default 10m layers
        else:
            raise ValueError("Subsurface must include 'layers' or 'velocity'")
        
        # Compute travel times for each source-receiver pair
        travel_times = []
        
        for i, source in enumerate(sources):
            source_pos = np.array(source)
            receiver_pos = np.array(receivers[i] if i < len(receivers) else receivers[0])
            
            # Compute offset
            if offsets and i < len(offsets):
                offset = offsets[i]
            else:
                offset = np.linalg.norm(receiver_pos - source_pos)
            
            # Compute travel time through layers (simplified: direct ray path)
            # For 1D: assume vertical ray path through layers
            total_time = 0.0
            depth = 0.0
            
            for thickness, velocity in zip(thicknesses, velocities):
                if depth + thickness >= abs(source_pos[1] - receiver_pos[1]):
                    # Ray reaches receiver in this layer
                    remaining_depth = abs(source_pos[1] - receiver_pos[1]) - depth
                    total_time += remaining_depth / velocity
                    break
                else:
                    total_time += thickness / velocity
                    depth += thickness
            
            travel_times.append(float(total_time))
        
        # Build output
        return {
            "predicted": {
                "travel_times": travel_times,
                "offsets": offsets if offsets else [float(np.linalg.norm(np.array(r) - np.array(s))) 
                                                     for s, r in zip(sources, receivers)],
            },
            "diagnostics": {
                "method": "1d_layered_traveltime",
                "layer_count": len(layers) if "layers" in subsurface else len(velocities),
            },
            "units": {
                "travel_times": "s",
                "offsets": "m",
            },
            "provenance": {
                "model": self.identity.to_key(),
                "method": "1d_layered_vertical_ray",
                "assumptions": [
                    "1D layered medium",
                    "Vertical ray paths",
                    "Direct arrival (no refraction)",
                ],
                "limitations": [
                    "No refraction or reflection",
                    "Simplified ray path geometry",
                    "Baseline implementation",
                ],
            },
        }

