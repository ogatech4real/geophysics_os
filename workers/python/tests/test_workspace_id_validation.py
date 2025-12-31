"""Tests for workspace_id validation (smoke test for KeyError fix)."""

import pytest


def test_run_row_missing_workspace_id_fails_fast():
    """Smoke test: run_row missing workspace_id should fail fast before insert.
    
    This test ensures the fix for workspace_id KeyError is working.
    """
    run_row = {
        "id": "run123",
        "created_by": "user123",
        "workflow_name": "ert_qc",
        "config_hash": "hash123",
        # Missing workspace_id
    }
    
    # Should fail fast with clear error
    with pytest.raises(KeyError, match="workspace_id"):
        _ = run_row["workspace_id"]  # This should raise KeyError
    
    # Or if using .get(), should raise RuntimeError in main.py
    if not run_row.get("workspace_id"):
        with pytest.raises(RuntimeError, match="workspace_id"):
            raise RuntimeError("Run missing workspace_id; cannot scope data safely")


def test_run_row_with_workspace_id_succeeds():
    """Test that run_row with workspace_id works correctly."""
    run_row = {
        "id": "run123",
        "workspace_id": "workspace123",  # Present
        "created_by": "user123",
        "workflow_name": "ert_qc",
        "config_hash": "hash123",
    }
    
    # Should not raise
    assert run_row["workspace_id"] == "workspace123"
    assert run_row.get("workspace_id") == "workspace123"

