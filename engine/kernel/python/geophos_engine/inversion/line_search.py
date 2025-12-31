"""
Line search and step control for inversion.

Implements damping, step size control, and related methods.
"""

import numpy as np
from typing import Dict, Any, Optional, Callable


def compute_damping(
    iteration: int,
    initial_damping: float = 1.0,
    damping_factor: float = 0.5,
    min_damping: float = 1e-6,
) -> float:
    """Compute damping parameter for Levenberg-Marquardt.
    
    Args:
        iteration: Current iteration number
        initial_damping: Initial damping value
        damping_factor: Factor to reduce damping each iteration
        min_damping: Minimum damping value
        
    Returns:
        Damping parameter
    """
    damping = initial_damping * (damping_factor ** iteration)
    return max(damping, min_damping)


def adaptive_damping(
    misfit_old: float,
    misfit_new: float,
    damping: float,
    reduction_factor: float = 0.5,
    increase_factor: float = 2.0,
) -> float:
    """Adaptively adjust damping based on misfit reduction.
    
    Args:
        misfit_old: Previous misfit value
        misfit_new: New misfit value
        damping: Current damping value
        reduction_factor: Factor to reduce damping if misfit decreases
        increase_factor: Factor to increase damping if misfit increases
        
    Returns:
        Adjusted damping parameter
    """
    if misfit_new < misfit_old:
        # Misfit decreased: reduce damping
        return damping * reduction_factor
    else:
        # Misfit increased: increase damping
        return damping * increase_factor


def armijo_line_search(
    model: np.ndarray,
    direction: np.ndarray,
    misfit_func: Callable,
    initial_step: float = 1.0,
    reduction_factor: float = 0.5,
    armijo_constant: float = 1e-4,
    max_iterations: int = 10,
) -> float:
    """Armijo line search for step size.
    
    Args:
        model: Current model
        direction: Search direction
        misfit_func: Function to compute misfit (model) -> float
        initial_step: Initial step size
        reduction_factor: Factor to reduce step size
        armijo_constant: Armijo constant (typically 1e-4)
        max_iterations: Maximum line search iterations
        
    Returns:
        Step size
    """
    misfit_old = misfit_func(model)
    
    # Compute gradient approximation for Armijo condition
    gradient = compute_gradient_approximation(model, misfit_func)
    gradient_dot_direction = np.dot(gradient.flatten(), direction.flatten())
    
    step = initial_step
    for _ in range(max_iterations):
        model_new = model + step * direction
        misfit_new = misfit_func(model_new)
        
        # Armijo condition
        if misfit_new <= misfit_old + armijo_constant * step * gradient_dot_direction:
            return step
        
        step *= reduction_factor
    
    return step


def compute_gradient_approximation(
    model: np.ndarray,
    misfit_func: Callable,
    epsilon: float = 1e-6,
) -> np.ndarray:
    """Compute gradient approximation using finite differences.
    
    Args:
        model: Model parameter array
        misfit_func: Function to compute misfit (model) -> float
        epsilon: Perturbation size
        
    Returns:
        Gradient approximation
    """
    misfit_0 = misfit_func(model)
    
    model_flat = model.flatten()
    gradient_flat = np.zeros_like(model_flat)
    
    for i in range(len(model_flat)):
        model_pert = model_flat.copy()
        model_pert[i] += epsilon
        model_pert_reshaped = model_pert.reshape(model.shape)
        misfit_pert = misfit_func(model_pert_reshaped)
        gradient_flat[i] = (misfit_pert - misfit_0) / epsilon
    
    return gradient_flat.reshape(model.shape)

