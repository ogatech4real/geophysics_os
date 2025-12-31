"""
Format detection for geophysical data files.

Detects method and format with confidence scoring.
"""

import csv
import io
from typing import Dict, Any, Optional


def detect_ert_csv_format(content: bytes) -> Dict[str, Any]:
    """Detect ERT CSV format and method.
    
    Analyzes file headers and structure to determine:
    - Method (ERT, IP, ERT+IP)
    - Format (Syscal, AGI, generic)
    - Confidence level
    
    Args:
        content: File content as bytes
        
    Returns:
        Detection result with method, format, confidence, signals
    """
    try:
        text = content.decode("utf-8", errors="ignore")
        lines = text.split("\n")[:50]  # Analyze first 50 lines
    except Exception:
        return {
            "method": "unknown",
            "format": "unknown",
            "confidence": 0.0,
            "signals": ["Failed to decode file as UTF-8"],
        }
    
    signals = []
    confidence = 0.0
    method = "unknown"
    format_type = "unknown"
    
    # Check for Syscal format markers
    syscal_markers = [
        "Syscal",
        "IRIS Instruments",
        "a", "b", "m", "n",  # Electrode columns
        "Rhoa",  # Apparent resistivity
    ]
    syscal_score = sum(1 for marker in syscal_markers if marker in text[:500])
    
    if syscal_score >= 3:
        format_type = "syscal"
        confidence += 0.6
        signals.append("Syscal format markers detected")
    
    # Check for AGI format markers
    agi_markers = [
        "AGI",
        "Advanced Geosciences",
        "Resistivity",
    ]
    agi_score = sum(1 for marker in agi_markers if marker in text[:500])
    
    if agi_score >= 2 and syscal_score < 3:
        format_type = "agi"
        confidence += 0.5
        signals.append("AGI format markers detected")
    
    # Check for electrode columns (a, b, m, n)
    has_electrodes = any(
        col in text[:500].lower()
        for col in ["\ta\t", "\tb\t", "\tm\t", "\tn\t", ",a,", ",b,", ",m,", ",n,"]
    )
    
    if has_electrodes:
        confidence += 0.3
        signals.append("Electrode columns (a, b, m, n) detected")
    
    # Check for apparent resistivity
    has_resistivity = any(
        term in text[:500].lower()
        for term in ["rhoa", "apparent", "resistivity", "resistance"]
    )
    
    if has_resistivity:
        confidence += 0.2
        signals.append("Resistivity data detected")
    
    # Check for IP data (chargeability, decay)
    has_ip = any(
        term in text[:500].lower()
        for term in ["chargeability", "ip", "decay", "msec"]
    )
    
    if has_ip:
        method = "ert_ip"
        confidence += 0.2
        signals.append("IP data detected")
    elif has_resistivity or has_electrodes:
        method = "ert"
        confidence += 0.1
    
    # Check for generic CSV structure
    try:
        reader = csv.reader(io.StringIO(text[:1000]))
        rows = list(reader)[:10]
        if len(rows) >= 3:  # Header + at least 2 data rows
            confidence += 0.1
            signals.append("Valid CSV structure detected")
    except Exception:
        pass
    
    # Normalize confidence
    confidence = min(confidence, 1.0)
    
    # Determine format if still unknown
    if format_type == "unknown" and confidence >= 0.3:
        format_type = "generic_csv"
        signals.append("Generic ERT CSV format")
    
    return {
        "method": method if method != "unknown" else "ert",
        "format": format_type if format_type != "unknown" else "csv",
        "confidence": round(confidence, 2),
        "signals": signals,
    }

