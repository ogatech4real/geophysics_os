"""
Canonical schema for Seismic data.

Defines standardized data structure with deterministic serialization.
CRITICAL: All times normalized to seconds, all distances normalized to meters.
"""

import json
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from datetime import datetime, timezone
from .core.survey import SurveyGeometry, infer_dimensionality, validate_survey_geometry


@dataclass
class SeismicCanonical:
    """Canonical representation of seismic data.
    
    CRITICAL: All times are in seconds, all distances are in meters (SI units).
    Original units are stored in metadata only.
    """
    
    # Spatial metadata (required)
    survey: SurveyGeometry  # From canonical.core.survey
    
    # Shot/receiver geometry
    shots: List[Dict[str, Any]]  # [{id, x, y, z, time0?}, ...]
    receivers: List[Dict[str, Any]]  # [{id, x, y, z}, ...]
    
    # Travel-time picks
    picks: List[Dict[str, Any]]  # [{shot_id, receiver_id, t_first_arrival, uncertainty?}, ...]
    
    # Survey organization
    line_id: Optional[str] = None  # For multi-line surveys
    survey_id: Optional[str] = None  # For grouping multiple lines
    
    # Metadata
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: Optional[str] = None
    
    def __post_init__(self):
        """Post-initialization validation and defaults."""
        if self.created_at is None:
            self.created_at = datetime.now(timezone.utc).isoformat()
        
        # Ensure metadata exists
        if self.metadata is None:
            self.metadata = {}
        
        # Validate survey geometry
        errors = validate_survey_geometry(self.survey)
        if errors:
            raise ValueError(f"Invalid survey geometry: {', '.join(errors)}")
        
        # Validate picks reference valid shots/receivers
        self._validate_picks()
    
    def _validate_picks(self):
        """Validate that picks reference valid shot and receiver IDs."""
        shot_ids = {s["id"] for s in self.shots}
        receiver_ids = {r["id"] for r in self.receivers}
        
        for i, pick in enumerate(self.picks):
            shot_id = pick.get("shot_id")
            receiver_id = pick.get("receiver_id")
            
            if shot_id not in shot_ids:
                raise ValueError(f"Pick {i} references invalid shot_id: {shot_id}")
            if receiver_id not in receiver_ids:
                raise ValueError(f"Pick {i} references invalid receiver_id: {receiver_id}")
            
            # Validate travel time is positive
            t = pick.get("t_first_arrival")
            if t is None or t <= 0:
                raise ValueError(f"Pick {i} has invalid travel time: {t}")


def normalize_time_to_seconds(value: float, units: str) -> float:
    """Normalize time value to seconds (SI units).
    
    CRITICAL: All times must be normalized to seconds at ingestion.
    
    Args:
        value: Time value in original units
        units: Original units ("s", "ms", "ns")
        
    Returns:
        Time value in seconds
    """
    units_lower = units.lower()
    if units_lower == "s" or units_lower == "seconds":
        return value
    elif units_lower == "ms" or units_lower == "milliseconds":
        return value / 1000.0
    elif units_lower == "ns" or units_lower == "nanoseconds":
        return value / 1e9
    else:
        raise ValueError(f"Unknown time units: {units}")


def normalize_distance_to_meters(value: float, units: str) -> float:
    """Normalize distance value to meters (SI units).
    
    CRITICAL: All distances must be normalized to meters at ingestion.
    
    Args:
        value: Distance value in original units
        units: Original units ("m", "ft", "km")
        
    Returns:
        Distance value in meters
    """
    units_lower = units.lower()
    if units_lower == "m" or units_lower == "meters":
        return value
    elif units_lower == "ft" or units_lower == "feet":
        return value * 0.3048  # 1 ft = 0.3048 m
    elif units_lower == "km" or units_lower == "kilometers":
        return value * 1000.0
    else:
        raise ValueError(f"Unknown distance units: {units}")


def to_canonical(parsed_data: Dict[str, Any], method: str = "seismic") -> SeismicCanonical:
    """Convert parsed data to canonical structure.
    
    CRITICAL: Normalizes all times to seconds and all distances to meters.
    Stores original units in metadata.
    
    Args:
        parsed_data: Output from parser
        method: Geophysical method (seismic)
        
    Returns:
        SeismicCanonical structure
    """
    # Extract original units from parsed data
    original_time_units = parsed_data.get("time_units", "s")
    original_distance_units = parsed_data.get("distance_units", "m")
    
    # Normalize shots
    shots = []
    for shot in parsed_data.get("shots", []):
        normalized_shot = {
            "id": shot["id"],
            "x": normalize_distance_to_meters(shot["x"], original_distance_units),
            "y": normalize_distance_to_meters(shot.get("y", 0.0), original_distance_units) if shot.get("y") is not None else 0.0,
            "z": normalize_distance_to_meters(shot["z"], original_distance_units),
        }
        if "time0" in shot:
            normalized_shot["time0"] = normalize_time_to_seconds(shot["time0"], original_time_units)
        shots.append(normalized_shot)
    
    # Normalize receivers
    receivers = []
    for receiver in parsed_data.get("receivers", []):
        normalized_receiver = {
            "id": receiver["id"],
            "x": normalize_distance_to_meters(receiver["x"], original_distance_units),
            "y": normalize_distance_to_meters(receiver.get("y", 0.0), original_distance_units) if receiver.get("y") is not None else 0.0,
            "z": normalize_distance_to_meters(receiver["z"], original_distance_units),
        }
        receivers.append(normalized_receiver)
    
    # Normalize picks
    picks = []
    for pick in parsed_data.get("picks", []):
        normalized_pick = {
            "shot_id": pick["shot_id"],
            "receiver_id": pick["receiver_id"],
            "t_first_arrival": normalize_time_to_seconds(pick["t_first_arrival"], original_time_units),
        }
        if "uncertainty" in pick:
            normalized_pick["uncertainty"] = normalize_time_to_seconds(pick["uncertainty"], original_time_units)
        picks.append(normalized_pick)
    
    # Build survey geometry
    survey = _build_survey_geometry(parsed_data, shots, receivers)
    
    # Build metadata with original units
    metadata = parsed_data.get("metadata", {}).copy()
    metadata["original_time_units"] = original_time_units
    metadata["original_distance_units"] = original_distance_units
    metadata["source_format"] = parsed_data.get("format", "unknown")
    metadata["pick_count"] = len(picks)
    
    return SeismicCanonical(
        survey=survey,
        shots=shots,
        receivers=receivers,
        picks=picks,
        line_id=parsed_data.get("line_id"),
        survey_id=parsed_data.get("survey_id"),
        metadata=metadata,
    )


def _build_survey_geometry(parsed_data: Dict[str, Any], shots: List[Dict], receivers: List[Dict]) -> SurveyGeometry:
    """Build SurveyGeometry from parsed data and normalized coordinates."""
    # Combine shots and receivers for sensor list
    sensors = []
    for shot in shots:
        sensors.append({
            "id": shot["id"],
            "x": shot["x"],
            "y": shot.get("y", 0.0),
            "z": shot["z"],
            "type": "shot",
        })
    for receiver in receivers:
        sensors.append({
            "id": receiver["id"],
            "x": receiver["x"],
            "y": receiver.get("y", 0.0),
            "z": receiver["z"],
            "type": "receiver",
        })
    
    # Infer dimensionality
    dimensionality = infer_dimensionality(sensors)
    
    # Extract CRS if present
    crs = parsed_data.get("crs")
    
    # Extract topology
    topology = parsed_data.get("topology", "line")
    
    return SurveyGeometry(
        dimensionality=dimensionality,
        crs=crs,
        sensors=sensors,
        topology=topology,
        units="m",  # Always meters in canonical
        datum=parsed_data.get("datum"),
        acquisition=parsed_data.get("acquisition"),
    )


def serialize_canonical(canonical: SeismicCanonical) -> bytes:
    """Serialize canonical to JSON bytes with deterministic ordering and rounding.
    
    CRITICAL: Use compact JSON (no indent, separators) for hash stability.
    """
    # Sort shots/receivers by id for stable ordering
    sorted_shots = sorted(canonical.shots, key=lambda s: str(s["id"]))
    sorted_receivers = sorted(canonical.receivers, key=lambda r: str(r["id"]))
    sorted_picks = sorted(canonical.picks, key=lambda p: (str(p["shot_id"]), str(p["receiver_id"])))
    
    # Round floats to 6 decimal places for hash stability
    def round_floats(obj):
        if isinstance(obj, float):
            return round(obj, 6)
        elif isinstance(obj, dict):
            return {k: round_floats(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [round_floats(item) for item in obj]
        return obj
    
    # Convert survey geometry to dict
    survey_dict = {
        "dimensionality": canonical.survey.dimensionality,
        "crs": canonical.survey.crs,
        "bounds": canonical.survey.bounds,
        "sensors": canonical.survey.sensors,
        "topology": canonical.survey.topology,
        "units": canonical.survey.units,
        "datum": canonical.survey.datum,
        "acquisition": canonical.survey.acquisition,
    }
    
    data = {
        "survey": round_floats(survey_dict),
        "shots": round_floats(sorted_shots),
        "receivers": round_floats(sorted_receivers),
        "picks": round_floats(sorted_picks),
        "line_id": canonical.line_id,
        "survey_id": canonical.survey_id,
        "metadata": canonical.metadata,
        "created_at": canonical.created_at,
    }
    
    # CRITICAL: Compact JSON for hash stability (no indent)
    json_str = json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),  # No spaces
        ensure_ascii=False,  # Preserve Unicode
    )
    return json_str.encode("utf-8")


def deserialize_canonical(content: bytes) -> SeismicCanonical:
    """Deserialize canonical JSON bytes to SeismicCanonical structure.
    
    Args:
        content: JSON bytes
        
    Returns:
        SeismicCanonical structure
    """
    data = json.loads(content.decode("utf-8"))
    
    # Reconstruct survey geometry
    survey_data = data.get("survey", {})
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
    
    return SeismicCanonical(
        survey=survey,
        shots=data.get("shots", []),
        receivers=data.get("receivers", []),
        picks=data.get("picks", []),
        line_id=data.get("line_id"),
        survey_id=data.get("survey_id"),
        metadata=data.get("metadata", {}),
        created_at=data.get("created_at"),
    )


def validate_seismic_canonical(canonical: SeismicCanonical) -> List[str]:
    """Validate seismic canonical data and return list of errors (empty if valid).
    
    Args:
        canonical: SeismicCanonical instance to validate
        
    Returns:
        List of error messages (empty if valid)
    """
    errors = []
    
    # Validate survey geometry
    errors.extend(validate_survey_geometry(canonical.survey))
    
    # Validate shots
    if not canonical.shots:
        errors.append("No shots defined")
    else:
        for i, shot in enumerate(canonical.shots):
            if "id" not in shot:
                errors.append(f"Shot {i} missing id")
            if "x" not in shot or "z" not in shot:
                errors.append(f"Shot {i} missing required x or z coordinate")
            if "time0" in shot and shot["time0"] < 0:
                errors.append(f"Shot {i} has negative time0")
    
    # Validate receivers
    if not canonical.receivers:
        errors.append("No receivers defined")
    else:
        for i, receiver in enumerate(canonical.receivers):
            if "id" not in receiver:
                errors.append(f"Receiver {i} missing id")
            if "x" not in receiver or "z" not in receiver:
                errors.append(f"Receiver {i} missing required x or z coordinate")
    
    # Validate picks
    shot_ids = {s["id"] for s in canonical.shots}
    receiver_ids = {r["id"] for r in canonical.receivers}
    
    for i, pick in enumerate(canonical.picks):
        if "shot_id" not in pick or "receiver_id" not in pick:
            errors.append(f"Pick {i} missing shot_id or receiver_id")
        elif pick["shot_id"] not in shot_ids:
            errors.append(f"Pick {i} references invalid shot_id: {pick['shot_id']}")
        elif pick["receiver_id"] not in receiver_ids:
            errors.append(f"Pick {i} references invalid receiver_id: {pick['receiver_id']}")
        
        if "t_first_arrival" not in pick:
            errors.append(f"Pick {i} missing t_first_arrival")
        elif pick["t_first_arrival"] <= 0:
            errors.append(f"Pick {i} has non-positive travel time: {pick['t_first_arrival']}")
    
    return errors

