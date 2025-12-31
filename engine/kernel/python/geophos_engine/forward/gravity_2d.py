"""
2D Gravity forward model (baseline implementation).

2D slab/prism Bouguer anomaly approximation.
"""

import numpy as np
from typing import Dict, Any, List
from .base import ForwardModel
from ...types import ModelIdentity
from ...validation import validate_forward_inputs


class Gravity2DForwardModel(ForwardModel):
    """2D Gravity forward model for Bouguer anomaly computation."""
    
    def __init__(self):
        identity = ModelIdentity(
            method="gravity",
            model_name="gravity_2d_slab",
            model_version="1.0.0",
            inputs_schema_version="1.0",
        )
        super().__init__(identity)
    
    def simulate(
        self,
        inputs: Dict[str, Any],
        config: Dict[str, Any] = None,
    ) -> Dict[str, Any]:
        """Simulate 2D gravity anomaly.
        
        Args:
            inputs: Dictionary with:
                - geometry: {
                    "stations": List of station positions [(x, y, z), ...] or [(x, y), ...]
                  }
                - subsurface: {
                    "bodies": List of density bodies [{
                        "x_min": float, "x_max": float,
                        "y_min": float, "y_max": float,
                        "z_min": float, "z_max": float,
                        "density": float (density contrast in g/cm³)
                    }, ...]
                    "density": Optional uniform density contrast
                  }
            config: Solver configuration (optional)
        
        Returns:
            Dictionary with predicted gravity anomalies
        """
        if config is None:
            config = {}
        
        # Extract inputs
        geometry = inputs.get("geometry", {})
        subsurface = inputs.get("subsurface", {})
        
        # Validate
        validate_forward_inputs(geometry, ["stations"])
        
        stations = geometry["stations"]
        
        # Gravitational constant
        G = 6.67430e-11  # m³/kg/s²
        G_cgs = 6.67430e-8  # cm³/g/s² (for g/cm³ density)
        
        # Get bodies or uniform density
        if "bodies" in subsurface:
            bodies = subsurface["bodies"]
        elif "density" in subsurface:
            # Create single body covering domain
            bodies = [{
                "x_min": -100.0, "x_max": 100.0,
                "y_min": -100.0, "y_max": 100.0,
                "z_min": 0.0, "z_max": 10.0,
                "density": subsurface["density"],
            }]
        else:
            raise ValueError("Subsurface must include 'bodies' or 'density'")
        
        # Compute gravity anomaly at each station
        anomalies = []
        
        for station in stations:
            station_pos = np.array(station)
            if len(station_pos) == 2:
                station_pos = np.array([station_pos[0], station_pos[1], 0.0])
            
            total_anomaly = 0.0
            
            for body in bodies:
                # Simplified: use point mass approximation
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
                
                # Mass
                volume = (body["x_max"] - body["x_min"]) * \
                         (body["y_max"] - body["y_min"]) * \
                         (body["z_max"] - body["z_min"])
                density_contrast = body.get("density", 0.1)  # g/cm³
                mass = density_contrast * volume * 1e6  # Convert to kg (assuming m³ volume)
                
                # Vertical component of gravity (simplified point mass)
                # Full implementation would use proper 2D slab/prism solution
                g_z = G * mass * (body_center[2] - station_pos[2]) / (r**3 + 1e-10)
                
                # Convert to mGal
                anomaly_mgal = g_z * 1e5
                total_anomaly += anomaly_mgal
            
            anomalies.append(float(total_anomaly))
        
        # Build output
        return {
            "predicted": {
                "anomaly": anomalies,
            },
            "diagnostics": {
                "method": "2d_slab_point_mass_approximation",
                "body_count": len(bodies),
            },
            "units": {
                "anomaly": "mGal",
            },
            "provenance": {
                "model": self.identity.to_key(),
                "method": "2d_slab_point_mass",
                "assumptions": [
                    "Point mass approximation for density bodies",
                    "Vertical component only",
                    "Simplified field equations",
                ],
                "limitations": [
                    "No full 2D slab solution",
                    "Simplified point mass approximation",
                    "Baseline implementation",
                ],
            },
        }

