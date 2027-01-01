"""
Storage utilities for downloading and uploading files.

Handles Supabase Storage operations with proper validation and error handling.
"""

import requests
from typing import Optional
from urllib.parse import quote
from .security import validate_bucket, normalize_path, validate_path_prefix
from ..config import SUPABASE_URL, SERVICE_ROLE_KEY
from ..supabase_headers import service_headers

STORAGE = f"{SUPABASE_URL}/storage/v1"

STORAGE_HEADERS = {
    **service_headers(SERVICE_ROLE_KEY),
}


def parse_storage_uri(uri: str) -> tuple[str, str]:
    """Parse Supabase storage URI into bucket and path.
    
    Args:
        uri: Storage URI (e.g., "supabase://datasets-raw/user123/file.csv")
        
    Returns:
        Tuple of (bucket, path)
        
    Raises:
        ValueError: If URI format is invalid
    """
    if not uri.startswith("supabase://"):
        raise ValueError(f"Invalid storage URI format: {uri}")
    
    parts = uri[11:].split("/", 1)  # Remove "supabase://" prefix
    if len(parts) != 2:
        raise ValueError(f"Invalid storage URI format: {uri}")
    
    bucket, path = parts
    return bucket, path


def download_from_storage(uri: str, user_id: str) -> bytes:
    """Download file from Supabase Storage.
    
    Args:
        uri: Storage URI (supabase://bucket/path)
        user_id: User ID for path validation
        
    Returns:
        File content as bytes
        
    Raises:
        ValueError: If validation fails
        requests.RequestException: If download fails
    """
    from ..errors import TransientError, PermanentError, classify_error
    
    bucket, path = parse_storage_uri(uri)
    
    # Validate bucket and path
    validate_bucket(bucket)
    validate_path_prefix(path, user_id)
    
    # Normalize path
    normalized_path = normalize_path(path)
    
    # Download from Storage
    url = f"{STORAGE}/object/{bucket}/{quote(normalized_path, safe='/')}"
    try:
        r = requests.get(url, headers=STORAGE_HEADERS, timeout=60)
        r.raise_for_status()
        return r.content
    except requests.RequestException as e:
        is_transient, _ = classify_error(e)
        if is_transient:
            raise TransientError(f"Storage download failed: {e}") from e
        else:
            raise PermanentError(f"Storage download failed: {e}") from e


def upload_to_storage(
    bucket: str,
    path: str,
    content: bytes,
    content_type: str = "application/json",
    user_id: Optional[str] = None,
) -> None:
    """Upload file to Supabase Storage.
    
    Args:
        bucket: Storage bucket
        path: Storage path
        content: File content
        content_type: MIME type
        user_id: User ID for validation (optional if already validated)
        
    Raises:
        ValueError: If validation fails
        TransientError: If upload fails transiently
        PermanentError: If upload fails permanently
    """
    from ..errors import TransientError, PermanentError, classify_error
    
    # Only the trusted registration endpoint writes scientific input snapshots.
    if bucket == "datasets-input":
        raise ValueError("Verified input snapshots are read-only for workflow writers")
    # Validate bucket
    validate_bucket(bucket)
    
    # Validate path if user_id provided
    if user_id:
        validate_path_prefix(path, user_id)
    
    # Normalize path
    normalized_path = normalize_path(path)
    
    # Upload
    url = f"{STORAGE}/object/{bucket}/{quote(normalized_path, safe='/')}"
    headers = {
        **STORAGE_HEADERS,
        "Content-Type": content_type,
        "x-upsert": "true",
    }
    
    try:
        r = requests.post(url, headers=headers, data=content, timeout=60)
        if r.status_code >= 400:
            # Try PUT fallback
            r2 = requests.put(url, headers=headers, data=content, timeout=60)
            r2.raise_for_status()
    except requests.RequestException as e:
        is_transient, _ = classify_error(e)
        if is_transient:
            raise TransientError(f"Storage upload failed: {e}") from e
        else:
            raise PermanentError(f"Storage upload failed: {e}") from e

