"""Research handlers must not publish via the operational dispatcher."""
from unittest.mock import patch
import pytest

from worker import main
from worker.errors import PermanentError

@pytest.mark.parametrize("workflow", ["qc_placeholder", "ert_ip_placeholder", "ert_inversion", "seismic_qc", "bundle_zip"])
def test_nonrelease_workflow_fails_before_dispatch(workflow):
    run = {"id": "run", "created_by": "owner", "workspace_id": "workspace", "workflow_name": workflow}
    job = {"id": "job", "run_id": "run", "attempts": 1, "payload": {"workflow_name": workflow}}
    with patch("worker.main.select_one", return_value=run), \
         patch("worker.main.execute_workflow") as execute, \
         patch("worker.main.stage_outputs") as stage, \
         patch("worker.main.publish_workflow_outputs") as publish, \
         patch("worker.main.finish_workflow_job") as finish:
        with pytest.raises(PermanentError, match="Workflow publication not enabled"):
            main.process_job(job, 1)
        execute.assert_not_called()
        stage.assert_not_called()
        publish.assert_not_called()
        assert finish.call_args.args[:3] == ("job", 1, "failed")

def test_readiness_is_false_until_probe_succeeds_and_expires():
    from worker.health import Readiness
    with patch("worker.health.monotonic", return_value=10.0) as now:
        ready = Readiness(max_age=30)
        assert not ready.ready()
        ready.record(True)
        assert ready.ready()
        now.return_value = 40.1
        assert not ready.ready()
        ready.record(True)
        assert ready.ready()
        ready.record(False)
        assert not ready.ready()


def test_readiness_requires_all_storage_and_database_probes():
    from worker.health import check_dependencies
    import requests
    with patch("worker.health.requests.get") as get:
        get.return_value.__enter__.return_value.status_code = 200
        assert check_dependencies("http://127.0.0.1:9", "dummy")
        assert get.call_count == 4
        get.return_value.__enter__.return_value.status_code = 503
        assert not check_dependencies("http://127.0.0.1:9", "dummy")
        get.side_effect = requests.ConnectionError()
        assert not check_dependencies("http://127.0.0.1:9", "dummy")
