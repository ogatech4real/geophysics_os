"""Independent analytical cases for the strict solver-input contract."""
from copy import deepcopy
import math

import numpy as np
import pytest

from geophos_engine.ert_observations import (
    AXIS_CONVENTION, SCHEMA_VERSION, load_ert_observations, validate_ert_observations,
)


def fixture(kind="transfer_resistance"):
    # 100 ohm-m half-space, Wenner a=5 m, nonsequential IDs.
    # ABMN order A=0, B=15, M=5, N=10; reverse A/B or M/N changes sign.
    ids = [70, 10, 90, 30]
    r = 100 / (10 * math.pi)
    rows = [
        (20, 70, 30, 10, 90, 1),
        (5, 30, 70, 10, 90, -1),
        (12, 70, 30, 90, 10, -1),
        (19, 10, 90, 70, 30, 1),  # reciprocal
        (21, 30, 70, 90, 10, 1),  # both polarities reversed
    ]
    return {
        "schema_version": SCHEMA_VERSION, "method": "ert",
        "geometry": {"dimension": "2.5d", "axis_convention": AXIS_CONVENTION,
                     "coordinate_unit": "m", "electrodes": [
                         {"id": i, "x_m": x, "z_m": 0} for i, x in zip(ids, (0, 5, 10, 15))
                     ]},
        "measurement_kind": kind,
        "measurement_unit": "ohm" if kind == "transfer_resistance" else "ohm_m",
        "observations": [
            dict(id=i, a=a, b=b, m=m, n=n,
                 value=r * sign if kind == "transfer_resistance" else 100,
                 standard_deviation=.01 if kind == "transfer_resistance" else .01 * 10 * math.pi)
            for i, a, b, m, n, sign in rows
        ],
    }


@pytest.mark.parametrize("kind", ["transfer_resistance", "apparent_resistivity"])
def test_wenner_polarity_reciprocity_and_uncertainty(kind):
    data = validate_ert_observations(fixture(kind))
    assert [e.id for e in data.electrodes] == [70, 10, 90, 30]
    assert [r.id for r in data.observations] == [20, 5, 12, 19, 21]
    assert data.observations[0].electrode_ids == (70, 30, 10, 90)
    assert [r.geometric_factor_m for r in data.observations] == pytest.approx(
        [10 * math.pi, -10 * math.pi, -10 * math.pi, 10 * math.pi, 10 * math.pi])
    assert [r.apparent_resistivity_ohm_m for r in data.observations] == pytest.approx([100] * 5)
    assert [r.apparent_resistivity_std_ohm_m for r in data.observations] == pytest.approx([.1 * math.pi] * 5)
    assert data.transfer_resistance_ohm == pytest.approx([100 / (10 * math.pi) * s for s in (1,-1,-1,1,1)])
    assert data.standard_deviation_ohm == pytest.approx([.01] * 5)
    assert data.data_weights_per_ohm == pytest.approx([100] * 5)
    assert data.weighted_residuals(data.transfer_resistance_ohm) == (0,) * 5
    pred = [r + 2*sigma for r, sigma in zip(data.transfer_resistance_ohm, data.standard_deviation_ohm)]
    assert data.weighted_residuals(pred) == pytest.approx([2] * 5)
    assert data.weighted_residuals(np.array(pred)) == pytest.approx([2] * 5)
    assert load_ert_observations(data.to_json_bytes()) == data
    assert load_ert_observations(data.to_json_bytes()).to_json_bytes() == data.to_json_bytes()


def test_dipole_dipole_signed_factor():
    # ABMN at x=0,5,10,15; denominator -1/15, K=-30*pi.
    p = fixture()
    p["observations"] = [dict(id=1, a=70, b=10, m=90, n=30,
                              value=-50/(30*math.pi), standard_deviation=.001)]
    row = validate_ert_observations(p).observations[0]
    assert row.geometric_factor_m == pytest.approx(-30*math.pi)
    assert row.apparent_resistivity_ohm_m == pytest.approx(50)


@pytest.mark.parametrize("field,value", [
    ("schema_version","unknown"), ("method","ert_ip"), ("measurement_kind","voltage"),
    ("measurement_unit","mV"), ("measurement_unit","ohm_m"), ("observations",[]),
])
def test_invalid_header(field,value):
    p = fixture()
    p[field] = value
    with pytest.raises(ValueError):
        validate_ert_observations(p)


@pytest.mark.parametrize("field,value", [
    ("dimension","3d"), ("axis_convention","depth_down"), ("coordinate_unit","ft"),
])
def test_invalid_geometry_header(field,value):
    p = fixture()
    p["geometry"][field] = value
    with pytest.raises(ValueError):
        validate_ert_observations(p)


@pytest.mark.parametrize("field,value", [
    ("id",True), ("id",1.1), ("id","70"), ("a",True), ("a",70.0), ("a",7),
    ("m",70), ("value",0), ("value",-1), ("value",float("nan")), ("value",True),
    ("value",float("inf")), ("standard_deviation",0), ("standard_deviation",-1),
    ("standard_deviation",float("nan")), ("standard_deviation",float("inf")),
    ("standard_deviation",True), ("standard_deviation",1e-320),
])
def test_invalid_observation(field,value):
    p = fixture()
    p["observations"][0][field] = value
    with pytest.raises(ValueError):
        validate_ert_observations(p)


@pytest.mark.parametrize("field,value", [
    ("id",True), ("id",10), ("x_m",5), ("x_m",float("inf")), ("x_m",True), ("z_m",-1),
])
def test_invalid_electrodes(field,value):
    p = fixture()
    p["geometry"]["electrodes"][0][field] = value
    with pytest.raises(ValueError):
        validate_ert_observations(p)


def test_missing_uncertainty_and_duplicate_ids_rejected():
    p = fixture()
    del p["observations"][0]["standard_deviation"]
    with pytest.raises(ValueError):
        validate_ert_observations(p)
    p = fixture()
    p["observations"][1]["id"] = p["observations"][0]["id"]
    with pytest.raises(ValueError, match="duplicate observation"):
        validate_ert_observations(p)


def test_precision_and_distinct_repeated_measurements_retained():
    p = fixture()
    p["observations"][0]["standard_deviation"] = 1.2345678912345e-9
    new = deepcopy(p["observations"][0])
    new["id"] = 777
    p["observations"].append(new)
    data = validate_ert_observations(p)
    assert data.standard_deviation_ohm[0] == 1.2345678912345e-9
    assert len(data.observations) == 6
    assert data.observations[-1].electrode_ids == data.observations[0].electrode_ids
    assert load_ert_observations(data.to_json_bytes()) == data


def test_no_silently_defaulted_legacy_or_extra_fields():
    with pytest.raises(ValueError):
        validate_ert_observations({"method":"ert","measurements":[{"a":1,"b":2,"m":3,"n":4}]})
    p = fixture()
    p["observations"][0]["units"] = "mV"
    with pytest.raises(ValueError):
        validate_ert_observations(p)


@pytest.mark.parametrize("content", [
    b'{"schema_version":"wrong","schema_version":"ert-observations/v1"}',
    b'{"value":NaN}', b'{"value":Infinity}', b'\xff', b'', b'not-json',
])
def test_invalid_json(content):
    with pytest.raises(ValueError):
        load_ert_observations(content)


def test_geometry_zero_sensitivity_rejected():
    # An extremely distant receiver pair makes cancellation unresolved.
    p = fixture()
    p["geometry"]["electrodes"] = [
        {"id": 70, "x_m": 0, "z_m": 0},
        {"id": 30, "x_m": 1, "z_m": 0},
        {"id": 10, "x_m": 1e9, "z_m": 0},
        {"id": 90, "x_m": 1e9 + 1, "z_m": 0},
    ]
    with pytest.raises(ValueError, match="geometric sensitivity"):
        validate_ert_observations(p)


def test_invalid_predictions():
    data = validate_ert_observations(fixture())
    with pytest.raises(ValueError, match="count"):
        data.weighted_residuals([1.0])
    with pytest.raises(ValueError, match="finite"):
        data.weighted_residuals([float("nan")] * 5)
    with pytest.raises(ValueError, match="range"):
        data.weighted_residuals([10**1000] * 5)
    with pytest.raises(ValueError, match="real number"):
        data.weighted_residuals([True] * 5)


def test_negative_apparent_resistivity_is_not_repaired_by_abs():
    p = fixture("apparent_resistivity")
    p["observations"][0]["value"] = -100
    with pytest.raises(ValueError, match="apparent_resistivity"):
        validate_ert_observations(p)
    p = fixture()
    p["observations"][1]["value"] *= -1
    with pytest.raises(ValueError, match="apparent_resistivity"):
        validate_ert_observations(p)
