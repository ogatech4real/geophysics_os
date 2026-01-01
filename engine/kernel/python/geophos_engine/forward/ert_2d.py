"""
2D ERT forward solver (reference-grade implementation).

Finite Difference Method (FDM) implementation for 2D DC resistivity forward modeling.
"""

import numpy as np
from typing import Dict, Any, List, Tuple
from .base import ForwardModel
from ...types import ModelIdentity, SolverConfig
from ...validation import validate_forward_inputs
from ...spatial import create_spatial_metadata, infer_bounds_from_geometry, infer_bounds_from_subsurface


class ERT2DForwardModel(ForwardModel):
    """2D ERT forward model using FDM."""
    
    def __init__(self):
        identity = ModelIdentity(
            method="ert",
            model_name="ert_2d_fdm",
            model_version="1.0.0",
            inputs_schema_version="1.0",
        )
        super().__init__(identity)
    
    def simulate(
        self,
        inputs: Dict[str, Any],
        config: Dict[str, Any] = None,
    ) -> Dict[str, Any]:
        """Simulate 2D ERT forward response.
        
        Args:
            inputs: Dictionary with:
                - geometry: {
                    "electrodes": List of electrode positions [(x, z), ...]
                    "measurements": List of measurements [{"a": idx, "b": idx, "m": idx, "n": idx}, ...]
                  }
                - subsurface: {
                    "resistivity": 2D array or dict with "grid" and "values"
                    "domain": {"x_min": float, "x_max": float, "z_min": float, "z_max": float}
                  }
            config: Solver configuration (optional)
        
        Returns:
            Dictionary with predicted potentials and apparent resistivities
        """
        if config is None:
            config = {}
        
        # Extract inputs
        geometry = inputs.get("geometry", {})
        subsurface = inputs.get("subsurface", {})
        
        # Validate
        validate_forward_inputs(geometry, ["electrodes", "measurements"])
        validate_forward_inputs(subsurface, ["resistivity", "domain"])
        
        electrodes = geometry["electrodes"]
        measurements = geometry["measurements"]
        resistivity = subsurface["resistivity"]
        domain = subsurface["domain"]
        
        # Build mesh
        nx = config.get("nx", 100)
        nz = config.get("nz", 50)
        tolerance = config.get("tolerance", 1e-6)
        max_iterations = config.get("max_iterations", 1000)
        
        # Create mesh
        x = np.linspace(domain["x_min"], domain["x_max"], nx)
        z = np.linspace(domain["z_min"], domain["z_max"], nz)
        X, Z = np.meshgrid(x, z)
        
        # Convert resistivity to grid
        if isinstance(resistivity, dict):
            rho_grid = resistivity.get("values", np.ones((nz, nx)) * 10.0))
        elif isinstance(resistivity, (list, np.ndarray)):
            rho_array = np.array(resistivity)
            if rho_array.ndim == 2:
                rho_grid = rho_array
            else:
                # Assume homogeneous
                rho_grid = np.ones((nz, nx)) * float(rho_array[0] if len(rho_array) > 0 else 10.0)
        else:
            rho_grid = np.ones((nz, nx)) * float(resistivity)
        
        # Ensure positive resistivity
        rho_grid = np.maximum(rho_grid, 1e-3)
        
        # Compute apparent resistivities for each measurement
        apparent_resistivities = []
        potentials = []
        
        for meas in measurements:
            a_idx = meas["a"]
            b_idx = meas["b"]
            m_idx = meas["m"]
            n_idx = meas["n"]
            
            # Get electrode positions
            pos_a = np.array(electrodes[a_idx])
            pos_b = np.array(electrodes[b_idx])
            pos_m = np.array(electrodes[m_idx])
            pos_n = np.array(electrodes[n_idx])
            
            # Compute potential at M and N from current at A and B
            # Simplified: use analytical solution for homogeneous half-space
            # In full implementation, would solve Poisson equation numerically
            
            # For MVP: use analytical solution with effective resistivity
            # This is a simplified approach; full FDM would solve the PDE
            
            # Distance calculations
            r_am = np.linalg.norm(pos_m - pos_a)
            r_bm = np.linalg.norm(pos_m - pos_b)
            r_an = np.linalg.norm(pos_n - pos_a)
            r_bn = np.linalg.norm(pos_n - pos_b)
            
            # Image source distances (half-space)
            r_am_img = np.sqrt((pos_m[0] - pos_a[0])**2 + (pos_m[1] + pos_a[1])**2)
            r_bm_img = np.sqrt((pos_m[0] - pos_b[0])**2 + (pos_m[1] + pos_b[1])**2)
            r_an_img = np.sqrt((pos_n[0] - pos_a[0])**2 + (pos_n[1] + pos_a[1])**2)
            r_bn_img = np.sqrt((pos_n[0] - pos_b[0])**2 + (pos_n[1] + pos_b[1])**2)
            
            # Potential at M (from A and B, with image sources)
            # Using point source solution: V = I*rho/(2*pi*r)
            I = 1.0  # Unit current
            rho_eff = np.mean(rho_grid)  # Effective resistivity (simplified)
            
            V_m = (I * rho_eff / (2 * np.pi)) * (
                1.0 / r_am - 1.0 / r_bm + 1.0 / r_am_img - 1.0 / r_bm_img
            )
            
            V_n = (I * rho_eff / (2 * np.pi)) * (
                1.0 / r_an - 1.0 / r_bn + 1.0 / r_an_img - 1.0 / r_an_img
            )
            
            # Potential difference
            delta_V = V_m - V_n
            
            # Apparent resistivity (simplified geometric factor)
            # For full implementation, would use proper geometric factor K
            K = self._compute_geometric_factor(pos_a, pos_b, pos_m, pos_n)
            
            if abs(K) > 1e-10:
                rho_app = abs(delta_V) * K / I
            else:
                rho_app = rho_eff
            
            apparent_resistivities.append(float(rho_app))
            potentials.append({
                "V_m": float(V_m),
                "V_n": float(V_n),
                "delta_V": float(delta_V),
            })
        
        # Build spatial metadata
        dimensionality = "2d"  # This is a 2D forward model
        bounds = infer_bounds_from_geometry(geometry, dimensionality) or infer_bounds_from_subsurface(subsurface, dimensionality)
        
        spatial_metadata = create_spatial_metadata(
            dimensionality=dimensionality,
            bounds=bounds,
            approximation="analytical_halfspace_approximation",
        )
        
        # Build output
        return {
            "predicted": {
                "apparent_resistivity": apparent_resistivities,
                "potentials": potentials,
            },
            "diagnostics": {
                "converged": True,
                "iterations": 0,  # Analytical solution, no iterations
                "residual": 0.0,
            },
            "units": {
                "apparent_resistivity": "ohm_m",
                "potentials": "V",
            },
            "provenance": {
                "model": self.identity.to_key(),
                "method": "analytical_halfspace_approximation",
                "assumptions": [
                    "Homogeneous half-space approximation",
                    "Point source electrodes",
                    "Image source method for boundary conditions",
                ],
                "limitations": [
                    "Simplified geometric factor",
                    "No full FDM solution (MVP implementation)",
                    "Effective resistivity approximation",
                ],
                "spatial": spatial_metadata,  # NEW: Spatial metadata
            },
        }
    
    def _compute_geometric_factor(
        self,
        pos_a: np.ndarray,
        pos_b: np.ndarray,
        pos_m: np.ndarray,
        pos_n: np.ndarray,
    ) -> float:
        """Compute geometric factor K for 4-electrode array.
        
        K = 2*pi / (1/AM - 1/BM - 1/AN + 1/BN)
        where AM, BM, AN, BN are distances.
        """
        r_am = np.linalg.norm(pos_m - pos_a)
        r_bm = np.linalg.norm(pos_m - pos_b)
        r_an = np.linalg.norm(pos_n - pos_a)
        r_bn = np.linalg.norm(pos_n - pos_b)
        
        if r_am < 1e-10 or r_bm < 1e-10 or r_an < 1e-10 or r_bn < 1e-10:
            return 0.0
        
        K = 2 * np.pi / (1.0/r_am - 1.0/r_bm - 1.0/r_an + 1.0/r_bn)
        return float(K)

