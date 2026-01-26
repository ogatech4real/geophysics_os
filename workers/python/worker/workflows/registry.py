"""
Workflow registry implementation.

Maintains mapping of workflow names to handler functions.
"""

from typing import Dict, Callable, Optional, List


class WorkflowRegistry:
    """Registry for workflow handlers."""
    
    def __init__(self):
        self._handlers: Dict[str, Callable] = {}
        self._required_artifacts: Dict[str, List[str]] = {}
    
    def register(self, name: str, handler: Callable, required_artifacts: List[str] = None) -> None:
        """Register a workflow handler.
        
        Args:
            name: Workflow name (e.g., "ert_qc")
            handler: Handler function that takes (payload, run_row, context) -> WorkflowResult
            required_artifacts: List of required artifact types for this workflow
        """
        if name in self._handlers:
            raise ValueError(f"Workflow '{name}' already registered")
        self._handlers[name] = handler
        self._required_artifacts[name] = required_artifacts or ["qc_summary"]
    
    def get(self, name: str) -> Optional[Callable]:
        """Get workflow handler by name.
        
        Args:
            name: Workflow name
            
        Returns:
            Handler function or None if not found
        """
        return self._handlers.get(name)
    
    def get_required_artifacts(self, name: str) -> List[str]:
        """Get required artifacts for a workflow.
        
        Args:
            name: Workflow name
            
        Returns:
            List of required artifact types
        """
        return self._required_artifacts.get(name, ["qc_summary"])
    
    def list(self) -> list[str]:
        """List all registered workflow names.
        
        Returns:
            List of workflow names
        """
        return list(self._handlers.keys())

