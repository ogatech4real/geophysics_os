"""
Constraint handling for inversion.

Implements bounds, positivity, and related constraints.
"""

import numpy as np
from typing import Dict, Any, Optional, Tuple


def apply_bounds(
    model: np.ndarray,
    lower_bound: Optional[np.ndarray] = None,
    upper_bound: Optional[np.ndarray] = None,
) -> np.ndarray:
    """Apply bounds to model parameters.
    
    Args:
        model: Model parameter array
        lower_bound: Lower bounds (same shape as model)
        upper_bound: Upper bounds (same shape as model)
        
    Returns:
        Constrained model array
    """
    constrained = model.copy()
    
    if lower_bound is not None:
        constrained = np.maximum(constrained, lower_bound)
    
    if upper_bound is not None:
        constrained = np.minimum(constrained, upper_bound)
    
    return constrained


def enforce_positivity(
    model: np.ndarray,
    epsilon: float = 1e-10,
) -> np.ndarray:
    """Enforce positivity constraint.
    
    Args:
        model: Model parameter array
        epsilon: Minimum value threshold
        
    Returns:
        Positive model array
    """
    return np.maximum(model, epsilon)


def log_transform(
    model: np.ndarray,
    epsilon: float = 1e-10,
) -> np.ndarray:
    """Transform model to log space (enforces positivity).
    
    Args:
        model: Model parameter array (must be positive)
        epsilon: Minimum value threshold
        
    Returns:
        Log-transformed model array
    """
    model_positive = enforce_positivity(model, epsilon)
    return np.log(model_positive)


def exp_transform(
    log_model: np.ndarray,
) -> np.ndarray:
    """Transform model from log space back to linear space.
    
    Args:
        log_model: Log-transformed model array
        
    Returns:
        Linear model array (positive)
    """
    return np.exp(log_model)


def compute_bounds_violation(
    model: np.ndarray,
    lower_bound: Optional[np.ndarray] = None,
    upper_bound: Optional[np.ndarray] = None,
) -> Tuple[int, float]:
    """Compute bounds violation statistics.
    
    Args:
        model: Model parameter array
        lower_bound: Lower bounds
        upper_bound: Upper bounds
        
    Returns:
        Tuple of (violation_count, max_violation)
    """
    violations = 0
    max_violation = 0.0
    
    if lower_bound is not None:
        below = model < lower_bound
        violations += np.sum(below)
        if np.any(below):
            max_violation = max(max_violation, np.max(lower_bound[below] - model[below]))
    
    if upper_bound is not None:
        above = model > upper_bound
        violations += np.sum(above)
        if np.any(above):
            max_violation = max(max_violation, np.max(model[above] - upper_bound[above]))
    
    return int(violations), float(max_violation)

