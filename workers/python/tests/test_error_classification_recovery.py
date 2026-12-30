"""Regression tests for the worker's explicit error-classification contract."""

import unittest
from unittest.mock import patch

import requests

from worker.errors import (
    ContractViolationError,
    MissingResourceError,
    PermanentError,
    StorageError,
    TransientError,
    ValidationError,
    classify_error,
    create_error_report,
)
from worker.retry import retry_with_backoff, should_retry


class TestErrorClassificationRecovery(unittest.TestCase):
    def test_generic_permanent_never_retried(self):
        error = PermanentError("Invalid operation")
        self.assertEqual(classify_error(error), (False, "permanent_error"))
        self.assertFalse(should_retry(error, attempt=1, max_attempts=3))

    def test_generic_permanent_runs_only_once(self):
        calls = []

        def fail():
            calls.append(True)
            raise PermanentError("Invalid operation")

        with patch("worker.retry.time.sleep") as sleep:
            with self.assertRaises(PermanentError):
                retry_with_backoff(fail, max_attempts=3)
        self.assertEqual(len(calls), 1)
        sleep.assert_not_called()

    def test_specific_permanent_labels_preserved(self):
        for error, label in (
            (ValidationError("Invalid"), "validation_error"),
            (ContractViolationError("Contract"), "contract_violation"),
            (MissingResourceError("Missing"), "missing_resource"),
            (ValueError("Invalid"), "validation_error"),
            (KeyError("Missing"), "missing_resource"),
        ):
            with self.subTest(error=error):
                self.assertEqual(classify_error(error), (False, label))
                self.assertFalse(should_retry(error, 1, 3))

    def test_explicit_transient_retries_within_budget(self):
        error = TransientError("Temporary")
        self.assertEqual(classify_error(error), (True, "transient_error"))
        self.assertTrue(should_retry(error, 1, 3))
        self.assertFalse(should_retry(error, 3, 3))

    def test_specific_transient_labels_preserved(self):
        self.assertEqual(classify_error(StorageError("Storage")),
                         (True, "storage_error"))
        self.assertEqual(classify_error(requests.Timeout("Timeout")),
                         (True, "network_timeout"))

    def test_http_error_without_response_is_classifiable(self):
        error = requests.HTTPError("No response available")
        self.assertEqual(classify_error(error), (True, "unknown_transient"))
        self.assertFalse(should_retry(error, 3, 3))

    def test_http_client_and_server_classification(self):
        for status, expected in (
            (401, (False, "http_client_error")),
            (404, (False, "http_client_error")),
            (429, (True, "http_transient")),
            (503, (True, "http_transient")),
            (500, (True, "http_server_error")),
        ):
            with self.subTest(status=status):
                response = requests.Response()
                response.status_code = status
                self.assertEqual(
                    classify_error(requests.HTTPError("HTTP error", response=response)),
                    expected,
                )

    def test_unknown_error_preserves_bounded_retry_policy(self):
        error = RuntimeError("Unclassified")
        self.assertEqual(classify_error(error), (True, "unknown_transient"))
        self.assertTrue(should_retry(error, 1, 3))
        self.assertFalse(should_retry(error, 3, 3))

    def test_structured_error_report_marks_permanent(self):
        try:
            raise PermanentError("Permanent operation failure")
        except PermanentError as error:
            report = create_error_report(error, {"workflow": "test"})
        self.assertIs(report["is_transient"], False)
        self.assertEqual(report["error_type"], "permanent_error")
        self.assertEqual(report["context"], {"workflow": "test"})


if __name__ == "__main__":
    unittest.main()
