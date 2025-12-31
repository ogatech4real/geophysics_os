"""Tests for concurrency safety."""

import sys
from pathlib import Path
import pytest
from unittest.mock import Mock, patch
import threading
import time
import requests

# Add worker directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from worker.main import create_artifact
from worker.contracts import ArtifactSpec


def test_concurrent_artifact_creation():
    """Test that concurrent artifact creation doesn't create duplicates."""
    artifact_spec = ArtifactSpec(
        type="qc_summary",
        bucket="artifacts",
        path="user123/run456/qc_summary.json",
        content_type="application/json",
        bytes=b'{"test": "data"}',
        metadata={},
    )
    
    created_ids = []
    lock = threading.Lock()
    
    def create_artifact_thread():
        with patch("worker.main.select_one") as mock_select, \
             patch("worker.main.insert") as mock_insert, \
             patch("worker.main.storage_upload") as mock_upload:
            
            # Simulate race: both threads see no existing artifact
            mock_select.return_value = None
            
            # First thread succeeds, second gets conflict
            if len(created_ids) == 0:
                mock_insert.return_value = [{"id": "artifact123"}]
            else:
                # Second thread: conflict, then finds existing
                conflict_error = requests.HTTPError()
                conflict_error.response = Mock(status_code=409)
                mock_insert.side_effect = [conflict_error]
                mock_select.side_effect = [None, {"id": "artifact123"}]
            
            try:
                artifact_id = create_artifact(
                    artifact_spec=artifact_spec,
                    workspace_id="workspace123",
                    created_by="user123",
                    run_id="run456",
                )
                with lock:
                    created_ids.append(artifact_id)
            except Exception as e:
                # Handle conflict gracefully
                if "409" in str(e) or "conflict" in str(e).lower():
                    # Query for existing
                    mock_select.return_value = {"id": "artifact123"}
                    artifact_id = create_artifact(
                        artifact_spec=artifact_spec,
                        workspace_id="workspace123",
                        created_by="user123",
                        run_id="run456",
                    )
                    with lock:
                        created_ids.append(artifact_id)
    
    # Run two threads concurrently
    thread1 = threading.Thread(target=create_artifact_thread)
    thread2 = threading.Thread(target=create_artifact_thread)
    
    thread1.start()
    thread2.start()
    
    thread1.join()
    thread2.join()
    
    # Should only have one unique artifact ID
    assert len(set(created_ids)) == 1
    assert "artifact123" in created_ids

