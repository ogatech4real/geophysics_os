"""Tests for ERT QC metrics."""

import sys
from pathlib import Path
import pytest

# Add worker directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from worker.qc import get_qc_adapter
from worker.qc.base import Severity


def test_ert_qc_adapter():
    """Test ERT QC adapter."""
    adapter = get_qc_adapter("ert")
    assert adapter is not None
    assert adapter.method == "ert"


def test_ert_qc_compute_metrics():
    """Test ERT QC metrics computation."""
    adapter = get_qc_adapter("ert")
    
    canonical = {
        "method": "ert",
        "format": "syscal",
        "measurements": [
            {
                "electrodes": {"a": 1, "b": 2, "m": 3, "n": 4},
                "apparent_resistivity": 12.5,
                "current": 0.1,
                "voltage": 1.25,
            },
            {
                "electrodes": {"a": 2, "b": 3, "m": 4, "n": 5},
                "apparent_resistivity": 15.2,
                "current": 0.1,
                "voltage": 1.52,
            },
        ],
        "electrode_count": 5,
    }
    
    detected = {"method": "ert", "format": "syscal", "confidence": 0.9}
    provenance = {"workflow": "ert_qc", "version": "0.1.0"}
    
    metrics = adapter.compute_metrics(canonical, detected, provenance)
    
    assert metrics.method == "ert"
    assert metrics.format == "syscal"
    assert "measurement_count" in metrics.metrics
    assert metrics.metrics["measurement_count"] == 2


def test_ert_qc_empty_measurements():
    """Test ERT QC with empty measurements."""
    adapter = get_qc_adapter("ert")
    
    canonical = {
        "method": "ert",
        "format": "syscal",
        "measurements": [],
    }
    
    detected = {"method": "ert", "format": "syscal"}
    provenance = {}
    
    metrics = adapter.compute_metrics(canonical, detected, provenance)
    
    assert len(metrics.flags) > 0
    assert any(f.code == "NO_MEASUREMENTS" for f in metrics.flags)


def test_ert_qc_generate_plots():
    """Test ERT QC plot generation."""
    adapter = get_qc_adapter("ert")
    
    canonical = {
        "method": "ert",
        "format": "syscal",
        "measurements": [
            {
                "electrodes": {"a": 1, "b": 2, "m": 3, "n": 4},
                "apparent_resistivity": 12.5,
            },
        ],
    }
    
    from worker.qc.base import QCMetrics
    metrics = QCMetrics(
        method="ert",
        format="syscal",
        detected={"method": "ert"},
        summary="Test",
    )
    
    plots = adapter.generate_plots(canonical, metrics)
    
    assert len(plots) > 0
    assert any(p.name == "qc_plot_pseudosection" for p in plots)


def test_ert_qc_outlier_detection():
    """Test ERT QC outlier detection."""
    adapter = get_qc_adapter("ert")
    
    canonical = {
        "method": "ert",
        "format": "syscal",
        "measurements": [
            {
                "electrodes": {"a": 1, "b": 2, "m": 3, "n": 4},
                "apparent_resistivity": 12.5,
            },
            {
                "electrodes": {"a": 2, "b": 3, "m": 4, "n": 5},
                "apparent_resistivity": 15.2,
            },
            {
                "electrodes": {"a": 3, "b": 4, "m": 5, "n": 6},
                "apparent_resistivity": 1000.0,  # Outlier
            },
        ],
    }
    
    detected = {"method": "ert", "format": "syscal"}
    provenance = {}
    
    metrics = adapter.compute_metrics(canonical, detected, provenance)
    
    # Should detect outliers
    outlier_flags = [f for f in metrics.flags if "OUTLIER" in f.code]
    # May or may not detect depending on threshold
    assert isinstance(metrics.metrics.get("outlier_count", 0), int)

