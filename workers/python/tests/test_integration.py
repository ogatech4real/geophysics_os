"""Integration tests with mocked Supabase calls."""

import sys
from pathlib import Path
import pytest
from unittest.mock import Mock, patch

# Add worker directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from worker.main import execute_workflow, create_artifact, check_required_artifacts
from worker.contracts import ArtifactSpec, WorkflowContext


@patch("worker.main.select_one")
@patch("worker.main.insert")
@patch("worker.main.storage_upload")
def test_create_artifact_integration(mock_upload, mock_insert, mock_select):
    """Test artifact creation with mocked Supabase calls."""
    # Mock: no existing artifact
    mock_select.return_value = None
    
    # Mock: insert returns artifact
    mock_insert.return_value = [{"id": "artifact123"}]
    
    artifact_spec = ArtifactSpec(
        type="qc_summary",
        bucket="artifacts",
        path="user123/run456/qc_summary.json",
        content_type="application/json",
        bytes=b'{"test": "data"}',
        metadata={},
    )
    
    artifact_id = create_artifact(
        artifact_spec=artifact_spec,
        workspace_id="workspace123",
        created_by="user123",
        run_id="run456",
    )
    
    assert artifact_id == "artifact123"
    mock_upload.assert_called_once()
    mock_insert.assert_called_once()


@patch("worker.main.select")
def test_check_required_artifacts_all_present(mock_select):
    """Test checking required artifacts when all present."""
    mock_select.return_value = [
        {"type": "qc_summary"},
        {"type": "qc_plot"},
    ]
    
    result = check_required_artifacts("run123", ["qc_summary", "qc_plot"])
    assert result is True


@patch("worker.main.select")
def test_check_required_artifacts_missing(mock_select):
    """Test checking required artifacts when some missing."""
    mock_select.return_value = [
        {"type": "qc_summary"},
    ]
    
    result = check_required_artifacts("run123", ["qc_summary", "qc_plot"])
    assert result is False


@patch("worker.main.get_workflow_handler")
def test_execute_workflow_integration(mock_get_handler):
    """Test workflow execution with mocked handler."""
    # Mock handler
    mock_handler = Mock(return_value={
        "status": "succeeded",
        "artifacts": [],
        "updates": {},
        "errors": [],
    })
    mock_get_handler.return_value = mock_handler

    payload = {"workflow_name": "ert_qc", "config": {}}
    run_row = {
        "id": "run123",
        "created_by": "user123",
        "workflow_name": "ert_qc",
        "config_hash": "hash123",
        "created_at": "2024-01-01T00:00:00Z",
    }

    result = execute_workflow(payload, run_row)

    assert result["status"] == "succeeded"
    mock_get_handler.assert_called_once_with("ert_qc")
    mock_handler.assert_called_once()
    validated_payload, passed_run, context = mock_handler.call_args.args
    assert validated_payload["workflow_name"] == "ert_qc"
    assert validated_payload["config"] == payload["config"]
    assert passed_run == run_row
    assert isinstance(context, WorkflowContext)
    assert context.timestamps["created_at"] == run_row["created_at"]
    assert result == mock_handler.return_value

