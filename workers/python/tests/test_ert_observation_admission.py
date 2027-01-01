"""Native package admission through the authoritative ERT QC handler."""
import hashlib
import json
from pathlib import Path
from unittest.mock import Mock, patch
from uuid import uuid4

import pytest

from geophos_engine.ert_observation_package import (
    PACKAGE_SCHEMA_VERSION, load_ert_observation_package,
)
from worker.contracts import WorkflowContext
from worker.errors import TransientError
from worker.publication import stage_outputs
from worker.workflows.ert_qc import handle_ert_qc

EXAMPLE = (Path(__file__).resolve().parents[3] /
           "apps/web/nextjs-app/public/examples/ert-observation-package-v1.json")
CONTEXT = WorkflowContext(worker_id="test-worker", engine_version="test-engine", timestamps={})


def fixture(raw=None, format=PACKAGE_SCHEMA_VERSION, method="ert"):
    if raw is None:
        raw = EXAMPLE.read_bytes()
    run = {k: str(uuid4()) for k in ("id", "created_by", "workspace_id", "project_id", "dataset_id")}
    run.update(workflow_name="ert_qc", workflow_version="ert_qc@0.1.0",
               config={"format": "csv", "field_inversion_qualified": True}, config_hash="a"*64,
               input_revision_id=run["dataset_id"])
    payload = {"workflow_name": "ert_qc", "dataset_id": run["dataset_id"],
               "format": "csv", "field_inversion_qualified": True}
    digest = hashlib.sha256(raw).hexdigest()
    uri = f'supabase://datasets-input/{run["created_by"]}/{run["dataset_id"]}/{digest}/raw'
    revision = {"dataset_id": run["dataset_id"], "snapshot_uri": uri, "raw_sha256": digest,
                "size_bytes": len(raw), "method": method, "format": format,
                "source_filename": "example.json" if format.startswith("ert-observation") else "example.csv", "registration_version": "ert-input/v1"}
    return raw, run, payload, revision


def execute(run, payload, revision, raw):
    with patch("requests.get", return_value=Mock(json=lambda: [revision])) as lookup, \
         patch("worker.workflows.ert_observation_qc.download_from_storage", return_value=raw) as download, \
         patch("worker.workflows.ert_qc.run_ingestion") as legacy, \
         patch("worker.importer.upload_to_storage") as upload:
        result = handle_ert_qc(payload, run, CONTEXT)
    params = lookup.call_args.kwargs["params"]
    for key in ("workspace_id", "project_id", "created_by"):
        assert params[key] == f"eq.{run[key]}"
    legacy.assert_not_called()
    upload.assert_not_called()
    return result, download


def test_native_package_admission_is_pinned_exact_and_not_inversion():
    raw, run, payload, revision = fixture()
    result, download = execute(run, payload, revision, raw)
    download.assert_called_once_with(revision["snapshot_uri"], run["created_by"])
    assert result["status"] == "succeeded", result["errors"]
    assert len(result["artifacts"]) == 1
    artifact = result["artifacts"][0]
    assert artifact["type"] == "qc_summary"
    qc = json.loads(artifact["bytes"])
    readiness = qc["scientific_readiness"]
    assert readiness == artifact["metadata"]["scientific_readiness"]
    assert readiness["status"] == "observation_contract_admitted"
    assert readiness["observation_contract_qualified"] is True
    assert readiness["field_inversion_qualified"] is False
    assert readiness["acquisition_provenance_verified"] is False
    assert readiness["declared_data_origin"] == "synthetic"
    assert readiness["declared_uncertainty_method"] == "synthetic_model"
    assert qc["metrics"]["measurement_count"] == 5
    assert qc["metrics"]["unique_ordered_abmn_count"] == 4
    assert qc["metrics"]["referenced_electrode_count"] == 4
    assert qc["metrics"]["resistivity_stats"]["min"] == pytest.approx(100)
    assert qc["metrics"]["resistivity_stats"]["max"] == pytest.approx(100)
    update = result["updates"]["dataset"]
    assert update["id"] == run["dataset_id"]
    assert update["raw_dataset_sha256"] == revision["raw_sha256"]
    assert update["normalized_dataset_sha256"] == hashlib.sha256(update["normalized_bytes"]).hexdigest()
    assert qc["provenance"]["normalized_sha256"] == update["normalized_dataset_sha256"]
    assert qc["provenance"]["input_revision_id"] == run["input_revision_id"]
    assert qc["provenance"]["input_snapshot_uri"] == revision["snapshot_uri"]
    assert qc["provenance"]["parser_contract_version"] == PACKAGE_SCHEMA_VERSION
    assert load_ert_observation_package(update["normalized_bytes"]) == load_ert_observation_package(raw)
    assert "source_reference" not in qc and "acquisition" not in qc

    # Same registered input produces identical normalized bytes across runs.
    again, _ = execute({**run, "id": str(uuid4())}, payload, revision, raw)
    assert again["updates"]["dataset"]["normalized_bytes"] == update["normalized_bytes"]

    # Existing leased publication stages content under per-run hash paths.
    with patch("worker.publication.put_immutable") as put:
        manifest, published = stage_outputs(result, run, 1, Mock())
    assert len(manifest) == 1 and put.call_count == 2
    assert manifest[0]["metadata"]["scientific_readiness"] == readiness
    assert published["raw_dataset_sha256"] == revision["raw_sha256"]
    assert published["normalized_dataset_sha256"] == update["normalized_dataset_sha256"]
    assert published["normalized_uri"].endswith(f'/{run["id"]}/attempt-1/{update["normalized_dataset_sha256"]}/normalized.json')


@pytest.mark.parametrize("mutation", ["missing_sigma", "missing_source_reference", "malformed",
                                      "legacy_csv", "forged_qualification", "wrong_units", "negative_rho"])
def test_invalid_native_bytes_fail_without_legacy_fallback(mutation):
    data = json.loads(EXAMPLE.read_bytes())
    if mutation == "missing_sigma":
        del data["observation_document"]["observations"][0]["standard_deviation"]
    elif mutation == "missing_source_reference":
        del data["acquisition"]["source_reference"]
    elif mutation == "forged_qualification":
        data["field_inversion_qualified"] = True
    elif mutation == "wrong_units":
        data["observation_document"]["measurement_unit"] = "mV"
    elif mutation == "negative_rho":
        data["observation_document"]["observations"][0]["value"] *= -1
    raw = (b"{invalid" if mutation == "malformed" else b"a,b,m,n,rho\n1,4,2,3,100\n"
           if mutation == "legacy_csv" else json.dumps(data).encode())
    raw, run, payload, revision = fixture(raw)
    result, _ = execute(run, payload, revision, raw)
    assert result["status"] == "failed"
    assert "ERT_OBSERVATION_PACKAGE_INVALID" in result["errors"][0]
    assert not result["artifacts"] and not result["updates"]


def test_corrupt_native_snapshot_stops_before_decoder_and_publisher():
    raw, run, payload, revision = fixture()
    with patch("worker.workflows.ert_observation_qc.load_ert_observation_package") as decode:
        result, _ = execute(run, payload, revision, raw + b" ")
    decode.assert_not_called()
    assert result["status"] == "failed" and "hash or size mismatch" in result["errors"][0]
    assert not result["artifacts"] and not result["updates"]


@pytest.mark.parametrize("method,format", [("ert_ip", PACKAGE_SCHEMA_VERSION),
                                         ("ert", "ert-observation-package/v2")])
def test_wrong_method_or_version_never_downloads(method, format):
    raw, run, payload, revision = fixture(method=method, format=format)
    result, download = execute(run, payload, revision, raw)
    assert result["status"] == "failed"
    download.assert_not_called()
    assert not result["artifacts"] and not result["updates"]


def test_native_transient_storage_failure_remains_retryable():
    raw, run, payload, revision = fixture()
    with patch("requests.get", return_value=Mock(json=lambda: [revision])), \
         patch("worker.workflows.ert_observation_qc.download_from_storage", side_effect=TransientError("retry")):
        with pytest.raises(TransientError):
            handle_ert_qc(payload, run, CONTEXT)


def test_missing_native_snapshot_is_terminal():
    raw, run, payload, revision = fixture()
    with patch("requests.get", return_value=Mock(json=lambda: [revision])), \
         patch("worker.workflows.ert_observation_qc.download_from_storage", side_effect=ValueError("missing")):
        result = handle_ert_qc(payload, run, CONTEXT)
    assert result["status"] == "failed" and not result["artifacts"] and not result["updates"]


def test_legacy_format_cannot_be_promoted_by_payload_or_config():
    raw, run, payload, revision = fixture(format="csv")
    payload["format"] = PACKAGE_SCHEMA_VERSION
    run["config"]["format"] = PACKAGE_SCHEMA_VERSION
    with patch("requests.get", return_value=Mock(json=lambda: [revision])), \
         patch("worker.workflows.ert_qc.admit_ert_observation_package") as admit, \
         patch("worker.workflows.ert_qc.run_ingestion", return_value={"status":"failed","errors":["legacy"]}) as legacy:
        result = handle_ert_qc(payload, run, CONTEXT)
    assert result["status"] == "failed"
    legacy.assert_called_once()
    admit.assert_not_called()
