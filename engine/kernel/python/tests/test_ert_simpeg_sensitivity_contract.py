"""Test the exact chain rule and data coordinates without importing SimPEG."""
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import pytest

from geophos_engine import ert_simpeg_forward as f
from geophos_engine import ert_simpeg_sensitivity as s

EXAMPLE = (Path(__file__).resolve().parents[4] /
           "apps/web/nextjs-app/public/examples/ert-observation-package-v1.json")
SPEC = f.ERTMeshSpec(-5, 5, 5, 2, (5, 10))


def blob_sha(blob):
    return hashlib.sha256(blob).hexdigest()


def setup(monkeypatch, rho=None):
    blob = EXAMPLE.read_bytes()
    model = np.arange(10, dtype=float).reshape(2, 5)+20 if rho is None else rho
    builds = []
    order = np.array([0, 4, 1, 2, 3])
    # Nonsymmetric independent linear operator in full conductivity coordinates.
    matrix = np.random.default_rng(173).normal(size=(5, SPEC.total_cells))

    class FakeSimulation:
        def fields(self, sigma):
            self.fields_model = sigma.copy()
            self.fields_calls = getattr(self, "fields_calls", 0)+1
            return object()
        def verify(self, sigma, fields):
            np.testing.assert_array_equal(sigma, self.fields_model)
            assert fields is not None
        def dpred(self, sigma, f=None):
            self.verify(sigma, f)
            return matrix @ sigma
        def Jvec(self, sigma, direction, f=None):
            self.verify(sigma, f)
            return matrix @ direction
        def Jtvec(self, sigma, weights, f=None):
            self.verify(sigma, f)
            return matrix.T @ weights

    def build(problem):
        problem._versions = dict(f.PINNED_BACKEND)
        problem._solver_order = order.copy()
        problem._simulation = FakeSimulation()
        builds.append(problem._simulation)

    monkeypatch.setattr(f.ERTForwardProblem, "_build_simulation", build)
    linear = s.linearize_ert(blob, blob_sha(blob), SPEC, np.log(model))
    assert len(builds) == 1 and builds[0].fields_calls == 1
    # Independently enumerate each full cell's core owner and explicit
    # derivative matrix in solver order. Top-down logical rows vs bottom-up
    # solver ordering, including two side and bottom padding cells.
    indices = []
    for back_row in range(4):
        r = min(3-back_row, 1)
        for back_col in range(9):
            c = max(0, min(back_col-2, 4))
            indices.append(r*5+c)
    sigma = 1/np.exp(np.log(model)).ravel()[indices]
    E = np.eye(10)[indices]
    solver_J = matrix @ (-sigma[:, None]*E)
    J = np.empty((5, 10))
    J[order] = solver_J
    predicted = np.empty(5)
    predicted[order] = matrix @ sigma
    rows = json.loads(blob)["observation_document"]["observations"]
    observed = np.array([row["value"] for row in rows])
    std = np.array([row["standard_deviation"] for row in rows])
    return linear, J, predicted, observed, std, builds[0]


def test_padding_and_signed_row_permutation_chain_rule(monkeypatch):
    linear, J, predicted, observed, std, sim = setup(monkeypatch)
    direction = np.arange(10).reshape(2, 5)*0.1-0.3
    w = np.array([3, -1, 8, -2, 0.6])
    result = linear.report()
    assert result["forward"]["observation_ids"] == [20, 5, 12, 42, 99]
    assert result["field_inversion_qualified"] is False
    np.testing.assert_allclose(result["forward"]["predicted_transfer_resistance_ohm"], predicted)
    np.testing.assert_allclose(linear.jvec(direction), J @ direction.ravel())
    np.testing.assert_allclose(linear.jtvec(w).ravel(), J.T @ w)
    np.testing.assert_allclose(linear.weighted_jvec(direction), (J @ direction.ravel())/std)
    np.testing.assert_allclose(linear.weighted_jtvec(w).ravel(), J.T @ (w/std))
    residual = (predicted-observed)/std
    np.testing.assert_allclose(result["weighted_residual"], residual)
    assert result["data_objective"] == pytest.approx(.5*np.dot(residual,residual))
    np.testing.assert_allclose(linear.gradient().ravel(), J.T @ (residual/std))
    assert sim.fields_calls == 1


def test_returned_diagnostics_cannot_mutate_fixed_linearization(monkeypatch):
    linear, *_ = setup(monkeypatch)
    orig = linear.report()
    copy = linear.report()
    copy["forward"]["observation_ids"][0] = -999
    copy["weighted_residual"][0] = 0
    assert linear.report() == orig
    same, *_ = setup(monkeypatch)
    other, *_ = setup(monkeypatch, np.full((2, 5), 33.))
    assert same.report()["log_model_sha256"] == orig["log_model_sha256"]
    assert other.report()["log_model_sha256"] != orig["log_model_sha256"]
    assert other.report()["forward"]["observation_package_sha256"] == orig["forward"]["observation_package_sha256"]


@pytest.mark.parametrize("direction", [
    [1]*10, [[1]*4]*2, [[True]*5]*2, [["1"]*5]*2,
    [[np.nan]*5]*2, [[np.inf]*5]*2, [[1+2j]*5]*2,
])
def test_invalid_log_direction_fails_before_backend(monkeypatch, direction):
    linear, *_, sim = setup(monkeypatch)
    monkeypatch.setattr(sim, "Jvec", lambda *a, **k: pytest.fail("backend invoked"))
    with pytest.raises(ValueError):
        linear.jvec(direction)


@pytest.mark.parametrize("direction", [
    [1, 2], [[1]*5], [True]*5, ["0"]*5, [np.inf]*5, [1+2j]*5,
])
def test_invalid_data_direction_fails_before_backend(monkeypatch, direction):
    linear, *_, sim = setup(monkeypatch)
    monkeypatch.setattr(sim, "Jtvec", lambda *a, **k: pytest.fail("backend invoked"))
    with pytest.raises(ValueError):
        linear.jtvec(direction)
    with pytest.raises(ValueError):
        linear.weighted_jtvec(direction)


@pytest.mark.parametrize("value", [
    True, "3.2", np.nan, np.inf, 1+2j, -1000, 1000,
    math.log(f.MIN_RESISTIVITY_OHM_M), math.log(f.MAX_RESISTIVITY_OHM_M),
])
def test_invalid_or_boundary_models_fail_before_build(monkeypatch, value):
    monkeypatch.setattr(f.ERTForwardProblem, "_build_simulation", lambda *a: pytest.fail("backend invoked"))
    blob = EXAMPLE.read_bytes()
    with pytest.raises(ValueError):
        s.linearize_ert(blob, blob_sha(blob), SPEC, [[value]*5]*2)


def test_budgets_and_revision_mismatch_fail_before_build(monkeypatch):
    monkeypatch.setattr(f.ERTForwardProblem, "_build_simulation", lambda *a: pytest.fail("backend invoked"))
    blob = EXAMPLE.read_bytes()
    with pytest.raises(ValueError, match="SHA-256"):
        s.linearize_ert(blob, "0"*64, SPEC, np.zeros((2,5)))
    big = f.ERTMeshSpec(-5, 5, 400, 60, (5,))
    with pytest.raises(ValueError, match="budget"):
        s.linearize_ert(blob, blob_sha(blob), big, np.zeros((60,400)))
    doc = json.loads(blob)
    row = doc["observation_document"]["observations"][0]
    doc["observation_document"]["observations"] = [
        dict(row, id=i) for i in range(s.MAX_LINEARIZATION_OBSERVATIONS+1)]
    many = json.dumps(doc).encode()
    with pytest.raises(ValueError, match="budget"):
        s.linearize_ert(many, blob_sha(many), SPEC, np.zeros((2,5)))


@pytest.mark.parametrize("bad", [[1], [1+2j]*5, [np.nan]*5, [np.inf]*5, ["1"]*5])
def test_bad_backend_jvec_rejected(monkeypatch, bad):
    linear, *_, sim = setup(monkeypatch)
    monkeypatch.setattr(sim, "Jvec", lambda *a, **k: bad)
    with pytest.raises(RuntimeError, match="Jvec"):
        linear.jvec(np.ones((2,5)))


@pytest.mark.parametrize("bad", [[1], [1+2j]*36, [np.nan]*36, [np.inf]*36, ["1"]*36])
def test_bad_backend_jtvec_rejected(monkeypatch, bad):
    linear, *_, sim = setup(monkeypatch)
    monkeypatch.setattr(sim, "Jtvec", lambda *a, **k: bad)
    with pytest.raises(RuntimeError, match="Jtvec"):
        linear.jtvec(np.ones(5))


def test_high_magnitude_whitening_fails_closed(monkeypatch):
    linear, *_, sim = setup(monkeypatch)
    monkeypatch.setattr(sim, "Jtvec", lambda *a, **k: pytest.fail("backend invoked"))
    with pytest.raises(ValueError, match="non-finite"):
        linear.weighted_jtvec(np.full(5, np.finfo(float).max))


def test_zero_and_linear_vector_products(monkeypatch):
    linear, *_ = setup(monkeypatch)
    a = np.arange(10, dtype=float).reshape(2,5)
    b = np.ones((2,5))
    w = np.arange(5, dtype=float)-2
    np.testing.assert_array_equal(linear.jvec(np.zeros((2,5))), np.zeros(5))
    np.testing.assert_array_equal(linear.jtvec(np.zeros(5)), np.zeros((2,5)))
    np.testing.assert_allclose(linear.jvec(2*a-b), 2*linear.jvec(a)-linear.jvec(b))
    np.testing.assert_allclose(linear.weighted_jtvec(3*w), 3*linear.weighted_jtvec(w))
