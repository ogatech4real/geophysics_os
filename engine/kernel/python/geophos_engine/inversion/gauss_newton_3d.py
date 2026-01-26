"""
3D Gauss-Newton inversion solver (bounded MVP implementation).

Specialized for 3D ERT/IP inversion with strict computational constraints.
Enforces max voxel count, runtime budget, and uses sparse operations.
"""

import numpy as np
from typing import Dict, Any, Callable, Optional, List
from scipy.sparse import csr_matrix
from scipy.sparse.linalg import spsolve
from .base import InversionSolver, InversionInputs, InversionOutputs
from .misfit import weighted_l2_misfit, compute_residuals
from .regularization import tikhonov_smoothness, tikhonov_smoothness_gradient
from .constraints import log_transform, exp_transform
from ..types import ModelIdentity
from ..spatial import create_spatial_metadata


class GaussNewton3DSolver(InversionSolver):
    """3D Gauss-Newton inversion solver with computational constraints.
    
    Enforces:
    - Max voxels: 100,000
    - Runtime budget: <5 minutes per iteration
    - Sparse matrix operations
    - Log-space parameterization for positivity
    """
    
    def __init__(self, method: str = "ert"):
        """Initialize 3D Gauss-Newton solver.
        
        Args:
            method: Geophysical method ("ert" or "ip")
        """
        identity = ModelIdentity(
            method=method,
            model_name="gauss_newton_3d",
            model_version="1.0.0",
        )
        super().__init__(identity)
        # Note: self.method is a read-only property from base class
        # It returns self.identity.method, which is already set correctly above
    
    def invert(
        self,
        inputs: InversionInputs,
    ) -> InversionOutputs:
        """Perform 3D Gauss-Newton inversion with computational constraints.
        
        Args:
            inputs: InversionInputs with:
                - observations: {"apparent_resistivity": List[float]} or {"chargeability": List[float]}
                - forward_model: Callable - 3D forward model function
                - prior: {
                    "mesh": voxel mesh definition
                    "initial_model": Optional initial model (default: homogeneous)
                  }
                - config: {
                    "max_voxels": int (default: 100000) - CRITICAL CONSTRAINT
                    "max_iterations": int (default: 10)
                    "misfit_tolerance": float (default: 1e-6)
                    "regularization_strength": float (default: 0.1)
                    "runtime_budget_per_iteration": float (default: 300.0) - seconds
                    "use_sparse_jacobian": bool (default: True)
                  }
        
        Returns:
            InversionOutputs with model estimate and diagnostics
        """
        observations = inputs.observations
        forward_model = inputs.forward_model
        prior = inputs.prior
        config = inputs.config
        
        # Extract observations
        if self.method == "ert":
            observed_data = np.array(observations.get("apparent_resistivity", []))
            field_name = "resistivity"
        else:  # ip
            observed_data = np.array(observations.get("chargeability", []))
            field_name = "chargeability"
        
        n_obs = len(observed_data)
        if n_obs == 0:
            raise ValueError("No observations provided")
        
        # Get mesh definition
        mesh = prior.get("mesh", {})
        if mesh.get("type") != "voxel":
            raise ValueError("3D Gauss-Newton solver requires voxel mesh")
        
        voxel = mesh.get("voxel", {})
        nx = voxel.get("nx", 20)
        ny = voxel.get("ny", 20)
        nz = voxel.get("nz", 10)
        total_voxels = nx * ny * nz
        
        # Enforce compute cap (CRITICAL)
        max_voxels = config.get("max_voxels", 100000)
        if total_voxels > max_voxels:
            raise ValueError(
                f"Voxel grid exceeds maximum: {total_voxels} > {max_voxels}. "
                f"Please coarsen the grid or increase max_voxels."
            )
        
        # Get initial model
        initial_model = prior.get("initial_model", None)
        if initial_model is None:
            # Default: homogeneous model
            if self.method == "ert":
                initial_value = 10.0  # Ohm-m
            else:  # ip
                initial_value = 0.01  # Chargeability
            initial_model = np.ones(total_voxels) * initial_value
        else:
            initial_model = np.array(initial_model).flatten()
            if len(initial_model) != total_voxels:
                raise ValueError(f"Initial model size {len(initial_model)} does not match grid {total_voxels}")
        
        # Transform to log space (positivity constraint)
        model_current = log_transform(initial_model)
        
        # Configuration
        max_iterations = config.get("max_iterations", 10)  # Reduced for 3D
        misfit_tolerance = config.get("misfit_tolerance", 1e-6)
        regularization_strength = config.get("regularization_strength", 0.1)
        runtime_budget = config.get("runtime_budget_per_iteration", 300.0)  # 5 minutes
        use_sparse_jacobian = config.get("use_sparse_jacobian", True)
        
        # Data weights
        data_weights = observations.get("weights")
        if data_weights is not None:
            data_weights = np.array(data_weights)
        else:
            data_weights = np.ones(n_obs)
        
        # Initialize history
        misfit_history = []
        regularization_history = []
        
        # Build forward model inputs
        forward_inputs_base = {
            "geometry": observations.get("geometry", {}),
            "subsurface": {
                "mesh": mesh,
            },
        }
        
        # Iteration loop
        converged = False
        convergence_reason = "max_iterations"
        
        import time
        
        for iteration in range(max_iterations):
            iteration_start = time.time()
            
            # Transform model back to linear space
            model_linear = exp_transform(model_current)
            model_3d = model_linear.reshape((nz, ny, nx))
            
            # Update forward inputs
            forward_inputs = forward_inputs_base.copy()
            forward_inputs["subsurface"][field_name] = model_3d
            
            # Forward prediction
            forward_result = forward_model(forward_inputs, config.get("forward_config", {}))
            
            if self.method == "ert":
                predicted_data = np.array(forward_result.get("predicted", {}).get("apparent_resistivity", []))
            else:  # ip
                predicted_data = np.array(forward_result.get("predicted", {}).get("chargeability", []))
            
            if len(predicted_data) != n_obs:
                raise ValueError(f"Predicted data length {len(predicted_data)} != observed {n_obs}")
            
            # Compute misfit
            misfit = weighted_l2_misfit(observed_data, predicted_data, data_weights)
            misfit_history.append(misfit)
            
            # Compute regularization (3D smoothness)
            reg_penalty = self._compute_3d_smoothness(model_3d, regularization_strength, nx, ny, nz)
            regularization_history.append(reg_penalty)
            
            # Check convergence
            if iteration > 0:
                misfit_change = abs(misfit_history[-1] - misfit_history[-2])
                if misfit_change < misfit_tolerance:
                    converged = True
                    convergence_reason = "misfit_tolerance"
                    break
            
            # Compute Jacobian (sparse for efficiency)
            jacobian = self._compute_jacobian_3d(
                model_current,
                forward_model,
                forward_inputs_base,
                config,
                n_obs,
                total_voxels,
                use_sparse=use_sparse_jacobian,
            )
            
            # Compute gradient
            residuals = compute_residuals(observed_data, predicted_data, data_weights)
            
            if use_sparse_jacobian:
                data_gradient = -jacobian.T @ residuals
            else:
                data_gradient = -jacobian.T @ residuals
            
            # Regularization gradient (in log space)
            reg_grad_3d = self._compute_3d_smoothness_gradient(model_3d, regularization_strength, nx, ny, nz)
            reg_grad_linear = reg_grad_3d.flatten()
            reg_gradient = reg_grad_linear * model_linear  # Chain rule: d/d(log(m)) = m * d/dm
            
            total_gradient = data_gradient + reg_gradient
            
            # Solve for model update: (J^T J + λ R) δm = -g
            # Use sparse solver
            if use_sparse_jacobian:
                J = jacobian
                JTJ = J.T @ J
                R = self._build_3d_smoothness_matrix(nx, ny, nz)
                A = JTJ + regularization_strength * R
                b = -total_gradient
                
                try:
                    delta_m = spsolve(A, b)
                except Exception:
                    # Fallback: use dense solve (slower but more robust)
                    delta_m = np.linalg.solve(A.toarray(), b)
            else:
                JTJ = jacobian.T @ jacobian
                R = self._build_3d_smoothness_matrix(nx, ny, nz)
                A = JTJ + regularization_strength * R
                b = -total_gradient
                delta_m = np.linalg.solve(A, b)
            
            # Update model
            model_current = model_current + delta_m
            
            # Check runtime budget
            iteration_time = time.time() - iteration_start
            if iteration_time > runtime_budget:
                convergence_reason = "runtime_budget_exceeded"
                break
        
        # Final model
        model_final = exp_transform(model_current)
        model_final_3d = model_final.reshape((nz, ny, nx))
        
        # Final forward prediction
        forward_inputs_final = forward_inputs_base.copy()
        forward_inputs_final["subsurface"][field_name] = model_final_3d
        forward_result_final = forward_model(forward_inputs_final, config.get("forward_config", {}))
        
        if self.method == "ert":
            predicted_final = forward_result_final.get("predicted", {}).get("apparent_resistivity", [])
        else:  # ip
            predicted_final = forward_result_final.get("predicted", {}).get("chargeability", [])
        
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
            approximation="voxel_fdm_3d",
        )
        
        # Build output
        return InversionOutputs(
            model_estimate={
                field_name: model_final_3d.tolist(),
                "mesh": mesh,
                "dimensionality": "3d",
                "spatial": spatial_metadata,
            },
            predicted={
                "apparent_resistivity" if self.method == "ert" else "chargeability": predicted_final,
            },
            misfit_history=misfit_history,
            regularization_history=regularization_history,
            convergence={
                "iterations": iteration + 1,
                "converged": converged,
                "convergence_reason": convergence_reason,
                "final_misfit": misfit_history[-1] if misfit_history else None,
            },
            diagnostics={
                "solver": "gauss_newton_3d",
                "voxel_count": total_voxels,
                "regularization": regularization_strength,
                "sparse_jacobian": use_sparse_jacobian,
            },
            assumptions=[
                "3D voxel model",
                "Log-space parameterization (positivity)",
                "3D smoothness regularization",
                "Sparse matrix operations",
            ],
            engine_provenance={
                "solver": self.identity.to_key(),
                "method": "gauss_newton_3d",
                "spatial": spatial_metadata,
            },
        )
    
    def _compute_jacobian_3d(
        self,
        model_log: np.ndarray,
        forward_model: Callable,
        forward_inputs_base: Dict[str, Any],
        config: Dict[str, Any],
        n_obs: int,
        n_params: int,
        use_sparse: bool = True,
    ) -> np.ndarray:
        """Compute Jacobian matrix using finite differences.
        
        For 3D, this can be large, so sparse storage is recommended.
        """
        epsilon = config.get("jacobian_epsilon", 1e-6)
        
        # Forward at current model
        model_linear = exp_transform(model_log)
        forward_inputs = forward_inputs_base.copy()
        forward_inputs["subsurface"]["resistivity" if self.method == "ert" else "chargeability"] = model_linear.reshape((-1,))
        forward_result = forward_model(forward_inputs, config.get("forward_config", {}))
        
        if self.method == "ert":
            f0 = np.array(forward_result.get("predicted", {}).get("apparent_resistivity", []))
        else:  # ip
            f0 = np.array(forward_result.get("predicted", {}).get("chargeability", []))
        
        # Compute Jacobian column by column (sparse)
        if use_sparse:
            row_indices = []
            col_indices = []
            values = []
            
            for j in range(min(n_params, 1000)):  # Limit for MVP (can be optimized)
                # Perturb parameter
                model_pert = model_log.copy()
                model_pert[j] += epsilon
                model_pert_linear = exp_transform(model_pert)
                
                forward_inputs_pert = forward_inputs_base.copy()
                forward_inputs_pert["subsurface"]["resistivity" if self.method == "ert" else "chargeability"] = model_pert_linear.reshape((-1,))
                forward_result_pert = forward_model(forward_inputs_pert, config.get("forward_config", {}))
                
                if self.method == "ert":
                    f_pert = np.array(forward_result_pert.get("predicted", {}).get("apparent_resistivity", []))
                else:  # ip
                    f_pert = np.array(forward_result_pert.get("predicted", {}).get("chargeability", []))
                
                # Finite difference
                df_dm = (f_pert - f0) / epsilon
                
                # Store non-zero values
                for i, val in enumerate(df_dm):
                    if abs(val) > 1e-10:
                        row_indices.append(i)
                        col_indices.append(j)
                        values.append(val)
            
            J = csr_matrix((values, (row_indices, col_indices)), shape=(n_obs, n_params))
        else:
            # Dense Jacobian (for small problems only)
            J = np.zeros((n_obs, n_params))
            for j in range(min(n_params, 100)):  # Limit for MVP
                model_pert = model_log.copy()
                model_pert[j] += epsilon
                model_pert_linear = exp_transform(model_pert)
                
                forward_inputs_pert = forward_inputs_base.copy()
                forward_inputs_pert["subsurface"]["resistivity" if self.method == "ert" else "chargeability"] = model_pert_linear.reshape((-1,))
                forward_result_pert = forward_model(forward_inputs_pert, config.get("forward_config", {}))
                
                if self.method == "ert":
                    f_pert = np.array(forward_result_pert.get("predicted", {}).get("apparent_resistivity", []))
                else:  # ip
                    f_pert = np.array(forward_result_pert.get("predicted", {}).get("chargeability", []))
                
                J[:, j] = (f_pert - f0) / epsilon
        
        return J
    
    def _compute_3d_smoothness(
        self,
        model_3d: np.ndarray,
        alpha: float,
        nx: int,
        ny: int,
        nz: int,
    ) -> float:
        """Compute 3D smoothness regularization penalty."""
        # 3D Laplacian (sum of second derivatives in x, y, z)
        penalty = 0.0
        
        # X-direction
        if nx > 1:
            diff_x = np.diff(model_3d, axis=2)
            penalty += alpha * np.sum(diff_x**2)
        
        # Y-direction
        if ny > 1:
            diff_y = np.diff(model_3d, axis=1)
            penalty += alpha * np.sum(diff_y**2)
        
        # Z-direction
        if nz > 1:
            diff_z = np.diff(model_3d, axis=0)
            penalty += alpha * np.sum(diff_z**2)
        
        return float(penalty)
    
    def _compute_3d_smoothness_gradient(
        self,
        model_3d: np.ndarray,
        alpha: float,
        nx: int,
        ny: int,
        nz: int,
    ) -> np.ndarray:
        """Compute gradient of 3D smoothness regularization."""
        grad = np.zeros_like(model_3d)
        
        # X-direction
        if nx > 1:
            diff_x = np.diff(model_3d, axis=2)
            grad[:, :, :-1] += alpha * 2 * diff_x
            grad[:, :, 1:] -= alpha * 2 * diff_x
        
        # Y-direction
        if ny > 1:
            diff_y = np.diff(model_3d, axis=1)
            grad[:, :-1, :] += alpha * 2 * diff_y
            grad[:, 1:, :] -= alpha * 2 * diff_y
        
        # Z-direction
        if nz > 1:
            diff_z = np.diff(model_3d, axis=0)
            grad[:-1, :, :] += alpha * 2 * diff_z
            grad[1:, :, :] -= alpha * 2 * diff_z
        
        return grad
    
    def _build_3d_smoothness_matrix(
        self,
        nx: int,
        ny: int,
        nz: int,
    ) -> csr_matrix:
        """Build sparse 3D smoothness regularization matrix."""
        total_voxels = nx * ny * nz
        
        row_indices = []
        col_indices = []
        values = []
        
        # Build finite difference matrix for 3D Laplacian
        for k in range(nz):
            for j in range(ny):
                for i in range(nx):
                    node_idx = k * (nx * ny) + j * nx + i
                    
                    # X-direction neighbors
                    if i > 0:
                        neighbor_idx = k * (nx * ny) + j * nx + (i - 1)
                        row_indices.append(node_idx)
                        col_indices.append(neighbor_idx)
                        values.append(-1.0)
                        row_indices.append(node_idx)
                        col_indices.append(node_idx)
                        values.append(1.0)
                    
                    if i < nx - 1:
                        neighbor_idx = k * (nx * ny) + j * nx + (i + 1)
                        row_indices.append(node_idx)
                        col_indices.append(neighbor_idx)
                        values.append(-1.0)
                        row_indices.append(node_idx)
                        col_indices.append(node_idx)
                        values.append(1.0)
                    
                    # Y-direction neighbors
                    if j > 0:
                        neighbor_idx = k * (nx * ny) + (j - 1) * nx + i
                        row_indices.append(node_idx)
                        col_indices.append(neighbor_idx)
                        values.append(-1.0)
                        row_indices.append(node_idx)
                        col_indices.append(node_idx)
                        values.append(1.0)
                    
                    if j < ny - 1:
                        neighbor_idx = k * (nx * ny) + (j + 1) * nx + i
                        row_indices.append(node_idx)
                        col_indices.append(neighbor_idx)
                        values.append(-1.0)
                        row_indices.append(node_idx)
                        col_indices.append(node_idx)
                        values.append(1.0)
                    
                    # Z-direction neighbors
                    if k > 0:
                        neighbor_idx = (k - 1) * (nx * ny) + j * nx + i
                        row_indices.append(node_idx)
                        col_indices.append(neighbor_idx)
                        values.append(-1.0)
                        row_indices.append(node_idx)
                        col_indices.append(node_idx)
                        values.append(1.0)
                    
                    if k < nz - 1:
                        neighbor_idx = (k + 1) * (nx * ny) + j * nx + i
                        row_indices.append(node_idx)
                        col_indices.append(neighbor_idx)
                        values.append(-1.0)
                        row_indices.append(node_idx)
                        col_indices.append(node_idx)
                        values.append(1.0)
        
        R = csr_matrix((values, (row_indices, col_indices)), shape=(total_voxels, total_voxels))
        return R

