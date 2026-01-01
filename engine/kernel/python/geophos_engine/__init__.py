"""
Geophysics OS Engine.

Pure physics engine for forward modeling across all geophysical methods.
"""

from .forward.base import ForwardModel
from .types import (
    Method,
    ForwardInputs,
    ForwardOutputs,
    ModelIdentity,
    SolverConfig,
)
from .registry import (
    ForwardModelRegistry,
    register_forward_model,
    get_forward_model,
    list_forward_models,
)

# Import all forward models
from .forward.ert_2d import ERT2DForwardModel
from .forward.ert_3d import ERT3DForwardModel
from .forward.ip import IPForwardModel
from .forward.ip_3d import IP3DForwardModel
from .forward.seismic_1d import Seismic1DForwardModel
from .forward.gpr_1d import GPR1DForwardModel
from .forward.magnetics_2d import Magnetics2DForwardModel
from .forward.gravity_2d import Gravity2DForwardModel
from .forward.magnetics_3d import Magnetics3DForwardModel
from .forward.gravity_3d import Gravity3DForwardModel
from .forward.em_1d import EM1DForwardModel

# Register all models
register_forward_model(ERT2DForwardModel())
register_forward_model(ERT3DForwardModel())
register_forward_model(IPForwardModel())
register_forward_model(IP3DForwardModel())
register_forward_model(Seismic1DForwardModel())
register_forward_model(GPR1DForwardModel())
register_forward_model(Magnetics2DForwardModel())
register_forward_model(Gravity2DForwardModel())
register_forward_model(Magnetics3DForwardModel())
register_forward_model(Gravity3DForwardModel())
register_forward_model(EM1DForwardModel())

__all__ = [
    "ForwardModel",
    "Method",
    "ForwardInputs",
    "ForwardOutputs",
    "ModelIdentity",
    "SolverConfig",
    "ForwardModelRegistry",
    "register_forward_model",
    "get_forward_model",
    "list_forward_models",
]

