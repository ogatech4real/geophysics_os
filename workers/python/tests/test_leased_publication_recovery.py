"""R09B.2B fault-injection checks for the active publication path."""
from threading import Event
from unittest.mock import Mock, patch
from uuid import uuid4

import pytest
import requests

from worker import main, publication
from worker.errors import PermanentError, TransientError
from worker.utils import sha256_bytes


def fixture():
    run = {k: str(uuid4()) for k in ("id", "created_by", "workspace_id", "dataset_id")}
    run["workflow_name"] = "ert_qc"
    artifact = {"bucket": "artifacts", "type": "qc_summary",
                "path": f"{run['created_by']}/{run['id']}/qc_summary/summary.json",
                "bytes": b'{"qc": 1}', "content_type": "application/json", "metadata": {}}
    data = b'{"normalized": 1}'
    result = {"status": "succeeded", "errors": [], "artifacts": [artifact],
              "updates": {"dataset": {"id": run["dataset_id"], "normalized_bytes": data,
                                       "normalized_dataset_sha256": sha256_bytes(data),
                                       "raw_dataset_sha256": "a"*64}}}
    return run, result


def response(status, content=b""):
    r = requests.Response()
    r.status_code = status
    r._content = content
    return r


@pytest.mark.parametrize("status", [200, 201, 400, 409])
def test_create_only_upload_and_verified_replay(status):
    with patch("worker.publication.requests.post", return_value=response(status)) as post, \
         patch("worker.publication.requests.get", return_value=response(200, b"test")):
        publication.put_immutable("artifacts", "u/r/attempt-1/test", b"test", "text/plain")
    assert post.call_args.kwargs["headers"]["x-upsert"] == "false"


def test_existing_object_with_wrong_bytes_fails_closed():
    with patch("worker.publication.requests.post", return_value=response(409)), \
         patch("worker.publication.requests.get", return_value=response(200, b"stale")):
        with pytest.raises(PermanentError, match="differs"):
            publication.put_immutable("artifacts", "u/r/x", b"new", "text/plain")


def test_storage_timeout_is_transient():
    with patch("worker.publication.requests.post", side_effect=requests.Timeout):
        with pytest.raises(TransientError):
            publication.put_immutable("artifacts", "u/r/x", b"new", "text/plain")


def test_distinct_attempt_paths_and_matching_manifest_hashes():
    run, result = fixture()
    with patch("worker.publication.put_immutable") as upload:
        a1, d1 = publication.stage_outputs(result, run, 1, Mock())
        a2, d2 = publication.stage_outputs(result, run, 2, Mock())
    assert "attempt-1" in a1[0]["path"] and "attempt-2" in a2[0]["path"]
    assert a1[0]["path"] != a2[0]["path"]
    assert a1[0]["content_sha256"] == sha256_bytes(result["artifacts"][0]["bytes"])
    assert d1["normalized_uri"] != d2["normalized_uri"]
    assert d1["normalized_dataset_sha256"] == d2["normalized_dataset_sha256"]
    assert all("normalized_bytes" not in d for d in (d1,d2))
    assert upload.call_count == 4


@pytest.mark.parametrize("bad_path", ["../escape", "other/run/a", None])
def test_reject_wrong_tenant_or_invalid_path(bad_path):
    run, result = fixture()
    result["artifacts"][0]["path"] = bad_path or f"{run['created_by']}/{run['id']}/../escape"
    with patch("worker.publication.put_immutable") as upload:
        with pytest.raises(PermanentError):
            publication.stage_outputs(result, run, 1, Mock())
    upload.assert_not_called()


def test_heartbeat_renews_then_marks_lost_on_unconfirmed_renewal():
    signal = Event()
    def reject(*_):
        signal.set()
        raise TransientError("heartbeat lost")
    with patch("worker.publication.renew_workflow_lease", side_effect=reject) as renew:
        with publication.JobLease("job", 1, interval=0.01) as lease:
            assert signal.wait(2)
            assert lease.lost.wait(2)
            with pytest.raises(publication.LeaseLost):
                lease.ensure_current()
    renew.assert_called_once_with("job", 1)
    assert not lease.thread.is_alive()


def test_lost_lease_never_calls_completion_rpc():
    run, result = fixture()
    lease = Mock()
    lease.ensure_current.side_effect = publication.LeaseLost("expired")
    with patch("worker.main.select_one", return_value=run), \
         patch("worker.main.execute_workflow", return_value=result) as execute, \
         patch("worker.main.publish_workflow_outputs") as publish, \
         patch("worker.main.finish_workflow_job") as finish:
        with pytest.raises(publication.LeaseLost):
            main._process_claimed_job({"id":"job", "run_id":run["id"]},1,lease)
    execute.assert_not_called()
    publish.assert_not_called()
    finish.assert_not_called()


def test_publish_replays_same_json_body_after_response_loss():
    reply = Mock()
    reply.json.return_value = True
    with patch("worker.publication.requests.post", side_effect=[requests.Timeout(), reply]) as post:
        publication.publish_workflow_outputs("job", 2, [{"path":"p"}], None)
    assert post.call_count == 2
    assert post.call_args_list[0] == post.call_args_list[1]
    assert post.call_args.kwargs["json"]["p_attempt"] == 2


def test_no_legacy_database_write_on_success():
    run, result = fixture()
    with patch("worker.main.select_one", return_value=run), \
         patch("worker.main.execute_workflow", return_value=result), \
         patch("worker.publication.put_immutable"), \
         patch("worker.main.publish_workflow_outputs") as publish, \
         patch("worker.main.finish_workflow_job") as finish, \
         patch("worker.main.insert") as insert, patch("worker.main.patch") as update:
        main.process_job({"id":"job","run_id":run["id"],"attempts":2},2)
    publish.assert_called_once()
    assert publish.call_args.args[2][0]["path"].find("attempt-2") > 0
    finish.assert_not_called()
    insert.assert_not_called()
    update.assert_not_called()
