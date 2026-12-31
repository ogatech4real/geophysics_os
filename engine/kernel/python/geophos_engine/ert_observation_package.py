"""R09C.1B: immutable, explicitly declared ERT observation packages.

The envelope preserves acquisition and uncertainty declarations alongside
the unchanged numerical v1 observation contract. Admission checks their
presence and consistency, not the truth or adequacy of the declarations.
"""
from dataclasses import dataclass
import json

from .ert_observations import (
    MAX_PAYLOAD_BYTES,
    ERTObservations,
    decode_ert_json,
    validate_ert_observations,
)

PACKAGE_SCHEMA_VERSION = "ert-observation-package/v1"
UNCERTAINTY_METHODS = ("instrument_reported", "repeat_statistics",
                       "declared_model", "synthetic_model")


def _require_fields(value, names, where):
    if not isinstance(value, dict) or set(value) != set(names):
        raise ValueError(f"{where}: expected exactly {', '.join(names)}")


def _reference(value, where):
    # Keep reference strings bounded and unambiguous. They are declarations,
    # not paths or URLs that this validator reads, resolves or fetches.
    if (not isinstance(value, str) or not 1 <= len(value) <= 512
            or value != value.strip() or not value.isprintable()):
        raise ValueError(f"{where}: expected nonempty printable reference (1-512 characters)")
    return value


@dataclass(frozen=True)
class ERTObservationPackage:
    data_origin: str
    source_reference: str
    coordinate_reference: str
    uncertainty_method: str
    uncertainty_reference: str
    observations: ERTObservations

    def to_dict(self) -> dict:
        return {
            "schema_version": PACKAGE_SCHEMA_VERSION,
            "acquisition": {
                "data_origin": self.data_origin,
                "source_reference": self.source_reference,
                "coordinate_reference": self.coordinate_reference,
                "uncertainty": {
                    "method": self.uncertainty_method,
                    "reference": self.uncertainty_reference,
                },
            },
            "observation_document": self.observations.to_input_dict(),
        }

    def to_json_bytes(self) -> bytes:
        # Do not use the legacy canonicalizer (six-decimal rounding).
        content = json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"),
                             ensure_ascii=False, allow_nan=False).encode("utf-8")
        if len(content) > MAX_PAYLOAD_BYTES:
            raise ValueError("Normalized ERT observation package exceeds 20 MiB")
        return content


def load_ert_observation_package(content: bytes) -> ERTObservationPackage:
    data = decode_ert_json(content)
    _require_fields(data, ("schema_version", "acquisition", "observation_document"), "package")
    if data["schema_version"] != PACKAGE_SCHEMA_VERSION:
        raise ValueError("Unsupported ERT observation package schema version")
    acquisition = data["acquisition"]
    _require_fields(acquisition, ("data_origin", "source_reference", "coordinate_reference",
                                  "uncertainty"), "acquisition")
    origin = acquisition["data_origin"]
    if origin not in ("measured", "synthetic"):
        raise ValueError("acquisition.data_origin: expected measured or synthetic")
    uncertainty = acquisition["uncertainty"]
    _require_fields(uncertainty, ("method", "reference"), "acquisition.uncertainty")
    method = uncertainty["method"]
    if method not in UNCERTAINTY_METHODS:
        raise ValueError("acquisition.uncertainty.method: unsupported uncertainty method")
    if origin == "measured" and method == "synthetic_model":
        raise ValueError("Measured observations cannot declare synthetic-model uncertainty")
    if origin == "synthetic" and method == "instrument_reported":
        raise ValueError("Synthetic observations cannot declare instrument-reported uncertainty")
    return ERTObservationPackage(
        data_origin=origin,
        source_reference=_reference(acquisition["source_reference"], "acquisition.source_reference"),
        coordinate_reference=_reference(acquisition["coordinate_reference"], "acquisition.coordinate_reference"),
        uncertainty_method=method,
        uncertainty_reference=_reference(uncertainty["reference"], "acquisition.uncertainty.reference"),
        observations=validate_ert_observations(data["observation_document"]),
    )
