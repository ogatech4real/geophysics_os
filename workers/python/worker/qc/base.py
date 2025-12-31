"""
QC base framework.

Defines common QC result schema, flags, severity levels, and plot spec interface.
"""

from typing import Dict, Any, List, Optional, Literal
from dataclasses import dataclass, field
from enum import Enum


class Severity(Enum):
    """QC flag severity levels."""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


@dataclass
class QCFlag:
    """QC flag with severity and evidence."""
    code: str
    severity: Severity
    message: str
    evidence: Dict[str, Any] = field(default_factory=dict)


@dataclass
class QCPlotSpec:
    """Specification for a QC plot."""
    name: str  # Unique plot name (e.g., "qc_plot_pseudosection")
    title: str
    description: str
    format: Literal["png", "pdf"] = "png"
    width: int = 10
    height: int = 8
    dpi: int = 150


@dataclass
class QCMetrics:
    """QC metrics for a dataset."""
    method: str
    format: str
    detected: Dict[str, Any]
    summary: str
    metrics: Dict[str, Any] = field(default_factory=dict)
    flags: List[QCFlag] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)
    provenance: Dict[str, Any] = field(default_factory=dict)


@dataclass
class QCResult:
    """Complete QC result."""
    metrics: QCMetrics
    plots: List[QCPlotSpec] = field(default_factory=list)
    status: Literal["passed", "warning", "failed"] = "passed"


class QCAdapter:
    """Base class for QC adapters."""
    
    def __init__(self, method: str):
        self.method = method
    
    def compute_metrics(
        self,
        canonical: Dict[str, Any],
        detected: Dict[str, Any],
        provenance: Dict[str, Any],
    ) -> QCMetrics:
        """Compute QC metrics from canonical data.
        
        Args:
            canonical: Canonical dataset structure
            detected: Detection results from ingestion
            provenance: Provenance metadata
            
        Returns:
            QCMetrics object
        """
        raise NotImplementedError
    
    def generate_plots(
        self,
        canonical: Dict[str, Any],
        metrics: QCMetrics,
    ) -> List[QCPlotSpec]:
        """Generate plot specifications.
        
        Args:
            canonical: Canonical dataset structure
            metrics: Computed QC metrics
            
        Returns:
            List of QCPlotSpec objects
        """
        raise NotImplementedError
    
    def validate(self, canonical: Dict[str, Any]) -> bool:
        """Validate canonical data structure.
        
        Args:
            canonical: Canonical dataset structure
            
        Returns:
            True if valid
        """
        return True

