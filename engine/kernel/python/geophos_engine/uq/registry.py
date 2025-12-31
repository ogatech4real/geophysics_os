"""
UQ method registry.

Registers and retrieves UQ methods by stable key.
"""

from typing import Dict, Optional
from .base import UQMethod
from .propagation import LinearizedUQ, BootstrapUQ


class UQRegistry:
    """Registry for UQ methods."""
    
    def __init__(self):
        self._methods: Dict[str, UQMethod] = {}
        self._register_defaults()
    
    def _register_defaults(self):
        """Register default UQ methods."""
        # Linearized UQ
        linearized = LinearizedUQ()
        self._methods["linearized:1.0.0"] = linearized
        
        # Bootstrap UQ
        bootstrap = BootstrapUQ()
        self._methods["bootstrap:1.0.0"] = bootstrap
    
    def register(self, key: str, method: UQMethod):
        """Register a UQ method.
        
        Args:
            key: Method key (e.g., "linearized:1.0.0")
            method: UQ method instance
        """
        self._methods[key] = method
    
    def get(self, key: str) -> Optional[UQMethod]:
        """Get UQ method by key.
        
        Args:
            key: Method key
            
        Returns:
            UQ method or None if not found
        """
        return self._methods.get(key)
    
    def list_methods(self) -> list[str]:
        """List all registered UQ method keys.
        
        Returns:
            List of method keys
        """
        return sorted(self._methods.keys())


# Global registry instance
_registry = UQRegistry()


def get_uq_method(key: str) -> Optional[UQMethod]:
    """Get UQ method by key.
    
    Args:
        key: Method key (e.g., "linearized:1.0.0")
        
    Returns:
        UQ method or None if not found
    """
    return _registry.get(key)


def register_uq_method(key: str, method: UQMethod):
    """Register a UQ method.
    
    Args:
        key: Method key
        method: UQ method instance
    """
    _registry.register(key, method)

