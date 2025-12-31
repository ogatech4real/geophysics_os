"""
Uncertainty quantification (UQ) package.

Provides deterministic UQ methods for geophysical inversions.
"""

from .base import UQMethod, UQResult, UQConfig
from .propagation import LinearizedUQ, BootstrapUQ
from .registry import get_uq_method, register_uq_method, UQRegistry

__all__ = [
    "UQMethod",
    "UQResult",
    "UQConfig",
    "LinearizedUQ",
    "BootstrapUQ",
    "get_uq_method",
    "register_uq_method",
    "UQRegistry",
]

