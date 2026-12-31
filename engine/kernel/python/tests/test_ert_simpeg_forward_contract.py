"""Mandatory dependency-free contract tests for the optional numerical backend."""
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from geophos_engine import ert_simpeg_forward as f

EXAMPLE = (Path(__file__).resolve().parents[4] /
           "apps/web/nextjs-app/public/examples/ert-observation-package-v1.json")


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def prepare(blob=None, spec=None):
    blob = EXAMPLE.read_bytes() if blob is None else blob
    return f.prepare_ert_forward(blob, digest(blob),
                                 spec or f.ERTMeshSpec(-2, 1, 20, 5, (2, 4)))


def test_exact_bytes_and_geometry_precede_backend(monkeypatch):
    monkeypatch.setattr(f, "_resolve_backend", lambda: pytest.fail("solver loaded"))
    blob = EXAMPLE.read_bytes()
    problem = prepare(blob)
    assert problem._simulation is None
    assert problem._node_indices == {70: 2, 0: 7, 90: 12, 30: 17}
    assert list(problem._groups) == [(70, 30), (30, 70), (0, 90), (70, 0)]
    assert [i for i, _, _ in problem._groups[(70, 30)]] == [0, 4]
    for wrong in ("0"*64, "A"*64, "", None):
        with pytest.raises(ValueError):
            f.prepare_ert_forward(blob, wrong, problem._spec)
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        f.prepare_ert_forward(blob+b"\n", digest(blob), problem._spec)
    with pytest.raises(ValueError):
        f.prepare_ert_forward(bytearray(blob), digest(blob), problem._spec)
    with pytest.raises(ValueError, match="explicit"):
        f.prepare_ert_forward(blob, digest(blob), None)


@pytest.mark.parametrize("x,pattern", [(5.1, "coincide"), (-2, "outside"), (18, "outside")])
def test_unsupported_electrode_locations_rejected(x, pattern):
    data = json.loads(EXAMPLE.read_bytes())
    data["observation_document"]["geometry"]["electrodes"][1]["x_m"] = x
    # Preserve a valid positive apparent resistivity after the geometry edit.
    doc = data["observation_document"]
    doc.update(measurement_kind="apparent_resistivity", measurement_unit="ohm_m")
    for row in doc["observations"]:
        row.update(value=100, standard_deviation=1)
    with pytest.raises(ValueError, match=pattern):
        prepare(json.dumps(data).encode())


def test_admitted_document_validation_retained():
    data = json.loads(EXAMPLE.read_bytes())
    del data["acquisition"]
    with pytest.raises(ValueError):
        prepare(json.dumps(data).encode())


@pytest.mark.parametrize("args", [
    (0, 0, 20, 5, (2,)), (float("nan"), 1, 20, 5, (2,)),
    (0, 1, True, 5, (2,)), (0, 1, 20.0, 5, (2,)),
    (0, 1, 3, 5, (2,)), (0, 1, 20, 1, (2,)),
    (0, 1, 20, 5, ()), (0, 1, 20, 5, (4, 2)),
    (0, 1, 20, 5, (0.5,)), (0, 1, 20, 5, (True,)),
    (0, 1, 1000, 1000, (2,)), (0, 1, 20, 5, (100000,)),
])
def test_mesh_limits(args):
    with pytest.raises(ValueError):
        f.ERTMeshSpec(*args)


def test_normalized_mesh_identity_and_conductivity_mapping():
    spec = f.ERTMeshSpec(0, 1, 4, 2, [2])
    assert spec.to_json_bytes() == f.ERTMeshSpec(0.0, 1.0, 4, 2, (2.0,)).to_json_bytes()
    core = np.array([[1., 2., 3., 4.], [5., 6., 7., 8.]])
    expected = np.array([[5, 5, 6, 7, 8, 8], [5, 5, 6, 7, 8, 8],
                         [1, 1, 2, 3, 4, 4]], dtype=float)
    assert spec.total_cells == 18
    np.testing.assert_array_equal(f._mesh_conductivity(core, spec), (1/expected).ravel())


@pytest.mark.parametrize("invalid", [
    100, [100]*100, [[100]*20]*4, [[100]*19]*5, [[100]*20, [100]],
    *[[[value]*20]*5 for value in (True, "100", 0, -10, 0.001, 1e7, np.nan, np.inf, 1+2j)],
])
def test_model_rejected_before_solver_import(invalid, monkeypatch):
    problem = prepare()
    monkeypatch.setattr(problem, "_build_simulation", lambda: pytest.fail("solver loaded"))
    with pytest.raises(ValueError):
        problem.predict(invalid)


def stub(problem, values):
    # SimPEG's grouped order is 0,4,1,2,3; return signed values in that order.
    def build():
        problem._solver_order = np.array([0, 4, 1, 2, 3])
        problem._versions = dict(f.PINNED_BACKEND)
        problem._simulation = SimpleNamespace(dpred=lambda sigma: values)
    problem._build_simulation = build


def test_signed_order_provenance_and_model_hash():
    problem = prepare()
    stub(problem, np.array([1., -5., -2., 3., -4.]))
    rho = np.full((5, 20), 100.)
    result = problem.predict(rho)
    assert result["observation_ids"] == [20, 5, 12, 42, 99]
    assert result["predicted_transfer_resistance_ohm"] == [1, -2, 3, -4, -5]
    assert result["predicted_apparent_resistivity_ohm_m"] == pytest.approx(
        np.pi*np.array([10, 20, 30, 120, -50]))
    assert result["observation_package_sha256"] == digest(EXAMPLE.read_bytes())
    assert result["field_inversion_qualified"] is False
    assert problem.predict(rho)["model_sha256"] == result["model_sha256"]
    rho[1, 2] = 101
    new = problem.predict(rho)
    assert new["model_sha256"] != result["model_sha256"]
    assert new["mesh_sha256"] == result["mesh_sha256"]


@pytest.mark.parametrize("bad", [[1], np.ones((5, 1)), [1, 2, 3, 4, np.nan],
                                 [1, 2, 3, 4, np.inf], [1, 2, 3, 4, 2+1j]])
def test_invalid_backend_outputs_never_published(bad):
    problem = prepare()
    stub(problem, bad)
    with pytest.raises(RuntimeError, match="backend response"):
        problem.predict(np.full((5, 20), 100.))


def test_unpinned_backend_fails_explicitly(monkeypatch):
    monkeypatch.setattr(f.importlib.metadata, "version", lambda name: "0.0")
    with pytest.raises(RuntimeError, match="Unqualified backend version"):
        f._resolve_backend()
