"""
Common QC utilities.

Shared utilities: robust stats, missing-value checks, unit normalization,
deterministic JSON serialization.
"""

import json
import math
from typing import List, Dict, Any, Optional
import statistics


def robust_mean(values: List[float]) -> Optional[float]:
    """Compute robust mean using median of medians.
    
    Args:
        values: List of numeric values
        
    Returns:
        Robust mean or None if empty
    """
    if not values:
        return None
    
    # Remove NaN and infinite values
    clean = [v for v in values if math.isfinite(v)]
    if not clean:
        return None
    
    return statistics.median(clean)


def robust_std(values: List[float]) -> Optional[float]:
    """Compute robust standard deviation using MAD.
    
    Args:
        values: List of numeric values
        
    Returns:
        Robust standard deviation or None if empty
    """
    if not values:
        return None
    
    # Remove NaN and infinite values
    clean = [v for v in values if math.isfinite(v)]
    if not clean:
        return None
    
    if len(clean) < 2:
        return 0.0
    
    median = statistics.median(clean)
    mad = statistics.median([abs(v - median) for v in clean])
    
    # Convert MAD to approximate standard deviation
    return mad * 1.4826


def detect_outliers_mad(values: List[float], threshold: float = 3.0) -> List[int]:
    """Detect outliers using Median Absolute Deviation (MAD).
    
    Args:
        values: List of numeric values
        threshold: MAD threshold (default 3.0)
        
    Returns:
        List of outlier indices
    """
    if not values:
        return []
    
    clean_values = [(i, v) for i, v in enumerate(values) if math.isfinite(v)]
    if len(clean_values) < 2:
        return []
    
    median = statistics.median([v for _, v in clean_values])
    mad = statistics.median([abs(v - median) for _, v in clean_values])
    
    if mad == 0:
        return []
    
    outliers = []
    for i, v in clean_values:
        z_score = abs((v - median) / mad) if mad > 0 else 0
        if z_score > threshold:
            outliers.append(i)
    
    return outliers


def detect_outliers_zscore(values: List[float], threshold: float = 3.0) -> List[int]:
    """Detect outliers using Z-score.
    
    Args:
        values: List of numeric values
        threshold: Z-score threshold (default 3.0)
        
    Returns:
        List of outlier indices
    """
    if not values:
        return []
    
    clean_values = [(i, v) for i, v in enumerate(values) if math.isfinite(v)]
    if len(clean_values) < 2:
        return []
    
    try:
        mean = statistics.mean([v for _, v in clean_values])
        stdev = statistics.stdev([v for _, v in clean_values])
    except statistics.StatisticsError:
        return []
    
    if stdev == 0:
        return []
    
    outliers = []
    for i, v in clean_values:
        z_score = abs((v - mean) / stdev)
        if z_score > threshold:
            outliers.append(i)
    
    return outliers


def check_missing_values(values: List[Any]) -> Dict[str, Any]:
    """Check for missing values in a list.
    
    Args:
        values: List of values
        
    Returns:
        Dictionary with missing value statistics
    """
    total = len(values)
    if total == 0:
        return {
            "total": 0,
            "missing": 0,
            "missing_pct": 0.0,
            "has_missing": False,
        }
    
    missing = sum(1 for v in values if v is None or (isinstance(v, float) and math.isnan(v)))
    
    return {
        "total": total,
        "missing": missing,
        "missing_pct": (missing / total) * 100.0,
        "has_missing": missing > 0,
    }


def normalize_units(value: float, from_unit: str, to_unit: str) -> float:
    """Normalize units (basic implementation).
    
    Args:
        value: Value to convert
        from_unit: Source unit
        to_unit: Target unit
        
    Returns:
        Converted value
    """
    # Basic unit conversions
    conversions = {
        ("ohm_m", "ohm_cm"): lambda x: x * 100,
        ("ohm_cm", "ohm_m"): lambda x: x / 100,
        ("ms", "s"): lambda x: x / 1000,
        ("s", "ms"): lambda x: x * 1000,
    }
    
    key = (from_unit, to_unit)
    if key in conversions:
        return conversions[key](value)
    
    # If units match or unknown, return as-is
    if from_unit == to_unit:
        return value
    
    # Default: no conversion
    return value


def serialize_qc_result(result: Dict[str, Any]) -> bytes:
    """Serialize QC result to deterministic JSON.
    
    Args:
        result: QC result dictionary
        
    Returns:
        JSON bytes with deterministic formatting
    """
    def serialize_value(v: Any) -> Any:
        if isinstance(v, dict):
            return {k: serialize_value(v) for k, v in sorted(v.items())}
        elif isinstance(v, list):
            return [serialize_value(item) for item in v]
        elif isinstance(v, float):
            # Format floats consistently (6 decimal places)
            if math.isnan(v):
                return None
            if math.isinf(v):
                return None
            return round(v, 6)
        elif isinstance(v, bool):
            return v
        elif isinstance(v, (int, str)):
            return v
        elif v is None:
            return None
        else:
            return str(v)
    
    serialized = serialize_value(result)
    json_str = json.dumps(serialized, sort_keys=True, separators=(",", ":"))
    return json_str.encode("utf-8")


def compute_basic_stats(values: List[float]) -> Dict[str, float]:
    """Compute basic statistics for a list of values.
    
    Args:
        values: List of numeric values
        
    Returns:
        Dictionary with statistics
    """
    clean = [v for v in values if math.isfinite(v)]
    
    if not clean:
        return {
            "count": 0,
            "min": None,
            "max": None,
            "mean": None,
            "median": None,
            "stdev": None,
        }
    
    try:
        return {
            "count": len(clean),
            "min": float(min(clean)),
            "max": float(max(clean)),
            "mean": float(statistics.mean(clean)),
            "median": float(statistics.median(clean)),
            "stdev": float(statistics.stdev(clean)) if len(clean) > 1 else 0.0,
        }
    except statistics.StatisticsError:
        return {
            "count": len(clean),
            "min": float(clean[0]) if clean else None,
            "max": float(clean[0]) if clean else None,
            "mean": float(clean[0]) if clean else None,
            "median": float(clean[0]) if clean else None,
            "stdev": 0.0,
        }

