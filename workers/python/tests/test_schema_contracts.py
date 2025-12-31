"""Tests for schema contract validation."""

import sys
from pathlib import Path
import pytest

# Add worker directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from worker.contracts import (
    validate_workflow_payload,
    validate_artifact_spec,
)
from worker.errors import ValidationError


def test_workflow_payload_validation_success():
    """Test successful workflow payload validation."""
    payload = {
        "workflow_name": "ert_qc",
        "config": {"method": "ert"},
    }
    
    result = validate_workflow_payload(payload)
    assert result["workflow_name"] == "ert_qc"


def test_workflow_payload_validation_missing_required():
    """Test workflow payload validation fails for missing required field."""
    payload = {
        "config": {"method": "ert"},
        # Missing workflow_name
    }
    
    with pytest.raises(ValueError, match="workflow_name"):
        validate_workflow_payload(payload)


def test_artifact_spec_validation_success():
    """Test successful artifact spec validation."""
    spec = {
        "type": "qc_summary",
        "bucket": "artifacts",
        "path": "user123/run456/qc_summary.json",
        "content_type": "application/json",
        "bytes": b'{"test": "data"}',
        "metadata": {},
    }
    
    result = validate_artifact_spec(spec)
    assert result["type"] == "qc_summary"


def test_artifact_spec_validation_missing_field():
    """Test artifact spec validation fails for missing field."""
    spec = {
        "type": "qc_summary",
        "bucket": "artifacts",
        # Missing path, content_type, bytes, metadata
    }
    
    with pytest.raises(ValueError):
        validate_artifact_spec(spec)


def test_artifact_spec_validation_wrong_type():
    """Test artifact spec validation fails for wrong type."""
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

