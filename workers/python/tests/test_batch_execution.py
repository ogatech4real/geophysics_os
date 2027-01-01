"""Finite queue lifecycle, including ambiguous failures; no network."""
import unittest
from threading import Event
from unittest.mock import Mock

from worker.batch import run_batch
from worker.supabase_headers import service_headers


class BatchTests(unittest.TestCase):
    def setUp(self):
        self.validate = Mock()
        self.ready = Mock(return_value=True)
        self.claim = Mock(return_value=None)
        self.process = Mock()
        self.stopped = Event()

    def execute(self, limit=4, window=120, clock=lambda: 0):
        return run_batch(limit, window, validate=self.validate, ready=self.ready,
                         claim=self.claim, process=self.process, stopped=self.stopped, clock=clock)

    def test_empty_exits_after_one_claim(self):
        self.assertEqual(self.execute(), 0)
        self.validate.assert_called_once()
        self.claim.assert_called_once()
        self.process.assert_not_called()

    def test_limit_preserves_remaining_backlog(self):
        jobs = [{"id": str(i), "attempts": i + 1} for i in range(3)]
        self.claim.side_effect = jobs
        self.assertEqual(self.execute(limit=2), 2)
        self.assertEqual(self.claim.call_count, 2)
        self.assertEqual(self.process.call_args_list[1].args, (jobs[1], 2))

    def test_deadline_prevents_new_claim_after_active_work(self):
        self.claim.return_value = {"id": "a", "attempts": 1}
        times = iter([0, 1, 121])
        self.assertEqual(self.execute(clock=lambda: next(times)), 1)
        self.claim.assert_called_once()

    def test_dependency_failure_is_not_idle(self):
        self.ready.return_value = False
        with self.assertRaises(RuntimeError):
            self.execute()
        self.claim.assert_not_called()

    def test_claim_failure_propagates_no_retry(self):
        self.claim.side_effect = RuntimeError("ambiguous")
        with self.assertRaises(RuntimeError):
            self.execute()
        self.claim.assert_called_once()
        self.process.assert_not_called()

    def test_job_exception_propagates_no_second_claim(self):
        self.claim.return_value = {"id": "a", "attempts": 1}
        self.process.side_effect = RuntimeError("uncertain publication")
        with self.assertRaises(RuntimeError):
            self.execute()
        self.claim.assert_called_once()

    def test_stop_during_claim_never_processes_claim(self):
        def interrupted():
            self.stopped.set()
            return {"id": "a", "attempts": 1}
        self.claim.side_effect = interrupted
        with self.assertRaises(RuntimeError):
            self.execute()
        self.process.assert_not_called()

    def test_bad_bounds_rejected_before_services(self):
        for limit, window in [(0, 120), (True, 120), (101, 120), (1, 0), (1, 3601)]:
            with self.subTest(limit=limit, window=window), self.assertRaises(ValueError):
                self.execute(limit, window)
        self.validate.assert_not_called()

    def test_opaque_secret_and_legacy_auth_headers(self):
        opaque = "sb_secret_" + "fixture"
        self.assertEqual(service_headers(opaque), {"apikey": opaque})
        legacy = "fixture-legacy"
        self.assertEqual(service_headers(legacy), {"apikey": legacy, "Authorization": "Bearer " + legacy})
        with self.assertRaises(RuntimeError):
            service_headers("sb_publishable_fixture")
