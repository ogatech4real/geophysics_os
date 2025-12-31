"""Tests for Seismic QC metrics (baseline)."""

import sys
from pathlib import Path
import pytest

# Add worker directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from worker.qc import get_qc_adapter


def test_seismic_qc_adapter():
    """Test Seismic QC adapter."""
    adapter = get_qc_adapter("seismic")
    assert adapter is not None
    assert adapter.method == "seismic"


def test_seismic_qc_compute_metrics():
    """Test Seismic QC metrics computation."""
    adapter = get_qc_adapter("seismic")
    
    canonical = {
        "method": "seismic",
        "format": "segy",
        "traces": [
            [1.0, 2.0, 3.0, 4.0, 5.0],
            [2.0, 3.0, 4.0, 5.0, 6.0],
            [3.0, 4.0, 5.0, 6.0, 7.0],
        ],
    }
    
    detected = {"method": "seismic", "format": "segy"}
    provenance = {"workflow": "seismic_qc"}
    
    metrics = adapter.compute_metrics(canonical, detected, provenance)
    
    assert metrics.method == "seismic"
    assert "trace_count" in metrics.metrics
    assert metrics.metrics["trace_count"] == 3


def test_seismic_qc_empty_traces():
    """Test Seismic QC with empty traces."""
    adapter = get_qc_adapter("seismic")
    
    canonical = {
        "method": "seismic",
        "format": "segy",
        "traces": [],
    }
    
    detected = {"method": "seismic"}
    provenance = {}
    
    metrics = adapter.compute_metrics(canonical, detected, provenance)
    
    assert len(metrics.flags) > 0
    assert any(f.code == "NO_TRACES" for f in metrics.flags)


def test_seismic_qc_generate_plots():
    """Test Seismic QC plot generation."""
    adapter = get_qc_adapter("seismic")
    
    canonical = {
        "method": "seismic",
        "format": "segy",
        "traces": [
            [1.0, 2.0, 3.0, 4.0, 5.0],
        ],
    }
    
    from worker.qc.base import QCMetrics
    metrics = QCMetrics(
        method="seismic",
        format="segy",
        detected={"method": "seismic"},
        summary="Test",
    )
    
    plots = adapter.generate_plots(canonical, metrics)
    
    assert len(plots) > 0
    assert any("trace" in p.name.lower() for p in plots)

