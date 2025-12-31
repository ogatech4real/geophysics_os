"""
Forward model registry.

Registers forward models with stable identifiers and provides lookup.
"""

from typing import Dict, Optional, List
from .forward.base import ForwardModel
from .types import ModelIdentity


class ForwardModelRegistry:
    """Registry for forward models."""
    
    def __init__(self):
        self._models: Dict[str, ForwardModel] = {}
        self._models_by_method: Dict[str, List[str]] = {}
    
    def register(self, model: ForwardModel) -> None:
        """Register a forward model.
        
        Args:
            model: ForwardModel instance
            
        Raises:
            ValueError: If model key already exists
        """
        key = model.identity.to_key()
        if key in self._models:
            raise ValueError(f"Model with key '{key}' already registered")
        
        self._models[key] = model
        
        # Index by method
        method = model.method
        if method not in self._models_by_method:
            self._models_by_method[method] = []
        self._models_by_method[method].append(key)
    
    def get_model(self, key: str) -> Optional[ForwardModel]:
        """Get forward model by key.
        
        Args:
            key: Model key (format: "method:model_name:version")
            
        Returns:
            ForwardModel or None if not found
        """
        return self._models.get(key)
    
    def list_models(self, method: Optional[str] = None) -> List[str]:
        """List model keys.
        
        Args:
            method: Optional method filter
            
        Returns:
            List of model keys (sorted for determinism)
        """
        if method:
            return sorted(self._models_by_method.get(method, []))
        else:
            return sorted(self._models.keys())


# Global registry instance
_registry = ForwardModelRegistry()


def register_forward_model(model: ForwardModel) -> None:
    """Register a forward model (convenience function).
    
    Args:
        model: ForwardModel instance
    """
    _registry.register(model)


def get_forward_model(key: str) -> Optional[ForwardModel]:
    """Get forward model by key (convenience function).
    
    Args:
        key: Model key
        
    Returns:
        ForwardModel or None if not found
    """
    return _registry.get_model(key)


def list_forward_models(method: Optional[str] = None) -> List[str]:
    """List forward model keys (convenience function).
    
    Args:
        method: Optional method filter
        
    Returns:
        List of model keys
    """
    return _registry.list_models(method)

