"""Defence in depth: direct dispatch must not bypass inversion recovery gates."""
import unittest
from unittest.mock import patch

from worker.contracts import WorkflowContext
from worker.workflows import get_workflow_handler
from worker.workflows.ert_inversion import handle_ert_inversion


class TestERTInversionReadiness(unittest.TestCase):
    def test_direct_and_registry_dispatch_fail_closed(self):
        context = WorkflowContext(worker_id="qa", engine_version="qa", timestamps={})
        registered = get_workflow_handler("ert_inversion")
        self.assertIs(registered, handle_ert_inversion)
        payloads = (
            {},
            {"dataset_id": "unused", "config": {"dimensionality": "2d"}},
            {"dataset_id": "unused", "config": {
                "dimensionality": "3d", "observed_data": [100.0],
                "electrodes": [[0, 0, 0]], "measurements": [],
                "allow_synthetic": True, "field_inversion_qualified": True,
            }},
        )
        with patch("requests.sessions.Session.request", side_effect=AssertionError("network used")):
            for handler in (handle_ert_inversion, registered):
                for payload in payloads:
                    result = handler(payload, {"dataset_id": "unused"}, context)
                    self.assertEqual(result["status"], "failed")
                    self.assertEqual(result["artifacts"], [])
                    self.assertEqual(result["updates"], {})
                    self.assertTrue(result["errors"][0].startswith("ERT_INVERSION_NOT_QUALIFIED:"))


if __name__ == "__main__":
    unittest.main()
