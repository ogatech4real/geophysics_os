"""R09B1 regression checks for the actual ERT QC handoff."""
import hashlib
import json
from pathlib import Path
from unittest.mock import Mock, patch
from uuid import uuid4

from worker.contracts import WorkflowContext
from worker.importer import normalized_storage_path
from worker.workflows.ert_qc import handle_ert_qc


def fixture():
    run = {k: str(uuid4()) for k in ("id", "created_by", "workspace_id", "project_id", "dataset_id")}
    run.update(workflow_name="ert_qc", workflow_version="ert_qc@0.1.0", config={}, config_hash="a" * 64)
    payload = {"workflow_name": "ert_qc", "dataset_id": run["dataset_id"]}
    run["input_revision_id"] = run["dataset_id"]
    raw = (Path(__file__).parent / "fixtures" / "syscal_sample.csv").read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    path = f'{run["created_by"]}/{run["dataset_id"]}/{digest}/raw'
    row = {"dataset_id": run["dataset_id"], "snapshot_uri": f"supabase://datasets-input/{path}",
           "raw_sha256": digest, "size_bytes": len(raw), "method": "ert", "format": "csv",
           "source_filename": "sample.csv", "registration_version": "ert-input/v1"}
    return run, payload, row, path


context = WorkflowContext(worker_id="qa", engine_version="qa", timestamps={})


def test_real_ingestion_and_qc_with_mocked_storage():
    run, payload, row, path = fixture()
    raw = (Path(__file__).parent / "fixtures" / "syscal_sample.csv").read_bytes()
    with patch("requests.get", return_value=Mock(json=lambda: [row])) as lookup, \
         patch("worker.importer.download_from_storage", return_value=raw), \
         patch("worker.importer.upload_to_storage") as upload:
        result = handle_ert_qc(payload, run, context)
    assert result["status"] == "succeeded", result["errors"]
    params = lookup.call_args.kwargs["params"]
    for key in ("created_by", "workspace_id", "project_id"):
        assert params[key] == f"eq.{run[key]}"
    assert "raw_bucket" not in params["select"] and "raw_path" not in params["select"]
    summary = next(a for a in result["artifacts"] if a["type"] == "qc_summary")
    qc = json.loads(summary["bytes"])
    assert qc["provenance"]["input_revision_id"] == run["dataset_id"]
    assert qc["provenance"]["input_snapshot_uri"] == row["snapshot_uri"]
    assert qc["scientific_readiness"]["status"] == "qc_only"
    assert qc["scientific_readiness"]["required_observation_schema"] == "ert-observations/v1"
    assert qc["scientific_readiness"]["observation_contract_qualified"] is False
    assert qc["scientific_readiness"]["field_inversion_qualified"] is False
    assert summary["metadata"]["scientific_readiness"] == qc["scientific_readiness"]
    assert qc["metrics"]["measurement_count"] == 5
    assert qc["metrics"]["valid_resistivity_count"] == 5
    assert abs(qc["metrics"]["resistivity_stats"]["mean"] - 17.76) < 1e-6
    update = result["updates"]["dataset"]
    upload.assert_not_called()
    assert "normalized_uri" not in update
    assert update["raw_dataset_sha256"] == hashlib.sha256(raw).hexdigest()
    assert update["normalized_dataset_sha256"] == hashlib.sha256(update["normalized_bytes"]).hexdigest()
    plots = [a for a in result["artifacts"] if a["type"] == "qc_plot"]
    assert len(plots) == 3
    assert all(a["bytes"].startswith(b"\x89PNG\r\n\x1a\n") for a in plots)


def test_missing_or_conflicting_dataset_fails_without_io():
    run, payload, _, _ = fixture()
    with patch("requests.get") as lookup:
        assert handle_ert_qc(payload, {**run, "dataset_id": None}, context)["status"] == "failed"
        assert handle_ert_qc({**payload, "dataset_id": str(uuid4())}, run, context)["status"] == "failed"
        assert handle_ert_qc(payload, {**run, "input_revision_id": None}, context)["status"] == "failed"
        lookup.assert_not_called()


def test_foreign_or_nonsnapshot_reference_fails_before_download():
    run, payload, row, _ = fixture()
    for uri in (f"supabase://datasets-raw/{uuid4()}/sample.csv", f"supabase://artifacts/{run['created_by']}/sample.csv"):
        with patch("requests.get", return_value=Mock(json=lambda: [{**row, "snapshot_uri": uri}])), \
             patch("worker.workflows.ert_qc.run_ingestion") as ingestion:
            result = handle_ert_qc(payload, run, context)
            assert result["status"] == "failed"
            assert not result["artifacts"] and not result["updates"]
            ingestion.assert_not_called()


def test_normalized_path_contract_handles_root_and_project_prefixes():
    assert normalized_storage_path("user/file.csv", "dataset") == "user/dataset/normalized.json"
    assert normalized_storage_path("user/project/file.csv", "dataset") == "user/project/dataset/normalized.json"


def test_dataset_update_failure_cannot_mark_run_succeeded():
    import pytest
    from worker.main import process_job
    from worker.errors import PermanentError
    run, payload, _, _ = fixture()
    output = {"status": "succeeded", "artifacts": [], "errors": [],
              "updates": {"dataset": {"id": run["dataset_id"], "normalized_uri": "mock"}}}
    job = {"id": str(uuid4()), "run_id": run["id"], "payload": payload}
    with patch("worker.main.patch") as db_patch, \
         patch("worker.main.finish_workflow_job") as finish, \
         patch("worker.main.publish_workflow_outputs") as publish, \
         patch("worker.main.select_one", return_value=run), \
         patch("worker.main.execute_workflow", return_value=output), \
         patch("worker.main.get_required_artifacts", return_value=[]):
        with pytest.raises(PermanentError, match="hashes"):
            process_job(job, 1)
    db_patch.assert_not_called()
    publish.assert_not_called()
    finish.assert_called_once()
    assert finish.call_args.args[0:3] == (job["id"], 1, "failed")


def test_corrupt_snapshot_fails_before_detection_and_publication():
    run, payload, row, _ = fixture()
    with patch("requests.get", return_value=Mock(json=lambda: [row])), \
         patch("worker.importer.download_from_storage", return_value=b"changed bytes"), \
         patch("worker.importer.profile_file") as profiler, \
         patch("worker.importer.upload_to_storage") as upload:
        result = handle_ert_qc(payload, run, context)
    assert result["status"] == "failed"
    assert "hash or size mismatch" in result["errors"][0]
    assert not result["artifacts"] and not result["updates"]
    profiler.assert_not_called()
    upload.assert_not_called()


def test_snapshot_missing_fails_before_detection():
    run, payload, row, _ = fixture()
    with patch("requests.get", return_value=Mock(json=lambda: [row])), \
         patch("worker.importer.download_from_storage", side_effect=ValueError("missing")), \
         patch("worker.importer.profile_file") as profiler:
        result = handle_ert_qc(payload, run, context)
    assert result["status"] == "failed"
    assert not result["artifacts"] and not result["updates"]
    profiler.assert_not_called()


def test_verified_input_never_uses_ai_fallback(monkeypatch):
    from worker.importer import run_ingestion
    raw = b"invalid csv"
    monkeypatch.setenv("OPENAI_API_KEY", "local-test-only")
    with patch("worker.importer.download_from_storage", return_value=raw), \
         patch("worker.importer.profile_file", return_value={"overall_confidence": 0.4, "method": "ert", "format": "csv"}), \
         patch("worker.importer.parse_with_registry", side_effect=ValueError("bad CSV")), \
         patch("worker.parsers.ai_detector.detect_with_ai") as detect:
        result = run_ingestion({"dataset_id": "dataset", "raw_uri": "supabase://datasets-input/user/dataset/hash/raw",
            "expected_raw_sha256": hashlib.sha256(raw).hexdigest(), "expected_raw_size_bytes": len(raw),
            "source_filename": "example.csv", "deterministic_only": True, "defer_normalized_upload": True})
    assert result["status"] == "failed"
    detect.assert_not_called()


def test_orchestrator_fetches_authoritative_input_pin():
    from worker.main import process_job
    run, payload, _, _ = fixture()
    job = {"id": str(uuid4()), "run_id": run["id"], "payload": payload}
    failed = {"status": "failed", "artifacts": [], "updates": {}, "errors": ["qa stop"]}
    with patch("worker.main.select_one", return_value=run) as select, \
         patch("worker.main.execute_workflow", return_value=failed) as execute, \
         patch("worker.main.finish_workflow_job"):
        process_job(job, 1)
    assert "input_revision_id" in select.call_args.kwargs["columns"].split(",")
    assert execute.call_args.args[1]["input_revision_id"] == run["dataset_id"]
