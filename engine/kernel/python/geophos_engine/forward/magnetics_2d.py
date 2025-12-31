"""
2D Magnetics forward model (baseline implementation).

2D dipole/line-body anomaly or prism approximation.
"""

import numpy as np
from typing import Dict, Any, List
from .base import ForwardModel
from ...types import ModelIdentity
from ...validation import validate_forward_inputs


class Magnetics2DForwardModel(ForwardModel):
    """2D Magnetics forward model for magnetic anomaly computation."""
    
    def __init__(self):
        identity = ModelIdentity(
            method="magnetics",
            model_name="magnetics_2d_prism",
            model_version="1.0.0",
            inputs_schema_version="1.0",
        )
        super().__init__(identity)
    
    def simulate(
        self,
        inputs: Dict[str, Any],
        config: Dict[str, Any] = None,
    ) -> Dict[str, Any]:
        """Simulate 2D magnetic anomaly.
        
        Args:
            inputs: Dictionary with:
                - geometry: {
                    "stations": List of station positions [(x, y, z), ...] or [(x, y), ...]
                  }
                - subsurface: {
                    "bodies": List of magnetic bodies [{
                        "x_min": float, "x_max": float,
                        "y_min": float, "y_max": float,
                        "z_min": float, "z_max": float,
                        "susceptibility": float,
                        "inclination": float, "declination": float
                    }, ...]
                    "susceptibility": Optional uniform susceptibility
                  }
            config: Solver configuration (optional)
        
        Returns:
            Dictionary with predicted magnetic anomalies
        """
        if config is None:
            config = {}
        
        # Extract inputs
        geometry = inputs.get("geometry", {})
        subsurface = inputs.get("subsurface", {})
        
        # Validate
        validate_forward_inputs(geometry, ["stations"])
        
        stations = geometry["stations"]
        
        # Get magnetic field parameters
        field_strength = config.get("field_strength", 50000.0)  # Default 50000 nT
        inclination = config.get("inclination", 60.0)  # Default 60 degrees
        declination = config.get("declination", 0.0)  # Default 0 degrees
        
        # Get bodies or uniform susceptibility
        if "bodies" in subsurface:
            bodies = subsurface["bodies"]
        elif "susceptibility" in subsurface:
            # Create single body covering domain
            bodies = [{
                "x_min": -100.0, "x_max": 100.0,
                "y_min": -100.0, "y_max": 100.0,
                "z_min": 0.0, "z_max": 10.0,
                "susceptibility": subsurface["susceptibility"],
                "inclination": inclination,
                "declination": declination,
            }]
        else:
            raise ValueError("Subsurface must include 'bodies' or 'susceptibility'")
        
        # Compute magnetic anomaly at each station
        anomalies = []
        
        for station in stations:
            station_pos = np.array(station)
            if len(station_pos) == 2:
                station_pos = np.array([station_pos[0], station_pos[1], 0.0])
            
            total_anomaly = 0.0
            
            for body in bodies:
                # Simplified: use dipole approximation
                body_center = np.array([
                    (body["x_min"] + body["x_max"]) / 2.0,
                    (body["y_min"] + body["y_max"]) / 2.0,
                    (body["z_min"] + body["z_max"]) / 2.0,
                ])
                
                # Distance vector
                r_vec = station_pos - body_center
                r = np.linalg.norm(r_vec)
                
                if r < 1e-10:
                    continue
                
                # Dipole moment (simplified)
                volume = (body["x_max"] - body["x_min"]) * \
                         (body["y_max"] - body["y_min"]) * \
                         (body["z_max"] - body["z_min"])
                susceptibility = body.get("susceptibility", 0.01)
                moment = field_strength * susceptibility * volume
                
                # Dipole field (simplified)
                # Full implementation would use proper dipole field equations
                anomaly = moment / (r**3 + 1e-10)
                total_anomaly += anomaly
            
            anomalies.append(float(total_anomaly))
        
        # Build output
        return {
            "predicted": {
                "anomaly": anomalies,
            },
            "diagnostics": {
                "method": "2d_prism_dipole_approximation",
                "body_count": len(bodies),
            },
            "units": {
                "anomaly": "nT",
            },
            "provenance": {
                "model": self.identity.to_key(),
                "method": "2d_prism_dipole",
                "assumptions": [
                    "Dipole approximation for magnetic bodies",
                    "Uniform magnetization",
                    "Simplified field equations",
                ],
                "limitations": [
                    "No full prism solution",
                    "Simplified dipole approximation",
                    "Baseline implementation",
                ],
            },
        }

