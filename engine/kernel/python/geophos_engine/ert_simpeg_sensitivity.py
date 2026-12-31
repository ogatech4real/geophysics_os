"""R09C.2B: isolated matrix-free linearization of the R09C.2A ERT adapter.

The independent model coordinates are natural-log core resistivities (ohm-m).
Forward and adjoint products preserve signed transfer-resistance row order.
No optimizer, regularization, worker dispatch, or field qualification.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import math

import numpy as np

from .ert_simpeg_forward import (
    ERTMeshSpec, MIN_RESISTIVITY_OHM_M, MAX_RESISTIVITY_OHM_M,
    _finite_real, _mesh_conductivity, prepare_ert_forward,
)

SENSITIVITY_SCHEMA_VERSION = "ert-simpeg-sensitivity/v1"
# Deliberately smaller budget than forward-only work because fields and factors
# remain resident during differentiation. Not a service memory guarantee.
MAX_LINEARIZATION_CELLS = 20_000
MAX_LINEARIZATION_OBSERVATIONS = 128


def _array(value, shape, name):
    try:
        raw = np.asarray(value, dtype=object)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name}: invalid numerical array") from exc
    if raw.shape != shape:
        raise ValueError(f"{name}: expected shape {shape}")
    return np.asarray([_finite_real(v, name) for v in raw.flat],
                      dtype=np.float64).reshape(shape)


def _backend_vector(value, length, name):
    raw = np.asarray(value)
    if (raw.shape != (length,) or raw.dtype.kind not in "fiu"
            or not np.all(np.isfinite(raw))):
        raise RuntimeError(f"{name}: invalid backend vector")
    result = raw.astype(np.float64)
    if not np.all(np.isfinite(result)):
        raise RuntimeError(f"{name}: unrepresentable backend vector")
    return result


def _finite_result(value, name):
    if not np.all(np.isfinite(value)):
        raise ValueError(f"{name}: non-finite result")
    return value


def _core_indices(spec):
    """Map each backend cell to its owning core cell, same layout as forward."""
    p = len(spec.padding_widths_m)
    ids = np.arange(spec.nz*spec.nx, dtype=np.intp).reshape(spec.nz, spec.nx)
    return np.pad(ids, ((0, p), (p, p)), mode="edge")[::-1, :].ravel(order="C")


def _sigma_direction(sigma, indices, direction):
    # sigma = exp(-E m): derivative is -diag(sigma) E.
    with np.errstate(over="ignore", invalid="ignore"):
        return _finite_result(-sigma*direction.ravel()[indices], "conductivity direction")


def _core_adjoint(sigma, indices, full_adjoint, spec):
    # E^T sums every duplicate edge/pad contribution back to the owning
    # core cell. Merely cropping the padded gradient is not the adjoint.
    with np.errstate(over="ignore", invalid="ignore"):
        contribution = -sigma*full_adjoint
        result = np.bincount(indices, weights=contribution,
                             minlength=spec.nz*spec.nx).reshape(spec.nz, spec.nx)
    return _finite_result(result, "log-resistivity adjoint")


class ERTSensitivity:
    """Fixed-model private solver fields; not safe to share across threads.

    Construct using linearize_ert, so model, exact data bytes, geometry, row
    ordering and fields cannot silently drift independently. Each product
    evaluates at the same core model. Create a fresh object for a new model.
    """

    def __init__(self, problem, log_rho, rho):
        self._problem = problem
        self._spec = problem._spec
        self._shape = (self._spec.nz, self._spec.nx)
        self._indices = _core_indices(self._spec)
        self._sigma = _mesh_conductivity(rho, self._spec)
        # Check that forward mapping and derivative mapping refer to the same
        # physical conductivity, including all padded boundary cells.
        if not np.array_equal(self._sigma, 1.0/rho.ravel()[self._indices]):
            raise RuntimeError("Forward and derivative conductivity mappings disagree")
        self._data = problem._package.observations
        self._n_data = len(self._data.observations)
        self._weights = np.asarray(self._data.data_weights_per_ohm, dtype=float)
        self._observed = np.asarray(self._data.transfer_resistance_ohm, dtype=float)
        _finite_result(self._weights, "data weights")
        if np.any(self._weights <= 0):
            raise ValueError("Data weights must be positive")
        problem._build_simulation()
        sim = problem._simulation
        self._fields = sim.fields(self._sigma)
        self._forward = problem._response(rho, sim.dpred(self._sigma, f=self._fields))
        predicted = np.asarray(self._forward["predicted_transfer_resistance_ohm"])
        with np.errstate(over="ignore", invalid="ignore"):
            residual = (predicted-self._observed)*self._weights
        self._residual = _finite_result(residual, "weighted residual")
        with np.errstate(over="ignore", invalid="ignore"):
            self._objective = float(0.5*np.dot(residual, residual))
        _finite_result(self._objective, "data objective")
        self._log_digest = hashlib.sha256(
            b"ert-log-resistivity/v1\0" + self._spec.to_json_bytes() + b"\0"
            + log_rho.astype("<f8", copy=False).tobytes(order="C")
        ).hexdigest()

    def report(self):
        """Copy only JSON-safe diagnostics, never solver fields or factors."""
        return {
            "schema_version": SENSITIVITY_SCHEMA_VERSION,
            "mode": "isolated_candidate_sensitivity_only",
            "field_inversion_qualified": False,
            "parameterization": "natural_log_core_resistivity_ohm_m",
            "data_coordinates": "signed_transfer_resistance_ohm_in_observation_order",
            "objective_convention": "0.5 * sum(((prediction - observation) / standard_deviation)**2)",
            "log_model_sha256": self._log_digest,
            "forward": deepcopy(self._forward),
            "observed_transfer_resistance_ohm": self._observed.tolist(),
            "data_weights_per_ohm": self._weights.tolist(),
            "weighted_residual": self._residual.tolist(),
            "data_objective": self._objective,
        }

    def jvec(self, log_direction):
        """J v, signed ohms per unit natural-log resistivity direction."""
        v = _array(log_direction, self._shape, "log-resistivity direction")
        ds = _sigma_direction(self._sigma, self._indices, v)
        p = self._problem
        values = _backend_vector(p._simulation.Jvec(self._sigma, ds, f=self._fields),
                                 self._n_data, "Jvec")
        original = np.empty(self._n_data, dtype=float)
        original[p._solver_order] = values
        return original

    def jtvec(self, data_direction):
        """J^T w in surface-first core-grid coordinates."""
        w = _array(data_direction, (self._n_data,), "data direction")
        p = self._problem
        full = _backend_vector(
            p._simulation.Jtvec(self._sigma, w[p._solver_order], f=self._fields),
            self._spec.total_cells, "Jtvec",
        )
        return _core_adjoint(self._sigma, self._indices, full, self._spec)

    def weighted_jvec(self, log_direction):
        """(W J) v in dimensionless whitened data coordinates."""
        with np.errstate(over="ignore", invalid="ignore"):
            return _finite_result(self._weights*self.jvec(log_direction), "weighted Jvec")

    def weighted_jtvec(self, whitened_data_direction):
        """(W J)^T w; apply the diagonal whitening once, not twice."""
        w = _array(whitened_data_direction, (self._n_data,), "whitened data direction")
        with np.errstate(over="ignore", invalid="ignore"):
            weighted = _finite_result(self._weights*w, "adjoint whitening")
        return self.jtvec(weighted)

    def gradient(self):
        """Gradient of the unregularized 0.5 ||W(predicted-observed)||²."""
        return self.weighted_jtvec(self._residual)


def linearize_ert(package_bytes: bytes, expected_sha256: str,
                  mesh_spec: ERTMeshSpec, log_core_resistivity) -> ERTSensitivity:
    """Verify the revision and solve once for a strictly interior log model."""
    problem = prepare_ert_forward(package_bytes, expected_sha256, mesh_spec)
    if (mesh_spec.total_cells > MAX_LINEARIZATION_CELLS
            or len(problem._package.observations.observations) > MAX_LINEARIZATION_OBSERVATIONS):
        raise ValueError("Survey or mesh exceeds sensitivity candidate budget")
    log_rho = _array(log_core_resistivity, (mesh_spec.nz, mesh_spec.nx), "log-resistivity")
    # A derivative at a hard bound requires a separately defined feasible
    # direction policy. Here only strictly interior points are qualified.
    if (np.any(log_rho <= math.log(MIN_RESISTIVITY_OHM_M))
            or np.any(log_rho >= math.log(MAX_RESISTIVITY_OHM_M))):
        raise ValueError("Log-resistivity must be strictly interior to candidate bounds")
    rho = np.exp(log_rho)
    return ERTSensitivity(problem, log_rho, rho)
