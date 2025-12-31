"""
ERT CSV parser.

Parses various ERT CSV formats (Syscal, AGI, generic) into structured data.
"""

import csv
import io
from typing import Dict, Any, List, Optional
import re


class ERTParseError(Exception):
    """Error parsing ERT CSV data."""
    pass


def parse_ert_csv(content: bytes, format_type: str = "auto") -> Dict[str, Any]:
    """Parse ERT CSV file into structured data.
    
    Args:
        content: CSV file content as bytes
        format_type: Format type ("syscal", "agi", "generic_csv", or "auto")
        
    Returns:
        Parsed data structure with electrodes, measurements, geometry
        
    Raises:
        ERTParseError: If parsing fails
    """
    try:
        text = content.decode("utf-8", errors="replace")
    except Exception as e:
        raise ERTParseError(f"Failed to decode file: {e}")
    
    # Auto-detect format if needed
    if format_type == "auto":
        from .detector import detect_ert_csv_format
        detection = detect_ert_csv_format(content)
        format_type = detection["format"]
    
    # Parse based on format
    if format_type == "syscal":
        return parse_syscal_csv(text)
    elif format_type == "agi":
        return parse_agi_csv(text)
    else:
        return parse_generic_csv(text)


def parse_syscal_csv(text: str) -> Dict[str, Any]:
    """Parse Syscal format CSV.
    
    Expected columns: a, b, m, n, Rhoa, I, V, etc.
    """
    reader = csv.DictReader(io.StringIO(text))
    rows = list(reader)
    
    if not rows:
        raise ERTParseError("Empty CSV file")
    
    # Extract required columns
    required_cols = ["a", "b", "m", "n"]
    missing = [col for col in required_cols if col not in rows[0]]
    if missing:
        raise ERTParseError(f"Missing required columns: {missing}")
    
    measurements = []
    for i, row in enumerate(rows, 1):
        try:
            measurement = {
                "a": int(float(row["a"])),
                "b": int(float(row["b"])),
                "m": int(float(row["m"])),
                "n": int(float(row["n"])),
            }
            
            # Apparent resistivity (Rhoa)
            if "Rhoa" in row and row["Rhoa"]:
                measurement["apparent_resistivity"] = float(row["Rhoa"])
            
            # Current and voltage if present
            if "I" in row and row["I"]:
                measurement["current"] = float(row["I"])
            if "V" in row and row["V"]:
                measurement["voltage"] = float(row["V"])
            
            # IP data if present
            if "Msec" in row and row["Msec"]:
                measurement["chargeability"] = float(row["Msec"])
            
            measurements.append(measurement)
        except (ValueError, KeyError) as e:
            raise ERTParseError(f"Error parsing row {i}: {e}")
    
    return {
        "format": "syscal",
        "measurements": measurements,
        "count": len(measurements),
    }


def parse_agi_csv(text: str) -> Dict[str, Any]:
    """Parse AGI format CSV.
    
    Similar structure to Syscal but may have different column names.
    """
    reader = csv.DictReader(io.StringIO(text))
    rows = list(reader)
    
    if not rows:
        raise ERTParseError("Empty CSV file")
    
    # Try to find electrode columns (case-insensitive)
    header_lower = {k.lower(): k for k in rows[0].keys()}
    
    electrode_map = {}
    for std_name in ["a", "b", "m", "n"]:
        for variant in [std_name, f"electrode_{std_name}", f"{std_name}_electrode"]:
            if variant in header_lower:
                electrode_map[std_name] = header_lower[variant]
                break
    
    if len(electrode_map) < 4:
        raise ERTParseError(f"Could not find all electrode columns. Found: {list(electrode_map.keys())}")
    
    measurements = []
    for i, row in enumerate(rows, 1):
        try:
            measurement = {
                "a": int(float(row[electrode_map["a"]])),
                "b": int(float(row[electrode_map["b"]])),
                "m": int(float(row[electrode_map["m"]])),
                "n": int(float(row[electrode_map["n"]])),
            }
            
            # Find resistivity column
            for col_name, col_key in header_lower.items():
                if "resist" in col_name or "rho" in col_name:
                    if row[col_key]:
                        measurement["apparent_resistivity"] = float(row[col_key])
                    break
            
            measurements.append(measurement)
        except (ValueError, KeyError) as e:
            raise ERTParseError(f"Error parsing row {i}: {e}")
    
    return {
        "format": "agi",
        "measurements": measurements,
        "count": len(measurements),
    }


def parse_generic_csv(text: str) -> Dict[str, Any]:
    """Parse generic ERT CSV format.
    
    Attempts to auto-detect column structure.
    """
    reader = csv.DictReader(io.StringIO(text))
    rows = list(reader)
    
    if not rows:
        raise ERTParseError("Empty CSV file")
    
    # Find electrode columns (case-insensitive)
    header_lower = {k.lower(): k for k in rows[0].keys()}
    
    electrode_map = {}
    for std_name in ["a", "b", "m", "n"]:
        # Try exact match first
        if std_name in header_lower:
            electrode_map[std_name] = header_lower[std_name]
        else:
            # Try variants
            for variant in [f"electrode_{std_name}", f"{std_name}_electrode", f"elec_{std_name}"]:
                if variant in header_lower:
                    electrode_map[std_name] = header_lower[variant]
                    break
    
    if len(electrode_map) < 4:
        raise ERTParseError(f"Could not find all electrode columns. Available: {list(rows[0].keys())}")
    
    measurements = []
    for i, row in enumerate(rows, 1):
        try:
            measurement = {
                "a": int(float(row[electrode_map["a"]])),
                "b": int(float(row[electrode_map["b"]])),
                "m": int(float(row[electrode_map["m"]])),
                "n": int(float(row[electrode_map["n"]])),
            }
            
            # Try to find resistivity/resistance column
            for col_name, col_key in header_lower.items():
                if any(term in col_name for term in ["resist", "rho", "apparent"]):
                    if row[col_key] and row[col_key].strip():
                        try:
                            measurement["apparent_resistivity"] = float(row[col_key])
                        except ValueError:
                            pass
                    break
            
            measurements.append(measurement)
        except (ValueError, KeyError) as e:
            raise ERTParseError(f"Error parsing row {i}: {e}")
    
    return {
        "format": "generic_csv",
        "measurements": measurements,
        "count": len(measurements),
    }
