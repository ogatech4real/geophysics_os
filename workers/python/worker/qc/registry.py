"""
QC registry.

Registers QC adapters by method (ert_ip, seismic, gpr, magnetics, gravity, em).
"""

from typing import Dict, Optional, List
from .base import QCAdapter


class QCRegistry:
    """Registry for QC adapters."""
    
    def __init__(self):
        self._adapters: Dict[str, QCAdapter] = {}
    
    def register(self, method: str, adapter: QCAdapter) -> None:
        """Register a QC adapter for a method.
        
        Args:
            method: Geophysical method (ert, ert_ip, seismic, gpr, etc.)
            adapter: QCAdapter instance
        """
        if method in self._adapters:
            raise ValueError(f"QC adapter for method '{method}' already registered")
        self._adapters[method] = adapter
    
    def get(self, method: str) -> Optional[QCAdapter]:
        """Get QC adapter for a method.
        
        Args:
            method: Geophysical method
            
        Returns:
            QCAdapter or None if not found
        """
        return self._adapters.get(method)
    
    def list_methods(self) -> List[str]:
        """List all registered methods.
        
        Returns:
            List of method names
        """
        return list(self._adapters.keys())


# Global registry instance
_registry = QCRegistry()


def register_qc_adapter(method: str, adapter: QCAdapter) -> None:
    """Register a QC adapter (convenience function).
    
    Args:
        method: Geophysical method
        adapter: QCAdapter instance
    """
    _registry.register(method, adapter)


def get_qc_adapter(method: str) -> Optional[QCAdapter]:
    """Get QC adapter for a method (convenience function).
    
    Args:
        method: Geophysical method
        
    Returns:
        QCAdapter or None if not found
    """
    return _registry.get(method)

