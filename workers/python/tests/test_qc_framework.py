"""Tests for QC framework."""

import sys
from pathlib import Path
import pytest
import json

# Add worker directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from worker.qc import (
    get_qc_adapter,
    QCMetrics,
    QCFlag,
    Severity,
    serialize_qc_result,
)
from worker.qc.common import (
    robust_mean,
    robust_std,
    detect_outliers_mad,
    detect_outliers_zscore,
    check_missing_values,
    compute_basic_stats,
)


def test_get_qc_adapter_ert():
    """Test getting ERT QC adapter."""
    adapter = get_qc_adapter("ert")
    assert adapter is not None
    assert adapter.method == "ert"


def test_get_qc_adapter_seismic():
    """Test getting Seismic QC adapter."""
    adapter = get_qc_adapter("seismic")
    assert adapter is not None
    assert adapter.method == "seismic"


def test_get_qc_adapter_unknown():
    """Test getting unknown adapter returns None."""
    adapter = get_qc_adapter("unknown_method")
    assert adapter is None


def test_robust_mean():
    """Test robust mean computation."""
    values = [1.0, 2.0, 3.0, 4.0, 5.0]
    result = robust_mean(values)
    assert result == 3.0


def test_robust_mean_empty():
    """Test robust mean with empty list."""
    result = robust_mean([])
    assert result is None


def test_robust_std():
    """Test robust standard deviation."""
    values = [1.0, 2.0, 3.0, 4.0, 5.0]
    result = robust_std(values)
    assert result is not None
    assert result > 0


def test_detect_outliers_mad():
    """Test outlier detection using MAD."""
    values = [1.0, 2.0, 3.0, 4.0, 5.0, 100.0]  # 100 is outlier
    outliers = detect_outliers_mad(values, threshold=3.0)
    assert len(outliers) > 0


def test_detect_outliers_zscore():
    """Test exact outlier index and threshold sensitivity using sample Z-scores."""
    small_sample = [1.0, 2.0, 3.0, 4.0, 5.0, 100.0]
    # The extreme value has sample Z-score about 2.04, not greater than 3.
    assert detect_outliers_zscore(small_sample, threshold=3.0) == []
    assert detect_outliers_zscore(small_sample, threshold=2.0) == [5]

    values = [1.0, 2.0, 3.0, 4.0, 5.0] * 3 + [100.0]
    # With 16 observations, the extreme value has sample Z-score about 3.74.
    assert detect_outliers_zscore(values, threshold=3.0) == [15]
    assert detect_outliers_zscore(values, threshold=4.0) == []


def test_check_missing_values():
    """Test missing value check."""
    values = [1.0, 2.0, None, 4.0, float("nan")]
    result = check_missing_values(values)
    assert result["has_missing"] is True
    assert result["missing"] > 0


def test_compute_basic_stats():
    """Test basic statistics computation."""
    values = [1.0, 2.0, 3.0, 4.0, 5.0]
    stats = compute_basic_stats(values)
    assert stats["count"] == 5
    assert stats["min"] == 1.0
    assert stats["max"] == 5.0
    assert stats["mean"] == 3.0


def test_serialize_qc_result():
    """Test QC result serialization."""
    result = {
        "method": "ert",
        "format": "syscal",
        "summary": "Test summary",
        "metrics": {"count": 10},
        "flags": [],
    }
    bytes_result = serialize_qc_result(result)
    assert isinstance(bytes_result, bytes)
    assert len(bytes_result) > 0
    
    # Should be valid JSON
    decoded = json.loads(bytes_result.decode("utf-8"))
    assert decoded["method"] == "ert"


def test_qc_flag():
    """Test QC flag creation."""
    flag = QCFlag(
        code="TEST_FLAG",
        severity=Severity.WARNING,
        message="Test message",
        evidence={"key": "value"},
    )
    assert flag.code == "TEST_FLAG"
    assert flag.severity == Severity.WARNING
    assert flag.message == "Test message"


def test_qc_metrics_structure():
    """Test QCMetrics structure."""
    metrics = QCMetrics(
        method="ert",
        format="syscal",
        detected={"method": "ert", "format": "syscal"},
        summary="Test summary",
        metrics={"count": 10},
        flags=[],
        recommendations=["Test recommendation"],
        provenance={"workflow": "test"},
    )
    assert metrics.method == "ert"
    assert metrics.format == "syscal"
    assert len(metrics.recommendations) == 1

