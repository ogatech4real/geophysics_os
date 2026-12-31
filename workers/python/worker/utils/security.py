"""
Security utilities for worker operations.

Enforces bucket allowlist, path normalization, and validation rules.
"""

import urllib.parse
from typing import List

# Allowed storage buckets (non-negotiable)
ALLOWED_BUCKETS = ["datasets-raw", "datasets-norm", "artifacts", "datasets-input"]


def validate_bucket(bucket: str) -> None:
    """Validate that bucket is in allowlist.
    
    Args:
        bucket: Bucket name to validate
        
    Raises:
        ValueError: If bucket is not in allowlist
    """
    if bucket not in ALLOWED_BUCKETS:
        raise ValueError(f"Bucket '{bucket}' not allowed. Allowed buckets: {ALLOWED_BUCKETS}")


def normalize_path(path: str) -> str:
    """Normalize storage path to prevent traversal attacks.
    
    Args:
        path: Raw path string
        
    Returns:
        Normalized path
        
    Raises:
        ValueError: If path contains traversal patterns
    """
    # Remove traversal patterns
    if ".." in path:
        raise ValueError("Path contains traversal pattern '..'")
    
    # Remove double slashes
    path = path.replace("//", "/")
    
    # Remove leading/trailing slashes
    path = path.strip("/")
    
    return path


def validate_path_prefix(path: str, user_id: str) -> None:
    """Validate that path starts with user_id prefix.
    
    Args:
        path: Path to validate
        user_id: Expected user ID prefix
        
    Raises:
        ValueError: If path doesn't start with user_id/
    """
    # Normalize path first
    normalized = normalize_path(path)
    
    # Decode URL encoding
    decoded = urllib.parse.unquote(normalized)
    
    # Check prefix
    expected_prefix = f"{user_id}/"
    if not decoded.startswith(expected_prefix):
        raise ValueError(
            f"Path must start with '{expected_prefix}'. Got: {decoded}"
        )


def validate_storage_operation(bucket: str, path: str, user_id: str) -> None:
    """Validate complete storage operation (bucket + path).
    
    Args:
        bucket: Bucket name
        path: Storage path
        user_id: User ID for path validation
        
    Raises:
        ValueError: If validation fails
    """
    validate_bucket(bucket)
    validate_path_prefix(path, user_id)

