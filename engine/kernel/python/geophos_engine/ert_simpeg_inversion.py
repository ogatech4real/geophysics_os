"""R09C.3A: bounded regularized synthetic ERT inversion, offline candidate only.

Uses the qualified R09C.2A/B signed forward and adjoint contracts. A separate
block parameter grid defines model degrees of freedom; no dense Jacobian or
uncertainty estimate. Not exposed to worker, web, or real survey workflows.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import math

import numpy as np

from .ert_simpeg_forward import (
    ERTMeshSpec, MIN_RESISTIVITY_OHM_M, MAX_RESISTIVITY_OHM_M,
    _finite_real, prepare_ert_forward,
)
from .ert_simpeg_sensitivity import _array, _finite_result, linearize_ert

INVERSION_SCHEMA_VERSION = "ert-simpeg-inversion/v1"
MAX_INVERSION_CELLS = 10_000
MAX_INVERSION_OBSERVATIONS = 96
MAX_PARAMETERS = 256
MAX_OBJECTIVE_EVALUATIONS = 200
MAX_ITERATIONS = 120


@dataclass(frozen=True)
class ERTInversionSpec:
    """All model bounds, regularization and optimizer budgets are explicit.

    The parameter grid partitions the forward core evenly. Smoothness is
    defined on nearest-neighbor block differences in index coordinates.
    Weights are relative to the *sum*, not mean, whitened data objective.
    """
    block_nx: int
    block_nz: int
    rho_min_ohm_m: float
    rho_max_ohm_m: float
    alpha_smallness: float
    alpha_x: float
    alpha_z: float
    max_iterations: int
    max_evaluations: int
    gradient_tolerance: float
    relative_objective_tolerance: float

    def __post_init__(self):
        if (type(self.block_nx) is not int or type(self.block_nz) is not int
                or min(self.block_nx, self.block_nz) < 1
                or self.block_nx*self.block_nz > MAX_PARAMETERS):
            raise ValueError("Invalid inversion parameter-grid dimensions")
        for name in ("rho_min_ohm_m", "rho_max_ohm_m", "alpha_smallness",
                     "alpha_x", "alpha_z", "gradient_tolerance",
                     "relative_objective_tolerance"):
            object.__setattr__(self, name, _finite_real(getattr(self, name), name))
        if not MIN_RESISTIVITY_OHM_M < self.rho_min_ohm_m < self.rho_max_ohm_m < MAX_RESISTIVITY_OHM_M:
            raise ValueError("Inversion bounds must be strictly inside sensitivity domain")
        if (not 0 < self.alpha_smallness <= 1e6
                or not 0 <= self.alpha_x <= 1e6 or not 0 <= self.alpha_z <= 1e6):
            raise ValueError("Require positive smallness and nonnegative bounded smoothness")
        if (type(self.max_iterations) is not int or not 1 <= self.max_iterations <= MAX_ITERATIONS
                or type(self.max_evaluations) is not int or not 2 <= self.max_evaluations <= MAX_OBJECTIVE_EVALUATIONS):
            raise ValueError("Invalid iteration or objective evaluation budget")
        if (not 0 < self.gradient_tolerance <= 1
                or not 0 < self.relative_objective_tolerance <= 1e-2):
            raise ValueError("Invalid optimizer tolerances")

    @property
    def shape(self):
        return (self.block_nz, self.block_nx)

    @property
    def log_bounds(self):
        return math.log(self.rho_min_ohm_m), math.log(self.rho_max_ohm_m)


class BlockMap:
    """Repeat equal-sized blocks onto the forward core; adjoint sums cells."""
    def __init__(self, mesh, config):
        if mesh.nx % config.block_nx or mesh.nz % config.block_nz:
            raise ValueError("Parameter blocks must exactly partition the forward core")
        self.shape = config.shape
        self.repeat_z = mesh.nz // config.block_nz
        self.repeat_x = mesh.nx // config.block_nx
        self.core_shape = (mesh.nz, mesh.nx)

    def expand(self, block_model):
        return np.repeat(np.repeat(block_model, self.repeat_z, axis=0),
                         self.repeat_x, axis=1)

    def adjoint(self, core_gradient):
        return core_gradient.reshape(self.shape[0], self.repeat_z,
                                     self.shape[1], self.repeat_x).sum(axis=(1, 3))


def regularizer(m, reference, config):
    """0.5*(a_s ||m-ref||² + a_x ||D_x m||² + a_z ||D_z m||²) and gradient."""
    delta = m-reference
    dx, dz = np.diff(m, axis=1), np.diff(m, axis=0)
    small = 0.5*config.alpha_smallness*float(np.sum(delta**2))
    horizontal = 0.5*config.alpha_x*float(np.sum(dx**2))
    vertical = 0.5*config.alpha_z*float(np.sum(dz**2))
    g = config.alpha_smallness*delta
    g[:, :-1] -= config.alpha_x*dx
    g[:, 1:] += config.alpha_x*dx
    g[:-1, :] -= config.alpha_z*dz
    g[1:, :] += config.alpha_z*dz
    return {"smallness": small, "smoothness_x": horizontal,
            "smoothness_z": vertical, "total": small+horizontal+vertical}, g


def _projected_gradient_inf(model, gradient, lo, hi):
    # Feasible descent residual with unit step, including active bound cells.
    return float(np.max(np.abs(model-np.clip(model-gradient, lo, hi))))


def _model_hash(value, mesh, config):
    # Bind the block coordinate convention and underlying mesh identity.
    import json
    grid = json.dumps({"block_nx": config.block_nx, "block_nz": config.block_nz},
                      sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(b"ert-block-log-resistivity/v1\0"+mesh.to_json_bytes()
                          +b"\0"+grid+b"\0"+value.astype("<f8", copy=False).tobytes(order="C")).hexdigest()


class _EvaluationBudget(Exception):
    pass


class _Objective:
    """One evaluation owns one fixed-model linearization; cache only results."""
    def __init__(self, blob, digest, mesh, config, mapping, reference):
        self.blob, self.digest, self.mesh, self.config = blob, digest, mesh, config
        self.mapping, self.reference = mapping, reference
        self.evaluations = 0
        self.last = None
        self.history = []
        self.accepted = None

    def evaluate(self, x):
        x = np.asarray(x, dtype=float).reshape(self.config.shape)
        lo, hi = self.config.log_bounds
        if not np.all(np.isfinite(x)) or np.any(x < lo) or np.any(x > hi):
            raise ValueError("Optimizer proposed non-finite or out-of-bounds model")
        if self.last is not None and np.array_equal(x, self.last["x"]):
            return self.last
        if self.evaluations >= self.config.max_evaluations:
            raise _EvaluationBudget()
        self.evaluations += 1
        linear = linearize_ert(self.blob, self.digest, self.mesh, self.mapping.expand(x))
        data = linear.report()
        core_gradient = _array(linear.gradient(), self.mapping.core_shape, "core gradient")
        penalties, reg_gradient = regularizer(x, self.reference, self.config)
        gradient = _finite_result(self.mapping.adjoint(core_gradient)+reg_gradient, "objective gradient")
        objective = float(data["data_objective"]+penalties["total"])
        _finite_result(objective, "total objective")
        if objective < 0:
            raise RuntimeError("Negative least-squares objective")
        residual = np.asarray(data["weighted_residual"], dtype=float)
        rms = float(np.sqrt(np.mean(residual**2)))
        _finite_result(rms, "weighted RMS")
        self.last = {
            "x": x.copy(), "gradient": gradient, "data": data, "penalties": penalties,
            "objective": objective, "weighted_rms": rms, "evaluation": self.evaluations,
            "projected_gradient_inf": _projected_gradient_inf(x, gradient, lo, hi),
            "block_model_sha256": _model_hash(x, self.mesh, self.config),
        }
        return self.last

    def value_gradient(self, x):
        record = self.evaluate(x)
        return record["objective"], record["gradient"].ravel().copy()

    def accept(self, x):
        record = self.evaluate(x)
        if self.accepted is not None:
            if np.array_equal(record["x"], self.accepted["x"]):
                return
            previous = self.accepted["objective"]
            if record["objective"] > previous+1e-10*max(1., previous):
                raise RuntimeError("Optimizer accepted a non-descent iterate")
        self.history.append({
            "iteration": len(self.history), "evaluation": record["evaluation"],
            "data_objective": record["data"]["data_objective"],
            "regularization": dict(record["penalties"]), "total_objective": record["objective"],
            "weighted_rms": record["weighted_rms"],
            "projected_gradient_inf": record["projected_gradient_inf"],
            "block_model_sha256": record["block_model_sha256"],
        })
        self.accepted = record


def invert_ert(package_bytes: bytes, expected_sha256: str, mesh: ERTMeshSpec,
               config: ERTInversionSpec, initial_log_resistivity,
               reference_log_resistivity) -> dict:
    """Fit a declared synthetic package only. No hidden defaults or held-out data.

    The reference and initial values are numerical natural logs of ohm-m and
    must be explicitly specified in block-grid coordinates. Model bounds are
    active in the optimizer, not post-solve clipping. The strict evaluation
    budget counts all expensive PDE/gradient evaluations, including trials.
    """
    if not isinstance(config, ERTInversionSpec):
        raise ValueError("Require explicit ERTInversionSpec")
    problem = prepare_ert_forward(package_bytes, expected_sha256, mesh)
    if problem._package.data_origin != "synthetic":
        raise ValueError("R09C.3A accepts declared synthetic observations only")
    if (mesh.total_cells > MAX_INVERSION_CELLS
            or len(problem._package.observations.observations) > MAX_INVERSION_OBSERVATIONS):
        raise ValueError("Mesh or survey exceeds inversion candidate budget")
    mapping = BlockMap(mesh, config)
    initial = _array(initial_log_resistivity, config.shape, "initial log-resistivity")
    reference = _array(reference_log_resistivity, config.shape, "reference log-resistivity")
    lo, hi = config.log_bounds
    for name, value in (("initial", initial), ("reference", reference)):
        if np.any(value < lo) or np.any(value > hi):
            raise ValueError(f"{name} model outside specified inversion bounds")

    # Import only in the isolated solver invocation. Sensitivity checks the
    # pinned scientific backend versions before each actual linearization.
    from scipy.optimize import minimize

    objective = _Objective(package_bytes, expected_sha256, mesh, config, mapping, reference)
    objective.accept(initial.ravel())
    initial_record = objective.accepted
    status, message, converged = "evaluation_budget", "Strict evaluation budget reached", False
    try:
        result = minimize(objective.value_gradient, initial.ravel(), jac=True,
                          method="L-BFGS-B", bounds=[(lo, hi)]*initial.size,
                          callback=objective.accept,
                          options={"maxiter": config.max_iterations,
                                   "maxfun": config.max_evaluations,
                                   "gtol": config.gradient_tolerance,
                                   "ftol": config.relative_objective_tolerance, "maxls": 20})
        objective.accept(result.x)
        converged = bool(result.success)
        message = str(result.message)
        status = "converged" if converged else (
            "iteration_or_optimizer_limit" if result.status == 1 else "optimizer_stopped")
    except _EvaluationBudget:
        # Preserve only the last accepted iterate, not the latest trial.
        pass
    final = objective.accepted
    rho = np.exp(final["x"])
    core_rho = mapping.expand(rho)
    # No claim of scientific acceptance from optimizer termination itself.
    return {
        "schema_version": INVERSION_SCHEMA_VERSION,
        "mode": "isolated_candidate_synthetic_inversion",
        "field_inversion_qualified": False,
        "optimizer": "scipy.optimize.minimize/L-BFGS-B",
        "optimizer_converged": converged, "termination": status, "optimizer_message": message,
        "objective_evaluations": objective.evaluations,
        "accepted_iterations": len(objective.history)-1,
        "history": objective.history, "config": asdict(config),
        "parameterization": "natural_log_resistivity_ohm_m_equal_core_blocks",
        "initial_log_resistivity": initial.tolist(), "reference_log_resistivity": reference.tolist(),
        "initial_block_model_sha256": initial_record["block_model_sha256"],
        "reference_block_model_sha256": _model_hash(reference, mesh, config),
        "final_block_model_sha256": final["block_model_sha256"],
        "final_log_resistivity": final["x"].tolist(),
        "final_block_resistivity_ohm_m": rho.tolist(),
        "final_core_resistivity_ohm_m": core_rho.tolist(),
        "initial_data": initial_record["data"], "final_data": final["data"],
        "initial_weighted_rms": initial_record["weighted_rms"],
        "final_weighted_rms": final["weighted_rms"],
        "initial_total_objective": initial_record["objective"],
        "final_total_objective": final["objective"],
    }
