"""
Generic QC workflow handler.

Routes non-ERT workflows through universal QC pipeline.
"""

import json
import os
import uuid
import hashlib
from datetime import datetime, timezone
from typing import Dict, Any
from ..contracts import WorkflowResult, WorkflowContext
from ..qc import get_qc_adapter, serialize_qc_result
from .base import create_workflow_result, create_artifact_spec

WORKER_ID = os.environ.get("WORKER_ID", f"worker-{uuid.uuid4()}")

def now_iso() -> str:
    """Get current UTC timestamp as ISO string."""
    return datetime.now(timezone.utc).isoformat()

def sha256_bytes(b: bytes) -> str:
    """Compute SHA-256 hash of bytes."""
    return hashlib.sha256(b).hexdigest()


def handle_qc_generic(
    payload: Dict[str, Any],
    run_row: Dict[str, Any],
    context: WorkflowContext,
) -> WorkflowResult:
    """Generic QC workflow handler.
    
    Routes to appropriate QC adapter based on method.
    
    Args:
        payload: Job payload
        run_row: Run row from database
        context: Workflow context
        
    Returns:
        WorkflowResult with QC artifacts
    """
    user_id = run_row["created_by"]
    run_id = run_row["id"]
    
    # Determine method from payload or workflow name
    method = payload.get("method", "unknown")
    if method == "unknown":
        # Try to infer from workflow name
        workflow_name = run_row.get("workflow_name", "")
        if "seismic" in workflow_name.lower():
            method = "seismic"
        elif "gpr" in workflow_name.lower():
            method = "gpr"
        elif "mag" in workflow_name.lower() or "magnetics" in workflow_name.lower():
            method = "magnetics"
        elif "grav" in workflow_name.lower() or "gravity" in workflow_name.lower():
            method = "gravity"
        elif "em" in workflow_name.lower():
            method = "em"
    
    # Get QC adapter
    qc_adapter = get_qc_adapter(method)
    
    if not qc_adapter:
        # Create placeholder QC summary
        qc_data = {
            "method": method,
            "format": "unknown",
            "summary": f"No QC adapter available for method: {method}",
            "status": "not_supported",
        }
        qc_bytes = json.dumps(qc_data, indent=2, sort_keys=True).encode("utf-8")
        
        return create_workflow_result(
            status="succeeded",
            artifacts=[create_artifact_spec(
                artifact_type="qc_summary",
                bucket="artifacts",
                path=f"{user_id}/{run_id}/qc_summary/qc_summary.json",
                content=qc_bytes,
                content_type="application/json",
                metadata={
                    "content_type": "application/json",
                    "bytes": len(qc_bytes),
                    "workflow_name": run_row.get("workflow_name", "qc_generic"),
                    "worker_id": WORKER_ID,
                    "generated_at": now_iso(),
                },
            )],
        )
    
    # Get canonical data (placeholder - would come from ingestion)
    canonical = payload.get("canonical", {})
    detected = payload.get("detected", {"method": method, "format": "unknown"})
    
    # Build provenance
    provenance = {
        "workflow_name": run_row.get("workflow_name", "qc_generic"),
        "workflow_version": payload.get("workflow_version", "0.1.0"),
        "engine_version": context.engine_version,
        "config_hash": run_row.get("config_hash", ""),
        "worker_id": WORKER_ID,
        "timestamp": now_iso(),
    }
    
    # Compute QC metrics
    qc_metrics = qc_adapter.compute_metrics(
        canonical=canonical,
        detected=detected,
        provenance=provenance,
    )
    
    # Generate plots
    plot_specs = qc_adapter.generate_plots(
        canonical=canonical,
        metrics=qc_metrics,
    )
    
    # Get spatial metadata from canonical (if available)
    spatial_metadata = None
    dimensionality = "2d"  # Default for most methods
    
    if isinstance(canonical, dict):
        # Check for survey geometry (from Phase 0)
        if "survey" in canonical:
            survey = canonical["survey"]
            if isinstance(survey, dict):
                dimensionality = survey.get("dimensionality", "2d")
                spatial_metadata = {
                    "dimensionality": dimensionality,
                    "crs": survey.get("crs"),
                    "bounds": survey.get("bounds"),
                    "topology": survey.get("topology"),
                    "units": survey.get("units", "m"),
                }
        
        # For IP/ERT, default to 2d if not specified
        if method in ["ert", "ert_ip", "ip"] and not spatial_metadata:
            dimensionality = "2d"
            spatial_metadata = {"dimensionality": "2d"}
    
    # Serialize QC summary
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
    
    # Create artifacts
    artifacts = [
        create_artifact_spec(
            artifact_type="qc_summary",
            bucket="artifacts",
            path=f"{user_id}/{run_id}/qc_summary/qc_summary.json",
            content=qc_summary_bytes,
            content_type="application/json",
            metadata={
                "content_type": "application/json",
                "bytes": len(qc_summary_bytes),
                "workflow_name": run_row.get("workflow_name", "qc_generic"),
                "workflow_version": payload.get("workflow_version", "0.1.0"),
                "engine_version": context.engine_version,
                "config_hash": run_row.get("config_hash", ""),
                "worker_id": WORKER_ID,
                "generated_at": now_iso(),
            },
        )
    ]
    
    # Generate plot artifacts
    for plot_spec in plot_specs:
        plot_bytes = b""
        
        # Generate actual plots based on plot_spec name
        from ..qc.plotter import (
            plot_pseudosection,
            plot_chargeability_pseudosection,
            plot_coverage,
            plot_histogram,
            plot_decay_curve,
        )
        
        measurements = canonical.get("measurements", [])
        
        if plot_spec.name == "qc_plot_pseudosection":
            _, plot_bytes = plot_pseudosection(
                measurements,
                title=plot_spec.title,
            )
        elif plot_spec.name == "qc_plot_chargeability_pseudosection":
            _, plot_bytes = plot_chargeability_pseudosection(
                measurements,
                title=plot_spec.title,
            )
        elif plot_spec.name == "qc_plot_coverage":
            _, plot_bytes = plot_coverage(
                measurements,
                title=plot_spec.title,
            )
        elif plot_spec.name == "qc_plot_histogram" or plot_spec.name == "qc_plot_chargeability_histogram":
            # Extract values for histogram
            values = []
            if plot_spec.name == "qc_plot_chargeability_histogram":
                values = [
                    m.get("chargeability", 0.0)
                    for m in measurements
                    if m.get("chargeability", 0.0) > 0
                ]
            else:
                # Try to find resistivity or other values
                values = [
                    m.get("apparent_resistivity", 0.0)
                    for m in measurements
                    if m.get("apparent_resistivity", 0.0) > 0
                ]
            
            if values:
                _, plot_bytes = plot_histogram(
                    values,
                    title=plot_spec.title,
                )
        elif plot_spec.name == "qc_plot_decay_curve":
            # Find first decay curve
            for m in measurements:
                decay_data = m.get("decay_curve") or m.get("metadata", {}).get("decay_curve")
                if decay_data and isinstance(decay_data, dict):
                    time_points = decay_data.get("time", [])
                    voltage_values = decay_data.get("voltage", [])
                    if time_points and voltage_values:
                        _, plot_bytes = plot_decay_curve(
                            time_points,
                            voltage_values,
                            title=plot_spec.title,
                        )
                        break
        
        if plot_bytes:
            artifacts.append(create_artifact_spec(
                artifact_type="qc_plot",
                bucket="artifacts",
                path=f"{user_id}/{run_id}/plots/{plot_spec.name}.png",
                content=plot_bytes,
                content_type="image/png",
                metadata={
                    "plot_name": plot_spec.name,
                    "plot_title": plot_spec.title,
                    "workflow_name": run_row.get("workflow_name", "qc_generic"),
                    "dimensionality": dimensionality,  # NEW: Explicit dimensionality
                    "worker_id": WORKER_ID,
                    "generated_at": now_iso(),
                },
            ))
    
    return create_workflow_result(
        status="succeeded",
        artifacts=artifacts,
    )

