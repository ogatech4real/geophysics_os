"""
Base workflow handler utilities.

Common functionality for all workflow handlers.
"""

from typing import Dict, Any, List
from ..contracts import WorkflowResult, ArtifactSpec, WorkflowContext, Literal


def create_workflow_result(
    status: Literal["succeeded", "failed"],
    artifacts: List[ArtifactSpec],
    updates: Dict[str, Any] = None,
    errors: List[str] = None,
) -> WorkflowResult:
    """Create a WorkflowResult.
    
    Args:
        status: Workflow status
        artifacts: List of artifacts to create
        updates: Updates to apply to run/dataset
        errors: Non-fatal errors
        
    Returns:
        WorkflowResult
    """
    return WorkflowResult(
        status=status,
        artifacts=artifacts or [],
        updates=updates or {},
        errors=errors or [],
    )


def create_artifact_spec(
    artifact_type: str,
    bucket: str,
    path: str,
    content: bytes,
    content_type: str,
    metadata: Dict[str, Any],
) -> ArtifactSpec:
    """Create an ArtifactSpec.
    
    Args:
        artifact_type: Artifact type (e.g., "qc_summary")
        bucket: Storage bucket
        path: Storage path
        content: Artifact content bytes
        content_type: MIME type
        metadata: Artifact metadata
        
    Returns:
        ArtifactSpec
    """
    return ArtifactSpec(
        type=artifact_type,
        bucket=bucket,
        path=path,
        content_type=content_type,
        bytes=content,
        metadata=metadata,
    )

