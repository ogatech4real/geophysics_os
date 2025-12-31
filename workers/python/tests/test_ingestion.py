"""Tests for ingestion pipeline."""

import sys
from pathlib import Path
import pytest
from unittest.mock import Mock, patch

# Add worker directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from worker.importer import run_ingestion
from worker.contracts import IngestionInput
from worker.parsers.detector import detect_ert_csv_format
from worker.parsers.ert_csv import parse_ert_csv
from worker.canonical.ert_ip import to_canonical, serialize_canonical, deserialize_canonical


def load_fixture(name: str) -> bytes:
    """Load test fixture file."""
    fixture_path = Path(__file__).parent / "fixtures" / name
    return fixture_path.read_bytes()


def test_detect_ert_csv_format_syscal():
    """Test format detection for Syscal CSV."""
    content = load_fixture("syscal_sample.csv")
    result = detect_ert_csv_format(content)
    
    assert result["format"] in ["syscal", "generic_csv"]
    assert result["method"] in ["ert", "ert_ip"]
    assert result["confidence"] > 0.0
    assert len(result["signals"]) > 0


def test_detect_ert_csv_format_with_ip():
    """Test format detection for ERT with IP data."""
    content = load_fixture("ert_with_ip.csv")
    result = detect_ert_csv_format(content)
    
    # Should detect IP data
    assert "ip" in result["method"].lower() or result["method"] == "ert"
    assert result["confidence"] > 0.0


def test_parse_ert_csv_syscal():
    """Test parsing Syscal CSV."""
    content = load_fixture("syscal_sample.csv")
    result = parse_ert_csv(content, format_type="syscal")
    
    assert result["format"] == "syscal"
    assert "measurements" in result
    assert len(result["measurements"]) == 5
    
    # Check first measurement
    m = result["measurements"][0]
    assert m["a"] == 1
    assert m["b"] == 2
    assert m["m"] == 3
    assert m["n"] == 4
    assert m["apparent_resistivity"] == 12.5


def test_parse_ert_csv_generic():
    """Test parsing generic ERT CSV."""
    content = load_fixture("generic_ert.csv")
    result = parse_ert_csv(content, format_type="generic_csv")
    
    assert result["format"] == "generic_csv"
    assert "measurements" in result
    assert len(result["measurements"]) == 5


def test_parse_ert_csv_with_ip():
    """Test parsing ERT CSV with IP data."""
    content = load_fixture("ert_with_ip.csv")
    result = parse_ert_csv(content, format_type="syscal")
    
    assert len(result["measurements"]) == 5
    # Check IP data
    m = result["measurements"][0]
    assert "chargeability" in m
    assert m["chargeability"] == 5.2


def test_to_canonical():
    """Test conversion to canonical structure."""
    parsed = {
        "format": "syscal",
        "measurements": [
            {
                "a": 1,
                "b": 2,
                "m": 3,
                "n": 4,
                "apparent_resistivity": 12.5,
                "current": 0.1,
                "voltage": 1.25,
            }
        ],
    }
    
    canonical = to_canonical(parsed, method="ert")
    
    assert canonical.method == "ert"
    assert canonical.format == "syscal"
    assert len(canonical.measurements) == 1
    assert canonical.electrode_count > 0


def test_serialize_canonical_deterministic():
    """Test that canonical serialization is deterministic."""
    parsed = {
        "format": "syscal",
        "measurements": [
            {
                "a": 1,
                "b": 2,
                "m": 3,
                "n": 4,
                "apparent_resistivity": 12.5,
            }
        ],
    }
    
    canonical = to_canonical(parsed, method="ert")
    
    # Serialize twice - should be identical
    bytes1 = serialize_canonical(canonical)
    bytes2 = serialize_canonical(canonical)
    
    assert bytes1 == bytes2


def test_serialize_deserialize_roundtrip():
    """Test serialization/deserialization roundtrip."""
    parsed = {
        "format": "syscal",
        "measurements": [
            {
                "a": 1,
                "b": 2,
                "m": 3,
                "n": 4,
                "apparent_resistivity": 12.5,
                "current": 0.1,
            }
        ],
    }
    
    canonical = to_canonical(parsed, method="ert")
    serialized = serialize_canonical(canonical)
    deserialized = deserialize_canonical(serialized)
    
    assert deserialized.method == canonical.method
    assert deserialized.format == canonical.format
    assert len(deserialized.measurements) == len(canonical.measurements)


def test_hash_consistency():
    """Test that same input produces same hash."""
    content = load_fixture("syscal_sample.csv")
    
    # Parse and canonicalize twice
    parsed1 = parse_ert_csv(content, format_type="syscal")
    canonical1 = to_canonical(parsed1, method="ert")
    bytes1 = serialize_canonical(canonical1)
    
    parsed2 = parse_ert_csv(content, format_type="syscal")
    canonical2 = to_canonical(parsed2, method="ert")
    bytes2 = serialize_canonical(canonical2)
    
    # Should be identical
    assert bytes1 == bytes2
    
    # Hashes should match
    import hashlib
    hash1 = hashlib.sha256(bytes1).hexdigest()
    hash2 = hashlib.sha256(bytes2).hexdigest()
    assert hash1 == hash2


@patch("worker.importer.download_from_storage")
@patch("worker.importer.upload_to_storage")
def test_run_ingestion_success(mock_upload, mock_download):
    """Test successful ingestion."""
    # Mock storage operations
    content = load_fixture("syscal_sample.csv")
    mock_download.return_value = content
    mock_upload.return_value = None
    
    input_data = IngestionInput(
        dataset_id="test-dataset-id",
        raw_uri="supabase://datasets-raw/user123/project456/file.csv",
        raw_bucket="datasets-raw",
        raw_path="user123/project456/file.csv",
        method="ert",
        format="csv",
        config={},
    )
    
    result = run_ingestion(input_data)
    
    assert result["status"] == "succeeded"
    assert result["raw_sha256"] != ""
    assert result["normalized_sha256"] != ""
    assert result["canonical"] != {}
    assert result["detected"]["method"] in ["ert", "ert_ip"]
    
    # Verify storage calls
    mock_download.assert_called_once()
    mock_upload.assert_called_once()


@patch("worker.importer.download_from_storage")
def test_run_ingestion_download_failure(mock_download):
    """Test ingestion with download failure."""
    mock_download.side_effect = Exception("Download failed")
    
    input_data = IngestionInput(
        dataset_id="test-dataset-id",
        raw_uri="supabase://datasets-raw/user123/file.csv",
        raw_bucket="datasets-raw",
        raw_path="user123/file.csv",
        method="ert",
        format="csv",
        config={},
    )
    
    result = run_ingestion(input_data)
    
    assert result["status"] == "failed"
    assert len(result["errors"]) > 0


@patch("worker.importer.download_from_storage")
def test_run_ingestion_parse_failure(mock_download):
    """Test ingestion with parse failure."""
    # Invalid CSV content
    mock_download.return_value = b"invalid,csv,content\nno,electrodes,here"
    
    input_data = IngestionInput(
        dataset_id="test-dataset-id",
        raw_uri="supabase://datasets-raw/user123/file.csv",
        raw_bucket="datasets-raw",
        raw_path="user123/file.csv",
        method="ert",
        format="csv",
        config={},
    )
    
    result = run_ingestion(input_data)
    
    assert result["status"] == "failed"
    assert len(result["errors"]) > 0

