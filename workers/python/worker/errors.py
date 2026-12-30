"""
Error classification and handling.

Classifies errors as transient or permanent for retry logic.
"""

from typing import Optional, Dict, Any
import requests
import traceback


class GeophysicsOSError(Exception):
    """Base exception for Geophysics OS errors."""
    pass


class TransientError(GeophysicsOSError):
    """Transient error that should be retried."""
    pass


class PermanentError(GeophysicsOSError):
    """Permanent error that should not be retried."""
    pass


class NetworkError(TransientError):
    """Network-related transient error."""
    pass


class StorageError(TransientError):
    """Storage-related transient error."""
    pass


class ValidationError(PermanentError):
    """Schema validation error (permanent)."""
    pass


class ContractViolationError(PermanentError):
    """Contract violation error (permanent)."""
    pass


class MissingResourceError(PermanentError):
    """Missing resource error (permanent)."""
    pass


def classify_error(error: Exception) -> tuple[bool, str]:
    """Classify error as transient or permanent.

    Args:
        error: Exception to classify

    Returns:
        Tuple of (is_transient, error_type)
    """
    # Network errors (transient)
    if isinstance(error, (requests.Timeout, requests.ConnectionError)):
        return True, "network_timeout"

    if isinstance(error, requests.HTTPError):
        status_code = getattr(error.response, "status_code", None)
        if status_code in [429, 503, 502, 504]:  # Rate limit, service unavailable
            return True, "http_transient"
        if status_code in [400, 401, 403, 404]:  # Client errors (usually permanent)
            return False, "http_client_error"
        if isinstance(status_code, int) and status_code >= 500:  # Server errors (transient)
            return True, "http_server_error"

    # Storage errors
    if isinstance(error, StorageError):
        return True, "storage_error"

    # Validation errors (permanent)
    if isinstance(error, (ValidationError, ValueError, TypeError)):
        return False, "validation_error"

    # Contract violations (permanent)
    if isinstance(error, ContractViolationError):
        return False, "contract_violation"

    # Missing resources (permanent)
    if isinstance(error, (MissingResourceError, KeyError, FileNotFoundError)):
        return False, "missing_resource"

    # Honor explicitly classified exceptions after preserving the specific
    # labels above. In particular, a generic PermanentError must not fall
    # through to the unknown-transient fallback.
    if isinstance(error, PermanentError):
        return False, "permanent_error"
    if isinstance(error, TransientError):
        return True, "transient_error"

    # Default: preserve the existing bounded-retry policy for unknown errors.
    return True, "unknown_transient"


def create_error_report(
    error: Exception,
    context: Dict[str, Any],
) -> Dict[str, Any]:
    """Create structured error report.

    Args:
        error: Exception that occurred
        context: Context information (workflow, dataset_id, etc.)

    Returns:
        Structured error report dictionary
    """
    is_transient, error_type = classify_error(error)

    # Sanitize stack trace (remove sensitive paths if needed)
    stack_trace = traceback.format_exc()

    return {
        "error_class": error.__class__.__name__,
        "error_type": error_type,
        "is_transient": is_transient,
        "message": str(error),
        "stack_trace": stack_trace,
        "context": context,
    }

