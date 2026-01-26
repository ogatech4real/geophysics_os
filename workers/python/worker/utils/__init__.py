"""Utility modules for worker."""

import hashlib


def sha256_bytes(b: bytes) -> str:
    """Compute SHA-256 hash of bytes.
    
    Args:
        b: Bytes to hash
        
    Returns:
        Hexadecimal string representation of the hash
    """
    return hashlib.sha256(b).hexdigest()

