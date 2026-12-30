"""
Canonical schema for ERT/IP data.

Defines standardized data structure with deterministic serialization.
"""

import json
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict, field
from .core.survey import SurveyGeometry, infer_dimensionality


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
    # Optional provenance supplied by the caller; never assign processing time here.
    created_at: Optional[str] = None
    survey: Optional[SurveyGeometry] = None  # NEW: Shared survey geometry core

    def __post_init__(self):
        if self.measurements is None:
            self.measurements = []
        if self.metadata is None:
            self.metadata = {}

        # Create default survey geometry if not provided (backward compatibility)
        if self.survey is None:
            self.survey = SurveyGeometry(
                dimensionality="2d",  # Default assumption for ERT
                topology="line",  # Common for ERT surveys
                units="m",
            )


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

    # Build survey geometry from parsed data
    survey = _build_survey_geometry(parsed_data, electrode_count)

    return ERTCanonical(
        method=method,
        format=parsed_data.get("format", "unknown"),
        measurements=measurements,
        electrode_count=electrode_count,
        metadata={
            "source_format": parsed_data.get("format"),
            "measurement_count": len(measurements),
        },
        survey=survey,
    )


def _build_survey_geometry(parsed_data: Dict[str, Any], electrode_count: int) -> SurveyGeometry:
    """Build SurveyGeometry from parsed data.

    This function extracts spatial metadata from parsed data if available,
    or creates a default geometry structure.

    Args:
        parsed_data: Output from parser
        electrode_count: Number of unique electrodes

    Returns:
        SurveyGeometry instance
    """
    # Check if parsed data has explicit spatial metadata
    if "spatial" in parsed_data:
        spatial = parsed_data["spatial"]
        return SurveyGeometry(
            dimensionality=spatial.get("dimensionality", "2d"),
            crs=spatial.get("crs"),
            bounds=spatial.get("bounds"),
            sensors=spatial.get("sensors"),
            topology=spatial.get("topology", "line"),
            units=spatial.get("units", "m"),
            datum=spatial.get("datum"),
            acquisition=spatial.get("acquisition"),
        )

    # Check if parsed data has electrode positions
    if "electrodes" in parsed_data:
        electrodes = parsed_data["electrodes"]
        sensors = []
        for i, electrode in enumerate(electrodes):
            # Handle both tuple and dict formats
            if isinstance(electrode, (list, tuple)):
                if len(electrode) == 2:
                    # (x, z) - 2D
                    sensors.append({"x": float(electrode[0]), "y": 0.0, "z": float(electrode[1]), "id": i, "type": "electrode"})
                elif len(electrode) == 3:
                    # (x, y, z) - 3D
                    sensors.append({"x": float(electrode[0]), "y": float(electrode[1]), "z": float(electrode[2]), "id": i, "type": "electrode"})
            elif isinstance(electrode, dict):
                # Dict format
                sensor = {"id": i, "type": "electrode"}
                if "x" in electrode:
                    sensor["x"] = float(electrode["x"])
                if "y" in electrode:
                    sensor["y"] = float(electrode["y"]) if electrode["y"] is not None else 0.0
                if "z" in electrode:
                    sensor["z"] = float(electrode["z"])
                sensors.append(sensor)

        if sensors:
            dimensionality = infer_dimensionality(sensors)
            return SurveyGeometry(
                dimensionality=dimensionality,
                sensors=sensors,
                topology="line",  # Default for ERT
                units="m",
            )

    # Default: create minimal survey geometry
    return SurveyGeometry(
        dimensionality="2d",  # Default assumption
        topology="line",
        units="m",
    )


def serialize_canonical(canonical: ERTCanonical) -> bytes:
    """Serialize canonical structure to deterministic JSON bytes.

    Uses sorted keys and stable formatting for reproducibility.
    Independent conversions have identical bytes when their input is identical.
    Explicit historical timestamps are preserved; absent timestamps remain null.
    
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
        elif hasattr(v, "__dict__") and not isinstance(v, (str, int, float, bool, type(None))):
            # Handle dataclass instances (like SurveyGeometry)
            return serialize_value(asdict(v))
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
    
    # Reconstruct survey geometry if present
    survey = None
    if "survey" in data and data["survey"]:
        survey_data = data["survey"]
        survey = SurveyGeometry(
            dimensionality=survey_data.get("dimensionality", "2d"),
            crs=survey_data.get("crs"),
            bounds=survey_data.get("bounds"),
            sensors=survey_data.get("sensors"),
            topology=survey_data.get("topology"),
            units=survey_data.get("units", "m"),
            datum=survey_data.get("datum"),
            acquisition=survey_data.get("acquisition"),
        )
    
    return ERTCanonical(
        method=data.get("method", "ert"),
        format=data.get("format", "unknown"),
        array_type=data.get("array_type", "unknown"),
        electrode_count=data.get("electrode_count", 0),
        measurements=measurements,
        metadata=data.get("metadata", {}),
        created_at=data.get("created_at"),
        survey=survey,
    )
