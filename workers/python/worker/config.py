"""
Configuration management with validation.

Centralizes environment variable access and provides startup validation.
"""

import os
import re
from pathlib import Path
import uuid
from typing import Optional


def get_required_env(key: str) -> str:
    """Get required environment variable or raise clear error.
    
    Args:
        key: Environment variable name
        
    Returns:
        Environment variable value
        
    Raises:
        RuntimeError: If environment variable is not set
    """
    value = os.environ.get(key)
    if not value:
        raise RuntimeError(
            f"Required environment variable '{key}' is not set. "
            f"Please set it before starting the worker. "
            f"See docs/ENV_VARIABLES.md for configuration instructions."
        )
    return value


def get_optional_env(key: str, default: str) -> str:
    """Get optional environment variable with default.
    
    Args:
        key: Environment variable name
        default: Default value if not set
        
    Returns:
        Environment variable value or default
    """
    return os.environ.get(key, default)


def validate_environment() -> None:
    """Validate all required environment variables at startup.
    
    Raises:
        RuntimeError: If any required variable is missing
    """
    try:
        # Validate required variables
        get_required_env("SUPABASE_URL")
        get_required_env("SUPABASE_SERVICE_ROLE_KEY")
        
        # Optional variables (will use defaults if not set)
        get_optional_env("WORKER_ID", f"worker-{uuid.uuid4()}")
        get_optional_env("WORKER_VERSION", "0.1.0")
        get_optional_env("ENGINE_VERSION", "dev")
        
        # OPENAI_API_KEY is optional (only needed for AI fallback)
        # Don't fail if not set - AI features will be disabled
        
    except RuntimeError:
        raise
    except Exception as e:
        raise RuntimeError(f"Environment validation failed: {e}") from e


# Centralized configuration
SUPABASE_URL = get_required_env("SUPABASE_URL").rstrip("/")
SERVICE_ROLE_KEY = get_required_env("SUPABASE_SERVICE_ROLE_KEY")
WORKER_ID = get_optional_env("WORKER_ID", f"worker-{uuid.uuid4()}")
# A built release image records its exact source commit. Runtime environment
# variables cannot falsely override that provenance.
_revision_file = Path(__file__).resolve().parent.parent / "release-revision.txt"
RELEASE_REVISION = _revision_file.read_text(encoding="ascii").strip() if _revision_file.is_file() else None
if RELEASE_REVISION is not None and not re.fullmatch(r"[0-9a-f]{40}", RELEASE_REVISION):
    raise RuntimeError("Invalid embedded release revision")
WORKER_VERSION = RELEASE_REVISION or get_optional_env("WORKER_VERSION", "0.1.0")
ENGINE_VERSION = RELEASE_REVISION or get_optional_env("ENGINE_VERSION", "dev")

