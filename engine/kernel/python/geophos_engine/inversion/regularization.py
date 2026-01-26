"""
Regularization functions.

Implements Tikhonov and related regularization priors.
"""

import numpy as np
from typing import Dict, Any, Optional


def tikhonov_smoothness(
    model: np.ndarray,
    alpha: float = 1.0,
    order: int = 1,
) -> float:
    """Compute Tikhonov smoothness regularization.
    
    Args:
        model: Model parameter array
        alpha: Regularization strength
        order: Derivative order (1 = first derivative, 2 = second derivative)
        
    Returns:
        Regularization penalty value
    """
    if order == 1:
        # First derivative (gradient)
        if model.ndim == 1:
            diff = np.diff(model)
        elif model.ndim == 2:
            diff_x = np.diff(model, axis=1)
            diff_z = np.diff(model, axis=0)
            diff = np.concatenate([diff_x.flatten(), diff_z.flatten()])
        else:
            # Flatten and use 1D difference
            diff = np.diff(model.flatten())
        
        penalty = alpha * 0.5 * np.sum(diff ** 2)
    
    elif order == 2:
        # Second derivative (curvature)
        if model.ndim == 1:
            diff2 = np.diff(model, n=2)
        elif model.ndim == 2:
            # Second derivatives in both directions
            diff2_x = np.diff(model, n=2, axis=1)
            diff2_z = np.diff(model, n=2, axis=0)
            diff2 = np.concatenate([diff2_x.flatten(), diff2_z.flatten()])
        else:
            diff2 = np.diff(model.flatten(), n=2)
        
        penalty = alpha * 0.5 * np.sum(diff2 ** 2)
    
    else:
        raise ValueError(f"Unsupported derivative order: {order}")
    
    return float(penalty)


def tikhonov_smoothness_gradient(
    model: np.ndarray,
    alpha: float = 1.0,
    order: int = 1,
) -> np.ndarray:
    """Compute gradient of Tikhonov smoothness regularization.
    
    Args:
        model: Model parameter array
        alpha: Regularization strength
        order: Derivative order
        
    Returns:
        Gradient array (same shape as model)
    """
    if order == 1:
        # First derivative gradient
        if model.ndim == 1:
            grad = np.zeros_like(model)
            grad[:-1] -= alpha * np.diff(model)
            grad[1:] += alpha * np.diff(model)
        elif model.ndim == 2:
            grad = np.zeros_like(model)
            # X direction
            diff_x = np.diff(model, axis=1)
            grad[:, :-1] -= alpha * diff_x
            grad[:, 1:] += alpha * diff_x
            # Z direction
            diff_z = np.diff(model, axis=0)
            grad[:-1, :] -= alpha * diff_z
            grad[1:, :] += alpha * diff_z
        else:
            # Flatten, compute, reshape
            model_flat = model.flatten()
            grad_flat = np.zeros_like(model_flat)
            diff = np.diff(model_flat)
            grad_flat[:-1] -= alpha * diff
            grad_flat[1:] += alpha * diff
            grad = grad_flat.reshape(model.shape)
        
        return grad
    
    elif order == 2:
        # Second derivative gradient (simplified)
        if model.ndim == 1:
            grad = np.zeros_like(model)
            diff2 = np.diff(model, n=2)
            grad[:-2] += alpha * diff2
            grad[1:-1] -= 2 * alpha * diff2
            grad[2:] += alpha * diff2
        else:
            # Flatten and use 1D approach
            model_flat = model.flatten()
            grad_flat = np.zeros_like(model_flat)
            diff2 = np.diff(model_flat, n=2)
            grad_flat[:-2] += alpha * diff2
            grad_flat[1:-1] -= 2 * alpha * diff2
            grad_flat[2:] += alpha * diff2
            grad = grad_flat.reshape(model.shape)
        
        return grad
    
    else:
        raise ValueError(f"Unsupported derivative order: {order}")


def tikhonov_matrix(
    n_params: int,
    alpha: float = 1.0,
    order: int = 1,
) -> np.ndarray:
    """Build Tikhonov regularization matrix.
    
    Args:
        n_params: Number of model parameters
        alpha: Regularization strength
        order: Derivative order
        
    Returns:
        Regularization matrix (n_params x n_params)
    """
    if order == 1:
        # First derivative matrix
        R = np.zeros((n_params, n_params))
        for i in range(n_params - 1):
            R[i, i] = alpha
            R[i, i + 1] = -alpha
            R[i + 1, i] = -alpha
            R[i + 1, i + 1] = alpha
    else:
        # Identity matrix for order != 1 (simplified)
        R = alpha * np.eye(n_params)
    
    return R


def minimum_norm(
    model: np.ndarray,
    alpha: float = 1.0,
    reference: Optional[np.ndarray] = None,
) -> float:
    """Compute minimum norm regularization.
    
    Args:
        model: Model parameter array
        alpha: Regularization strength
        reference: Reference model (default: zero)
        
    Returns:
        Regularization penalty value
    """
    if reference is None:
        reference = np.zeros_like(model)
    
    diff = model - reference
    penalty = alpha * 0.5 * np.sum(diff ** 2)
    
    return float(penalty)

