"""
Data misfit functions.

Implements weighted L2 misfit and related metrics.
"""

import numpy as np
from typing import Dict, Any, List, Optional


def weighted_l2_misfit(
    observed: np.ndarray,
    predicted: np.ndarray,
    weights: Optional[np.ndarray] = None,
) -> float:
    """Compute weighted L2 misfit.
    
    Args:
        observed: Observed data array
        predicted: Predicted data array
        weights: Optional weights array (default: uniform)
        
    Returns:
        Weighted L2 misfit value
    """
    residual = observed - predicted
    
    if weights is None:
        weights = np.ones_like(observed)
    
    # Weighted residual
    weighted_residual = weights * residual
    
    # L2 norm
    misfit = 0.5 * np.sum(weighted_residual ** 2)
    
    return float(misfit)


def compute_residuals(
    observed: np.ndarray,
    predicted: np.ndarray,
    weights: Optional[np.ndarray] = None,
) -> np.ndarray:
    """Compute weighted residuals.
    
    Args:
        observed: Observed data array
        predicted: Predicted data array
        weights: Optional weights array
        
    Returns:
        Weighted residual array
    """
    residual = observed - predicted
    
    if weights is not None:
        residual = weights * residual
    
    return residual


def compute_chi_squared(
    observed: np.ndarray,
    predicted: np.ndarray,
    uncertainties: np.ndarray,
) -> float:
    """Compute chi-squared statistic.
    
    Args:
        observed: Observed data array
        predicted: Predicted data array
        uncertainties: Data uncertainties (standard deviations)
        
    Returns:
        Chi-squared value
    """
    residual = observed - predicted
    chi_sq = np.sum((residual / uncertainties) ** 2)
    return float(chi_sq)


def compute_rms(
    observed: np.ndarray,
    predicted: np.ndarray,
) -> float:
    """Compute root mean square error.
    
    Args:
        observed: Observed data array
        predicted: Predicted data array
        
    Returns:
        RMS value
    """
    residual = observed - predicted
    rms = np.sqrt(np.mean(residual ** 2))
    return float(rms)


def compute_normalized_misfit(
    observed: np.ndarray,
    predicted: np.ndarray,
    weights: Optional[np.ndarray] = None,
) -> float:
    """Compute normalized misfit (misfit / data norm).
    
    Args:
        observed: Observed data array
        predicted: Predicted data array
        weights: Optional weights array
        
    Returns:
        Normalized misfit (0-1 scale)
    """
    misfit = weighted_l2_misfit(observed, predicted, weights)
    data_norm = np.linalg.norm(observed)
    
    if data_norm < 1e-10:
        return 0.0
    
    return float(misfit / (data_norm ** 2))

