"""Tests for retry and backoff logic."""

import sys
from pathlib import Path
import pytest
import time
from unittest.mock import Mock, patch

# Add worker directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from worker.errors import classify_error, TransientError, PermanentError
from worker.retry import (
    should_retry,
    compute_backoff_delay,
    compute_next_run_at,
    retry_with_backoff,
)
import requests


def test_classify_error_transient():
    """Test error classification for transient errors."""
    timeout_error = requests.Timeout("Request timeout")
    is_transient, error_type = classify_error(timeout_error)
    assert is_transient is True
    assert error_type == "network_timeout"


def test_classify_error_permanent():
    """Test error classification for permanent errors."""
    validation_error = ValueError("Invalid input")
    is_transient, error_type = classify_error(validation_error)
    assert is_transient is False
    assert error_type == "validation_error"


def test_should_retry_transient():
    """Test should_retry for transient errors."""
    transient_error = TransientError("Network error")
    assert should_retry(transient_error, attempt=1, max_attempts=3) is True
    assert should_retry(transient_error, attempt=2, max_attempts=3) is True
    assert should_retry(transient_error, attempt=3, max_attempts=3) is False  # Max reached


def test_should_retry_permanent():
    """Test should_retry for permanent errors."""
    permanent_error = PermanentError("Validation error")
    assert should_retry(permanent_error, attempt=1, max_attempts=3) is False  # Never retry


def test_compute_backoff_delay():
    """Test backoff delay computation."""
    assert compute_backoff_delay(1) == 0.0  # No delay for first attempt
    assert compute_backoff_delay(2) == 10.0  # 10s for second attempt
    assert compute_backoff_delay(3) == 20.0  # 20s for third attempt (exponential)


def test_retry_with_backoff_success():
    """Test retry_with_backoff succeeds on first attempt."""
    def func():
        return "success"
    
    result = retry_with_backoff(func, max_attempts=3)
    assert result == "success"


def test_retry_with_backoff_transient_retry():
    """Test retry_with_backoff retries transient errors."""
    attempt_count = [0]
    
    def func():
        attempt_count[0] += 1
        if attempt_count[0] < 2:
            raise TransientError("Transient error")
        return "success"
    
    result = retry_with_backoff(func, max_attempts=3, base_delay=0.1)
    assert result == "success"
    assert attempt_count[0] == 2


def test_retry_with_backoff_permanent_fails_immediately():
    """Test retry_with_backoff fails immediately for permanent errors."""
    attempt_count = [0]
    
    def func():
        attempt_count[0] += 1
        raise PermanentError("Permanent error")
    
    with pytest.raises(PermanentError):
        retry_with_backoff(func, max_attempts=3)
    
    assert attempt_count[0] == 1  # Only one attempt


def test_retry_with_backoff_max_attempts():
    """Test retry_with_backoff stops after max attempts."""
    attempt_count = [0]
    
    def func():
        attempt_count[0] += 1
        raise TransientError("Transient error")
    
    with pytest.raises(TransientError):
        retry_with_backoff(func, max_attempts=3, base_delay=0.1)
    
    assert attempt_count[0] == 3  # All attempts exhausted

