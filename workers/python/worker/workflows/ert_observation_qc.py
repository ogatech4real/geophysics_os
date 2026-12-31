"""Admit a native ERT observation package from a verified input revision.

Called only after the ERT QC handler binds the immutable snapshot to the
authoritative run and tenant. Legacy parser and QC geometry heuristics are
intentionally bypassed. No inversion or physical resolution is inferred.
"""
from datetime import datetime, timezone
import json

from geophos_engine.ert_observations import SCHEMA_VERSION
from geophos_engine.ert_observation_package import (
    PACKAGE_SCHEMA_VERSION, load_ert_observation_package,
)

from ..errors import TransientError
from ..utils import sha256_bytes
from ..utils.storage import download_from_storage
from .base import create_artifact_spec, create_workflow_result


def admit_ert_observation_package(run, context, revision, expected_uri):
    def failed(message):
        return create_workflow_result("failed", [], errors=[message])

    if revision["method"] != "ert" or revision["format"] != PACKAGE_SCHEMA_VERSION:
        return failed("Native observation package requires DC ERT and the explicit package format")
    try:
        content = download_from_storage(expected_uri, run["created_by"])
    except TransientError:
        raise
    except Exception:
        return failed("Verified native observation snapshot download failed")

    digest = sha256_bytes(content)
    if digest != revision["raw_sha256"] or len(content) != revision["size_bytes"]:
        return failed("Verified input snapshot hash or size mismatch")
    try:
        package = load_ert_observation_package(content)
        normalized = package.to_json_bytes()
    except ValueError as error:
        # Field names / validation reason only; no document contents or raw data
        # are attached to a failed publication.
        return failed(f"ERT_OBSERVATION_PACKAGE_INVALID: {str(error)[:300]}")

    normalized_digest = sha256_bytes(normalized)
    obs = package.observations
    rows = obs.observations
    used_ids = {identifier for row in rows for identifier in row.electrode_ids}
    readiness = {
        "status": "observation_contract_admitted",
        "required_observation_schema": SCHEMA_VERSION,
        "package_schema": PACKAGE_SCHEMA_VERSION,
        "observation_contract_qualified": True,
        "field_inversion_qualified": False,
        "acquisition_provenance_verified": False,
        "declared_data_origin": package.data_origin,
        "declared_uncertainty_method": package.uncertainty_method,
        "reason": "Explicit observation geometry, units and per-row uncertainty passed admission; "
                  "acquisition accuracy, uncertainty adequacy and field inversion remain unqualified.",
    }
    provenance = {
        "workflow_name": run["workflow_name"],
        "workflow_version": run.get("workflow_version") or "ert_qc@0.1.0",
        "engine_version": context.engine_version,
        "config_hash": run["config_hash"],
        "input_revision_id": revision["dataset_id"],
        "input_registration_version": revision["registration_version"],
        "input_snapshot_uri": expected_uri,
        "parser_contract_version": PACKAGE_SCHEMA_VERSION,
        "canonical_schema_version": PACKAGE_SCHEMA_VERSION,
        "observation_schema_version": SCHEMA_VERSION,
        "raw_sha256": digest,
        "normalized_sha256": normalized_digest,
        "worker_id": context.worker_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    summary = {
        "method": "ert",
        "format": PACKAGE_SCHEMA_VERSION,
        "detected": {"method": "ert", "format": PACKAGE_SCHEMA_VERSION,
                     "basis": "declared_format_and_strict_schema_validation"},
        "summary": f"Admitted {len(rows)} explicit DC ERT observations; no field inversion performed.",
        "scientific_readiness": readiness,
        "metrics": {
            "measurement_count": len(rows),
            "valid_resistivity_count": len(rows),
            "electrode_count": len(obs.electrodes),
            "referenced_electrode_count": len(used_ids),
            "unique_ordered_abmn_count": len({row.electrode_ids for row in rows}),
            "resistivity_stats": {
                "min": min(row.apparent_resistivity_ohm_m for row in rows),
                "max": max(row.apparent_resistivity_ohm_m for row in rows),
                "unit": "ohm_m",
            },
            "transfer_resistance_std_ohm": {
                "min": min(obs.standard_deviation_ohm),
                "max": max(obs.standard_deviation_ohm),
            },
        },
        "flags": [
            {"code": "ACQUISITION_DECLARATIONS_UNVERIFIED", "severity": "warning",
             "message": "Acquisition and uncertainty references are supplied declarations, not independently verified."},
            {"code": "FIELD_INVERSION_DISABLED", "severity": "info",
             "message": "Observation admission is not subsurface inversion qualification."},
        ],
        "recommendations": ["Review acquisition and uncertainty references before any scientific interpretation."],
        "spatial": {"dimensionality": "2.5d", "units": "m",
                    "axis_convention": "x_horizontal_z_elevation_positive_up"},
        "provenance": provenance,
    }
    summary_bytes = json.dumps(summary, sort_keys=True, separators=(",", ":"),
                               allow_nan=False).encode("utf-8")
    artifact = create_artifact_spec(
        artifact_type="qc_summary", bucket="artifacts",
        path=f'{run["created_by"]}/{run["id"]}/qc_summary/qc_summary.json',
        content=summary_bytes, content_type="application/json",
        metadata={
            "scientific_readiness": readiness, "workflow_name": run["workflow_name"],
            "workflow_version": provenance["workflow_version"],
            "engine_version": context.engine_version, "worker_id": context.worker_id,
            "generated_at": provenance["timestamp"], "config_hash": run["config_hash"],
            "dataset_id": revision["dataset_id"], "input_revision_id": revision["dataset_id"],
            "raw_sha256": digest, "normalized_sha256": normalized_digest,
        },
    )
    # The existing leased atomic publisher verifies and references normalized
    # bytes by hash. No standalone writes, mutable qualification flags or
    # new database privileges are needed.
    return create_workflow_result("succeeded", [artifact], updates={"dataset": {
        "id": revision["dataset_id"], "normalized_bytes": normalized,
        "normalized_dataset_sha256": normalized_digest, "raw_dataset_sha256": digest,
    }})
