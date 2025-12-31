"""Tests for security utilities."""

import sys
from pathlib import Path
import pytest

# Add worker directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from worker.utils.security import (
    validate_bucket,
    normalize_path,
    validate_path_prefix,
    validate_storage_operation,
)


def test_validate_bucket_allowed():
    """Test validation of allowed buckets."""
    validate_bucket("artifacts")
    validate_bucket("datasets-raw")
    validate_bucket("datasets-norm")


def test_validate_bucket_not_allowed():
    """Test validation rejects disallowed buckets."""
    with pytest.raises(ValueError, match="not allowed"):
        validate_bucket("malicious-bucket")


def test_normalize_path_valid():
    """Test normalization of valid paths."""
    path = "user123/run456/file.json"
    result = normalize_path(path)
    assert result == "user123/run456/file.json"


def test_normalize_path_removes_double_slash():
    """Test normalization removes double slashes."""
    path = "user123//run456/file.json"
    result = normalize_path(path)
    assert result == "user123/run456/file.json"


def test_normalize_path_rejects_traversal():
    """Test normalization rejects traversal patterns."""
    with pytest.raises(ValueError, match="traversal"):
        normalize_path("user123/../malicious/file.json")


def test_validate_path_prefix_valid():
    """Test path prefix validation with valid path."""
    validate_path_prefix("user123/run456/file.json", "user123")


def test_validate_path_prefix_invalid():
    """Test path prefix validation rejects wrong prefix."""
    with pytest.raises(ValueError, match="must start with"):
        validate_path_prefix("other_user/run456/file.json", "user123")


def test_validate_path_prefix_url_encoded():
    """Test path prefix validation after URL decoding."""
    # URL-encoded path should still be validated
    encoded = "user123%2Frun456%2Ffile.json"
    validate_path_prefix(encoded, "user123")


def test_validate_storage_operation_valid():
    """Test complete storage operation validation."""
    validate_storage_operation("artifacts", "user123/run456/file.json", "user123")


def test_validate_storage_operation_invalid_bucket():
    """Test storage operation validation rejects invalid bucket."""
    with pytest.raises(ValueError, match="not allowed"):
        validate_storage_operation("bad-bucket", "user123/file.json", "user123")


def test_validate_storage_operation_invalid_path():
    """Test storage operation validation rejects invalid path."""
    with pytest.raises(ValueError, match="must start with"):
        validate_storage_operation("artifacts", "other_user/file.json", "user123")

