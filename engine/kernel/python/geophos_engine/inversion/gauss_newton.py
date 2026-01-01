"""
Gauss-Newton inversion solver (reference-grade implementation).

Implements deterministic Gauss-Newton inversion with Tikhonov regularization.
"""

import numpy as np
from typing import Dict, Any, Callable, Optional, List
from .base import InversionSolver
from .misfit import weighted_l2_misfit, compute_residuals
from .regularization import tikhonov_smoothness, tikhonov_smoothness_gradient
from .constraints import log_transform, exp_transform, apply_bounds
from ..types import ModelIdentity
from ..spatial import create_spatial_metadata, infer_bounds_from_subsurface


class GaussNewtonSolver(InversionSolver):
    """Gauss-Newton inversion solver with Tikhonov regularization."""
    
    def __init__(self, method: str = "ert"):
        identity = ModelIdentity(
            method=method,
            model_name="gauss_newton",
            model_version="1.0.0",
        )
        super().__init__(identity)
    
    def invert(
        self,
        observations: Dict[str, Any],
        forward_model: Callable,
        prior: Dict[str, Any],
        config: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Perform Gauss-Newton inversion.
        
        Args:
            observations: Observed data dictionary
            forward_model: Forward model function
            prior: Prior model / initial guess
            config: Inversion configuration
            
        Returns:
            Inversion results dictionary
        """
        # Extract configuration
        max_iterations = config.get("max_iterations", 20)
        misfit_tolerance = config.get("misfit_tolerance", 1e-6)
        gradient_tolerance = config.get("gradient_tolerance", 1e-6)
        regularization_strength = config.get("regularization_strength", 0.1)
        use_log_space = config.get("use_log_space", True)
        damping = config.get("damping", 0.1)
        use_levenberg_marquardt = config.get("use_levenberg_marquardt", True)
        
        # Extract observations
        observed_data = np.array(observations.get("data", []))
        data_weights = observations.get("weights")
        if data_weights is not None:
            data_weights = np.array(data_weights)
        else:
            data_weights = np.ones_like(observed_data)
        
        # Extract prior model
        model_prior = np.array(prior.get("model", []))
        if model_prior.size == 0:
            raise ValueError("Prior model is required")
        
        # Transform to log space if requested
        if use_log_space:
            model_current = log_transform(model_prior)
        else:
            model_current = model_prior.copy()
        
        # Initialize history
        misfit_history = []
        regularization_history = []
        
        # Build forward model inputs
        forward_inputs = prior.get("forward_inputs", {})
        
        # Iteration loop
        converged = False
        convergence_reason = "max_iterations"
        
        for iteration in range(max_iterations):
            # Transform model back to linear space for forward modeling
            if use_log_space:
                model_linear = exp_transform(model_current)
            else:
                model_linear = model_current.copy()
            
            # Update forward model inputs with current model
            forward_inputs_updated = forward_inputs.copy()
            forward_inputs_updated["subsurface"] = forward_inputs_updated.get("subsurface", {}).copy()
            forward_inputs_updated["subsurface"]["resistivity"] = model_linear.tolist()
            
            # Forward prediction
            forward_result = forward_model(forward_inputs_updated, config.get("forward_config", {}))
            predicted_data = np.array(forward_result.get("predicted", {}).get("apparent_resistivity", []))
            
            if len(predicted_data) != len(observed_data):
                raise ValueError(f"Predicted data length {len(predicted_data)} != observed {len(observed_data)}")
            
            # Compute misfit
            misfit = weighted_l2_misfit(observed_data, predicted_data, data_weights)
            misfit_history.append(misfit)
            
            # Compute regularization
            reg_penalty = tikhonov_smoothness(model_linear, alpha=regularization_strength)
            regularization_history.append(reg_penalty)
            
            # Total objective
            objective = misfit + reg_penalty
            
            # Check convergence
            if iteration > 0:
                misfit_change = abs(misfit_history[-1] - misfit_history[-2])
                if misfit_change < misfit_tolerance:
                    converged = True
                    convergence_reason = "misfit_tolerance"
                    break
            
            # Compute Jacobian (finite difference approximation)
            jacobian = self._compute_jacobian(
                model_current,
                forward_model,
                forward_inputs,
                config,
                use_log_space,
                epsilon=config.get("jacobian_epsilon", 1e-6),
            )
            
            # Compute gradient
            residuals = compute_residuals(observed_data, predicted_data, data_weights)
            data_gradient = -jacobian.T @ residuals
            
            # Regularization gradient
            if use_log_space:
                # Gradient in log space (chain rule)
                reg_grad_linear = tikhonov_smoothness_gradient(model_linear, alpha=regularization_strength)
                reg_gradient = reg_grad_linear * model_linear  # d/d(log(m)) = m * d/dm
            else:
                reg_gradient = tikhonov_smoothness_gradient(model_linear, alpha=regularization_strength)
            
            total_gradient = data_gradient + reg_gradient
            
            # Check gradient convergence
            gradient_norm = np.linalg.norm(total_gradient)
            if gradient_norm < gradient_tolerance:
                converged = True
                convergence_reason = "gradient_tolerance"
                break
            
            # Build system matrix
            if use_levenberg_marquardt:
                # Levenberg-Marquardt: (J^T W J + lambda I + R)
                system_matrix = jacobian.T @ (data_weights[:, np.newaxis] * jacobian) + \
                               damping * np.eye(len(model_current))
            else:
                # Gauss-Newton: (J^T W J + R)
                system_matrix = jacobian.T @ (data_weights[:, np.newaxis] * jacobian)
            
            # Add regularization matrix
            reg_matrix = self._build_regularization_matrix(len(model_current), regularization_strength)
            system_matrix += reg_matrix
            
            # Solve for model update
            try:
                model_update = np.linalg.solve(system_matrix, -total_gradient)
            except np.linalg.LinAlgError:
                # Fallback to least squares
                model_update = np.linalg.lstsq(system_matrix, -total_gradient, rcond=None)[0]
            
            # Update model
            model_current = model_current + model_update
            
            # Apply bounds if specified
            if "lower_bound" in config or "upper_bound" in config:
                lower = config.get("lower_bound")
                upper = config.get("upper_bound")
                if use_log_space:
                    # Transform bounds to log space
                    if lower is not None:
                        lower = log_transform(np.array(lower))
                    if upper is not None:
                        upper = log_transform(np.array(upper))
                model_current = apply_bounds(model_current, lower, upper)
        
        # Final model
        if use_log_space:
            model_final = exp_transform(model_current)
        else:
            model_final = model_current.copy()
        
        # Final forward prediction
        forward_inputs_final = forward_inputs.copy()
        forward_inputs_final["subsurface"] = forward_inputs_final.get("subsurface", {}).copy()
        forward_inputs_final["subsurface"]["resistivity"] = model_final.tolist()
        forward_result_final = forward_model(forward_inputs_final, config.get("forward_config", {}))
        predicted_final = forward_result_final.get("predicted", {})
        
        # Extract spatial metadata from forward model output (if available)
        spatial_metadata = None
        dimensionality = "2d"  # Default
        mesh_definition = None
        
        # Try to get spatial metadata from forward model output
        if "provenance" in predicted_final and "spatial" in predicted_final["provenance"]:
            spatial_metadata = predicted_final["provenance"]["spatial"]
            dimensionality = spatial_metadata.get("dimensionality", "2d")
        
        # Build mesh definition from model shape
        if hasattr(model_final, "shape"):
            if len(model_final.shape) == 2:
                # 2D model
                mesh_definition = {
                    "type": "grid",
                    "dimensionality": "2d",
                    "shape": list(model_final.shape),
                }
            elif len(model_final.shape) == 3:
                # 3D model
                mesh_definition = {
                    "type": "voxel",
                    "dimensionality": "3d",
                    "shape": list(model_final.shape),
                }
        
        # Create spatial metadata if not present
        if spatial_metadata is None:
            # Try to infer from subsurface
            subsurface = forward_inputs.get("subsurface", {})
            bounds = infer_bounds_from_subsurface(subsurface, dimensionality)
            spatial_metadata = create_spatial_metadata(
                dimensionality=dimensionality,
                bounds=bounds,
            )
        
        # Build output
        return {
            "model_estimate": {
                "resistivity": model_final.tolist(),
                "shape": list(model_final.shape) if hasattr(model_final, "shape") else [len(model_final)],
                "mesh": mesh_definition,  # NEW: Mesh definition
                "dimensionality": dimensionality,  # NEW: Explicit dimensionality
            },
            "predicted": predicted_final,
            "misfit_history": misfit_history,
            "regularization_history": regularization_history,
            "convergence": {
                "converged": converged,
                "reason": convergence_reason,
                "iterations": iteration + 1,
                "final_misfit": misfit_history[-1] if misfit_history else None,
                "final_gradient_norm": float(gradient_norm) if "gradient_norm" in locals() else None,
            },
            "diagnostics": {
                "jacobian_condition": float(np.linalg.cond(jacobian)) if "jacobian" in locals() else None,
                "damping": damping,
                "regularization_strength": regularization_strength,
            },
            "assumptions": [
                "Weighted L2 misfit",
                "Tikhonov smoothness regularization",
                "Finite-difference Jacobian approximation",
                "Log-space parameterization" if use_log_space else "Linear parameterization",
            ],
            "engine_provenance": {
                "solver": self.identity.to_key(),
                "method": self.method,
                "solver_name": self.solver_name,
                "solver_version": self.solver_version,
                "spatial": spatial_metadata,  # NEW: Spatial metadata
            },
        }
    
    def _compute_jacobian(
        self,
        model: np.ndarray,
        forward_model: Callable,
        forward_inputs: Dict[str, Any],
        config: Dict[str, Any],
        use_log_space: bool,
        epsilon: float = 1e-6,
    ) -> np.ndarray:
        """Compute Jacobian matrix using finite differences.
        
        Args:
            model: Current model (in log space if use_log_space=True)
            forward_model: Forward model function
            forward_inputs: Forward model inputs template
            config: Configuration
            use_log_space: Whether model is in log space
            epsilon: Perturbation size
            
        Returns:
            Jacobian matrix (n_data x n_params)
        """
        # Get forward prediction at current model
        if use_log_space:
            model_linear = exp_transform(model)
        else:
            model_linear = model.copy()
        
        forward_inputs_base = forward_inputs.copy()
        forward_inputs_base["subsurface"] = forward_inputs_base.get("subsurface", {}).copy()
        forward_inputs_base["subsurface"]["resistivity"] = model_linear.tolist()
        forward_result_base = forward_model(forward_inputs_base, config.get("forward_config", {}))
        predicted_base = np.array(forward_result_base.get("predicted", {}).get("apparent_resistivity", []))
        
        n_data = len(predicted_base)
        n_params = len(model)
        
        jacobian = np.zeros((n_data, n_params))
        
        # Compute Jacobian column by column
        for i in range(n_params):
            # Perturb parameter
            model_pert = model.copy()
            model_pert[i] += epsilon
            
            if use_log_space:
                model_pert_linear = exp_transform(model_pert)
            else:
                model_pert_linear = model_pert.copy()
            
            # Forward prediction
            forward_inputs_pert = forward_inputs.copy()
            forward_inputs_pert["subsurface"] = forward_inputs_pert.get("subsurface", {}).copy()
            forward_inputs_pert["subsurface"]["resistivity"] = model_pert_linear.tolist()
            forward_result_pert = forward_model(forward_inputs_pert, config.get("forward_config", {}))
            predicted_pert = np.array(forward_result_pert.get("predicted", {}).get("apparent_resistivity", []))
            
            # Finite difference
            jacobian[:, i] = (predicted_pert - predicted_base) / epsilon
        
        return jacobian
    
    def _build_regularization_matrix(
        self,
        n_params: int,
        alpha: float,
    ) -> np.ndarray:
        """Build regularization matrix.
        
        Args:
            n_params: Number of parameters
            alpha: Regularization strength
            
        Returns:
            Regularization matrix
        """
        # Simplified: identity matrix scaled by alpha
        # Full implementation would use proper Tikhonov matrix
        return alpha * np.eye(n_params)

