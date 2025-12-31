"""
QC framework for Geophysics OS.

Registers all QC adapters and provides access to the registry.
"""

from .registry import QCRegistry, register_qc_adapter, get_qc_adapter
from .base import QCAdapter, QCMetrics, QCFlag, Severity, QCResult, QCPlotSpec
from .common import serialize_qc_result

# Import all adapters
from .ert_metrics import ERTQCAdapter
from .ip_metrics import IPQCAdapter
from .seismic_metrics import SeismicQCAdapter
from .gpr_metrics import GPRQCAdapter
from .mag_metrics import MagneticsQCAdapter
from .grav_metrics import GravityQCAdapter
from .em_metrics import EMQCAdapter

# Register adapters
register_qc_adapter("ert", ERTQCAdapter())
register_qc_adapter("ert_ip", IPQCAdapter())
register_qc_adapter("seismic", SeismicQCAdapter())
register_qc_adapter("gpr", GPRQCAdapter())
register_qc_adapter("magnetics", MagneticsQCAdapter())
register_qc_adapter("gravity", GravityQCAdapter())
register_qc_adapter("em", EMQCAdapter())

__all__ = [
    "QCRegistry",
    "register_qc_adapter",
    "get_qc_adapter",
    "QCAdapter",
    "QCMetrics",
    "QCFlag",
    "Severity",
    "QCResult",
    "QCPlotSpec",
    "serialize_qc_result",
]

