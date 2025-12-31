"""Tests for workflow dispatch system."""

import sys
from pathlib import Path
import pytest

# Add worker directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from worker.workflows import get_workflow_handler
from worker.contracts import WorkflowContext


def test_get_workflow_handler_known():
    """Test getting known workflow handler."""
    handler = get_workflow_handler("ert_qc")
    assert handler is not None
    assert callable(handler)


def test_get_workflow_handler_unknown():
    """Test getting unknown workflow fails safely."""
    with pytest.raises(ValueError, match="Unknown workflow"):
        get_workflow_handler("unknown_workflow")


def test_workflow_handler_signature():
    """Test workflow handler has correct signature."""
    handler = get_workflow_handler("ert_qc")
    
    # Create mock inputs
    payload = {
        "workflow_name": "ert_qc",
        "config": {},
    }
    run_row = {
        "id": "run123",
        "created_by": "user123",
        "workflow_name": "ert_qc",
        "config_hash": "hash123",
    }
    context = WorkflowContext(
        worker_id="worker1",
        engine_version="1.0.0",
        timestamps={},
    )
    
    # Handler should execute without error
    result = handler(payload, run_row, context)
    
    # Check result structure
    assert "status" in result
    assert "artifacts" in result
    assert result["status"] in ["succeeded", "failed"]
    assert isinstance(result["artifacts"], list)

