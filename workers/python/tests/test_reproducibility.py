"""Tests for reproducibility."""

import sys
from pathlib import Path
import pytest
import hashlib
import json

# Add worker directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from worker.main import sha256_bytes
from worker.contracts import validate_workflow_payload

# Import hashing function (simulate web app function)
def hashConfig(config: dict) -> str:
    """Hash configuration deterministically."""
    import json
    import hashlib
    canonical = json.dumps(config, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def test_config_hash_deterministic():
    """Test that same config produces same hash."""
    config1 = {"method": "ert", "tolerance": 1e-6}
    config2 = {"method": "ert", "tolerance": 1e-6}
    
    hash1 = hashConfig(config1)
    hash2 = hashConfig(config2)
    
    assert hash1 == hash2


def test_config_hash_different_for_different_configs():
    """Test that different configs produce different hashes."""
    config1 = {"method": "ert", "tolerance": 1e-6}
    config2 = {"method": "ert", "tolerance": 1e-5}
    
    hash1 = hashConfig(config1)
    hash2 = hashConfig(config2)
    
    assert hash1 != hash2


def test_artifact_hash_deterministic():
    """Test that same content produces same hash."""
    content1 = b'{"test": "data"}'
    content2 = b'{"test": "data"}'
    
    hash1 = sha256_bytes(content1)
    hash2 = sha256_bytes(content2)
    
    assert hash1 == hash2
    assert len(hash1) == 64  # SHA-256 hex length


def test_artifact_hash_different_for_different_content():
    """Test that different content produces different hashes."""
    content1 = b'{"test": "data1"}'
    content2 = b'{"test": "data2"}'
    
    hash1 = sha256_bytes(content1)
    hash2 = sha256_bytes(content2)
    
    assert hash1 != hash2


def test_payload_validation_deterministic():
    """Test that payload validation is deterministic."""
    payload = {
        "workflow_name": "ert_qc",
        "config": {"method": "ert"},
    }
    
    result1 = validate_workflow_payload(payload)
    result2 = validate_workflow_payload(payload)
    
    assert result1["workflow_name"] == result2["workflow_name"]
    assert result1["config"] == result2["config"]


def test_json_serialization_deterministic():
    """Test that JSON serialization is deterministic."""
    data = {
        "method": "ert",
        "config": {"tolerance": 1e-6, "max_iterations": 10},
    }
    
    # Serialize twice with sorted keys
    json1 = json.dumps(data, sort_keys=True, separators=(",", ":"))
    json2 = json.dumps(data, sort_keys=True, separators=(",", ":"))
    
    assert json1 == json2
    
    # Hashes should match
    hash1 = sha256_bytes(json1.encode("utf-8"))
    hash2 = sha256_bytes(json2.encode("utf-8"))
    
    assert hash1 == hash2

