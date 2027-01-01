"""Bounded offline linear diagnostics; never a field uncertainty estimator.

A is an explicitly whitened data Jacobian on log-resistivity parameters.
R is the deterministic quadratic regularization Hessian (not a calibrated
prior precision). All computed uncertainty is conditional on fixed A,
known independent unit Gaussian errors, and an unconstrained linear estimator.
"""
from __future__ import annotations

import numpy as np

MAX_DATA = 96
MAX_PARAMETERS = 256
RANK_RELATIVE_TOLERANCE = 1e-10


def _matrix(value, name):
    arr = np.asarray(value)
    if arr.ndim != 2 or arr.dtype.kind not in "fiu" or not np.all(np.isfinite(arr)):
        raise ValueError(f"{name}: expected a finite real matrix")
    return np.asarray(arr, dtype=float)


def _design(value):
    a = _matrix(value, "whitened Jacobian")
    n, p = a.shape
    if not (1 <= n <= MAX_DATA and 1 <= p <= MAX_PARAMETERS):
        raise ValueError("Jacobian dimensions outside diagnostic budget")
    return a


def _vector(value, length, name):
    arr = np.asarray(value)
    if arr.shape != (length,) or arr.dtype.kind not in "fiu" or not np.all(np.isfinite(arr)):
        raise ValueError(f"{name}: expected a finite real vector")
    return np.asarray(arr, dtype=float)


def regularization_hessian(nz, nx, smallness, horizontal, vertical):
    if type(nz) is not int or type(nx) is not int or min(nz, nx)<1 or nz*nx>MAX_PARAMETERS:
        raise ValueError("Invalid parameter grid")
    weights = _vector([smallness, horizontal, vertical], 3, "regularization weights")
    if weights[0] <= 0 or np.any(weights[1:] < 0):
        raise ValueError("Require positive smallness and nonnegative smoothness")
    r = np.eye(nz*nx)*weights[0]
    for z in range(nz):
        for x in range(nx):
            i = z*nx+x
            for j, weight in ((i+1, weights[1] if x+1<nx else 0.),
                              (i+nx, weights[2] if z+1<nz else 0.)):
                if weight:
                    r[i,i] += weight
                    r[j,j] += weight
                    r[i,j] -= weight
                    r[j,i] -= weight
    return r


def local_spectrum(jacobian):
    a = _design(jacobian)
    _, s, vh = np.linalg.svd(a, full_matrices=True)
    threshold = RANK_RELATIVE_TOLERANCE*s[0]
    rank = int(np.count_nonzero(s > threshold))
    # SVD solves in declared whitened coordinates. Full right basis is
    # essential: reduced SVD loses the structural p-n kernel.
    return {"singular_values": s, "rank_threshold": float(threshold),
            "rank": rank, "nullity": a.shape[1]-rank,
            "structural_nullity_lower_bound": max(0,a.shape[1]-a.shape[0]),
            "null_basis": vh[rank:].T.copy()}


def project_null_direction(jacobian, target):
    a = _design(jacobian)
    t = _vector(target,a.shape[1],"target direction")
    basis = local_spectrum(a)["null_basis"]
    v = basis @ (basis.T @ t)
    rms = float(np.sqrt(np.mean(v*v)))
    if rms <= 1e-12*max(1.,float(np.linalg.norm(t))):
        raise ValueError("No resolvable numerical null component in target direction")
    return v/rms


def linearized_estimator(jacobian, penalty):
    """G=(A.T A+R)^-1 A.T, M=GA, C=GG.T (sampling, not posterior)."""
    a = _design(jacobian)
    r = _matrix(penalty,"regularization Hessian")
    p = a.shape[1]
    if r.shape != (p,p) or not np.allclose(r,r.T,rtol=1e-12,atol=1e-12):
        raise ValueError("Require symmetric parameter-space penalty")
    from scipy.linalg import cho_factor, cho_solve
    try:
        cho_factor(r,lower=True,check_finite=True)
        factor=cho_factor(a.T@a+r,lower=True,check_finite=True)
        g=cho_solve(factor,a.T,check_finite=True)
    except np.linalg.LinAlgError as exc:
        raise ValueError("Penalty must be positive definite") from exc
    resolution=g@a
    covariance=g@g.T
    if not all(np.all(np.isfinite(x)) for x in (g,resolution,covariance)):
        raise ValueError("Non-finite linear estimator")
    return g,resolution,covariance


def conditional_noise_study(jacobian, penalty, truth, *, seed, draws=4096):
    """Repeated standard-normal errors in the *linearized* experiment.

    Interval coverage around the estimator's biased expectation is checked
    against known Gaussian sampling theory. Truth coverage is measured and
    compared to bias-aware theory, never required to equal 95%.
    """
    if type(seed) is not int or seed < 0 or type(draws) is not int or not 256 <= draws <= 8192:
        raise ValueError("Invalid noise experiment seed or draw budget")
    a=_design(jacobian)
    t=_vector(truth,a.shape[1],"known linearized truth increment")
    g,m,c=linearized_estimator(a,penalty)
    variance=np.diag(c)
    std=np.sqrt(np.maximum(variance,0.))
    active=std>1e-12
    if not np.any(active):
        raise ValueError("No nonzero sampling variance")
    expectation=m@t
    bias=expectation-t
    eps=np.random.default_rng(seed).standard_normal((draws,a.shape[0]))
    # No nonlinear inversions or clipping here: exact linear estimator.
    estimates=expectation[None,:]+eps@g.T
    z=(estimates[:,active]-expectation[active])/std[active]
    z_true=(estimates[:,active]-t[active])/std[active]
    k=1.959963984540054
    central_coverage=np.mean(np.abs(z)<=k,axis=0)
    truth_coverage=np.mean(np.abs(z_true)<=k,axis=0)
    from scipy.special import ndtr
    b=bias[active]/std[active]
    expected_truth_coverage=ndtr(k-b)-ndtr(-k-b)
    ratios=np.var(z,axis=0,ddof=1)
    return {"draws":draws,"seed":seed,"active_variance_count":int(active.sum()),
            "zero_variance_count":int((~active).sum()),
            "sampling_std_log":std,"resolution_diagonal":np.diag(m),
            "effective_data_degrees_of_freedom":float(np.trace(m)),
            "linearized_truth_increment":t,"expected_estimate_increment":expectation,
            "regularization_bias_log":bias,"active_variance_mask":active,
            "variance_ratios_active":ratios,
            "max_absolute_standardized_mean":float(np.max(np.abs(z.mean(axis=0)))),
            "centered_95_coverage_active":central_coverage,
            "truth_95_coverage_active":truth_coverage,
            "bias_aware_theory_truth_coverage_active":expected_truth_coverage,
            "mean_centered_95_coverage":float(central_coverage.mean()),
            "mean_truth_95_coverage":float(truth_coverage.mean()),
            "mean_bias_aware_theory_truth_coverage":float(expected_truth_coverage.mean()),
            "max_truth_coverage_theory_error":float(np.max(np.abs(truth_coverage-expected_truth_coverage))),
            "min_variance_ratio":float(ratios.min()),"max_variance_ratio":float(ratios.max())}
