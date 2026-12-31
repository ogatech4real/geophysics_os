"""R09C.1A: strict observation contract for flat-surface DC ERT.

This module neither infers missing survey metadata nor solves an inverse
problem. Legacy ingestion/QC dictionaries are deliberately not accepted.
"""
from dataclasses import dataclass
import json
import math
from numbers import Real
from typing import Sequence

SCHEMA_VERSION = "ert-observations/v1"
AXIS_CONVENTION = "x_horizontal_z_elevation_positive_up"
MAX_PAYLOAD_BYTES = 20 * 1024 * 1024
MAX_ELECTRODES = 20_000
MAX_OBSERVATIONS = 100_000
# Dimensionless cancellation guard, not a minimum physical sensitivity.
GEOMETRIC_CANCELLATION_RTOL = 1e-12


def _fields(value, required, where):
    if not isinstance(value, dict) or set(value) != set(required):
        raise ValueError(f"{where}: expected exactly {', '.join(required)}")
    return value


def _number(value, where):
    if type(value) not in (int, float):
        raise ValueError(f"{where}: expected a finite number")
    try:
        result = float(value)
    except OverflowError as exc:
        raise ValueError(f"{where}: number outside floating point range") from exc
    if not math.isfinite(result):
        raise ValueError(f"{where}: expected a finite number")
    return result


def _positive(value, where):
    result = _number(value, where)
    if result <= 0:
        raise ValueError(f"{where}: must be strictly positive")
    return result


def _identifier(value, where):
    # Do not coerce strings, floats, or booleans into electrode/observation IDs.
    if type(value) is not int or not 0 <= value <= 2**53 - 1:
        raise ValueError(f"{where}: expected a non-negative safe integer")
    return value


def _rows(value, limit, where):
    if not isinstance(value, list) or not 1 <= len(value) <= limit:
        raise ValueError(f"{where}: expected 1 to {limit} rows")
    return value


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _invalid_constant(value):
    raise ValueError(f"non-finite JSON constant: {value}")


@dataclass(frozen=True)
class Electrode:
    id: int
    x_m: float
    z_m: float


@dataclass(frozen=True)
class Observation:
    id: int
    electrode_ids: tuple[int, int, int, int]  # A, B, M, N; preserve order
    geometric_factor_m: float
    transfer_resistance_ohm: float
    transfer_resistance_std_ohm: float
    apparent_resistivity_ohm_m: float
    apparent_resistivity_std_ohm_m: float


@dataclass(frozen=True)
class ERTObservations:
    measurement_kind: str
    electrodes: tuple[Electrode, ...]
    observations: tuple[Observation, ...]

    @property
    def transfer_resistance_ohm(self) -> tuple[float, ...]:
        return tuple(row.transfer_resistance_ohm for row in self.observations)

    @property
    def standard_deviation_ohm(self) -> tuple[float, ...]:
        return tuple(row.transfer_resistance_std_ohm for row in self.observations)

    @property
    def data_weights_per_ohm(self) -> tuple[float, ...]:
        """Diagonal whitening weights 1/sigma; not inverse variances."""
        return tuple(1.0 / sigma for sigma in self.standard_deviation_ohm)

    def weighted_residuals(self, predicted_transfer_resistance_ohm: Sequence[float]) -> tuple[float, ...]:
        """Return dimensionless (predicted - observed)/sigma, in row order."""
        if len(predicted_transfer_resistance_ohm) != len(self.observations):
            raise ValueError("prediction count must match observation count")
        residuals = []
        for row, value in zip(self.observations, predicted_transfer_resistance_ohm):
            if isinstance(value, bool) or not isinstance(value, Real):
                raise ValueError(f"prediction {row.id}: expected a finite real number")
            try:
                prediction = _number(float(value), f"prediction {row.id}")
            except OverflowError as exc:
                raise ValueError(f"prediction {row.id}: number outside floating point range") from exc
            residuals.append(_number(
                (prediction - row.transfer_resistance_ohm) / row.transfer_resistance_std_ohm,
                f"weighted residual {row.id}",
            ))
        return tuple(residuals)

    def to_input_dict(self) -> dict:
        """Serialize the declared measurement representation, without rounding."""
        is_r = self.measurement_kind == "transfer_resistance"
        return {
            "schema_version": SCHEMA_VERSION,
            "method": "ert",
            "geometry": {
                "dimension": "2.5d", "axis_convention": AXIS_CONVENTION,
                "coordinate_unit": "m",
                "electrodes": [
                    {"id": e.id, "x_m": e.x_m, "z_m": e.z_m} for e in self.electrodes
                ],
            },
            "measurement_kind": self.measurement_kind,
            "measurement_unit": "ohm" if is_r else "ohm_m",
            "observations": [
                {
                    "id": row.id,
                    **dict(zip(("a", "b", "m", "n"), row.electrode_ids)),
                    "value": row.transfer_resistance_ohm if is_r else row.apparent_resistivity_ohm_m,
                    "standard_deviation": (
                        row.transfer_resistance_std_ohm if is_r else row.apparent_resistivity_std_ohm_m
                    ),
                } for row in self.observations
            ],
        }

    def to_json_bytes(self) -> bytes:
        return json.dumps(self.to_input_dict(), sort_keys=True, separators=(",", ":"),
                          allow_nan=False).encode("utf-8")


def _factor(electrodes, ids, where):
    a, b, m, n = (electrodes[i].x_m for i in ids)
    terms = []
    for x, y, sign in ((a, m, 1), (a, n, -1), (b, m, -1), (b, n, 1)):
        distance = _positive(abs(x - y), f"{where}: electrode separation")
        terms.append(_number(sign / distance, f"{where}: reciprocal separation"))
    try:
        denominator = math.fsum(terms)
        scale = math.fsum(abs(t) for t in terms)
    except OverflowError as exc:
        raise ValueError(f"{where}: geometric factor outside floating point range") from exc
    if scale == 0 or abs(denominator) <= GEOMETRIC_CANCELLATION_RTOL * scale:
        raise ValueError(f"{where}: zero or numerically degenerate geometric sensitivity")
    factor = _number(2 * math.pi / denominator, f"{where}: geometric factor")
    if factor == 0:
        raise ValueError(f"{where}: geometric factor underflow")
    return factor


def validate_ert_observations(payload: dict) -> ERTObservations:
    """Fail closed unless explicit units, geometry and per-row errors are present."""
    data = _fields(payload, ("schema_version", "method", "geometry", "measurement_kind",
                            "measurement_unit", "observations"), "input")
    if data["schema_version"] != SCHEMA_VERSION or data["method"] != "ert":
        raise ValueError("unsupported schema_version or method; only DC ERT is qualified")
    kind = data["measurement_kind"]
    if kind not in ("transfer_resistance", "apparent_resistivity"):
        raise ValueError("unsupported measurement_kind")
    if data["measurement_unit"] != ("ohm" if kind == "transfer_resistance" else "ohm_m"):
        raise ValueError("measurement_unit does not match measurement_kind")
    geometry = _fields(data["geometry"], ("dimension", "axis_convention", "coordinate_unit",
                                          "electrodes"), "geometry")
    if (geometry["dimension"] != "2.5d" or geometry["axis_convention"] != AXIS_CONVENTION
            or geometry["coordinate_unit"] != "m"):
        raise ValueError("only explicit 2.5d flat-surface geometry in metres is supported")
    electrodes = {}
    locations = set()
    for i, entry in enumerate(_rows(geometry["electrodes"], MAX_ELECTRODES, "electrodes")):
        where = f"electrodes[{i}]"
        e = _fields(entry, ("id", "x_m", "z_m"), where)
        identifier = _identifier(e["id"], where + ".id")
        x = _number(e["x_m"], where + ".x_m")
        z = _number(e["z_m"], where + ".z_m")
        if z != 0:
            raise ValueError(f"{where}: z_m must be zero; topography/buried electrodes unsupported")
        if identifier in electrodes or x in locations:
            raise ValueError(f"{where}: duplicate electrode ID or location")
        electrodes[identifier] = Electrode(identifier, x, z)
        locations.add(x)
    observations = []
    observation_ids = set()
    for i, entry in enumerate(_rows(data["observations"], MAX_OBSERVATIONS, "observations")):
        where = f"observations[{i}]"
        o = _fields(entry, ("id", "a", "b", "m", "n", "value", "standard_deviation"), where)
        identifier = _identifier(o["id"], where + ".id")
        if identifier in observation_ids:
            raise ValueError(f"{where}: duplicate observation ID")
        observation_ids.add(identifier)
        ids = tuple(_identifier(o[key], f"{where}.{key}") for key in ("a", "b", "m", "n"))
        if len(set(ids)) != 4 or any(key not in electrodes for key in ids):
            raise ValueError(f"{where}: ABMN must reference four distinct known electrodes")
        k = _factor(electrodes, ids, where)
        value = _number(o["value"], where + ".value")
        sigma = _positive(o["standard_deviation"], where + ".standard_deviation")
        if kind == "transfer_resistance":
            resistance, sigma_r = value, sigma
            rho, sigma_rho = k * value, abs(k) * sigma
        else:
            rho, sigma_rho = value, sigma
            resistance, sigma_r = value / k, sigma / abs(k)
        rho = _positive(rho, where + ".apparent_resistivity")
        resistance = _number(resistance, where + ".transfer_resistance")
        if resistance == 0:
            raise ValueError(f"{where}: transfer resistance underflow")
        sigma_r = _positive(sigma_r, where + ".transfer_resistance_std")
        sigma_rho = _positive(sigma_rho, where + ".apparent_resistivity_std")
        _positive(1.0 / sigma_r, where + ".data_weight")
        observations.append(Observation(identifier, ids, k, resistance, sigma_r, rho, sigma_rho))
    return ERTObservations(kind, tuple(electrodes.values()), tuple(observations))


def decode_ert_json(content: bytes):
    """Shared strict, bounded JSON decoder for versioned ERT documents."""
    if not isinstance(content, bytes) or not 0 < len(content) <= MAX_PAYLOAD_BYTES:
        raise ValueError("ERT observation payload must be nonempty bytes within 20 MiB")
    try:
        data = json.loads(content.decode("utf-8"), object_pairs_hook=_unique_object,
                          parse_constant=_invalid_constant)
    except (UnicodeError, RecursionError) as exc:
        raise ValueError("invalid ERT observation JSON") from exc
    return data


def load_ert_observations(content: bytes) -> ERTObservations:
    """Strict UTF-8 JSON admission; reject duplicate keys and non-finite literals."""
    return validate_ert_observations(decode_ert_json(content))
