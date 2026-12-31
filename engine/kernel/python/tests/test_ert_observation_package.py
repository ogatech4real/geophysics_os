"""Versioned native admission envelope: preserve declarations and numeric precision."""
from copy import deepcopy
import json
import math
from pathlib import Path

import pytest

from geophos_engine.ert_observation_package import (
    PACKAGE_SCHEMA_VERSION, load_ert_observation_package,
)

EXAMPLE = (Path(__file__).resolve().parents[4] /
           "apps/web/nextjs-app/public/examples/ert-observation-package-v1.json")


def payload():
    return json.loads(EXAMPLE.read_bytes())


def admit(document):
    return load_ert_observation_package(json.dumps(document).encode())


def test_example_package_analytical_mapping_and_exact_round_trip():
    p = load_ert_observation_package(EXAMPLE.read_bytes())
    assert p.data_origin == "synthetic"
    assert p.uncertainty_method == "synthetic_model"
    assert p.to_dict() == payload()
    assert p.to_dict()["schema_version"] == PACKAGE_SCHEMA_VERSION
    rows = p.observations.observations
    assert [row.id for row in rows] == [20, 5, 12, 42, 99]
    assert [row.electrode_ids for row in rows] == [
        (70, 30, 0, 90), (30, 70, 0, 90), (0, 90, 70, 30), (70, 0, 90, 30), (70, 30, 0, 90)]
    assert [row.geometric_factor_m for row in rows] == pytest.approx(
        [10*math.pi, -10*math.pi, 10*math.pi, -30*math.pi, 10*math.pi])
    assert [row.apparent_resistivity_ohm_m for row in rows] == pytest.approx([100]*5)
    assert p.observations.standard_deviation_ohm[0] == 0.0123456789123
    assert load_ert_observation_package(p.to_json_bytes()) == p
    assert load_ert_observation_package(p.to_json_bytes()).to_json_bytes() == p.to_json_bytes()


def test_measured_is_declaration_not_validation_of_acquisition():
    data = payload()
    data["acquisition"]["data_origin"] = "measured"
    data["acquisition"]["uncertainty"]["method"] = "instrument_reported"
    p = admit(data)
    assert p.data_origin == "measured"
    assert p.uncertainty_method == "instrument_reported"


@pytest.mark.parametrize("key", ["schema_version", "acquisition", "observation_document"])
def test_missing_envelope_fields(key):
    data = payload()
    del data[key]
    with pytest.raises(ValueError):
        admit(data)


@pytest.mark.parametrize("key,value", [
    ("data_origin", "unknown"), ("data_origin", True),
    ("source_reference", ""), ("source_reference", " "),
    ("source_reference", "x"*513), ("coordinate_reference", " line"),
    ("coordinate_reference", "line\nother"), ("uncertainty", {}),
])
def test_bad_acquisition(key, value):
    data = payload()
    data["acquisition"][key] = value
    with pytest.raises(ValueError):
        admit(data)


@pytest.mark.parametrize("origin,method", [
    ("measured", "synthetic_model"), ("synthetic", "instrument_reported"),
    ("measured", "unknown"), ("measured", None),
])
def test_inconsistent_or_unsupported_uncertainty(origin, method):
    data = payload()
    data["acquisition"]["data_origin"] = origin
    data["acquisition"]["uncertainty"]["method"] = method
    with pytest.raises(ValueError):
        admit(data)


def test_synthetic_repeat_statistics_are_valid_declarations():
    data = payload()
    data["acquisition"]["uncertainty"]["method"] = "repeat_statistics"
    assert admit(data).uncertainty_method == "repeat_statistics"


def test_missing_uncertainty_provenance_and_measurement_errors():
    data = payload()
    del data["acquisition"]["uncertainty"]["reference"]
    with pytest.raises(ValueError):
        admit(data)
    data = payload()
    del data["observation_document"]["observations"][0]["standard_deviation"]
    with pytest.raises(ValueError):
        admit(data)


def test_package_disallows_qualification_claims_and_legacy_documents():
    data = payload()
    data["field_inversion_qualified"] = True
    with pytest.raises(ValueError):
        admit(data)
    with pytest.raises(ValueError):
        admit(payload()["observation_document"])
    with pytest.raises(ValueError):
        admit({"method": "ert", "measurements": []})


def test_duplicate_nested_keys_nonfinite_and_unsupported_version():
    data = payload()
    data["schema_version"] = "ert-observation-package/v2"
    with pytest.raises(ValueError, match="version"):
        admit(data)
    with pytest.raises(ValueError, match="duplicate"):
        load_ert_observation_package(EXAMPLE.read_bytes().replace(
            b'"data_origin": "synthetic"', b'"data_origin": "measured", "data_origin": "synthetic"'))
    data = payload()
    data["observation_document"]["observations"][0]["value"] = float("inf")
    with pytest.raises(ValueError):
        admit(data)


def test_same_numeric_data_with_different_acquisition_produces_different_bytes():
    data = payload()
    changed = deepcopy(data)
    changed["acquisition"]["source_reference"] += "; changed"
    first = admit(data)
    second = admit(changed)
    assert first.observations == second.observations
    assert first.to_json_bytes() != second.to_json_bytes()
