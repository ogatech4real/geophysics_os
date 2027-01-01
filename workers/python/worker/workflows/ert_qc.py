"""
ERT QC workflow handler.

Uses the QC framework to compute metrics and generate plots.
"""

import os
import re
import uuid
from datetime import datetime, timezone
from typing import Dict, Any
from ..contracts import WorkflowResult, WorkflowContext, IngestionInput
from ..importer import run_ingestion
from ..utils.storage import parse_storage_uri
from ..utils.security import validate_storage_operation
from uuid import UUID
from ..qc import get_qc_adapter, serialize_qc_result
from .base import create_workflow_result, create_artifact_spec
from .ert_observation_qc import admit_ert_observation_package, PACKAGE_SCHEMA_VERSION

WORKER_ID = os.environ.get("WORKER_ID", f"worker-{uuid.uuid4()}")

def now_iso() -> str:
    """Get current UTC timestamp as ISO string."""
    return datetime.now(timezone.utc).isoformat()

def handle_ert_qc(
    payload: Dict[str, Any],
    run_row: Dict[str, Any],
    context: WorkflowContext,
) -> WorkflowResult:
    """ERT QC workflow handler.

    This handler:
    1. Calls importer to get canonical data
    2. Uses QC framework to compute metrics and generate plots
    3. Creates QC summary artifact and plot artifacts
    4. Returns updates for dataset table

    Args:
        payload: Job payload
        run_row: Run row from database
        context: Workflow context

    Returns:
        WorkflowResult with QC artifacts and dataset updates
    """
    def failed(message: str) -> WorkflowResult:
        return create_workflow_result(status="failed", artifacts=[], errors=[message])

    user_id = run_row["created_by"]
    run_id = run_row["id"]
    dataset_id = run_row.get("dataset_id")
    if not dataset_id:
        return failed("ERT QC requires a dataset linked to the run")
    if run_row.get("input_revision_id") != dataset_id:
        return failed("ERT QC requires a verified input revision")
    if payload.get("dataset_id") not in (None, dataset_id):
        return failed("Job dataset does not match run dataset")
    if payload.get("workflow_name") != run_row.get("workflow_name"):
        return failed("Job workflow does not match run workflow")
    # Service-role requests bypass RLS: bind every lookup to the trusted run.
    try:
        for value in (dataset_id, user_id, run_row.get("workspace_id"), run_row.get("project_id")):
            UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        return failed("ERT QC requires valid dataset, owner, workspace and project IDs")

    import requests
    from ..config import SUPABASE_URL, SERVICE_ROLE_KEY
    from ..supabase_headers import service_headers
    headers = service_headers(SERVICE_ROLE_KEY)
    response = requests.get(
        f"{SUPABASE_URL}/rest/v1/dataset_input_revisions",
        params={
            "dataset_id": f"eq.{dataset_id}",
            "workspace_id": f"eq.{run_row['workspace_id']}",
            "created_by": f"eq.{user_id}",
            "project_id": f"eq.{run_row['project_id']}",
            "select": "dataset_id,snapshot_uri,raw_sha256,size_bytes,method,format,source_filename,registration_version",
            "limit": 1,
        },
        headers=headers, timeout=30,
    )
    response.raise_for_status()
    rows = response.json()
    if not rows:
        return failed("Input revision not found in run project and tenant")
    dataset_row = rows[0]
    if dataset_row.get("method") not in ("ert", "ert_ip"):
        return failed("Dataset method is not ERT/IP")

    digest = dataset_row.get("raw_sha256")
    size = dataset_row.get("size_bytes")
    filename = dataset_row.get("source_filename")
    if (dataset_row.get("dataset_id") != dataset_id
            or dataset_row.get("registration_version") != "ert-input/v1"
            or not isinstance(dataset_row.get("format"), str)
            or not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest)
            or type(size) is not int or not 1 <= size <= 20 * 1024 * 1024
            or not isinstance(filename, str) or not filename or "/" in filename or "\\" in filename
            or filename in (".", "..")):
        return failed("Invalid verified input revision")
    expected_uri = f"supabase://datasets-input/{user_id}/{dataset_id}/{digest}/raw"
    if dataset_row.get("snapshot_uri") != expected_uri:
        return failed("Input snapshot URI is outside the run owner scope")
    raw_bucket, raw_path = parse_storage_uri(expected_uri)
    validate_storage_operation(raw_bucket, raw_path, user_id)

    # Only the immutable registration format selects this path. Neither a job
    # payload nor mutable dataset metadata may request scientific admission.
    if dataset_row["format"] == PACKAGE_SCHEMA_VERSION:
        if dataset_row["method"] != "ert" or not filename.lower().endswith(".json"):
            return failed("Native observation package requires DC ERT and JSON")
        return admit_ert_observation_package(run_row, context, dataset_row, expected_uri)
    if dataset_row["format"].startswith("ert-observation"):
        return failed("Unsupported native ERT observation package format")

    if dataset_row["format"] not in ("csv", "auto-detect", "syscal") or not filename.lower().endswith(".csv"):
        return failed("Input format not enabled for ERT QC release")

    ingestion_input = IngestionInput(
        dataset_id=dataset_id, raw_uri=expected_uri,
        raw_bucket=raw_bucket, raw_path=raw_path, method=dataset_row["method"],
        format=dataset_row["format"], config=run_row.get("config") or {},
        defer_normalized_upload=True, expected_raw_sha256=digest,
        expected_raw_size_bytes=size, source_filename=filename, deterministic_only=True,
    )
    ingestion_output = run_ingestion(ingestion_input)
    if ingestion_output["status"] != "succeeded":
        return create_workflow_result(status="failed", artifacts=[], errors=ingestion_output["errors"])
    errors = []
    artifacts = []
    updates = {}

    # Never dispatch a non-ERT method or succeed with a generic empty dataset.
    method = ingestion_output["detected"]["method"]
    canonical = ingestion_output["canonical"]
    if method not in ("ert", "ert_ip") or not canonical.get("measurements"):
        return failed("ERT QC requires parsed ERT/IP measurements")
    qc_adapter = get_qc_adapter(method)

    if qc_adapter:
        # Build provenance
        provenance = {
            "workflow_name": run_row.get("workflow_name", "ert_qc"),
            "workflow_version": run_row.get("workflow_version") or "ert_qc@0.1.0",
            "engine_version": context.engine_version,
            "config_hash": run_row.get("config_hash", ""),
            "input_revision_id": dataset_id,
            "input_registration_version": dataset_row["registration_version"],
            "input_snapshot_uri": expected_uri,
            "parser_contract_version": "ert-ingestion/v1",
            "canonical_schema_version": "ert-canonical/v1",
            "raw_sha256": ingestion_output["raw_sha256"],
            "normalized_sha256": ingestion_output["normalized_sha256"],
            "worker_id": WORKER_ID,
            "timestamp": now_iso(),
        }

        # Compute QC metrics
        qc_metrics = qc_adapter.compute_metrics(
            canonical=ingestion_output["canonical"],
            detected=ingestion_output["detected"],
            provenance=provenance,
        )

        # Generate plots
        plot_specs = qc_adapter.generate_plots(
            canonical=ingestion_output["canonical"],
            metrics=qc_metrics,
        )

        # Serialize QC summary
        # Get spatial metadata from canonical
        canonical_data = ingestion_output["canonical"]
        spatial_metadata = None
        dimensionality = "2d"  # Default for ERT

        if isinstance(canonical_data, dict) and "survey" in canonical_data:
            survey = canonical_data["survey"]
            if isinstance(survey, dict):
                dimensionality = survey.get("dimensionality", "2d")
                spatial_metadata = {
                    "dimensionality": dimensionality,
                    "crs": survey.get("crs"),
                    "bounds": survey.get("bounds"),
                    "topology": survey.get("topology"),
                    "units": survey.get("units", "m"),
                }

        # Legacy CSV/Excel canonical QC is not a solver-facing observation contract.
        # Verified input bytes and a successful QC run do not prove scientific admission.
        readiness = {
            "status": "qc_only",
            "required_observation_schema": "ert-observations/v1",
            "observation_contract_qualified": False,
            "field_inversion_qualified": False,
            "reason": "Legacy QC canonical data has not passed the explicit electrode, units and uncertainty contract.",
        }
        qc_summary = {
            "scientific_readiness": readiness,
            "method": qc_metrics.method,
            "format": qc_metrics.format,
            "detected": qc_metrics.detected,
            "summary": qc_metrics.summary,
            "metrics": qc_metrics.metrics,
            "flags": [
                {
                    "code": f.code,
                    "severity": f.severity.value,
                    "message": f.message,
                    "evidence": f.evidence,
                }
                for f in qc_metrics.flags
            ],
            "recommendations": qc_metrics.recommendations,
            "provenance": qc_metrics.provenance,
            "spatial": spatial_metadata or {"dimensionality": dimensionality},  # NEW: Explicit spatial metadata
        }

        qc_summary_bytes = serialize_qc_result(qc_summary)

        # Create QC summary artifact
        artifacts.append(create_artifact_spec(
            artifact_type="qc_summary",
            bucket="artifacts",
            path=f"{user_id}/{run_id}/qc_summary/qc_summary.json",
            content=qc_summary_bytes,
            content_type="application/json",
            metadata={
                "content_type": "application/json",
                "bytes": len(qc_summary_bytes),
                "scientific_readiness": readiness,
                "workflow_name": run_row.get("workflow_name", "ert_qc"),
                "workflow_version": run_row.get("workflow_version") or "ert_qc@0.1.0",
                "engine_version": context.engine_version,
                "config_hash": run_row.get("config_hash", ""),
                "dataset_id": dataset_id,
                "input_revision_id": dataset_id,
                "raw_sha256": ingestion_output["raw_sha256"],
                "normalized_sha256": ingestion_output["normalized_sha256"],
                "worker_id": WORKER_ID,
                "generated_at": now_iso(),
            },
        ))

        # Generate plot artifacts
        for plot_spec in plot_specs:
            # Render supported QC preview plots to actual PNG bytes.
            from ..qc.plotter import (
                plot_pseudosection,
                plot_coverage,
                plot_histogram,
            )

            plot_bytes = b""
            canonical = ingestion_output["canonical"]

            plot_title = plot_spec.title
            if plot_spec.name == "qc_plot_pseudosection":
                # This existing plot uses measurement index, not physical depth.
                plot_title = "Apparent resistivity by measurement (QC preview)"
                _, plot_bytes = plot_pseudosection(
                    canonical.get("measurements", []),
                    title=plot_title,
                )
            elif plot_spec.name == "qc_plot_coverage":
                _, plot_bytes = plot_coverage(
                    canonical.get("measurements", []),
                    title=plot_title,
                )
            elif plot_spec.name == "qc_plot_histogram":
                # Extract values for histogram
                values = []
                if canonical.get("measurements"):
                    values = [
                        m.get("apparent_resistivity", 0.0)
                        for m in canonical.get("measurements", [])
                        if m.get("apparent_resistivity", 0.0) > 0
                    ]
                if values:
                    _, plot_bytes = plot_histogram(
                        values,
                        title=plot_title,
                    )

            if plot_bytes:
                artifacts.append(create_artifact_spec(
                    artifact_type="qc_plot",
                    bucket="artifacts",
                    path=f"{user_id}/{run_id}/plots/{plot_spec.name}.png",
                    content=plot_bytes,
                    content_type="image/png",
                    metadata={
                        "content_type": "image/png",
                        "bytes": len(plot_bytes),
                        "plot_name": plot_spec.name,
                        "plot_title": plot_title,
                        "workflow_name": run_row.get("workflow_name", "ert_qc"),
                        "dimensionality": dimensionality,  # NEW: Explicit dimensionality
                        "worker_id": WORKER_ID,
                        "generated_at": now_iso(),
                    },
                ))

        # Prepare dataset updates
        updates["dataset"] = {
            "id": dataset_id,
            "normalized_bytes": ingestion_output["normalized_bytes"],
            "normalized_dataset_sha256": ingestion_output["normalized_sha256"],
            "raw_dataset_sha256": ingestion_output["raw_sha256"],
        }
    else:
        errors.append("No QC adapter found for method")
    return create_workflow_result(
        status="succeeded" if not errors else "failed",
        artifacts=artifacts,
        updates=updates,
        errors=errors,
    )
