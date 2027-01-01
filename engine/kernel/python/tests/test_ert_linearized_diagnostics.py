import numpy as np
import pytest

from geophos_engine.ert_linearized_diagnostics import (
    conditional_noise_study, linearized_estimator, local_spectrum,
    project_null_direction, regularization_hessian,
)
from geophos_engine.ert_simpeg_inversion import ERTInversionSpec, regularizer


def test_regularization_hessian_matches_exact_quadratic_gradient():
    c=ERTInversionSpec(4,3,10,300,.3,6,2,30,50,.1,1e-5)
    r=regularization_hessian(3,4,.3,6,2)
    m=np.arange(12,dtype=float).reshape(3,4)/10
    ref=np.ones_like(m)*.3
    _,g=regularizer(m,ref,c)
    np.testing.assert_allclose(r@m.ravel()-.3*ref.ravel(),g.ravel(),atol=1e-13)
    np.testing.assert_allclose(r,r.T)
    assert np.linalg.eigvalsh(r).min()>0


def test_full_svd_preserves_structural_nullity_and_projection():
    a=np.array([[2.,0.,0.,0.],[0.,3.,0.,0.]])
    s=local_spectrum(a)
    assert s["rank"]==2 and s["nullity"]==2
    assert s["structural_nullity_lower_bound"]==2
    v=project_null_direction(a,[1.,2.,3.,4.])
    np.testing.assert_allclose(a@v,0.,atol=1e-14)
    assert np.sqrt(np.mean(v*v))==pytest.approx(1.)
    with pytest.raises(ValueError,match="null component"):
        project_null_direction(a,[1.,2.,0.,0.])


def test_rank_deficiency_beyond_structural_bound():
    a=np.array([[1.,2.,3.],[2.,4.,6.]])
    s=local_spectrum(a)
    assert s["rank"]==1 and s["nullity"]==2
    np.testing.assert_allclose(a@s["null_basis"],0.,atol=1e-13)


def test_diagonal_analytic_estimator_resolution_and_sampling_covariance():
    a=np.diag([2.,3.])
    r=np.diag([1.,4.])
    g,m,c=linearized_estimator(a,r)
    np.testing.assert_allclose(g,np.diag([2/5,3/13]))
    np.testing.assert_allclose(m,np.diag([4/5,9/13]))
    np.testing.assert_allclose(c,np.diag([4/25,9/169]))
    assert not np.allclose(c,np.linalg.inv(a.T@a+r))


def test_zero_data_direction_has_zero_sampling_variance_not_certainty():
    a=np.array([[1.,0.]])
    g,m,c=linearized_estimator(a,np.eye(2))
    np.testing.assert_allclose(m,[[.5,0.],[0.,0.]])
    np.testing.assert_allclose(c,[[.25,0.],[0.,0.]])
    r=conditional_noise_study(a,np.eye(2),[0.,5.],seed=3)
    assert r["zero_variance_count"]==1
    assert r["regularization_bias_log"][1]==-5.
    assert not r["active_variance_mask"][1]


def test_conditional_coverage_separates_sampling_mean_from_truth():
    a=np.diag([1.,2.])
    r=conditional_noise_study(a,np.eye(2)*9,[3.,-2.],seed=9303201)
    assert .93<r["mean_centered_95_coverage"]<.97
    assert r["mean_truth_95_coverage"]<.15
    assert r["max_truth_coverage_theory_error"]<.04
    assert .90<r["min_variance_ratio"]<=r["max_variance_ratio"]<1.10


@pytest.mark.parametrize("a",[np.ones((97,2)),np.ones((1,257)),[[np.nan]],[[True]],[[1+2j]],[]])
def test_invalid_jacobians_rejected(a):
    with pytest.raises(ValueError):
        local_spectrum(a)


@pytest.mark.parametrize("r",[[[0.]], [[-1.]], [[np.nan]], [[1.,2.],[0.,1.]]])
def test_invalid_regularization_rejected(r):
    with pytest.raises(ValueError):
        linearized_estimator([[1.]],r)


def test_noise_budget_and_truth_shape_rejected():
    with pytest.raises(ValueError):
        conditional_noise_study([[1.]],[[1.]],[1.],seed=0,draws=10)
    with pytest.raises(ValueError):
        conditional_noise_study([[1.]],[[1.]],[1.,2.],seed=0)


def test_grid_hessian_validation():
    with pytest.raises(ValueError):
        regularization_hessian(100,100,1.,1.,1.)
    with pytest.raises(ValueError):
        regularization_hessian(2,2,0.,1.,1.)


def test_benchmark_gate_evaluates_all_metric_names_and_rejects_failures():
    from benchmarks.r09c3b2_nonuniqueness import LIMITS, evaluate_limits
    metrics={}
    # Explicit metric names mirror the benchmark-produced report rather
    # than deriving all keys from the thresholds under test.
    for metric in ("adjoint_product_relative_error", "linearized_null_relative_error",
                   "nonlinear_pair_train_prediction_rms", "nonlinear_pair_holdout_prediction_rms",
                   "alternative_train_weighted_rms", "alternative_holdout_weighted_rms",
                   "estimator_normal_equation_relative_error"):
        metrics[metric]=0.
    metrics.update(pair_log_model_rms=.24,min_variance_ratio=1.,max_variance_ratio=1.,
                   max_absolute_standardized_mean=0.,mean_centered_95_coverage=.95,
                   max_truth_coverage_theory_error=0.)
    assert len(evaluate_limits(metrics))==len(LIMITS)
    assert all(evaluate_limits(metrics).values())
    metrics["nonlinear_pair_holdout_prediction_rms"]=2.
    assert not evaluate_limits(metrics)["max_nonlinear_pair_holdout_prediction_rms"]
