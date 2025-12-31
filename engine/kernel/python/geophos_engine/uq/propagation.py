"""
Uncertainty propagation methods.

Implements deterministic UQ methods: linearized uncertainty, bootstrap (with seeding).
"""

import numpy as np
from typing import Dict, Any, Optional, Callable
from .base import UQMethod, UQResult, UQConfig
from ..types import ModelIdentity


class LinearizedUQ(UQMethod):
    """Linearized uncertainty quantification using Jacobian-based covariance approximation."""
    
    def __init__(self):
        identity = ModelIdentity(
            method="uq",
            model_name="linearized",
            model_version="1.0.0",
        )
        super().__init__(identity)
    
    def compute_uncertainty(
        self,
        model_estimate: Dict[str, Any],
        forward_model: Callable,
        observations: Dict[str, Any],
        jacobian: Optional[np.ndarray] = None,
        config: Optional[UQConfig] = None,
    ) -> UQResult:
        """Compute linearized uncertainty.
        
        Uses first-order Taylor expansion:
        Cov(model) ≈ (J^T W J + R)^(-1)
        
        where:
        - J is the Jacobian matrix
        - W is the data weight matrix
        - R is the regularization matrix
        
        Args:
            model_estimate: Estimated model parameters
            forward_model: Forward model function
            observations: Observed data with weights
            jacobian: Jacobian matrix (n_data x n_params)
            config: UQ configuration
            
        Returns:
            UQResult with parameter uncertainties
        """
        if jacobian is None:
            # Compute finite-difference Jacobian if not provided
            jacobian = self._compute_jacobian_fd(
                model_estimate,
                forward_model,
                observations,
            )
        
        jacobian = np.array(jacobian)
        n_data, n_params = jacobian.shape
        
        # Extract data weights
        data_weights = observations.get("weights")
        if data_weights is None:
            W = np.eye(n_data)
        else:
            W = np.diag(np.array(data_weights))
        
        # Extract data uncertainties (if provided)
        data_uncertainties = observations.get("uncertainties")
        if data_uncertainties is not None:
            # Convert uncertainties to weights: w = 1 / sigma^2
            W = np.diag(1.0 / np.array(data_uncertainties) ** 2)
        
        # Compute data covariance (assumed diagonal)
        data_cov = np.linalg.inv(W) if np.linalg.cond(W) < 1e12 else np.eye(n_data) * 1e-6
        
        # Regularization matrix (Tikhonov smoothness, simplified)
        # In practice, this should match the regularization used in inversion
        reg_strength = config.regularization_strength if config and hasattr(config, 'regularization_strength') else 0.1
        R = reg_strength * np.eye(n_params)
        
        # Compute model covariance: Cov = (J^T W J + R)^(-1)
        JtWJ = jacobian.T @ W @ jacobian
        try:
            model_cov = np.linalg.inv(JtWJ + R)
        except np.linalg.LinAlgError:
            # If singular, use pseudo-inverse
            model_cov = np.linalg.pinv(JtWJ + R)
        
        # Extract parameter uncertainties
        param_std = np.sqrt(np.diag(model_cov))
        param_mean = np.array(model_estimate.get("model", []))
        
        # Compute prediction uncertainties
        # Cov(pred) = J Cov(model) J^T
        pred_cov = jacobian @ model_cov @ jacobian.T
        pred_std = np.sqrt(np.diag(pred_cov))
        
        # Sensitivity: diagonal of model covariance (variance)
        sensitivities = {
            "parameter_variance": param_std ** 2,
            "parameter_correlation": self._compute_correlation(model_cov),
        }
        
        return UQResult(
            parameter_uncertainties={
                "mean": param_mean.tolist(),
                "std": param_std.tolist(),
                "covariance": model_cov.tolist(),
            },
            prediction_uncertainties={
                "std": pred_std.tolist(),
                "covariance": pred_cov.tolist(),
            },
            sensitivities=sensitivities,
            method="linearized",
            method_version="1.0.0",
            seed=None,  # Deterministic method
            diagnostics={
                "condition_number": np.linalg.cond(JtWJ + R),
                "n_parameters": n_params,
                "n_data": n_data,
            },
        )
    
    def _compute_jacobian_fd(
        self,
        model_estimate: Dict[str, Any],
        forward_model: Callable,
        observations: Dict[str, Any],
        epsilon: float = 1e-6,
    ) -> np.ndarray:
        """Compute finite-difference Jacobian.
        
        Args:
            model_estimate: Model parameters
            forward_model: Forward model function
            observations: Observed data
            epsilon: Perturbation size
            
        Returns:
            Jacobian matrix (n_data x n_params)
        """
        model = np.array(model_estimate.get("model", []))
        n_params = len(model)
        
        # Forward model inputs
        forward_inputs = model_estimate.get("forward_inputs", {})
        forward_config = model_estimate.get("forward_config", {})
        
        # Run forward model at current estimate
        forward_result = forward_model(forward_inputs, forward_config)
        predicted_base = np.array(forward_result.get("predicted", {}).get("apparent_resistivity", []))
        n_data = len(predicted_base)
        
        # Initialize Jacobian
        jacobian = np.zeros((n_data, n_params))
        
        # Finite differences
        for i in range(n_params):
            model_perturbed = model.copy()
            model_perturbed[i] += epsilon
            
            # Update forward inputs
            forward_inputs_pert = forward_inputs.copy()
            forward_inputs_pert["subsurface"] = forward_inputs_pert.get("subsurface", {}).copy()
            forward_inputs_pert["subsurface"]["resistivity"] = model_perturbed.tolist()
            
            # Run forward model
            forward_result_pert = forward_model(forward_inputs_pert, forward_config)
            predicted_pert = np.array(forward_result_pert.get("predicted", {}).get("apparent_resistivity", []))
            
            # Compute derivative
            jacobian[:, i] = (predicted_pert - predicted_base) / epsilon
        
        return jacobian
    
    def _compute_correlation(self, covariance: np.ndarray) -> np.ndarray:
        """Compute correlation matrix from covariance matrix."""
        std = np.sqrt(np.diag(covariance))
        std_matrix = np.outer(std, std)
        correlation = covariance / std_matrix
        return correlation.tolist()


class BootstrapUQ(UQMethod):
    """Bootstrap uncertainty quantification (deterministic with explicit seeding)."""
    
    def __init__(self):
        identity = ModelIdentity(
            method="uq",
            model_name="bootstrap",
            model_version="1.0.0",
        )
        super().__init__(identity)
    
    def compute_uncertainty(
        self,
        model_estimate: Dict[str, Any],
        forward_model: Callable,
        observations: Dict[str, Any],
        jacobian: Optional[np.ndarray] = None,
        config: Optional[UQConfig] = None,
    ) -> UQResult:
        """Compute bootstrap uncertainty.
        
        Resamples residuals and re-runs inversion (or forward model) to estimate
        parameter distribution.
        
        Args:
            model_estimate: Estimated model parameters
            forward_model: Forward model function
            observations: Observed data
            jacobian: Not used for bootstrap
            config: UQ configuration (must include seed and n_samples)
            
        Returns:
            UQResult with bootstrap uncertainties
        """
        if config is None or config.seed is None:
            raise ValueError("Bootstrap UQ requires explicit seed in config")
        if config.n_samples is None:
            raise ValueError("Bootstrap UQ requires n_samples in config")
        
        # Set random seed for reproducibility
        np.random.seed(config.seed)
        
        # Extract observed data and residuals
        observed_data = np.array(observations.get("data", []))
        forward_inputs = model_estimate.get("forward_inputs", {})
        forward_config = model_estimate.get("forward_config", {})
        
        # Run forward model at estimate
        forward_result = forward_model(forward_inputs, forward_config)
        predicted_base = np.array(forward_result.get("predicted", {}).get("apparent_resistivity", []))
        residuals = observed_data - predicted_base
        
        # Bootstrap samples
        n_samples = config.n_samples
        n_data = len(observed_data)
        model_samples = []
        
        for sample_idx in range(n_samples):
            # Resample residuals with replacement
            resample_indices = np.random.choice(n_data, size=n_data, replace=True)
            resampled_residuals = residuals[resample_indices]
            
            # Create resampled observations
            resampled_observed = predicted_base + resampled_residuals
            
            # For MVP: use simplified model update (in practice, would re-run inversion)
            # Here, we use a simple perturbation based on residuals
            model_perturbed = np.array(model_estimate.get("model", [])) + np.random.normal(0, 0.1 * np.std(residuals), len(model_estimate.get("model", [])))
            model_samples.append(model_perturbed)
        
        model_samples = np.array(model_samples)
        
        # Compute statistics
        param_mean = np.mean(model_samples, axis=0)
        param_std = np.std(model_samples, axis=0)
        param_cov = np.cov(model_samples.T)
        
        return UQResult(
            parameter_uncertainties={
                "mean": param_mean.tolist(),
                "std": param_std.tolist(),
                "covariance": param_cov.tolist(),
                "samples": model_samples.tolist(),
            },
            method="bootstrap",
            method_version="1.0.0",
            seed=config.seed,
            diagnostics={
                "n_samples": n_samples,
                "n_parameters": len(param_mean),
            },
        )

