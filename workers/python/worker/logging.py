"""
Structured logging for Geophysics OS worker.

Provides JSON-structured logging with traceability.
"""

import json
import os
import sys
import time
from datetime import datetime, timezone
from typing import Dict, Any, Optional
import traceback


WORKER_ID = os.environ.get("WORKER_ID", "unknown")


class StructuredLogger:
    """Structured JSON logger."""
    
    def __init__(self, worker_id: str = None):
        self.worker_id = worker_id or WORKER_ID
    
    def _log(
        self,
        level: str,
        event: str,
        job_id: Optional[str] = None,
        run_id: Optional[str] = None,
        workflow_name: Optional[str] = None,
        attempts: Optional[int] = None,
        duration_ms: Optional[float] = None,
        error: Optional[Exception] = None,
        **kwargs,
    ) -> None:
        """Internal logging method.
        
        Args:
            level: Log level (info, warning, error, debug)
            event: Event name (e.g., "job_locked", "artifact_uploaded")
            job_id: Job ID
            run_id: Run ID
            workflow_name: Workflow name
            attempts: Number of attempts
            duration_ms: Duration in milliseconds
            error: Exception (if any)
            **kwargs: Additional fields
        """
        log_entry = {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "level": level,
            "worker_id": self.worker_id,
            "event": event,
        }
        
        if job_id:
            log_entry["job_id"] = job_id
        if run_id:
            log_entry["run_id"] = run_id
        if workflow_name:
            log_entry["workflow_name"] = workflow_name
        if attempts is not None:
            log_entry["attempts"] = attempts
        if duration_ms is not None:
            log_entry["duration_ms"] = round(duration_ms, 2)
        
        if error:
            log_entry["error"] = {
                "class": error.__class__.__name__,
                "message": str(error),
                "type": type(error).__name__,
            }
        
        # Add any additional fields
        log_entry.update(kwargs)
        
        # Output as JSON
        print(json.dumps(log_entry), file=sys.stderr)
    
    def info(
        self,
        event: str,
        job_id: Optional[str] = None,
        run_id: Optional[str] = None,
        workflow_name: Optional[str] = None,
        **kwargs,
    ) -> None:
        """Log info event."""
        self._log("info", event, job_id, run_id, workflow_name, **kwargs)
    
    def warning(
        self,
        event: str,
        job_id: Optional[str] = None,
        run_id: Optional[str] = None,
        workflow_name: Optional[str] = None,
        **kwargs,
    ) -> None:
        """Log warning event."""
        self._log("warning", event, job_id, run_id, workflow_name, **kwargs)
    
    def error(
        self,
        event: str,
        error: Exception,
        job_id: Optional[str] = None,
        run_id: Optional[str] = None,
        workflow_name: Optional[str] = None,
        **kwargs,
    ) -> None:
        """Log error event."""
        self._log("error", event, job_id, run_id, workflow_name, error=error, **kwargs)
    
    def debug(
        self,
        event: str,
        job_id: Optional[str] = None,
        run_id: Optional[str] = None,
        workflow_name: Optional[str] = None,
        **kwargs,
    ) -> None:
        """Log debug event."""
        self._log("debug", event, job_id, run_id, workflow_name, **kwargs)
    
    def heartbeat(self) -> None:
        """Emit periodic heartbeat log."""
        self.info("heartbeat")


# Global logger instance
_logger = StructuredLogger()


def get_logger() -> StructuredLogger:
    """Get global logger instance.
    
    Returns:
        StructuredLogger instance
    """
    return _logger

