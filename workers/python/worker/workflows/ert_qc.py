"""
ERT QC workflow handler.

Uses the QC framework to compute metrics and generate plots.
"""

import json
import os
import uuid
import hashlib
from datetime import datetime, timezone
from typing import Dict, Any, List
from ..contracts import WorkflowResult, WorkflowContext, IngestionInput
from ..importer import run_ingestion
from ..qc import get_qc_adapter, serialize_qc_result
from ..qc.plotter import save_plot_to_bytes
from .base import create_workflow_result, create_artifact_spec

WORKER_ID = os.environ.get("WORKER_ID", f"worker-{uuid.uuid4()}")

def now_iso() -> str:
    """Get current UTC timestamp as ISO string."""
    return datetime.now(timezone.utc).isoformat()

def sha256_bytes(b: bytes) -> str:
    """Compute SHA-256 hash of bytes."""
    return hashlib.sha256(b).hexdigest()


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
    user_id = run_row["created_by"]
    run_id = run_row["id"]
    dataset_id = payload.get("dataset_id") or run_row.get("dataset_id")
    
    errors = []
    artifacts = []
    updates = {}
    
    # If dataset_id provided, run ingestion
    if dataset_id:
        # Get dataset row to fetch raw_uri
        import requests
        from ..config import SUPABASE_URL, SERVICE_ROLE_KEY
        REST = f"{SUPABASE_URL}/rest/v1"
        HEADERS = {
            "apikey": SERVICE_ROLE_KEY,
            "Authorization": f"Bearer {SERVICE_ROLE_KEY}",
            "Content-Type": "application/json",
        }
        
        # Fetch dataset row
        params = f"id=eq.{dataset_id}&select=id,raw_uri,method,format,raw_bucket,raw_path&limit=1"
        r = requests.get(f"{REST}/datasets?{params}", headers=HEADERS, timeout=30)
        r.raise_for_status()
        datasets = r.json()
        dataset_row = datasets[0] if datasets else None
        
        if not dataset_row:
            errors.append(f"Dataset {dataset_id} not found")
        else:
            # Prepare ingestion input
            ingestion_input = IngestionInput(
                dataset_id=dataset_id,
                raw_uri=dataset_row["raw_uri"],
                raw_bucket=dataset_row.get("raw_bucket", "datasets-raw"),
                raw_path=dataset_row.get("raw_path", ""),
                method=dataset_row.get("method", "ert"),
                format=dataset_row.get("format", "csv"),
                config=payload.get("config", {}),
            )
            
            # Run ingestion
            ingestion_output = run_ingestion(ingestion_input)
            
            if ingestion_output["status"] == "succeeded":
                # Get QC adapter
                method = ingestion_output["detected"]["method"]
                qc_adapter = get_qc_adapter(method)
                
                if not qc_adapter:
                    # Fallback to ERT adapter
                    qc_adapter = get_qc_adapter("ert")
                
                if qc_adapter:
                    # Build provenance
                    provenance = {
                        "workflow_name": run_row.get("workflow_name", "ert_qc"),
                        "workflow_version": payload.get("workflow_version", "0.1.0"),
                        "engine_version": context.engine_version,
                        "config_hash": run_row.get("config_hash", ""),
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
                    
                    qc_summary = {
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
                    qc_summary_hash = sha256_bytes(qc_summary_bytes)
                    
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
                            "workflow_name": run_row.get("workflow_name", "ert_qc"),
                            "workflow_version": payload.get("workflow_version", "0.1.0"),
                            "engine_version": context.engine_version,
                            "config_hash": run_row.get("config_hash", ""),
                            "dataset_id": dataset_id,
                            "raw_sha256": ingestion_output["raw_sha256"],
                            "normalized_sha256": ingestion_output["normalized_sha256"],
                            "worker_id": WORKER_ID,
                            "generated_at": now_iso(),
                        },
                    ))
                    
                    # Generate plot artifacts
                    for plot_spec in plot_specs:
                        # Re-generate plot (plots are generated in plotter)
                        # For now, we'll create placeholder plot bytes
                        # In production, plots would be generated here
                        from ..qc.plotter import (
                            plot_pseudosection,
                            plot_coverage,
                            plot_histogram,
                            plot_scatter,
                            plot_trace_preview,
                            plot_spectrum,
                        )
                        
                        plot_bytes = b""
                        canonical = ingestion_output["canonical"]
                        
                        if plot_spec.name == "qc_plot_pseudosection":
                            _, plot_bytes = plot_pseudosection(
                                canonical.get("measurements", []),
                                title=plot_spec.title,
                            )
                        elif plot_spec.name == "qc_plot_coverage":
                            _, plot_bytes = plot_coverage(
                                canonical.get("measurements", []),
                                title=plot_spec.title,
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
                                    title=plot_spec.title,
                                )
                        
                        if plot_bytes:
                            plot_hash = sha256_bytes(plot_bytes)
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
                                    "plot_title": plot_spec.title,
                                    "workflow_name": run_row.get("workflow_name", "ert_qc"),
                                    "dimensionality": dimensionality,  # NEW: Explicit dimensionality
                                    "worker_id": WORKER_ID,
                                    "generated_at": now_iso(),
                                },
                            ))
                    
                    # Prepare dataset updates
                    norm_path = f"{user_id}/{run_row.get('project_id', 'unknown')}/{dataset_id}/normalized.json"
                    norm_uri = f"supabase://datasets-norm/{norm_path}"
                    
                    updates["dataset"] = {
                        "id": dataset_id,
                        "normalized_uri": norm_uri,
                        "normalized_dataset_sha256": ingestion_output["normalized_sha256"],
                        "raw_dataset_sha256": ingestion_output["raw_sha256"],
                    }
                else:
                    errors.append("No QC adapter found for method")
            else:
                errors.extend(ingestion_output["errors"])
    else:
        # No dataset_id - create placeholder QC summary
        qc_data = {
            "type": "qc_summary",
            "generated_at": now_iso(),
            "worker_id": WORKER_ID,
            "workflow": "ert_qc",
            "status": "no_dataset",
            "message": "No dataset_id provided in payload",
        }
        
        qc_bytes = json.dumps(qc_data, indent=2, sort_keys=True).encode("utf-8")
        artifacts.append(create_artifact_spec(
            artifact_type="qc_summary",
            bucket="artifacts",
            path=f"{user_id}/{run_id}/qc_summary/qc_summary.json",
            content=qc_bytes,
            content_type="application/json",
            metadata={
                "content_type": "application/json",
                "bytes": len(qc_bytes),
                "workflow_name": run_row.get("workflow_name", "ert_qc"),
                "workflow_version": payload.get("workflow_version", "0.1.0"),
                "engine_version": context.engine_version,
                "config_hash": run_row.get("config_hash", ""),
                "worker_id": WORKER_ID,
                "generated_at": now_iso(),
            },
        ))
    
    return create_workflow_result(
        status="succeeded" if not errors else "failed",
        artifacts=artifacts,
        updates=updates,
        errors=errors,
    )
