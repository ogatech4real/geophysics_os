"""
Workflow registry and dispatch system.

Manages workflow handlers and routes jobs to appropriate handlers.
"""

from typing import Dict, Callable, Optional, List
from dataclasses import dataclass
from .registry import WorkflowRegistry, get_workflow_handler

__all__ = ["WorkflowRegistry", "get_workflow_handler", "register_workflow"]

# Import handlers to register them
from . import placeholder
from . import ert_qc
from . import qc_generic
from . import ert_inversion
from . import ip_inversion
from . import seismic_inversion
from . import gpr_inversion
from . import mag_inversion
from . import grav_inversion
from . import em_inversion
from . import bundle_zip
from . import uq_generic
from . import joint_inversion

# Registry instance
_registry = WorkflowRegistry()

# Register workflows with required artifacts
_registry.register("qc_placeholder", placeholder.handle_qc_placeholder, ["qc_summary"])
_registry.register("ert_ip_placeholder", placeholder.handle_ert_ip_placeholder, ["qc_summary"])
_registry.register("ert_qc", ert_qc.handle_ert_qc, ["qc_summary"])
_registry.register("qc_generic", qc_generic.handle_qc_generic, ["qc_summary"])
_registry.register("seismic_qc", qc_generic.handle_qc_generic, ["qc_summary"])
_registry.register("gpr_qc", qc_generic.handle_qc_generic, ["qc_summary"])
_registry.register("mag_qc", qc_generic.handle_qc_generic, ["qc_summary"])
_registry.register("grav_qc", qc_generic.handle_qc_generic, ["qc_summary"])
_registry.register("em_qc", qc_generic.handle_qc_generic, ["qc_summary"])
_registry.register("ert_inversion", ert_inversion.handle_ert_inversion, ["inversion_model", "inversion_history"])
_registry.register("ip_inversion", ip_inversion.handle_ip_inversion, ["inversion_model"])
_registry.register("seismic_inversion", seismic_inversion.handle_seismic_inversion, ["inversion_model"])
_registry.register("gpr_inversion", gpr_inversion.handle_gpr_inversion, ["inversion_model"])
_registry.register("mag_inversion", mag_inversion.handle_mag_inversion, ["inversion_model"])
_registry.register("grav_inversion", grav_inversion.handle_grav_inversion, ["inversion_model"])
_registry.register("em_inversion", em_inversion.handle_em_inversion, ["inversion_model"])
_registry.register("bundle_zip", bundle_zip.handle_bundle_zip, ["bundle_zip"])
_registry.register("uq_generic", uq_generic.handle_uq_generic, ["uq_summary"])
_registry.register("joint_inversion", joint_inversion.handle_joint_inversion, ["joint_plan"])


def register_workflow(name: str, handler: Callable) -> None:
    """Register a workflow handler.
    
    Args:
        name: Workflow name
        handler: Handler function
    """
    _registry.register(name, handler)


def get_workflow_handler(name: str) -> Optional[Callable]:
    """Get workflow handler by name.
    
    Args:
        name: Workflow name
        
    Returns:
        Handler function or None if not found
        
    Raises:
        ValueError: If workflow not found
    """
    handler = _registry.get(name)
    if handler is None:
        raise ValueError(f"Unknown workflow: {name}")
    return handler


def get_required_artifacts(name: str) -> List[str]:
    """Get required artifacts for a workflow.
    
    Args:
        name: Workflow name
        
    Returns:
        List of required artifact types
    """
    return _registry.get_required_artifacts(name)

