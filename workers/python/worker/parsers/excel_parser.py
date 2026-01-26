"""
Excel file parser for geophysical data.

Supports .xlsx and .xls formats.
Converts Excel data to canonical ERT/IP format.
"""

import io
from typing import Dict, Any, List, Optional
import pandas as pd


class ExcelParseError(Exception):
    """Error parsing Excel file."""
    pass


def parse_excel(content: bytes, sheet_name: Optional[str] = None) -> Dict[str, Any]:
    """Parse Excel file into structured data.
    
    Args:
        content: Excel file content as bytes
        sheet_name: Optional sheet name (defaults to first sheet)
        
    Returns:
        Parsed data structure with measurements, format info
        
    Raises:
        ExcelParseError: If parsing fails
    """
    try:
        # Read Excel file from bytes
        excel_file = io.BytesIO(content)
        
        # Try to read with openpyxl engine (supports .xlsx)
        try:
            if sheet_name:
                df = pd.read_excel(excel_file, sheet_name=sheet_name, engine='openpyxl')
            else:
                # Read first sheet
                df = pd.read_excel(excel_file, engine='openpyxl')
        except Exception:
            # Fallback to xlrd for .xls files
            excel_file.seek(0)
            if sheet_name:
                df = pd.read_excel(excel_file, sheet_name=sheet_name, engine='xlrd')
            else:
                df = pd.read_excel(excel_file, engine='xlrd')
        
        if df.empty:
            raise ExcelParseError("Excel file is empty")
        
        # Normalize column names (lowercase, strip whitespace)
        df.columns = [str(col).strip().lower() for col in df.columns]
        
        # Detect format based on columns
        format_type = detect_excel_format(df)
        
        # Parse based on detected format
        if format_type == "ert" or format_type == "ert_ip":
            return parse_ert_excel(df, format_type)
        else:
            # Generic Excel - try to infer structure
            return parse_generic_excel(df)
    
    except pd.errors.EmptyDataError:
        raise ExcelParseError("Excel file is empty")
    except Exception as e:
        raise ExcelParseError(f"Failed to parse Excel file: {e}") from e


def detect_excel_format(df: pd.DataFrame) -> str:
    """Detect Excel format (ERT, IP, ERT+IP, generic).
    
    Args:
        df: DataFrame with normalized column names
        
    Returns:
        Format type string
    """
    columns = [col.lower() for col in df.columns]
    
    # Check for electrode columns
    has_electrodes = all(col in columns for col in ["a", "b", "m", "n"])
    
    # Check for resistivity columns
    has_resistivity = any(
        col in columns for col in ["rhoa", "apparent resistivity", "resistivity", "resistance"]
    )
    
    # Check for IP columns
    has_ip = any(
        col in columns for col in ["chargeability", "ip", "msec", "ms", "decay"]
    )
    
    if has_electrodes and has_resistivity and has_ip:
        return "ert_ip"
    elif has_electrodes and has_resistivity:
        return "ert"
    elif has_electrodes:
        return "ert"  # Default to ERT if electrodes present
    else:
        return "generic"


def parse_ert_excel(df: pd.DataFrame, format_type: str) -> Dict[str, Any]:
    """Parse ERT/IP Excel data.
    
    Args:
        df: DataFrame with ERT/IP data
        format_type: "ert" or "ert_ip"
        
    Returns:
        Parsed data structure
    """
    measurements = []
    columns = [col.lower() for col in df.columns]
    
    # Required columns
    required = ["a", "b", "m", "n"]
    missing = [col for col in required if col not in columns]
    if missing:
        raise ExcelParseError(f"Missing required columns: {missing}")
    
    # Process each row
    for idx, row in df.iterrows():
        try:
            measurement = {
                "a": int(float(row["a"])),
                "b": int(float(row["b"])),
                "m": int(float(row["m"])),
                "n": int(float(row["n"])),
            }
            
            # Apparent resistivity
            rhoa_cols = ["rhoa", "apparent resistivity", "resistivity", "resistance"]
            for col in rhoa_cols:
                if col in columns and pd.notna(row[col]):
                    measurement["apparent_resistivity"] = float(row[col])
                    break
            
            # Current and voltage (optional)
            if "i" in columns and pd.notna(row["i"]):
                measurement["current"] = float(row["i"])
            if "v" in columns and pd.notna(row["v"]):
                measurement["voltage"] = float(row["v"])
            
            # IP data (chargeability)
            if format_type == "ert_ip":
                ip_cols = ["chargeability", "ip", "msec", "ms", "decay"]
                for col in ip_cols:
                    if col in columns and pd.notna(row[col]):
                        measurement["chargeability"] = float(row[col])
                        break
            
            measurements.append(measurement)
        
        except (ValueError, KeyError) as e:
            # Skip invalid rows but log warning
            continue
    
    if not measurements:
        raise ExcelParseError("No valid measurements found in Excel file")
    
    return {
        "format": format_type,
        "measurements": measurements,
        "count": len(measurements),
    }


def parse_generic_excel(df: pd.DataFrame) -> Dict[str, Any]:
    """Parse generic Excel data (fallback).
    
    Args:
        df: DataFrame with generic data
        
    Returns:
        Parsed data structure
    """
    # Convert to list of dicts
    records = df.to_dict("records")
    
    return {
        "format": "generic",
        "data": records,
        "count": len(records),
        "columns": list(df.columns),
    }
