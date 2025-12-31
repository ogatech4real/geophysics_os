"""Tests for contract validation."""

import pytest
import sys
from pathlib import Path

# Add worker directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from worker.contracts import (
    validate_workflow_payload,
    validate_artifact_spec,
    WorkflowPayload,
    ArtifactSpec,
)


def test_validate_workflow_payload_valid():
    """Test validation of valid workflow payload."""
    payload = {
        "workflow_name": "ert_qc",
        "workflow_version": "1.0.0",
        "run_id": "123e4567-e89b-12d3-a456-426614174000",
        "config": {"method": "ert"},
    }
    result = validate_workflow_payload(payload)
    assert result["workflow_name"] == "ert_qc"
    assert result["workflow_version"] == "1.0.0"


def test_validate_workflow_payload_missing_required():
    """Test validation fails when required field missing."""
    payload = {"config": {}}
    with pytest.raises(ValueError, match="workflow_name"):
        validate_workflow_payload(payload)


def test_validate_artifact_spec_valid():
    """Test validation of valid artifact spec."""
    spec = {
        "type": "qc_summary",
        "bucket": "artifacts",
        "path": "user123/run456/qc_summary.json",
        "content_type": "application/json",
        "bytes": b'{"test": "data"}',
        "metadata": {"key": "value"},
    }
    result = validate_artifact_spec(spec)
    assert result["type"] == "qc_summary"
    assert result["bytes"] == b'{"test": "data"}'


def test_validate_artifact_spec_missing_field():
    """Test validation fails when required field missing."""
    spec = {
        "type": "qc_summary",
        "bucket": "artifacts",
        # Missing path, content_type, bytes, metadata
    }
    with pytest.raises(ValueError):
        validate_artifact_spec(spec)


def test_validate_artifact_spec_wrong_bytes_type():
    """Test validation fails when bytes is not bytes."""
    spec = {
        "type": "qc_summary",
        "bucket": "artifacts",
        "path": "user123/run456/qc_summary.json",
        "content_type": "application/json",
        "bytes": "not bytes",  # Wrong type
        "metadata": {},
    }
    with pytest.raises(ValueError, match="bytes"):
        validate_artifact_spec(spec)

