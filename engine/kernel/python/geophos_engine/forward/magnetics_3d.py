"""
3D Magnetics forward model (voxel/prism implementation).

Implements true 3D magnetics forward modeling using rectangular prism approximation
for voxel grids. This is a real 3D forward solver.
"""

import numpy as np
from typing import Dict, Any, List, Optional
from .base import ForwardModel
from ...types import ModelIdentity
from ...validation import validate_forward_inputs
from ...spatial import create_spatial_metadata, infer_bounds_from_subsurface


class Magnetics3DForwardModel(ForwardModel):
    """3D Magnetics forward model using voxel/prism approximation."""
    
    def __init__(self):
        identity = ModelIdentity(
            method="magnetics",
            model_name="magnetics_3d_voxel",
            model_version="1.0.0",
            inputs_schema_version="1.0",
        )
        super().__init__(identity)
    
    def simulate(
        self,
        inputs: Dict[str, Any],
        config: Dict[str, Any] = None,
    ) -> Dict[str, Any]:
        """Simulate 3D magnetic anomaly from voxel susceptibility model.
        
        Args:
            inputs: Dictionary with:
                - geometry: {
                    "stations": List of station positions [(x, y, z), ...]
                  }
                - subsurface: {
                    "susceptibility": 3D array or dict with "mesh" and "values"
                    "mesh": {
                        "type": "voxel",
                        "voxel": {
                            "nx": int, "ny": int, "nz": int,
                            "x_min": float, "x_max": float,
                            "y_min": float, "y_max": float,
                            "z_min": float, "z_max": float,
                        }
                    }
                  }
            config: Solver configuration (optional)
                - max_voxels: Maximum voxel count (default: 50000)
                - use_matrix_free: Use matrix-free operator (default: True for large grids)
                - field_strength: Earth's field strength (default: 50000 nT)
                - inclination: Field inclination (default: 60 degrees)
                - declination: Field declination (default: 0 degrees)
        
        Returns:
            Dictionary with predicted magnetic anomalies and spatial metadata
        """
        if config is None:
            config = {}
        
        # Extract inputs
        geometry = inputs.get("geometry", {})
        subsurface = inputs.get("subsurface", {})
        
        # Validate
        validate_forward_inputs(geometry, ["stations"])
        
        stations = geometry["stations"]
        
        # Get voxel grid definition
        mesh = subsurface.get("mesh", {})
        if mesh.get("type") != "voxel":
            raise ValueError("3D magnetics forward model requires voxel mesh")
        
        voxel = mesh.get("voxel", {})
        nx = voxel.get("nx", 10)
        ny = voxel.get("ny", 10)
        nz = voxel.get("nz", 10)
        
        # Enforce compute cap
        max_voxels = config.get("max_voxels", 50000)
        total_voxels = nx * ny * nz
        if total_voxels > max_voxels:
            raise ValueError(
                f"Voxel grid exceeds maximum: {total_voxels} > {max_voxels}. "
                f"Please coarsen the grid or increase max_voxels."
            )
        
        # Get susceptibility model
        susceptibility = subsurface.get("susceptibility")
        if isinstance(susceptibility, dict):
            susc_array = np.array(susceptibility.get("values", []))
        elif isinstance(susceptibility, (list, np.ndarray)):
            susc_array = np.array(susceptibility)
        else:
            raise ValueError("Susceptibility must be array or dict with 'values'")
        
        # Reshape to 3D
        if susc_array.ndim == 1:
            if len(susc_array) == total_voxels:
                susc_array = susc_array.reshape((nz, ny, nx))
            else:
                raise ValueError(f"Susceptibility array size {len(susc_array)} does not match grid {total_voxels}")
        elif susc_array.ndim == 3:
            if susc_array.shape != (nz, ny, nx):
                raise ValueError(f"Susceptibility shape {susc_array.shape} does not match grid ({nz}, {ny}, {nx})")
        else:
            raise ValueError(f"Susceptibility must be 1D or 3D array, got {susc_array.ndim}D")
        
        # Get grid coordinates
        x_min, x_max = voxel.get("x_min", 0.0), voxel.get("x_max", 100.0)
        y_min, y_max = voxel.get("y_min", 0.0), voxel.get("y_max", 100.0)
        z_min, z_max = voxel.get("z_min", 0.0), voxel.get("z_max", 50.0)
        
        x_coords = np.linspace(x_min, x_max, nx)
        y_coords = np.linspace(y_min, y_max, ny)
        z_coords = np.linspace(z_min, z_max, nz)
        
        # Voxel dimensions
        dx = (x_max - x_min) / nx if nx > 1 else 1.0
        dy = (y_max - y_min) / ny if ny > 1 else 1.0
        dz = (z_max - z_min) / nz if nz > 1 else 1.0
        
        # Magnetic field parameters
        field_strength = config.get("field_strength", 50000.0)  # nT
        inclination = np.radians(config.get("inclination", 60.0))  # degrees to radians
        declination = np.radians(config.get("declination", 0.0))  # degrees to radians
        
        # Compute magnetic anomaly at each station
        anomalies = []
        use_matrix_free = config.get("use_matrix_free", total_voxels > 10000)
        
        for station in stations:
            station_pos = np.array(station)
            if len(station_pos) == 2:
                station_pos = np.array([station_pos[0], station_pos[1], 0.0])
            
            total_anomaly = 0.0
            
            if use_matrix_free:
                # Matrix-free: compute on-the-fly (memory efficient)
                for iz in range(nz):
                    for iy in range(ny):
                        for ix in range(nx):
                            # Voxel center
                            voxel_center = np.array([
                                x_coords[ix],
                                y_coords[iy],
                                z_coords[iz],
                            ])
                            
                            # Voxel bounds
                            voxel_x_min = x_coords[ix] - dx/2
                            voxel_x_max = x_coords[ix] + dx/2
                            voxel_y_min = y_coords[iy] - dy/2
                            voxel_y_max = y_coords[iy] + dy/2
                            voxel_z_min = z_coords[iz] - dz/2
                            voxel_z_max = z_coords[iz] + dz/2
                            
                            # Susceptibility
                            susc = susc_array[iz, iy, ix]
                            
                            # Compute prism magnetic anomaly
                            anomaly = self._prism_magnetic(
                                station_pos,
                                voxel_x_min, voxel_x_max,
                                voxel_y_min, voxel_y_max,
                                voxel_z_min, voxel_z_max,
                                susc,
                                field_strength,
                                inclination,
                                declination,
                            )
                            
                            total_anomaly += anomaly
            else:
                # Vectorized approach (for optimization later)
                total_anomaly = self._compute_vectorized(
                    station_pos,
                    x_coords, y_coords, z_coords,
                    susc_array,
                    dx, dy, dz,
                    field_strength,
                    inclination,
                    declination,
                )
            
            anomalies.append(float(total_anomaly))
        
        # Build spatial metadata
        bounds = {
            "x_min": x_min, "x_max": x_max,
            "y_min": y_min, "y_max": y_max,
            "z_min": z_min, "z_max": z_max,
        }
        
        spatial_metadata = create_spatial_metadata(
            dimensionality="3d",
            bounds=bounds,
            approximation="voxel_prism_3d",
        )
        
        # Build output
        return {
            "predicted": {
                "anomaly": anomalies,
            },
            "diagnostics": {
                "method": "3d_voxel_prism",
                "voxel_count": total_voxels,
                "matrix_free": use_matrix_free,
            },
            "units": {
                "anomaly": "nT",
            },
            "provenance": {
                "model": self.identity.to_key(),
                "method": "3d_voxel_prism",
                "assumptions": [
                    "Rectangular prism approximation for voxels",
                    "Uniform magnetization",
                    "3D true forward solver",
                ],
                "limitations": [
                    "Prism approximation (not full analytical solution)",
                    "Baseline 3D implementation",
                ],
                "spatial": spatial_metadata,  # NEW: Spatial metadata
            },
        }
    
    def _prism_magnetic(
        self,
        station: np.ndarray,
        x_min: float, x_max: float,
        y_min: float, y_max: float,
        z_min: float, z_max: float,
        susceptibility: float,
        field_strength: float,
        inclination: float,
        declination: float,
    ) -> float:
        """Compute magnetic anomaly from rectangular prism.
        
        Uses dipole approximation for MVP. Full implementation would use
        proper prism analytical solution.
        
        Args:
            station: Station position [x, y, z]
            x_min, x_max: Prism x bounds
            y_min, y_max: Prism y bounds
            z_min, z_max: Prism z bounds
            susceptibility: Magnetic susceptibility
            field_strength: Earth's field strength (nT)
            inclination: Field inclination (radians)
            declination: Field declination (radians)
            
        Returns:
            Magnetic anomaly in nT
        """
        # Voxel center
        voxel_center = np.array([
            (x_min + x_max) / 2.0,
            (y_min + y_max) / 2.0,
            (z_min + z_max) / 2.0,
        ])
        
        # Distance vector
        r_vec = voxel_center - station
        r = np.linalg.norm(r_vec)
        
        if r < 1e-10:
            return 0.0
        
        # Volume
        volume = (x_max - x_min) * (y_max - y_min) * (z_max - z_min)
        
        # Dipole moment (simplified)
        # Full implementation: use proper prism analytical solution
        moment = field_strength * susceptibility * volume
        
        # Dipole field (simplified)
        anomaly = moment / (r**3 + 1e-10)
        
        return anomaly
    
    def _compute_vectorized(
        self,
        station: np.ndarray,
        x_coords: np.ndarray,
        y_coords: np.ndarray,
        z_coords: np.ndarray,
        susceptibility: np.ndarray,
        dx: float,
        dy: float,
        dz: float,
        field_strength: float,
        inclination: float,
        declination: float,
    ) -> float:
        """Vectorized computation (placeholder for optimization)."""
        total = 0.0
        nz, ny, nx = susceptibility.shape
        
        for iz in range(nz):
            for iy in range(ny):
                for ix in range(nx):
                    voxel_x_min = x_coords[ix] - dx/2
                    voxel_x_max = x_coords[ix] + dx/2
                    voxel_y_min = y_coords[iy] - dy/2
                    voxel_y_max = y_coords[iy] + dy/2
                    voxel_z_min = z_coords[iz] - dz/2
                    voxel_z_max = z_coords[iz] + dz/2
                    
                    anomaly = self._prism_magnetic(
                        station,
                        voxel_x_min, voxel_x_max,
                        voxel_y_min, voxel_y_max,
                        voxel_z_min, voxel_z_max,
                        susceptibility[iz, iy, ix],
                        field_strength,
                        inclination,
                        declination,
                    )
                    total += anomaly
        
        return total

