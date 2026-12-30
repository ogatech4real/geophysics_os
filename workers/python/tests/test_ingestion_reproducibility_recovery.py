"""Regression tests for deterministic ERT/IP normalization and hashing."""

import hashlib
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from worker.canonical.ert_ip import (
    ERTCanonical,
    deserialize_canonical,
    serialize_canonical,
    to_canonical,
)
from worker.parsers.ert_csv import parse_ert_csv


FIXTURE = Path(__file__).parent / "fixtures" / "syscal_sample.csv"


def digest(content):
    return hashlib.sha256(content).hexdigest()


class TestIngestionReproducibilityRecovery(unittest.TestCase):
    def test_independent_conversions_have_identical_hashes(self):
        """Separate conversions must not incorporate the processing clock."""
        content = FIXTURE.read_bytes()
        first = to_canonical(parse_ert_csv(content, format_type="syscal"))
        second = to_canonical(parse_ert_csv(content, format_type="syscal"))

        # These assertions make the regression deterministic on any clock.
        self.assertIsNone(first.created_at)
        self.assertIsNone(second.created_at)
        first_bytes = serialize_canonical(first)
        second_bytes = serialize_canonical(second)
        self.assertEqual(first_bytes, second_bytes)
        self.assertEqual(digest(first_bytes), digest(second_bytes))
        self.assertIsNone(json.loads(first_bytes)["created_at"])

    def test_explicit_historical_timestamp_roundtrip(self):
        """Previously persisted creation timestamps must survive a roundtrip."""
        timestamp = "2025-01-26T12:34:56+00:00"
        canonical = ERTCanonical(
            method="ert", format="syscal", created_at=timestamp,
        )
        before = serialize_canonical(canonical)
        restored = deserialize_canonical(before)
        self.assertEqual(restored.created_at, timestamp)
        self.assertEqual(json.loads(before)["created_at"], timestamp)
        self.assertEqual(serialize_canonical(restored), before)

    def test_absent_or_null_timestamp_does_not_read_clock(self):
        """Older documents without the field and new nulls stay deterministic."""
        data = {"method": "ert", "format": "syscal", "measurements": []}
        missing = json.dumps(data).encode("utf-8")
        explicit_null = json.dumps(dict(data, created_at=None)).encode("utf-8")
        for document in (missing, explicit_null):
            with self.subTest(document=document):
                restored = deserialize_canonical(document)
                self.assertIsNone(restored.created_at)
                self.assertEqual(
                    serialize_canonical(restored),
                    serialize_canonical(deserialize_canonical(document)),
                )
        self.assertEqual(
            serialize_canonical(deserialize_canonical(missing)),
            serialize_canonical(deserialize_canonical(explicit_null)),
        )

    def test_material_measurement_change_changes_hash(self):
        content = FIXTURE.read_bytes()
        parsed_a = parse_ert_csv(content, format_type="syscal")
        parsed_b = parse_ert_csv(content, format_type="syscal")
        parsed_b["measurements"][0]["apparent_resistivity"] += 1.0
        first_bytes = serialize_canonical(to_canonical(parsed_a))
        second_bytes = serialize_canonical(to_canonical(parsed_b))
        self.assertNotEqual(first_bytes, second_bytes)
        self.assertNotEqual(digest(first_bytes), digest(second_bytes))

    def test_supplied_acquisition_provenance_is_retained(self):
        """Runtime timestamps are not manufactured; actual acquisition data stays."""
        parsed = parse_ert_csv(FIXTURE.read_bytes(), format_type="syscal")
        parsed["spatial"] = {
            "dimensionality": "2d",
            "acquisition": {"date": "2025-01-26", "instrument": "test"},
        }
        canonical = to_canonical(parsed)
        first_bytes = serialize_canonical(canonical)
        restored = deserialize_canonical(first_bytes)
        self.assertEqual(restored.survey.acquisition, parsed["spatial"]["acquisition"])
        self.assertEqual(serialize_canonical(restored), first_bytes)
        parsed["spatial"]["acquisition"]["date"] = "2025-01-27"
        self.assertNotEqual(digest(first_bytes), digest(serialize_canonical(to_canonical(parsed))))

    def test_repeated_ingestion_uploads_identical_normalized_bytes(self):
        """Exercise the actual importer, with storage operations mocked."""
        from worker.importer import run_ingestion

        content = FIXTURE.read_bytes()
        request = {
            "dataset_id": "recovery-test-dataset",
            "raw_uri": "supabase://datasets-raw/user123/project456/file.csv",
            "raw_bucket": "datasets-raw",
            "raw_path": "user123/project456/file.csv",
            "method": "ert",
            "format": "csv",
            "config": {},
        }
        with patch("worker.importer.download_from_storage", return_value=content) as download:
            with patch("worker.importer.upload_to_storage") as upload:
                first = run_ingestion(request)
                second = run_ingestion(request)
        self.assertEqual(first["status"], "succeeded", first["errors"])
        self.assertEqual(second["status"], "succeeded", second["errors"])
        self.assertEqual(first["raw_sha256"], digest(content))
        self.assertEqual(first["raw_sha256"], second["raw_sha256"])
        self.assertEqual(first["normalized_bytes"], second["normalized_bytes"])
        self.assertEqual(first["normalized_sha256"], second["normalized_sha256"])
        self.assertEqual(first["normalized_sha256"], digest(first["normalized_bytes"]))
        self.assertIsNone(first["canonical"]["created_at"])
        self.assertIsNone(second["canonical"]["created_at"])
        self.assertEqual(download.call_count, 2)
        self.assertEqual(upload.call_count, 2)
        for call in upload.call_args_list:
            self.assertEqual(call.kwargs["content"], first["normalized_bytes"])
            self.assertEqual(call.kwargs["bucket"], "datasets-norm")


if __name__ == "__main__":
    unittest.main()
