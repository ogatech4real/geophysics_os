"""R09B.2A: claim completion, retry safety and fail-closed publication."""
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
import requests

from worker import main
from worker.contracts import IngestionInput
from worker.errors import PermanentError, TransientError
from worker.importer import run_ingestion


RUN = {"id": "run", "created_by": "owner", "workspace_id": "workspace",
       "workflow_name": "ert_qc", "dataset_id": "dataset"}
JOB = {"id": "job", "run_id": "run", "payload": {"workflow_name": "ert_qc"}}


def result(status="succeeded", artifacts=None, errors=None):
    return {"status": status, "artifacts": artifacts or [], "errors": errors or [], "updates": {}}


@pytest.mark.parametrize("attempt", [1, 2, 3])
def test_transient_error_requeues_with_delay_then_stops(attempt):
    with patch("worker.main.select_one", return_value=RUN), \
         patch("worker.main.execute_workflow", side_effect=TransientError("temporary storage outage")), \
         patch("worker.main.finish_workflow_job") as finish, \
         patch("worker.main.stage_outputs") as persist:
        before = datetime.now(timezone.utc)
        with pytest.raises(TransientError if attempt < 3 else PermanentError):
            main.process_job({**JOB, "attempts": attempt}, attempt)
    persist.assert_not_called()
    finish.assert_called_once()
    job_id, number, status, error, next_at = finish.call_args.args
    assert (job_id, number) == ("job", attempt)
    assert "temporary storage outage" in error
    if attempt < 3:
        assert status == "queued"
        delay = (datetime.fromisoformat(next_at) - before).total_seconds()
        assert delay >= 10 * attempt - 0.1
    else:
        assert status == "failed" and next_at is None


def test_permanent_input_failure_never_requeues():
    with patch("worker.main.select_one", return_value=RUN), \
         patch("worker.main.execute_workflow", side_effect=PermanentError("invalid input")), \
         patch("worker.main.finish_workflow_job") as finish:
        with pytest.raises(PermanentError):
            main.process_job({**JOB, "attempts": 1}, 1)
    assert finish.call_args.args[2] == "failed"
    assert finish.call_args.args[4] is None


def test_failed_result_cannot_publish_even_if_handler_returns_artifacts():
    with patch("worker.main.select_one", return_value=RUN), \
         patch("worker.main.execute_workflow", return_value=result("failed", [{"type": "qc_summary"}], ["invalid"])), \
         patch("worker.main.stage_outputs") as persist, \
         patch("worker.main.finish_workflow_job") as finish:
        main.process_job(JOB, 1)
    persist.assert_not_called()
    assert finish.call_args.args[2:] == ("failed", "invalid", None)


def test_optional_artifact_failure_prevents_false_success():
    workflow = result(artifacts=[{"type": "qc_summary"}, {"type": "qc_plot"}])
    with patch("worker.main.select_one", return_value=RUN), \
         patch("worker.main.execute_workflow", return_value=workflow), \
         patch("worker.main.get_required_artifacts", return_value=["qc_summary"]), \
         patch("worker.main.stage_outputs", side_effect=PermanentError("qc_plot failed")), \
         patch("worker.main.publish_workflow_outputs") as publish, \
         patch("worker.main.finish_workflow_job") as finish:
        with pytest.raises(PermanentError):
            main.process_job(JOB, 1)
    publish.assert_not_called()
    assert finish.call_args.args[2] == "failed"
    assert "qc_plot" in finish.call_args.args[3]


def test_transient_staging_failure_can_retry_under_a_new_attempt():
    with patch("worker.main.select_one", return_value=RUN), \
         patch("worker.main.execute_workflow", return_value=result(artifacts=[{"type": "qc_summary"}])), \
         patch("worker.main.get_required_artifacts", return_value=["qc_summary"]), \
         patch("worker.main.stage_outputs", side_effect=TransientError("unknown stage outcome")), \
         patch("worker.main.publish_workflow_outputs") as publish, \
         patch("worker.main.finish_workflow_job") as finish:
        with pytest.raises(TransientError):
            main.process_job(JOB, 1)
    publish.assert_not_called()
    assert finish.call_args.args[2] == "queued"


def test_ambiguous_completion_never_reexecutes_or_downgrades_success():
    with patch("worker.main.select_one", return_value=RUN), \
         patch("worker.main.execute_workflow", return_value=result()) as execute, \
         patch("worker.main.get_required_artifacts", return_value=[]), \
         patch("worker.main.stage_outputs", return_value=([], None)), \
         patch("worker.main.publish_workflow_outputs", side_effect=TransientError("lost completion response")) as publish, \
         patch("worker.main.finish_workflow_job") as finish, \
         patch("worker.main.patch") as db_patch:
        with pytest.raises(TransientError):
            main.process_job(JOB, 1)
    execute.assert_called_once()
    publish.assert_called_once_with("job", 1, [], None)
    finish.assert_not_called()
    db_patch.assert_not_called()


def test_completion_http_retry_replays_exactly_same_transition():
    response = Mock()
    response.json.return_value = True
    with patch("worker.main.requests.post", side_effect=[requests.Timeout("response lost"), response]) as post:
        main.finish_workflow_job("job", 1, "failed", "invalid")
    assert post.call_count == 2
    assert post.call_args_list[0] == post.call_args_list[1]
    body = post.call_args.kwargs["json"]
    assert body["p_job_id"] == "job" and body["p_attempt"] == 1
    assert body["p_worker_id"] == main.WORKER_ID and body["p_status"] == "failed"


def test_stale_claim_rejection_not_retried():
    response = Mock()
    response.json.return_value = False
    with patch("worker.main.requests.post", return_value=response) as post:
        with pytest.raises(PermanentError, match="no longer current"):
            main.finish_workflow_job("job", 1, "failed", "obsolete")
    post.assert_called_once()


@pytest.mark.parametrize("error", [TransientError("temporary"), PermanentError("invalid")])
def test_workflow_dispatch_preserves_explicit_error_class(error):
    with patch("worker.main.get_workflow_handler", return_value=Mock(side_effect=error)):
        with pytest.raises(type(error)):
            main.execute_workflow(JOB["payload"], RUN)


@pytest.mark.parametrize("stage", ["download", "upload"])
def test_ingestion_preserves_transient_storage_failure(stage):
    raw = (Path(__file__).parent / "fixtures/syscal_sample.csv").read_bytes()
    input_data = IngestionInput(dataset_id="dataset", raw_uri="supabase://datasets-raw/user/project/sample.csv",
                                raw_bucket="datasets-raw", raw_path="user/project/sample.csv",
                                method="ert", format="csv", config={})
    with patch("worker.importer.download_from_storage",
               side_effect=TransientError("network") if stage == "download" else None,
               return_value=raw), \
         patch("worker.importer.upload_to_storage",
               side_effect=TransientError("network") if stage == "upload" else None):
        with pytest.raises(TransientError):
            run_ingestion(input_data)
