"""Tests for idempotency and concurrency."""

import sys
from pathlib import Path
import pytest
from unittest.mock import Mock, patch, MagicMock
import requests

# Add worker directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from worker.main import create_artifact
from worker.contracts import ArtifactSpec


def test_artifact_idempotency_same_content():
    """Test that creating same artifact twice produces same ID."""
    artifact_spec = ArtifactSpec(
        type="qc_summary",
        bucket="artifacts",
        path="user123/run456/qc_summary.json",
        content_type="application/json",
        bytes=b'{"test": "data"}',
        metadata={},
    )
    
    with patch("worker.main.select_one") as mock_select, \
         patch("worker.main.insert") as mock_insert, \
         patch("worker.main.storage_upload") as mock_upload:
        
        # First call: no existing artifact
        mock_select.return_value = None
        mock_insert.return_value = [{"id": "artifact123"}]
        
        artifact_id_1 = create_artifact(
            artifact_spec=artifact_spec,
            workspace_id="workspace123",
            created_by="user123",
            run_id="run456",
        )
        
        # Second call: existing artifact found
        mock_select.return_value = {"id": "artifact123"}
        
        artifact_id_2 = create_artifact(
            artifact_spec=artifact_spec,
            workspace_id="workspace123",
            created_by="user123",
            run_id="run456",
        )
        
        # Should return same ID
        assert artifact_id_1 == artifact_id_2 == "artifact123"
        
        # Insert should only be called once
        assert mock_insert.call_count == 1


def test_artifact_concurrency_race_condition():
    """Test that concurrent artifact creation handles race conditions."""
    artifact_spec = ArtifactSpec(
        type="qc_summary",
        bucket="artifacts",
        path="user123/run456/qc_summary.json",
        content_type="application/json",
        bytes=b'{"test": "data"}',
        metadata={},
    )
    
    with patch("worker.main.select_one") as mock_select, \
         patch("worker.main.insert") as mock_insert, \
         patch("worker.main.storage_upload") as mock_upload:
        
        # Simulate race condition: first select finds nothing, insert fails with 409
        mock_select.return_value = None
        
        # First insert attempt fails with conflict
        conflict_error = requests.HTTPError()
        conflict_error.response = Mock(status_code=409)
        mock_insert.side_effect = [conflict_error, None]
        
        # Second select finds existing artifact
        mock_select.side_effect = [None, {"id": "artifact123"}]
        
        artifact_id = create_artifact(
            artifact_spec=artifact_spec,
            workspace_id="workspace123",
            created_by="user123",
            run_id="run456",
        )
        
        # Should return existing artifact ID
        assert artifact_id == "artifact123"


def test_artifact_different_content_creates_different():
    """Test that different content creates different artifacts."""
    spec1 = ArtifactSpec(
        type="qc_summary",
        bucket="artifacts",
        path="user123/run456/qc_summary.json",
        content_type="application/json",
        bytes=b'{"test": "data1"}',
        metadata={},
    )
    
    spec2 = ArtifactSpec(
        type="qc_summary",
        bucket="artifacts",
        path="user123/run456/qc_summary.json",
        content_type="application/json",
        bytes=b'{"test": "data2"}',
        metadata={},
    )
    
    with patch("worker.main.select_one") as mock_select, \
         patch("worker.main.insert") as mock_insert, \
         patch("worker.main.storage_upload") as mock_upload:
        
        mock_select.return_value = None
        mock_insert.side_effect = [
            [{"id": "artifact1"}],
            [{"id": "artifact2"}],
        ]
        
        id1 = create_artifact(spec1, "workspace123", "user123", "run456")
        id2 = create_artifact(spec2, "workspace123", "user123", "run456")
        
        # Should create different artifacts
        assert id1 != id2
        assert mock_insert.call_count == 2

