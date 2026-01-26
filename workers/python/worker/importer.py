"""
Importer (deterministic ingestion pipeline).

Responsibilities:
- Fetch raw dataset file from Storage (raw_uri)
- Detect method/format with high confidence (headers, schema markers)
- Normalize into canonical internal schema
- Compute hashes (raw + normalized)
- Upload normalized output to Storage

This is a pure, deterministic function. It does NOT create database records.
The orchestrator (main.py) handles database operations.
"""

import hashlib
from typing import Dict, Any
from .contracts import IngestionInput, IngestionOutput
from .utils.storage import download_from_storage, upload_to_storage, parse_storage_uri
from .utils.security import validate_bucket, normalize_path
from .parsers.detector import detect_ert_csv_format
from .parsers.ert_csv import parse_ert_csv, ERTParseError
from .canonical.ert_ip import to_canonical, serialize_canonical
from .utils import sha256_bytes


def run_ingestion(input: IngestionInput) -> IngestionOutput:
    """Run ingestion pipeline.
    
    This is a pure, deterministic function:
    - Downloads from Storage (read-only side effect)
    - Uploads normalized data to Storage (write side effect)
    - Does NOT create database records (orchestrator does that)
    
    Args:
        input: IngestionInput with dataset_id, raw_uri, method, format, config
        
    Returns:
        IngestionOutput with normalized data, hashes, and status
        
    Raises:
        ValueError: If validation fails
        ERTParseError: If parsing fails
    """
    errors = []
    
    try:
        # 1. Parse storage URI and validate
        raw_bucket, raw_path = parse_storage_uri(input["raw_uri"])
        validate_bucket(raw_bucket)
        
        # Extract user_id from path for validation
        # Path format: {user_id}/{project_id}/{filename}
        path_parts = raw_path.split("/")
        if len(path_parts) < 1:
            raise ValueError("Invalid storage path format")
        user_id = path_parts[0]
        
        # 2. Download raw dataset
        try:
            raw_bytes = download_from_storage(input["raw_uri"], user_id)
        except Exception as e:
            return IngestionOutput(
                raw_sha256="",
                normalized_bytes=b"",
                normalized_sha256="",
                canonical={},
                detected={"method": "unknown", "format": "unknown"},
                status="failed",
                errors=[f"Storage download failed: {e}"],
            )
        
        # 3. Compute raw dataset hash
        raw_sha256 = sha256_bytes(raw_bytes)
        
        # 4. Detect format and method
        detected = detect_ert_csv_format(raw_bytes)
        method = detected.get("method", input.get("method", "ert"))
        format_type = detected.get("format", input.get("format", "csv"))
        
        # If detection confidence is low, use input values
        if detected.get("confidence", 0.0) < 0.3:
            method = input.get("method", "ert")
            format_type = input.get("format", "csv")
            errors.append(f"Low detection confidence ({detected.get('confidence', 0.0)}), using input values")
        
        # 5. Parse CSV
        try:
            parsed_data = parse_ert_csv(raw_bytes, format_type=format_type)
        except ERTParseError as e:
            return IngestionOutput(
                raw_sha256=raw_sha256,
                normalized_bytes=b"",
                normalized_sha256="",
                canonical={},
                detected=detected,
                status="failed",
                errors=[f"Parsing failed: {e}"],
            )
        
        # 6. Convert to canonical structure
        canonical = to_canonical(parsed_data, method=method)
        
        # 7. Serialize to deterministic JSON
        normalized_bytes = serialize_canonical(canonical)
        
        # 8. Compute normalized hash
        normalized_sha256 = sha256_bytes(normalized_bytes)
        
        # 9. Upload normalized dataset to Storage
        # Path: {user_id}/{project_id}/{dataset_id}/normalized.json
        path_parts = raw_path.split("/")
        if len(path_parts) >= 2:
            # Extract project_id from path
            project_part = path_parts[1] if len(path_parts) > 1 else "unknown"
            norm_path = f"{user_id}/{project_part}/{input['dataset_id']}/normalized.json"
        else:
            norm_path = f"{user_id}/{input['dataset_id']}/normalized.json"
        
        try:
            upload_to_storage(
                bucket="datasets-norm",
                path=norm_path,
                content=normalized_bytes,
                content_type="application/json",
                user_id=user_id,
            )
        except Exception as e:
            errors.append(f"Normalized dataset upload failed: {e}")
            # Continue anyway - hash is computed
        
        # Convert canonical to dict for output
        from dataclasses import asdict
        canonical_dict = asdict(canonical)
        
        return IngestionOutput(
            raw_sha256=raw_sha256,
            normalized_bytes=normalized_bytes,
            normalized_sha256=normalized_sha256,
            canonical=canonical_dict,
            detected={
                "method": method,
                "format": format_type,
                "confidence": detected.get("confidence", 0.0),
                "signals": detected.get("signals", []),
            },
            status="succeeded" if not errors else "failed",
            errors=errors,
        )
        
    except Exception as e:
        return IngestionOutput(
            raw_sha256="",
            normalized_bytes=b"",
            normalized_sha256="",
            canonical={},
            detected={"method": "unknown", "format": "unknown"},
            status="failed",
            errors=[f"Ingestion failed: {e}"],
        )
