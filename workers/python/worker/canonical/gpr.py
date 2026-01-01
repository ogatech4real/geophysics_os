"""
Canonical schema for GPR data.

Defines standardized data structure with deterministic serialization.
CRITICAL: All times normalized to seconds, all distances normalized to meters.
"""

import json
import numpy as np
from typing import Dict, Any, List, Optional, Union
from dataclasses import dataclass, field
from datetime import datetime, timezone
from .core.survey import SurveyGeometry, infer_dimensionality, validate_survey_geometry
from .seismic import normalize_time_to_seconds, normalize_distance_to_meters


@dataclass
class GPRCanonical:
    """Canonical representation of GPR data.
    
    CRITICAL: All times are in seconds, all distances are in meters (SI units).
    Original units are stored in metadata only.
    """
    
    # Spatial metadata (required)
    survey: SurveyGeometry  # From canonical.core.survey
    
    # Trace data
    traces: np.ndarray  # Shape: (n_traces, n_samples) or list of traces
    dt: float  # Sample interval (seconds)
    
    # Trace positions
    trace_positions: List[Dict[str, Any]]  # [{x, y, z, trace_id}, ...]
    
    # Time-zero correction
    time_zero_correction: Optional[float] = None  # Manual shift parameter (seconds)
    
    # Velocity model (optional)
    velocity_model: Optional[Dict[str, Any]] = None  # Constant v or layered v
    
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
        
        # Validate trace data
        self._validate_traces()
    
    def _validate_traces(self):
        """Validate trace data consistency."""
        # Convert to numpy array if not already
        if not isinstance(self.traces, np.ndarray):
            self.traces = np.array(self.traces)
        
        # Validate dt > 0
        if self.dt <= 0:
            raise ValueError(f"Invalid dt: {self.dt}. Must be positive.")
        
        # Validate trace count matches trace positions
        n_traces = self.traces.shape[0] if len(self.traces.shape) >= 2 else 1
        if n_traces != len(self.trace_positions):
            raise ValueError(
                f"Trace count mismatch: {n_traces} traces but {len(self.trace_positions)} trace positions"
            )
        
        # Validate trace positions have required fields
        for i, pos in enumerate(self.trace_positions):
            if "x" not in pos or "z" not in pos:
                raise ValueError(f"Trace position {i} missing required x or z coordinate")
            if "trace_id" not in pos:
                raise ValueError(f"Trace position {i} missing trace_id")


def to_canonical(parsed_data: Dict[str, Any], method: str = "gpr") -> GPRCanonical:
    """Convert parsed data to canonical structure.
    
    CRITICAL: Normalizes all times to seconds and all distances to meters.
    Stores original units in metadata.
    
    Args:
        parsed_data: Output from parser
        method: Geophysical method (gpr)
        
    Returns:
        GPRCanonical structure
    """
    # Extract original units from parsed data
    original_time_units = parsed_data.get("time_units", "ns")  # GPR typically in nanoseconds
    original_distance_units = parsed_data.get("distance_units", "m")
    
    # Normalize traces (keep as numpy array)
    traces = np.array(parsed_data.get("traces", []))
    if traces.size == 0:
        raise ValueError("No traces provided")
    
    # Normalize dt to seconds
    dt_original = parsed_data.get("dt", 0.0)
    dt = normalize_time_to_seconds(dt_original, original_time_units)
    
    # Normalize trace positions
    trace_positions = []
    for pos in parsed_data.get("trace_positions", []):
        normalized_pos = {
            "trace_id": pos["trace_id"],
            "x": normalize_distance_to_meters(pos["x"], original_distance_units),
            "y": normalize_distance_to_meters(pos.get("y", 0.0), original_distance_units) if pos.get("y") is not None else 0.0,
            "z": normalize_distance_to_meters(pos["z"], original_distance_units),
        }
        trace_positions.append(normalized_pos)
    
    # Normalize time-zero correction if present
    time_zero_correction = None
    if "time_zero_correction" in parsed_data:
        time_zero_correction = normalize_time_to_seconds(
            parsed_data["time_zero_correction"],
            original_time_units
        )
    
    # Normalize velocity model if present
    velocity_model = parsed_data.get("velocity_model")
    if velocity_model:
        normalized_velocity = {}
        if velocity_model.get("type") == "constant":
            # Velocity is already in m/s (SI), but check if conversion needed
            v = velocity_model.get("value", 0.0)
            v_units = velocity_model.get("units", "m/s")
            if v_units.lower() in ["m/s", "meters_per_second"]:
                normalized_velocity = {"type": "constant", "value": v, "units": "m/s"}
            else:
                # Convert if needed (e.g., km/s to m/s)
                if v_units.lower() in ["km/s", "kilometers_per_second"]:
                    normalized_velocity = {"type": "constant", "value": v * 1000.0, "units": "m/s"}
                else:
                    raise ValueError(f"Unknown velocity units: {v_units}")
        elif velocity_model.get("type") == "layered":
            # Normalize layer depths to meters
            layers = []
            for layer in velocity_model.get("layers", []):
                depth = normalize_distance_to_meters(layer["depth"], original_distance_units)
                v = layer.get("velocity", 0.0)
                v_units = layer.get("units", "m/s")
                if v_units.lower() in ["km/s", "kilometers_per_second"]:
                    v = v * 1000.0
                layers.append({"depth": depth, "velocity": v, "units": "m/s"})
            normalized_velocity = {"type": "layered", "layers": layers}
        else:
            normalized_velocity = velocity_model  # Keep as-is if unknown type
    else:
        normalized_velocity = None
    
    # Build survey geometry
    survey = _build_survey_geometry(parsed_data, trace_positions)
    
    # Build metadata with original units
    metadata = parsed_data.get("metadata", {}).copy()
    metadata["original_time_units"] = original_time_units
    metadata["original_distance_units"] = original_distance_units
    metadata["source_format"] = parsed_data.get("format", "unknown")
    metadata["trace_count"] = len(trace_positions)
    metadata["samples_per_trace"] = traces.shape[1] if len(traces.shape) >= 2 else traces.shape[0]
    
    return GPRCanonical(
        survey=survey,
        traces=traces,
        dt=dt,
        trace_positions=trace_positions,
        time_zero_correction=time_zero_correction,
        velocity_model=normalized_velocity,
        line_id=parsed_data.get("line_id"),
        survey_id=parsed_data.get("survey_id"),
        metadata=metadata,
    )


def _build_survey_geometry(parsed_data: Dict[str, Any], trace_positions: List[Dict]) -> SurveyGeometry:
    """Build SurveyGeometry from parsed data and normalized coordinates."""
    # Convert trace positions to sensors
    sensors = []
    for pos in trace_positions:
        sensors.append({
            "id": pos["trace_id"],
            "x": pos["x"],
            "y": pos.get("y", 0.0),
            "z": pos["z"],
            "type": "trace",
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


def serialize_canonical(canonical: GPRCanonical) -> bytes:
    """Serialize canonical to JSON bytes with deterministic ordering and rounding.
    
    CRITICAL: Use compact JSON (no indent, separators) for hash stability.
    Large arrays (traces) are stored as base64-encoded numpy arrays.
    """
    import base64
    
    # Sort trace positions by trace_id for stable ordering
    sorted_trace_positions = sorted(canonical.trace_positions, key=lambda p: str(p["trace_id"]))
    
    # Round floats to 6 decimal places for hash stability
    def round_floats(obj):
        if isinstance(obj, float):
            return round(obj, 6)
        elif isinstance(obj, dict):
            return {k: round_floats(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [round_floats(item) for item in obj]
        return obj
    
    # Convert traces to base64-encoded numpy array
    # Use np.save with compression for large arrays
    traces_bytes = None
    if canonical.traces.size > 0:
        # Save to bytes buffer
        from io import BytesIO
        buffer = BytesIO()
        np.save(buffer, canonical.traces, allow_pickle=False)
        traces_bytes = base64.b64encode(buffer.getvalue()).decode("ascii")
    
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
        "traces_base64": traces_bytes,
        "traces_shape": list(canonical.traces.shape),
        "dt": round(canonical.dt, 6),
        "trace_positions": round_floats(sorted_trace_positions),
        "time_zero_correction": round(canonical.time_zero_correction, 6) if canonical.time_zero_correction is not None else None,
        "velocity_model": round_floats(canonical.velocity_model) if canonical.velocity_model else None,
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


def deserialize_canonical(content: bytes) -> GPRCanonical:
    """Deserialize canonical JSON bytes to GPRCanonical structure.
    
    Args:
        content: JSON bytes
        
    Returns:
        GPRCanonical structure
    """
    import base64
    from io import BytesIO
    
    data = json.loads(content.decode("utf-8"))
    
    # Reconstruct traces from base64
    traces = np.array([])
    if "traces_base64" in data and data["traces_base64"]:
        traces_bytes = base64.b64decode(data["traces_base64"])
        buffer = BytesIO(traces_bytes)
        traces = np.load(buffer, allow_pickle=False)
    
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
    
    return GPRCanonical(
        survey=survey,
        traces=traces,
        dt=data.get("dt", 0.0),
        trace_positions=data.get("trace_positions", []),
        time_zero_correction=data.get("time_zero_correction"),
        velocity_model=data.get("velocity_model"),
        line_id=data.get("line_id"),
        survey_id=data.get("survey_id"),
        metadata=data.get("metadata", {}),
        created_at=data.get("created_at"),
    )


def validate_gpr_canonical(canonical: GPRCanonical) -> List[str]:
    """Validate GPR canonical data and return list of errors (empty if valid).
    
    Args:
        canonical: GPRCanonical instance to validate
        
    Returns:
        List of error messages (empty if valid)
    """
    errors = []
    
    # Validate survey geometry
    errors.extend(validate_survey_geometry(canonical.survey))
    
    # Validate dt > 0
    if canonical.dt <= 0:
        errors.append(f"Invalid dt: {canonical.dt}. Must be positive.")
    
    # Validate traces
    if canonical.traces.size == 0:
        errors.append("No traces defined")
    
    # Validate trace positions
    if not canonical.trace_positions:
        errors.append("No trace positions defined")
    else:
        for i, pos in enumerate(canonical.trace_positions):
            if "trace_id" not in pos:
                errors.append(f"Trace position {i} missing trace_id")
            if "x" not in pos or "z" not in pos:
                errors.append(f"Trace position {i} missing required x or z coordinate")
        
        # Validate trace count matches
        n_traces = canonical.traces.shape[0] if len(canonical.traces.shape) >= 2 else 1
        if n_traces != len(canonical.trace_positions):
            errors.append(
                f"Trace count mismatch: {n_traces} traces but {len(canonical.trace_positions)} trace positions"
            )
    
    # Validate time-zero correction if present
    if canonical.time_zero_correction is not None and canonical.time_zero_correction < 0:
        errors.append("Time-zero correction must be non-negative")
    
    # Validate velocity model if present
    if canonical.velocity_model:
        vtype = canonical.velocity_model.get("type")
        if vtype == "constant":
            v = canonical.velocity_model.get("value", 0.0)
            if v <= 0:
                errors.append("Constant velocity must be positive")
        elif vtype == "layered":
            layers = canonical.velocity_model.get("layers", [])
            if not layers:
                errors.append("Layered velocity model has no layers")
            else:
                for i, layer in enumerate(layers):
                    if "depth" not in layer or "velocity" not in layer:
                        errors.append(f"Layer {i} missing depth or velocity")
                    elif layer.get("velocity", 0.0) <= 0:
                        errors.append(f"Layer {i} has non-positive velocity")
    
    return errors

