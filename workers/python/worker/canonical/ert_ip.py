"""
Canonical schema for ERT/IP data.

Defines standardized data structure with deterministic serialization.
"""

import json
from typing import Dict, Any, List
from dataclasses import dataclass, asdict
from datetime import datetime, timezone


@dataclass
class ElectrodePair:
    """Electrode pair (current or potential)."""
    a: int  # Current electrode A
    b: int  # Current electrode B
    m: int  # Potential electrode M
    n: int  # Potential electrode N


@dataclass
class ERTMeasurement:
    """Single ERT measurement."""
    electrodes: ElectrodePair
    apparent_resistivity: float
    current: float = 0.0
    voltage: float = 0.0
    chargeability: float = 0.0  # IP data
    metadata: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


@dataclass
class ERTCanonical:
    """Canonical ERT/IP dataset structure."""
    method: str  # "ert" or "ert_ip"
    format: str  # Source format (syscal, agi, generic_csv)
    array_type: str = "unknown"  # wenner, schlumberger, dipole-dipole, etc.
    electrode_count: int = 0
    measurements: List[ERTMeasurement] = None
    metadata: Dict[str, Any] = None
    created_at: str = None
    
    def __post_init__(self):
        if self.measurements is None:
            self.measurements = []
        if self.metadata is None:
            self.metadata = {}
        if self.created_at is None:
            self.created_at = datetime.now(timezone.utc).isoformat()


def to_canonical(parsed_data: Dict[str, Any], method: str = "ert") -> ERTCanonical:
    """Convert parsed data to canonical structure.
    
    Args:
        parsed_data: Output from parser
        method: Geophysical method (ert, ert_ip)
        
    Returns:
        ERTCanonical structure
    """
    measurements = []
    for m in parsed_data.get("measurements", []):
        electrodes = ElectrodePair(
            a=m["a"],
            b=m["b"],
            m=m["m"],
            n=m["n"],
        )
        
        measurement = ERTMeasurement(
            electrodes=electrodes,
            apparent_resistivity=m.get("apparent_resistivity", 0.0),
            current=m.get("current", 0.0),
            voltage=m.get("voltage", 0.0),
            chargeability=m.get("chargeability", 0.0),
            metadata=m.get("metadata", {}),
        )
        measurements.append(measurement)
    
    # Determine electrode count from measurements
    all_electrodes = set()
    for m in measurements:
        all_electrodes.add(m.electrodes.a)
        all_electrodes.add(m.electrodes.b)
        all_electrodes.add(m.electrodes.m)
        all_electrodes.add(m.electrodes.n)
    electrode_count = len(all_electrodes)
    
    return ERTCanonical(
        method=method,
        format=parsed_data.get("format", "unknown"),
        measurements=measurements,
        electrode_count=electrode_count,
        metadata={
            "source_format": parsed_data.get("format"),
            "measurement_count": len(measurements),
        },
    )


def serialize_canonical(canonical: ERTCanonical) -> bytes:
    """Serialize canonical structure to deterministic JSON bytes.
    
    Uses sorted keys and stable formatting for reproducibility.
    
    Args:
        canonical: ERTCanonical structure
        
    Returns:
        JSON bytes with deterministic formatting
    """
    # Convert to dict
    data = asdict(canonical)
    
    # Custom serialization for nested structures
    def serialize_value(v: Any) -> Any:
        if isinstance(v, dict):
            return {k: serialize_value(v) for k, v in sorted(v.items())}
        elif isinstance(v, list):
            return [serialize_value(item) for item in v]
        elif isinstance(v, float):
            # Format floats consistently (6 decimal places)
            return round(v, 6)
        else:
            return v
    
    serialized = serialize_value(data)
    
    # Deterministic JSON (sorted keys, no whitespace variance)
    json_str = json.dumps(serialized, sort_keys=True, separators=(",", ":"))
    
    return json_str.encode("utf-8")


def deserialize_canonical(content: bytes) -> ERTCanonical:
    """Deserialize canonical JSON bytes to ERTCanonical structure.
    
    Args:
        content: JSON bytes
        
    Returns:
        ERTCanonical structure
    """
    data = json.loads(content.decode("utf-8"))
    
    # Reconstruct measurements
    measurements = []
    for m_data in data.get("measurements", []):
        electrodes = ElectrodePair(**m_data["electrodes"])
        measurement = ERTMeasurement(
            electrodes=electrodes,
            apparent_resistivity=m_data.get("apparent_resistivity", 0.0),
            current=m_data.get("current", 0.0),
            voltage=m_data.get("voltage", 0.0),
            chargeability=m_data.get("chargeability", 0.0),
            metadata=m_data.get("metadata", {}),
        )
        measurements.append(measurement)
    
    return ERTCanonical(
        method=data.get("method", "ert"),
        format=data.get("format", "unknown"),
        array_type=data.get("array_type", "unknown"),
        electrode_count=data.get("electrode_count", 0),
        measurements=measurements,
        metadata=data.get("metadata", {}),
        created_at=data.get("created_at"),
    )
