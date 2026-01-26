"""
Deterministic file format profiling.

Detects file formats, MIME types, and structure WITHOUT AI.
Fast, free, and deterministic.
"""

import csv
import io
import json
import struct
from typing import Dict, Any, Optional, Tuple
from pathlib import Path


# Magic bytes for format detection
EXCEL_XLSX_MAGIC = b"PK\x03\x04"  # ZIP-based format (XLSX, DOCX, etc.)
EXCEL_XLS_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"  # OLE2 format (XLS)
JSON_MAGIC_START = b"{"
JSON_MAGIC_START_ALT = b"["
CSV_INDICATORS = [b",", b"\t", b";"]


def detect_file_format(content: bytes, filename: Optional[str] = None) -> Dict[str, Any]:
    """Detect file format deterministically.
    
    Args:
        content: File content as bytes
        filename: Optional filename for extension-based detection
        
    Returns:
        Detection result with format, mime_type, confidence, signals
    """
    signals = []
    format_type = "unknown"
    mime_type = "application/octet-stream"
    confidence = 0.0
    
    if not content:
        return {
            "format": "unknown",
            "mime_type": "application/octet-stream",
            "confidence": 0.0,
            "signals": ["Empty file"],
        }
    
    # 1. Check magic bytes (most reliable)
    if content.startswith(EXCEL_XLSX_MAGIC):
        # Could be XLSX, DOCX, PPTX - check for Excel-specific markers
        if b"xl/" in content[:2000] or b"worksheets/" in content[:2000]:
            format_type = "excel_xlsx"
            mime_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            confidence = 0.95
            signals.append("Excel XLSX magic bytes detected")
        else:
            # ZIP-based but not Excel
            format_type = "zip"
            mime_type = "application/zip"
            confidence = 0.8
            signals.append("ZIP archive detected (not Excel)")
    
    elif content.startswith(EXCEL_XLS_MAGIC):
        format_type = "excel_xls"
        mime_type = "application/vnd.ms-excel"
        confidence = 0.95
        signals.append("Excel XLS (OLE2) magic bytes detected")
    
    elif content.startswith(JSON_MAGIC_START) or content.startswith(JSON_MAGIC_START_ALT):
        # Try to parse as JSON
        try:
            text = content.decode("utf-8", errors="strict")
            json.loads(text)
            format_type = "json"
            mime_type = "application/json"
            confidence = 0.9
            signals.append("Valid JSON structure detected")
        except (UnicodeDecodeError, json.JSONDecodeError):
            # Looks like JSON but invalid
            format_type = "text"
            mime_type = "text/plain"
            confidence = 0.3
            signals.append("JSON-like but invalid structure")
    
    # 2. Check filename extension (fallback)
    elif filename:
        ext = Path(filename).suffix.lower()
        if ext in [".xlsx", ".xlsm", ".xlsb"]:
            format_type = "excel_xlsx"
            mime_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            confidence = 0.7
            signals.append(f"Excel extension detected: {ext}")
        elif ext == ".xls":
            format_type = "excel_xls"
            mime_type = "application/vnd.ms-excel"
            confidence = 0.7
            signals.append("Excel XLS extension detected")
        elif ext == ".json":
            format_type = "json"
            mime_type = "application/json"
            confidence = 0.7
            signals.append("JSON extension detected")
        elif ext == ".csv":
            format_type = "csv"
            mime_type = "text/csv"
            confidence = 0.6
            signals.append("CSV extension detected")
    
    # 3. Try to decode as text and analyze structure
    if format_type == "unknown":
        try:
            text = content.decode("utf-8", errors="ignore")
            lines = text.split("\n")[:100]  # Analyze first 100 lines
            
            # Check for CSV structure
            if len(lines) >= 2:
                # Try to parse as CSV
                try:
                    reader = csv.reader(io.StringIO("\n".join(lines[:10])))
                    rows = list(reader)
                    if len(rows) >= 2:
                        # Has at least header + 1 data row
                        format_type = "csv"
                        mime_type = "text/csv"
                        confidence = 0.6
                        signals.append("CSV structure detected (text analysis)")
                except Exception:
                    pass
            
            # Check for JSON structure (if not already detected)
            if format_type == "unknown":
                try:
                    json.loads(text)
                    format_type = "json"
                    mime_type = "application/json"
                    confidence = 0.7
                    signals.append("JSON structure detected (text analysis)")
                except (json.JSONDecodeError, ValueError):
                    pass
            
            # Check for plain text
            if format_type == "unknown" and len(text) > 0:
                # If mostly printable ASCII, likely text
                printable_ratio = sum(1 for c in text[:1000] if c.isprintable() or c.isspace()) / min(1000, len(text))
                if printable_ratio > 0.9:
                    format_type = "text"
                    mime_type = "text/plain"
                    confidence = 0.5
                    signals.append("Plain text detected")
        
        except Exception:
            # Binary or encoding issues
            format_type = "binary"
            mime_type = "application/octet-stream"
            confidence = 0.4
            signals.append("Binary format detected (cannot decode as text)")
    
    return {
        "format": format_type,
        "mime_type": mime_type,
        "confidence": round(confidence, 2),
        "signals": signals,
    }


def profile_file_structure(content: bytes, format_type: str) -> Dict[str, Any]:
    """Profile file structure for detected format.
    
    Args:
        content: File content as bytes
        format_type: Detected format type
        
    Returns:
        Structure information (columns, rows, headers, etc.)
    """
    structure = {
        "has_headers": False,
        "column_count": 0,
        "row_count": 0,
        "key_columns": [],
        "data_types": {},
    }
    
    if format_type in ["csv", "text"]:
        try:
            text = content.decode("utf-8", errors="ignore")
            lines = text.split("\n")[:100]
            
            if len(lines) >= 2:
                reader = csv.reader(io.StringIO("\n".join(lines[:10])))
                rows = list(reader)
                
                if len(rows) >= 2:
                    structure["has_headers"] = True
                    structure["column_count"] = len(rows[0])
                    structure["row_count"] = len(rows) - 1  # Exclude header
                    structure["key_columns"] = rows[0] if rows else []
                    
                    # Infer data types from first data row
                    if len(rows) >= 2:
                        for i, val in enumerate(rows[1]):
                            if i < len(structure["key_columns"]):
                                col_name = structure["key_columns"][i]
                                try:
                                    float(val)
                                    structure["data_types"][col_name] = "float"
                                except ValueError:
                                    structure["data_types"][col_name] = "string"
        
        except Exception:
            pass
    
    elif format_type == "json":
        try:
            text = content.decode("utf-8", errors="strict")
            data = json.loads(text)
            
            if isinstance(data, dict):
                structure["key_columns"] = list(data.keys())
                structure["column_count"] = len(data.keys())
                structure["has_headers"] = True
            elif isinstance(data, list) and len(data) > 0:
                if isinstance(data[0], dict):
                    structure["key_columns"] = list(data[0].keys())
                    structure["column_count"] = len(data[0].keys())
                    structure["row_count"] = len(data)
                    structure["has_headers"] = True
        
        except Exception:
            pass
    
    return structure


def detect_geophysical_method(content: bytes, format_type: str, structure: Dict[str, Any]) -> Dict[str, Any]:
    """Detect geophysical method from file content.
    
    This is a deterministic method detection (no AI).
    Uses pattern matching and signal detection.
    
    Args:
        content: File content as bytes
        format_type: Detected file format
        structure: File structure information
        
    Returns:
        Method detection result with method, confidence, signals
    """
    signals = []
    method = "unknown"
    confidence = 0.0
    
    try:
        # Try to decode as text
        if format_type in ["csv", "text", "json"]:
            text = content.decode("utf-8", errors="ignore").lower()
        else:
            # For Excel, we'll need to parse it first (handled in parser)
            return {
                "method": "unknown",
                "confidence": 0.0,
                "signals": ["Cannot detect method from binary format without parsing"],
            }
        
        # Check for ERT/IP indicators
        ert_indicators = [
            "a", "b", "m", "n",  # Electrode columns
            "rhoa", "apparent", "resistivity", "resistance",
            "electrode", "quadrupole",
        ]
        ert_score = sum(1 for indicator in ert_indicators if indicator in text[:2000])
        
        ip_indicators = [
            "chargeability", "ip", "decay", "msec", "ms",
            "induced polarization",
        ]
        ip_score = sum(1 for indicator in ip_indicators if indicator in text[:2000])
        
        # Check structure for electrode columns
        key_cols_lower = [col.lower() for col in structure.get("key_columns", [])]
        has_electrodes = any(col in ["a", "b", "m", "n"] for col in key_cols_lower)
        
        if has_electrodes:
            confidence += 0.4
            signals.append("Electrode columns (a, b, m, n) detected in structure")
        
        if ert_score >= 3:
            confidence += 0.3
            signals.append(f"ERT indicators detected (score: {ert_score})")
        
        if ip_score >= 2:
            method = "ert_ip"
            confidence += 0.2
            signals.append(f"IP indicators detected (score: {ip_score})")
        elif ert_score >= 2 or has_electrodes:
            method = "ert"
            confidence += 0.2
            signals.append("ERT method detected")
        
        # Check for other geophysical methods
        seismic_indicators = ["seismic", "velocity", "travel time", "shot", "receiver"]
        if any(indicator in text[:2000] for indicator in seismic_indicators):
            method = "seismic"
            confidence = 0.5
            signals.append("Seismic indicators detected")
        
        gpr_indicators = ["gpr", "ground penetrating radar", "radar", "antenna"]
        if any(indicator in text[:2000] for indicator in gpr_indicators):
            method = "gpr"
            confidence = 0.5
            signals.append("GPR indicators detected")
        
        # Normalize confidence
        confidence = min(confidence, 1.0)
        
        if method == "unknown" and confidence > 0.3:
            method = "ert"  # Default to ERT if we have some confidence
        
        return {
            "method": method,
            "confidence": round(confidence, 2),
            "signals": signals,
        }
    
    except Exception as e:
        return {
            "method": "unknown",
            "confidence": 0.0,
            "signals": [f"Method detection failed: {e}"],
        }


def profile_file(content: bytes, filename: Optional[str] = None) -> Dict[str, Any]:
    """Complete file profiling (format + structure + method).
    
    This is the main entry point for deterministic file profiling.
    
    Args:
        content: File content as bytes
        filename: Optional filename for extension-based detection
        
    Returns:
        Complete profile with format, structure, method detection
    """
    # 1. Detect file format
    format_result = detect_file_format(content, filename)
    
    # 2. Profile structure
    structure = profile_file_structure(content, format_result["format"])
    
    # 3. Detect geophysical method
    method_result = detect_geophysical_method(content, format_result["format"], structure)
    
    return {
        "format": format_result["format"],
        "mime_type": format_result["mime_type"],
        "format_confidence": format_result["confidence"],
        "structure": structure,
        "method": method_result["method"],
        "method_confidence": method_result["confidence"],
        "signals": format_result["signals"] + method_result["signals"],
        "overall_confidence": round(
            (format_result["confidence"] + method_result["confidence"]) / 2, 2
        ),
    }
