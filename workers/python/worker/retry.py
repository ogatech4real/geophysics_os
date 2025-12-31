"""
Retry and backoff logic.

Implements exponential backoff and attempt budget management.
"""

import time
from typing import Callable, Any, Optional, Dict
from datetime import datetime, timezone, timedelta
from .errors import classify_error, TransientError, PermanentError


def compute_backoff_delay(attempt: int, base_delay: float = 10.0) -> float:
    """Compute exponential backoff delay.
    
    Args:
        attempt: Attempt number (1-indexed)
        base_delay: Base delay in seconds
        
    Returns:
        Delay in seconds
    """
    if attempt == 1:
        return 0.0  # No delay for first attempt
    elif attempt == 2:
        return base_delay  # 10s for second attempt
    else:
        # Exponential: base_delay * 2^(attempt-2)
        return base_delay * (2 ** (attempt - 2))


def should_retry(
    error: Exception,
    attempt: int,
    max_attempts: int,
) -> bool:
    """Determine if operation should be retried.
    
    Args:
        error: Exception that occurred
        attempt: Current attempt number
        max_attempts: Maximum number of attempts
        
    Returns:
        True if should retry, False otherwise
    """
    if attempt >= max_attempts:
        return False
    
    is_transient, _ = classify_error(error)
    return is_transient


def retry_with_backoff(
    func: Callable,
    max_attempts: int = 3,
    base_delay: float = 10.0,
    context: Optional[Dict[str, Any]] = None,
) -> Any:
    """Execute function with retry and exponential backoff.
    
    Args:
        func: Function to execute
        max_attempts: Maximum number of attempts
        base_delay: Base delay for backoff
        context: Optional context for error reporting
        
    Returns:
        Function result
        
    Raises:
        Last exception if all attempts fail
    """
    last_error = None
    
    for attempt in range(1, max_attempts + 1):
        try:
            return func()
        except Exception as e:
            last_error = e
            
            if not should_retry(e, attempt, max_attempts):
                # Permanent error or max attempts reached
                raise
            
            # Compute delay and wait
            delay = compute_backoff_delay(attempt, base_delay)
            if delay > 0:
                time.sleep(delay)
    
    # All attempts exhausted
    raise last_error


def compute_next_run_at(attempt: int, base_delay: float = 10.0) -> str:
    """Compute next_run_at timestamp for job queue.
    
    Args:
        attempt: Current attempt number
        base_delay: Base delay in seconds
        
    Returns:
        ISO timestamp string for next run
    """
    delay = compute_backoff_delay(attempt, base_delay)
    next_time = datetime.now(timezone.utc) + timedelta(seconds=delay)
    return next_time.isoformat()

