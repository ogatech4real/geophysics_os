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
from typing import Dict, Any, Optional
from .contracts import IngestionInput, IngestionOutput
from .errors import TransientError
from .utils.storage import download_from_storage, upload_to_storage, parse_storage_uri
from .utils.security import validate_bucket, normalize_path
from .parsers.file_profiler import profile_file
from .parsers.detector import detect_ert_csv_format  # Legacy fallback
from .parsers.registry import parse_with_registry
from .parsers.ert_csv import ERTParseError
from .parsers.excel_parser import ExcelParseError
from .canonical.ert_ip import to_canonical, serialize_canonical
from .utils import sha256_bytes


def normalized_storage_path(raw_path: str, dataset_id: str) -> str:
    """Use one path contract for the Storage upload and dataset DB reference."""
    parts = raw_path.split("/")
    if len(parts) >= 3:
        return f"{parts[0]}/{parts[1]}/{dataset_id}/normalized.json"
    return f"{parts[0]}/{dataset_id}/normalized.json"


def run_ingestion(input: IngestionInput) -> IngestionOutput:
    """Run ingestion pipeline.
    
    Normalization is deterministic; Storage access is not a pure operation:
    - Downloads from Storage (read-only side effect)
    - Legacy callers upload normalized data; leased workflows defer publication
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
        except TransientError:
            raise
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
        # Verified scientific inputs must match before any profiler, parser or
        # optional external service sees the bytes.
        if "expected_raw_sha256" in input or "expected_raw_size_bytes" in input:
            if (raw_sha256 != input.get("expected_raw_sha256")
                    or len(raw_bytes) != input.get("expected_raw_size_bytes")):
                return IngestionOutput(
                    raw_sha256=raw_sha256, normalized_bytes=b"", normalized_sha256="",
                    canonical={}, detected={"method": "unknown", "format": "unknown"},
                    status="failed", errors=["Verified input snapshot hash or size mismatch"],
                )
        
        # 4. Detect format and method using new profiler
        # Extract filename from path for better detection
        filename = input.get("source_filename") or (raw_path.split("/")[-1] if "/" in raw_path else None)
        
        # Use new file profiler (deterministic, supports Excel/JSON/etc)
        profile = profile_file(raw_bytes, filename=filename)
        
        # Fallback to legacy detector if profiler confidence is very low
        if profile["overall_confidence"] < 0.3:
            # Try legacy CSV detector as fallback
            legacy_detected = detect_ert_csv_format(raw_bytes)
            if legacy_detected.get("confidence", 0.0) > profile["overall_confidence"]:
                method = legacy_detected.get("method", input.get("method", "ert"))
                format_type = legacy_detected.get("format", input.get("format", "csv"))
                detected = legacy_detected
                errors.append(f"Using legacy detector (confidence: {legacy_detected.get('confidence', 0.0)})")
            else:
                # Use profiler results even if low confidence
                method = profile.get("method", input.get("method", "ert"))
                format_type = profile.get("format", input.get("format", "csv"))
                detected = {
                    "method": method,
                    "format": format_type,
                    "confidence": profile["overall_confidence"],
                    "signals": profile.get("signals", []),
                }
                errors.append(f"Low detection confidence ({profile['overall_confidence']}), using input values")
        else:
            # Use profiler results
            method = profile.get("method", input.get("method", "ert"))
            format_type = profile.get("format", input.get("format", "csv"))
            detected = {
                "method": method,
                "format": format_type,
                "confidence": profile["overall_confidence"],
                "signals": profile.get("signals", []),
            }
        
        # Normalize format_type for registry (excel_xlsx -> excel_xlsx, csv -> csv)
        registry_format = format_type
        if format_type in ["excel_xlsx", "excel_xls"]:
            registry_format = format_type  # Keep as-is
        elif format_type in ["csv", "text", "generic"]:
            registry_format = "csv"  # Normalize to csv for registry
        
        # 5. Try parsing with registry (supports CSV, Excel, etc.)
        parsed_data = None
        parsing_error = None
        
        try:
            # For CSV parsing, pass original format_type in kwargs if different from registry_format
            parser_kwargs = {}
            if registry_format == "csv" and format_type != registry_format:
                parser_kwargs["format_type"] = format_type  # Pass original format_type for CSV parser
            
            parsed_data = parse_with_registry(
                raw_bytes,
                format_type=registry_format,
                method=method,
                **parser_kwargs,
            )
        except (ERTParseError, ExcelParseError, ValueError) as e:
            parsing_error = e
            
            # If parsing fails and confidence is low, try AI fallback
            if detected.get("confidence", 0.0) < 0.5 and not input.get("deterministic_only", False):
                try:
                    from .parsers.ai_detector import detect_with_ai
                    import os
                    
                    api_key = os.environ.get("OPENAI_API_KEY")
                    if api_key:
                        # Try AI-assisted detection
                        ai_result = detect_with_ai(
                            raw_bytes,
                            filename=filename,
                            deterministic_profile=profile,
                            api_key=api_key,
                        )
                        
                        # Update detection with AI results (advisory only)
                        method = ai_result.get("method", method)
                        format_type = ai_result.get("format", format_type)
                        detected.update({
                            "method": method,
                            "format": format_type,
                            "confidence": ai_result.get("confidence", detected.get("confidence", 0.0)),
                            "signals": detected.get("signals", []) + ai_result.get("signals", []),
                            "ai_assisted": True,
                        })
                        
                        # Try parsing again with AI-detected format
                        registry_format = format_type
                        if format_type in ["excel_xlsx", "excel_xls"]:
                            registry_format = format_type
                        elif format_type in ["csv", "text", "generic"]:
                            registry_format = "csv"
                        
                        # For CSV parsing, pass original format_type in kwargs if different
                        parser_kwargs = {}
                        if registry_format == "csv" and format_type != registry_format:
                            parser_kwargs["format_type"] = format_type
                        
                        try:
                            parsed_data = parse_with_registry(
                                raw_bytes,
                                format_type=registry_format,
                                method=method,
                                **parser_kwargs,
                            )
                            parsing_error = None
                        except Exception as e2:
                            parsing_error = e2
                            errors.append(f"AI-assisted parsing also failed: {e2}")
                except Exception as ai_error:
                    # AI fallback failed - continue with original error
                    errors.append(f"AI fallback unavailable: {ai_error}")
        
        # If parsing still failed, return error
        if parsing_error:
            return IngestionOutput(
                raw_sha256=raw_sha256,
                normalized_bytes=b"",
                normalized_sha256="",
                canonical={},
                detected=detected,
                status="failed",
                errors=[f"Parsing failed: {parsing_error}"],
            )
        
        # 6. Convert to canonical structure
        # Only convert if we have ERT/IP data structure
        if parsed_data and parsed_data.get("format") in ["ert", "ert_ip", "syscal", "agi", "generic_csv"]:
            canonical = to_canonical(parsed_data, method=method)
        elif parsed_data:
            # For generic/unknown formats, create minimal canonical structure
            from .canonical.ert_ip import ERTCanonical
            canonical = ERTCanonical(
                method=method,
                measurements=[],
                metadata={"raw_format": format_type, "parsed_data": parsed_data},
            )
            errors.append(f"Generic format detected, minimal canonical structure created")
        else:
            # No parsed data - create empty canonical
            from .canonical.ert_ip import ERTCanonical
            canonical = ERTCanonical(
                method=method,
                measurements=[],
                metadata={"raw_format": format_type},
            )
            errors.append("No parsed data available")
        
        # 7. Serialize to deterministic JSON
        normalized_bytes = serialize_canonical(canonical)
        
        # 8. Compute normalized hash
        normalized_sha256 = sha256_bytes(normalized_bytes)
        
        # Leased workflows return bytes only; the orchestrator stages them
        # under an immutable attempt path. Preserve the standalone legacy API.
        if not input.get("defer_normalized_upload", False):
            norm_path = normalized_storage_path(raw_path, input["dataset_id"])
            try:
                upload_to_storage(
                    bucket="datasets-norm", path=norm_path, content=normalized_bytes,
                    content_type="application/json", user_id=user_id,
                )
            except TransientError:
                raise
            except Exception as e:
                errors.append(f"Normalized dataset upload failed: {e}")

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
        
    except TransientError:
        raise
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
