"""
3D IP forward model (bounded MVP implementation).

Uses 3D ERT mesh structure and computes chargeability on 3D voxel grid.
Second-stage forward model (after 3D ERT resistivity is known).
"""

import numpy as np
from typing import Dict, Any, List, Optional
from .base import ForwardModel
from ...types import ModelIdentity
from ...validation import validate_forward_inputs
from ...spatial import create_spatial_metadata


class IP3DForwardModel(ForwardModel):
    """3D IP forward model using 3D ERT mesh structure."""
    
    def __init__(self):
        identity = ModelIdentity(
            method="ip",
            model_name="ip_3d_td",
            model_version="1.0.0",
            inputs_schema_version="1.0",
        )
        super().__init__(identity)
    
    def simulate(
        self,
        inputs: Dict[str, Any],
        config: Dict[str, Any] = None,
    ) -> Dict[str, Any]:
        """Simulate 3D IP forward response.
        
        Uses the same 3D ERT mesh and computes chargeability response.
        This is a second-stage forward model (resistivity must be known).
        
        Args:
            inputs: Dictionary with:
                - geometry: {
                    "electrodes": List of electrode positions [(x, y, z), ...]
                    "measurements": List of measurements [{"a": idx, "b": idx, "m": idx, "n": idx}, ...]
                  }
                - subsurface: {
                    "resistivity": 3D resistivity model (from ERT inversion)
                    "chargeability": 3D chargeability model
                    "mesh": {
                        "type": "voxel",
                        "voxel": {...}  # Same as 3D ERT
                    }
                    "time_constant": Optional time constant (tau, in seconds)
                    "frequency_factor": Optional frequency factor (c, dimensionless)
                  }
            config: Solver configuration (optional)
                - max_voxels: Maximum voxel count (default: 100000)
                - time_windows: List of time windows for decay curve
        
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
        validate_forward_inputs(subsurface, ["resistivity", "chargeability", "mesh"])
        
        electrodes = geometry["electrodes"]
        measurements = geometry["measurements"]
        
        # Get voxel mesh definition (same as 3D ERT)
        mesh = subsurface.get("mesh", {})
        if mesh.get("type") != "voxel":
            raise ValueError("3D IP forward model requires voxel mesh")
        
        voxel = mesh.get("voxel", {})
        nx = voxel.get("nx", 20)
        ny = voxel.get("ny", 20)
        nz = voxel.get("nz", 10)
        
        # Enforce compute cap
        max_voxels = config.get("max_voxels", 100000)
        total_voxels = nx * ny * nz
        if total_voxels > max_voxels:
            raise ValueError(
                f"Voxel grid exceeds maximum: {total_voxels} > {max_voxels}. "
                f"Please coarsen the grid or increase max_voxels."
            )
        
        # Get resistivity model (must be provided from ERT inversion)
        resistivity = subsurface.get("resistivity")
        if isinstance(resistivity, dict):
            rho_3d = np.array(resistivity.get("values", []))
        elif isinstance(resistivity, (list, np.ndarray)):
            rho_3d = np.array(resistivity)
        else:
            raise ValueError("Resistivity must be array or dict with 'values'")
        
        # Reshape to 3D
        if rho_3d.ndim == 1:
            if len(rho_3d) == total_voxels:
                rho_3d = rho_3d.reshape((nz, ny, nx))
            else:
                raise ValueError(f"Resistivity array size {len(rho_3d)} does not match grid {total_voxels}")
        elif rho_3d.ndim == 3:
            if rho_3d.shape != (nz, ny, nx):
                raise ValueError(f"Resistivity shape {rho_3d.shape} does not match grid ({nz}, {ny}, {nx})")
        else:
            raise ValueError(f"Resistivity must be 1D or 3D array, got {rho_3d.ndim}D")
        
        # Get chargeability model
        chargeability = subsurface.get("chargeability")
        if isinstance(chargeability, dict):
            m_3d = np.array(chargeability.get("values", []))
        elif isinstance(chargeability, (list, np.ndarray)):
            m_3d = np.array(chargeability)
        else:
            raise ValueError("Chargeability must be array or dict with 'values'")
        
        # Reshape to 3D
        if m_3d.ndim == 1:
            if len(m_3d) == total_voxels:
                m_3d = m_3d.reshape((nz, ny, nx))
            else:
                raise ValueError(f"Chargeability array size {len(m_3d)} does not match grid {total_voxels}")
        elif m_3d.ndim == 3:
            if m_3d.shape != (nz, ny, nx):
                raise ValueError(f"Chargeability shape {m_3d.shape} does not match grid ({nz}, {ny}, {nx})")
        else:
            raise ValueError(f"Chargeability must be 1D or 3D array, got {m_3d.ndim}D")
        
        # Ensure chargeability is in valid range
        m_3d = np.clip(m_3d, 0.0, 1.0)
        
        # Get time parameters
        time_constant = subsurface.get("time_constant", 0.1)  # seconds
        frequency_factor = subsurface.get("frequency_factor", 0.5)
        time_windows = config.get("time_windows", [0.01, 0.02, 0.04, 0.08, 0.16, 0.32])  # seconds
        
        # Get grid coordinates
        x_min, x_max = voxel.get("x_min", 0.0), voxel.get("x_max", 100.0)
        y_min, y_max = voxel.get("y_min", 0.0), voxel.get("y_max", 100.0)
        z_min, z_max = voxel.get("z_min", 0.0), voxel.get("z_max", 50.0)
        
        x_coords = np.linspace(x_min, x_max, nx)
        y_coords = np.linspace(y_min, y_max, ny)
        z_coords = np.linspace(z_min, z_max, nz)
        
        # Compute apparent chargeability for each measurement
        apparent_chargeabilities = []
        decay_curves = []
        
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
            
            # Compute apparent chargeability (simplified for MVP)
            # Full implementation would solve coupled ERT+IP equations on 3D grid
            # For MVP: use weighted average of chargeability in sensitivity volume
            
            # Find nearest grid nodes
            idx_a = self._find_nearest_node_3d(pos_a, x_coords, y_coords, z_coords, nx, ny, nz)
            idx_b = self._find_nearest_node_3d(pos_b, x_coords, y_coords, z_coords, nx, ny, nz)
            idx_m = self._find_nearest_node_3d(pos_m, x_coords, y_coords, z_coords, nx, ny, nz)
            idx_n = self._find_nearest_node_3d(pos_n, x_coords, y_coords, z_coords, nx, ny, nz)
            
            # Simplified: use mean chargeability in region between electrodes
            # Full implementation would compute sensitivity-weighted chargeability
            if idx_a is not None and idx_b is not None:
                # Get chargeability values in region
                ka, ja, ia = np.unravel_index(idx_a, (nz, ny, nx))
                kb, jb, ib = np.unravel_index(idx_b, (nz, ny, nx))
                
                # Extract region (simplified: rectangular region)
                i_min, i_max = min(ia, ib), max(ia, ib)
                j_min, j_max = min(ja, jb), max(ja, jb)
                k_min, k_max = min(ka, kb), max(ka, kb)
                
                # Expand region slightly
                i_min = max(0, i_min - 2)
                i_max = min(nx - 1, i_max + 2)
                j_min = max(0, j_min - 2)
                j_max = min(ny - 1, j_max + 2)
                k_min = max(0, k_min - 2)
                k_max = min(nz - 1, k_max + 2)
                
                # Mean chargeability in region
                m_region = m_3d[k_min:k_max+1, j_min:j_max+1, i_min:i_max+1]
                m_app = float(np.mean(m_region))
            else:
                # Fallback: use mean chargeability
                m_app = float(np.mean(m_3d))
            
            # Decay curve using Cole-Cole model (simplified exponential decay)
            decay = []
            for t in time_windows:
                # Exponential decay: V(t) = V0 * m * exp(-t/tau)
                v_decay = m_app * np.exp(-t / time_constant)
                decay.append(float(v_decay))
            
            apparent_chargeabilities.append(m_app)
            decay_curves.append(decay)
        
        # Build spatial metadata
        bounds = {
            "x_min": x_min, "x_max": x_max,
            "y_min": y_min, "y_max": y_max,
            "z_min": z_min, "z_max": z_max,
        }
        
        spatial_metadata = create_spatial_metadata(
            dimensionality="3d",
            bounds=bounds,
            approximation="voxel_3d_second_stage",
        )
        
        # Build output
        return {
            "predicted": {
                "apparent_chargeability": apparent_chargeabilities,
                "chargeability": apparent_chargeabilities,  # Alias
                "decay_curves": decay_curves,
                "time_windows": time_windows,
            },
            "diagnostics": {
                "method": "3d_voxel_colecole",
                "voxel_count": total_voxels,
                "second_stage": True,  # Indicates this uses ERT resistivity
            },
            "units": {
                "apparent_chargeability": "mV/V",
                "chargeability": "mV/V",
                "decay_curves": "mV/V",
                "time_windows": "s",
            },
            "provenance": {
                "model": self.identity.to_key(),
                "method": "3d_voxel_colecole",
                "assumptions": [
                    "3D voxel chargeability model",
                    "Uses 3D ERT mesh structure",
                    "Second-stage forward model (resistivity known)",
                    "Simplified Cole-Cole decay model",
                ],
                "limitations": [
                    "Simplified sensitivity weighting (full implementation needed)",
                    "No full coupled ERT+IP solver",
                    "Baseline 3D implementation",
                ],
                "spatial": spatial_metadata,
            },
        }
    
    def _find_nearest_node_3d(
        self,
        pos: np.ndarray,
        x_coords: np.ndarray,
        y_coords: np.ndarray,
        z_coords: np.ndarray,
        nx: int,
        ny: int,
        nz: int,
    ) -> Optional[int]:
        """Find nearest grid node to electrode position."""
        if len(pos) < 3:
            return None
        
        # Find closest indices
        i = np.argmin(np.abs(x_coords - pos[0]))
        j = np.argmin(np.abs(y_coords - pos[1]))
        k = np.argmin(np.abs(z_coords - pos[2]))
        
        # Clamp to valid range
        i = max(0, min(i, nx - 1))
        j = max(0, min(j, ny - 1))
        k = max(0, min(k, nz - 1))
        
        # Convert to linear index
        node_idx = k * (nx * ny) + j * nx + i
        return node_idx

