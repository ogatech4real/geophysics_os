"""Tests for timestamp handling."""

import sys
from pathlib import Path
import re
from datetime import datetime, timezone

# Add worker directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from worker.main import now_iso


def test_now_iso_format():
    """Test that now_iso() returns ISO format timestamp."""
    timestamp = now_iso()
    
    # Should be ISO 8601 format
    iso_pattern = r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}\+\d{2}:\d{2}$"
    assert re.match(iso_pattern, timestamp) is not None


def test_now_iso_not_now_string():
    """Test that now_iso() does not return literal 'now()' string."""
    timestamp = now_iso()
    assert timestamp != "now()"
    assert "now()" not in timestamp


def test_now_iso_utc():
    """Test that now_iso() returns UTC timestamp."""
    timestamp = now_iso()
    
    # Parse and verify it's UTC
    dt = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    assert dt.tzinfo == timezone.utc or dt.tzinfo.utcoffset(dt).total_seconds() == 0

