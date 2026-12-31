"""Fail-closed ERT inversion boundary.

The retired legacy handler substituted synthetic observations for registered
field datasets and used an unqualified spatial solver. Do not re-enable it
by changing only the enqueue/worker/publication allowlists. Its historical
implementation remains available in Git at the R09B.2B checkpoint.
"""
from typing import Any, Dict

from ..contracts import WorkflowContext, WorkflowResult
from .base import create_workflow_result


def handle_ert_inversion(
    payload: Dict[str, Any],
    run_row: Dict[str, Any],
    context: WorkflowContext,
) -> WorkflowResult:
    """Reject direct dispatch before reading data, solving or staging outputs.

    Neither a client flag nor supplied observations, geometry, dimensionality
    or dataset ID can qualify a research backend. A new observed-data handler
    may replace this guard only after the R09C scientific and revision gates.
    """
    return create_workflow_result(
        status="failed",
        artifacts=[],
        updates={},
        errors=[
            "ERT_INVERSION_NOT_QUALIFIED: field-data ERT inversion is disabled "
            "pending scientific validation and immutable dataset revision contracts."
        ],
    )
