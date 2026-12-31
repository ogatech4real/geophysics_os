"""
Contracts for Geophysics OS worker system.

Defines TypedDict schemas for all data structures used in the worker pipeline.
These contracts ensure type safety and clear interfaces between components.
"""

from typing import TypedDict, Literal, Optional, Any, Dict, List
from dataclasses import dataclass


# ============================================================================
# Workflow Contracts
# ============================================================================

class WorkflowPayload(TypedDict, total=False):
    """Payload structure for workflow jobs."""
    workflow_name: str
    workflow_version: str
    run_id: str
    workspace_id: str
    created_by: str
    config: Dict[str, Any]
    dataset_id: Optional[str]
    method: Optional[str]
    format: Optional[str]
    raw_uri: Optional[str]


class ArtifactSpec(TypedDict):
    """Specification for an artifact to be created."""
    type: str
    bucket: str
    path: str
    content_type: str
    bytes: bytes
    metadata: Dict[str, Any]


class WorkflowResult(TypedDict):
    """Result returned by a workflow handler."""
    status: Literal["succeeded", "failed"]
    artifacts: List[ArtifactSpec]
    updates: Dict[str, Any]  # For run/dataset updates
    errors: List[str]  # Non-fatal errors


# ============================================================================
# Ingestion Contracts
# ============================================================================

class _IngestionOptions(TypedDict, total=False):
    defer_normalized_upload: bool
    expected_raw_sha256: str
    expected_raw_size_bytes: int
    source_filename: str
    deterministic_only: bool


class IngestionInput(_IngestionOptions):
    """Input for the ingestion pipeline."""
    dataset_id: str
    raw_uri: str
    raw_bucket: str
    raw_path: str
    method: str
    format: str
    config: Dict[str, Any]


class IngestionOutput(TypedDict):
    """Output from the ingestion pipeline."""
    raw_sha256: str
    normalized_bytes: bytes
    normalized_sha256: str
    canonical: Dict[str, Any]
    detected: Dict[str, Any]
    status: Literal["succeeded", "failed"]
    errors: List[str]


# ============================================================================
# Context Contracts
# ============================================================================

@dataclass
class WorkflowContext:
    """Context passed to workflow handlers."""
    worker_id: str
    engine_version: str
    timestamps: Dict[str, str]  # created_at, started_at, etc.


# ============================================================================
# Validation Helpers
# ============================================================================

def validate_workflow_payload(payload: Dict[str, Any]) -> WorkflowPayload:
    """Validate and normalize workflow payload."""
    if not isinstance(payload, dict):
        raise ValueError("Payload must be a dictionary")
    
    if "workflow_name" not in payload:
        raise ValueError("Payload missing required field: workflow_name")
    
    return WorkflowPayload(
        workflow_name=payload["workflow_name"],
        workflow_version=payload.get("workflow_version", ""),
        run_id=payload.get("run_id", ""),
        workspace_id=payload.get("workspace_id", ""),
        created_by=payload.get("created_by", ""),
        config=payload.get("config", {}),
        dataset_id=payload.get("dataset_id"),
        method=payload.get("method"),
        format=payload.get("format"),
        raw_uri=payload.get("raw_uri"),
    )


def validate_artifact_spec(spec: Dict[str, Any]) -> ArtifactSpec:
    """Validate artifact specification."""
    required_fields = ["type", "bucket", "path", "content_type", "bytes", "metadata"]
    for field in required_fields:
        if field not in spec:
            raise ValueError(f"Artifact spec missing required field: {field}")
    
    if not isinstance(spec["bytes"], bytes):
        raise ValueError("Artifact spec 'bytes' must be bytes")
    
    return ArtifactSpec(
        type=spec["type"],
        bucket=spec["bucket"],
        path=spec["path"],
        content_type=spec["content_type"],
        bytes=spec["bytes"],
        metadata=spec["metadata"],
    )

