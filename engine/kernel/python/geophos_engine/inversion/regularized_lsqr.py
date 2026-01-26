"""
Regularized Linear Least Squares inversion solver.

For linear inverse problems: d = G m
Solved with Tikhonov regularization: minimize ||G m - d||² + λ ||L m||²

Uses LSQR or Conjugate Gradient (CG) for matrix-free or sparse systems.
This is NOT Gauss-Newton (which is for nonlinear problems).

Used for: Gravity 3D, Magnetics 3D (linear inverse problems)
"""

import numpy as np
from typing import Dict, Any, List, Optional, Callable
from scipy.sparse.linalg import lsqr, cg
from scipy.sparse import csr_matrix, eye
from .base import InversionSolver, InversionInputs, InversionOutputs
from ..types import ModelIdentity
from ..spatial import create_spatial_metadata, infer_bounds_from_subsurface


class RegularizedLSQRSolver(InversionSolver):
    """Regularized linear least squares solver for linear inverse problems.
    
    Solves: minimize ||G m - d||² + λ ||L m||²
    where:
        G: Forward operator (Green's function matrix)
        m: Model parameters (density/susceptibility)
        d: Observed data (anomalies)
        L: Regularization operator (smoothness/roughness)
        λ: Regularization parameter
    
    Uses LSQR or CG for matrix-free or sparse systems.
    """
    
    def __init__(self, method: str = "gravity"):
        """Initialize regularized LSQR solver.
        
        Args:
            method: Geophysical method ("gravity" or "magnetics")
        """
        identity = ModelIdentity(
            method=method,
            model_name="regularized_lsqr_3d",
            model_version="1.0.0",
        )
        super().__init__(identity)
        # Note: self.method is a read-only property from base class
        # It returns self.identity.method, which is already set correctly above
    
    def invert(
        self,
        inputs: InversionInputs,
    ) -> InversionOutputs:
        """Solve regularized linear least squares inversion.
        
        Args:
            inputs: InversionInputs with:
                - observations: {"anomaly": List[float]} - observed anomalies
                - forward_model: Callable - forward model function
                - prior: {
                    "mesh": voxel mesh definition
                    "initial_model": Optional initial model (default: zeros)
                  }
                - config: {
                    "regularization": float or "auto" (default: 0.1)
                    "regularization_type": "smoothness" | "roughness" (default: "smoothness")
                    "solver": "lsqr" | "cg" (default: "lsqr")
                    "max_iterations": int (default: 100)
                    "tolerance": float (default: 1e-6)
                    "max_voxels": int (default: 50000)
                    "use_matrix_free": bool (default: True for large grids)
                  }
        
        Returns:
            InversionOutputs with model estimate and diagnostics
        """
        observations = inputs.observations
        forward_model = inputs.forward_model
        prior = inputs.prior
        config = inputs.config
        
        # Extract observations
        observed_anomalies = np.array(observations.get("anomaly", []))
        n_obs = len(observed_anomalies)
        
        if n_obs == 0:
            raise ValueError("No observations provided")
        
        # Get mesh definition
        mesh = prior.get("mesh", {})
        if mesh.get("type") != "voxel":
            raise ValueError("Regularized LSQR solver requires voxel mesh")
        
        voxel = mesh.get("voxel", {})
        nx = voxel.get("nx", 10)
        ny = voxel.get("ny", 10)
        nz = voxel.get("nz", 10)
        total_voxels = nx * ny * nz
        
        # Enforce compute cap
        max_voxels = config.get("max_voxels", 50000)
        if total_voxels > max_voxels:
            raise ValueError(
                f"Voxel grid exceeds maximum: {total_voxels} > {max_voxels}. "
                f"Please coarsen the grid or increase max_voxels."
            )
        
        # Get initial model
        initial_model = prior.get("initial_model", None)
        if initial_model is None:
            # Default: zeros
            initial_model = np.zeros(total_voxels)
        else:
            initial_model = np.array(initial_model).flatten()
            if len(initial_model) != total_voxels:
                raise ValueError(f"Initial model size {len(initial_model)} does not match grid {total_voxels}")
        
        # Get regularization parameters
        regularization = config.get("regularization", 0.1)
        if regularization == "auto":
            # Auto: use L-curve or similar (simplified for MVP)
            regularization = 0.1
        
        reg_type = config.get("regularization_type", "smoothness")
        solver_type = config.get("solver", "lsqr")
        max_iter = config.get("max_iterations", 100)
        tolerance = config.get("tolerance", 1e-6)
        use_matrix_free = config.get("use_matrix_free", total_voxels > 10000)
        
        # Get station positions (needed for forward operator)
        stations = observations.get("stations", [])
        if not stations:
            raise ValueError("Station positions required for forward operator")
        
        # Build forward operator G (Green's function matrix)
        # For large grids, use matrix-free operator
        if use_matrix_free or total_voxels > 10000:
            # Matrix-free: define operator as function
            def forward_operator(m):
                """Matrix-free forward operator."""
                m_3d = m.reshape((nz, ny, nx))
                subsurface = {
                    "mesh": mesh,
                    "density" if self.method == "gravity" else "susceptibility": m_3d,
                }
                inputs_dict = {
                    "geometry": {"stations": stations},
                    "subsurface": subsurface,
                }
                result = forward_model(inputs_dict, config={"use_matrix_free": True})
                return np.array(result["predicted"]["anomaly"])
            
            # Build regularization operator L (smoothness)
            L = self._build_smoothness_operator(nx, ny, nz, reg_type)
            
            # Solve: minimize ||G m - d||² + λ ||L m||²
            # Equivalent to: minimize ||[G; √λ L] m - [d; 0]||²
            # Use LSQR or CG
            
            if solver_type == "lsqr":
                # LSQR for least squares
                def augmented_operator(m):
                    """Augmented operator [G; √λ L]."""
                    forward = forward_operator(m)
                    reg = np.sqrt(regularization) * (L @ m)
                    return np.concatenate([forward, reg])
                
                augmented_data = np.concatenate([observed_anomalies, np.zeros(L.shape[0])])
                
                # Solve with LSQR
                result = lsqr(
                    augmented_operator,
                    augmented_data,
                    x0=initial_model,
                    atol=tolerance,
                    btol=tolerance,
                    iter_lim=max_iter,
                )
                model_estimate = result[0]
                iterations = result[2]
                residual_norm = result[3]
            else:
                # CG for normal equations
                # (G^T G + λ L^T L) m = G^T d
                def normal_operator(m):
                    """Normal operator (G^T G + λ L^T L) m."""
                    forward = forward_operator(m)
                    Gt_forward = self._apply_adjoint(forward, stations, mesh, forward_model, config)
                    reg = regularization * (L.T @ (L @ m))
                    return Gt_forward + reg
                
                Gt_d = self._apply_adjoint(observed_anomalies, stations, mesh, forward_model, config)
                
                # Solve with CG
                model_estimate, info = cg(
                    normal_operator,
                    Gt_d,
                    x0=initial_model,
                    tol=tolerance,
                    maxiter=max_iter,
                )
                iterations = info if isinstance(info, int) else max_iter
                residual_norm = np.linalg.norm(forward_operator(model_estimate) - observed_anomalies)
        else:
            # Build explicit matrix G (for small grids)
            G = self._build_greens_matrix(stations, mesh, forward_model, config)
            
            # Build regularization operator L
            L = self._build_smoothness_operator(nx, ny, nz, reg_type)
            
            # Build augmented system
            sqrt_lambda = np.sqrt(regularization)
            A = np.vstack([G, sqrt_lambda * L])
            b = np.concatenate([observed_anomalies, np.zeros(L.shape[0])])
            
            # Solve with LSQR
            result = lsqr(A, b, x0=initial_model, atol=tolerance, btol=tolerance, iter_lim=max_iter)
            model_estimate = result[0]
            iterations = result[2]
            residual_norm = result[3]
        
        # Reshape to 3D
        model_3d = model_estimate.reshape((nz, ny, nx))
        
        # Compute predicted response
        subsurface = {
            "mesh": mesh,
            "density" if self.method == "gravity" else "susceptibility": model_3d,
        }
        forward_inputs = {
            "geometry": {"stations": stations},
            "subsurface": subsurface,
        }
        forward_result = forward_model(forward_inputs, config={"use_matrix_free": use_matrix_free})
        predicted_anomalies = forward_result["predicted"]["anomaly"]
        
        # Compute misfit
        residuals = np.array(predicted_anomalies) - observed_anomalies
        misfit = np.linalg.norm(residuals) / np.linalg.norm(observed_anomalies)
        
        # Build spatial metadata
        bounds = {
            "x_min": voxel.get("x_min", 0.0),
            "x_max": voxel.get("x_max", 100.0),
            "y_min": voxel.get("y_min", 0.0),
            "y_max": voxel.get("y_max", 100.0),
            "z_min": voxel.get("z_min", 0.0),
            "z_max": voxel.get("z_max", 50.0),
        }
        
        spatial_metadata = create_spatial_metadata(
            dimensionality="3d",
            bounds=bounds,
            approximation="voxel_prism_3d",
        )
        
        # Build output
        return InversionOutputs(
            model_estimate={
                "density" if self.method == "gravity" else "susceptibility": model_3d.tolist(),
                "mesh": mesh,
                "dimensionality": "3d",
                "spatial": spatial_metadata,
            },
            predicted={
                "anomaly": predicted_anomalies,
            },
            misfit_history=[misfit],  # Single value for linear problem
            regularization_history=[regularization],
            convergence={
                "iterations": iterations,
                "converged": residual_norm < tolerance * np.linalg.norm(observed_anomalies),
                "residual_norm": float(residual_norm),
            },
            diagnostics={
                "solver": solver_type,
                "regularization": regularization,
                "regularization_type": reg_type,
                "voxel_count": total_voxels,
                "matrix_free": use_matrix_free,
            },
            assumptions=[
                "Linear inverse problem: d = G m",
                "Tikhonov regularization",
                "3D voxel model",
            ],
            engine_provenance={
                "solver": self.identity.to_key(),
                "method": "regularized_lsqr_3d",
                "spatial": spatial_metadata,
            },
        )
    
    def _build_smoothness_operator(self, nx: int, ny: int, nz: int, reg_type: str) -> np.ndarray:
        """Build smoothness/roughness regularization operator L.
        
        For smoothness: L is a finite difference operator (gradient)
        For roughness: L is a second-order difference operator (Laplacian)
        """
        total_voxels = nx * ny * nz
        
        if reg_type == "smoothness":
            # First-order differences (gradient)
            # Simplified: use 1D differences for MVP
            # Full implementation: 3D gradient operator
            L = np.zeros((total_voxels, total_voxels))
            idx = 0
            for iz in range(nz):
                for iy in range(ny):
                    for ix in range(nx):
                        # X-direction difference
                        if ix < nx - 1:
                            L[idx, idx] = -1.0
                            L[idx, idx + 1] = 1.0
                            idx += 1
                        # Y-direction difference
                        if iy < ny - 1:
                            L[idx, idx] = -1.0
                            L[idx, idx + nx] = 1.0
                            idx += 1
                        # Z-direction difference
                        if iz < nz - 1:
                            L[idx, idx] = -1.0
                            L[idx, idx + nx * ny] = 1.0
                            idx += 1
            
            # Trim unused rows
            L = L[:idx, :]
        else:
            # Roughness: second-order differences (Laplacian)
            # Simplified for MVP
            L = np.eye(total_voxels)
        
        return L
    
    def _build_greens_matrix(
        self,
        stations: List,
        mesh: Dict[str, Any],
        forward_model: Callable,
        config: Dict[str, Any],
    ) -> np.ndarray:
        """Build explicit Green's function matrix G (for small grids)."""
        voxel = mesh.get("voxel", {})
        nx = voxel.get("nx", 10)
        ny = voxel.get("ny", 10)
        nz = voxel.get("nz", 10)
        total_voxels = nx * ny * nz
        
        n_obs = len(stations)
        G = np.zeros((n_obs, total_voxels))
        
        # Build one column at a time (unit impulse response)
        for j in range(total_voxels):
            # Create unit model
            unit_model = np.zeros(total_voxels)
            unit_model[j] = 1.0
            unit_model_3d = unit_model.reshape((nz, ny, nx))
            
            # Forward model
            subsurface = {
                "mesh": mesh,
                "density" if self.method == "gravity" else "susceptibility": unit_model_3d,
            }
            forward_inputs = {
                "geometry": {"stations": stations},
                "subsurface": subsurface,
            }
            result = forward_model(forward_inputs, config=config)
            G[:, j] = result["predicted"]["anomaly"]
        
        return G
    
    def _apply_adjoint(
        self,
        data: np.ndarray,
        stations: List,
        mesh: Dict[str, Any],
        forward_model: Callable,
        config: Dict[str, Any],
    ) -> np.ndarray:
        """Apply adjoint operator G^T (for matrix-free CG)."""
        # For MVP: use explicit matrix construction
        # Full implementation: use adjoint-state method
        G = self._build_greens_matrix(stations, mesh, forward_model, config)
        return G.T @ data

