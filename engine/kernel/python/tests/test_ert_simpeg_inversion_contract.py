"""R09C.3A unit checks without loading the optional SimPEG backend."""
from dataclasses import replace
import hashlib
import json
from pathlib import Path

import numpy as np
import pytest

from geophos_engine.ert_simpeg_forward import ERTMeshSpec
from geophos_engine import ert_simpeg_inversion as inv

EXAMPLE = (Path(__file__).resolve().parents[4] /
           "apps/web/nextjs-app/public/examples/ert-observation-package-v1.json")
MESH = ERTMeshSpec(-5,5,8,4,(5,10))
CONFIG = inv.ERTInversionSpec(
    2,2,10,300,.1,.2,.3,50,80,1e-7,1e-12,
)


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def run(config=CONFIG, initial=None, reference=None, blob=None, digest=None, mesh=MESH):
    blob=EXAMPLE.read_bytes() if blob is None else blob
    initial=np.full(config.shape,np.log(100.)) if initial is None else initial
    reference=np.full(config.shape,np.log(90.)) if reference is None else reference
    return inv.invert_ert(blob,sha(blob) if digest is None else digest,mesh,
                          config,initial,reference)


def test_block_map_adjoint():
    mapper=inv.BlockMap(MESH,CONFIG)
    block=np.array([[1.,2.],[3.,4.]])
    core=mapper.expand(block)
    expected=np.block([[np.full((2,4),1.),np.full((2,4),2.)],
                       [np.full((2,4),3.),np.full((2,4),4.)]])
    np.testing.assert_array_equal(core,expected)
    w=np.arange(32,dtype=float).reshape(4,8)-5
    np.testing.assert_allclose(np.sum(core*w),np.sum(block*mapper.adjoint(w)))
    np.testing.assert_array_equal(mapper.adjoint(np.ones((4,8))),np.full((2,2),8.))


def test_regularizer_analytic_gradient_and_constant_reference():
    model=np.array([[2.,4.],[5.,3.]])
    reference=np.full((2,2),3.)
    q=np.array([[1.,-2.],[.3,.8]])
    p,g=inv.regularizer(model,reference,CONFIG)
    assert p["smallness"]==pytest.approx(.1/2*(1+1+4))
    assert p["smoothness_x"]==pytest.approx(.2/2*(4+4))
    assert p["smoothness_z"]==pytest.approx(.3/2*(9+1))
    fd=(inv.regularizer(model+1e-5*q,reference,CONFIG)[0]["total"]
        -inv.regularizer(model-1e-5*q,reference,CONFIG)[0]["total"])/(2e-5)
    assert fd==pytest.approx(np.sum(q*g),rel=1e-9)
    reg,grad=inv.regularizer(reference,reference,CONFIG)
    assert reg["total"]==0
    np.testing.assert_array_equal(grad,np.zeros((2,2)))


@pytest.mark.parametrize("change", [
    {"block_nx":True},{"block_nz":0},{"block_nx":1000},
    {"rho_min_ohm_m":0.01},{"rho_max_ohm_m":1e6},{"rho_min_ohm_m":400},
    {"alpha_smallness":0},{"alpha_x":-1},{"alpha_z":float("nan")},
    {"max_iterations":0},{"max_evaluations":1},{"max_evaluations":999},
    {"gradient_tolerance":True},{"relative_objective_tolerance":1.},
])
def test_invalid_config(change):
    with pytest.raises(ValueError):
        replace(CONFIG,**change)


def test_validation_before_optional_backend(monkeypatch):
    monkeypatch.setattr(inv,"linearize_ert",lambda *a,**k:pytest.fail("unexpected solver"))
    with pytest.raises(ValueError,match="SHA-256"):
        run(digest="0"*64)
    with pytest.raises(ValueError,match="partition"):
        run(config=replace(CONFIG,block_nx=3))
    with pytest.raises(ValueError,match="outside"):
        run(initial=np.zeros((2,2)))
    with pytest.raises(ValueError,match="outside"):
        run(reference=np.full((2,2),10.))
    with pytest.raises(ValueError):
        run(initial=[[True,True],[True,True]])
    with pytest.raises(ValueError):
        run(reference=np.ones((4,4)))
    with pytest.raises(ValueError,match="budget"):
        run(mesh=ERTMeshSpec(-5,5,200,100,(5,)))
    doc=json.loads(EXAMPLE.read_bytes())
    doc["acquisition"]["data_origin"]="measured"
    doc["acquisition"]["uncertainty"]["method"]="instrument_reported"
    with pytest.raises(ValueError,match="synthetic"):
        run(blob=json.dumps(doc).encode())
    doc=json.loads(EXAMPLE.read_bytes())
    rows=doc["observation_document"]["observations"]
    doc["observation_document"]["observations"]=[dict(rows[0],id=i) for i in range(inv.MAX_INVERSION_OBSERVATIONS+1)]
    with pytest.raises(ValueError,match="budget"):
        run(blob=json.dumps(doc).encode())


def mock_linearization(monkeypatch, target=None):
    # Independent quadratic numerical model in 32 core log coordinates.
    # Its exact gradient is known; verify block adjoint and objective descent
    # using actual scipy L-BFGS-B, not the SimPEG solver.
    target=np.array([[3.5,5.0],[4.5,5.3]]) if target is None else target
    mapper=inv.BlockMap(MESH,CONFIG)
    core_target=mapper.expand(target)
    calls=[]

    class Linear:
        def __init__(self,core):
            self.resid=core-core_target
        def report(self):
            v=self.resid.ravel()
            return {"data_objective":.5*float(np.dot(v,v)),
                    "weighted_residual":v.tolist(),"forward":{"field_inversion_qualified":False}}
        def gradient(self):
            return self.resid.copy()

    def linearize(blob,digest,mesh,core):
        calls.append(core.copy())
        assert sha(blob)==digest and mesh==MESH
        return Linear(core)

    monkeypatch.setattr(inv,"linearize_ert",linearize)
    return calls


def test_real_optimizer_with_known_quadratic(monkeypatch):
    calls=mock_linearization(monkeypatch)
    result=run()
    assert result["optimizer_converged"]
    assert result["termination"]=="converged"
    assert result["field_inversion_qualified"] is False
    assert result["objective_evaluations"]==len(calls)<=CONFIG.max_evaluations
    assert result["accepted_iterations"]<=CONFIG.max_iterations
    assert result["final_total_objective"]<result["initial_total_objective"]*.15
    history=[h["total_objective"] for h in result["history"]]
    assert np.max(np.diff(history))<=1e-10
    final=np.asarray(result["final_log_resistivity"])
    # Independent normal equation for combined data and regularizer.
    reference=np.full((2,2),np.log(90.))
    target=np.array([[3.5,5.0],[4.5,5.3]])
    basis=np.eye(4).reshape(4,2,2)
    mat=np.column_stack([inv.regularizer(a,np.zeros((2,2)),CONFIG)[1].ravel() for a in basis])
    exact=np.linalg.solve(8*np.eye(4)+mat,(8*target+CONFIG.alpha_smallness*reference).ravel())
    np.testing.assert_allclose(final.ravel(),exact,rtol=1e-6,atol=1e-6)
    np.testing.assert_allclose(result["final_core_resistivity_ohm_m"],inv.BlockMap(MESH,CONFIG).expand(np.exp(final)))
    assert result["initial_block_model_sha256"]!=result["final_block_model_sha256"]
    assert result["reference_block_model_sha256"]!=result["initial_block_model_sha256"]
    json.dumps(result,allow_nan=False)


def test_active_bounds_are_applied_during_solver(monkeypatch):
    calls=mock_linearization(monkeypatch,np.array([[1.,8.],[1.,8.]]))
    result=run()
    assert result["optimizer_converged"]
    lo,hi=CONFIG.log_bounds
    model=np.array(result["final_log_resistivity"])
    np.testing.assert_allclose(model,[[lo,hi],[lo,hi]],atol=1e-9)
    assert all(np.all(c>=lo) and np.all(c<=hi) for c in calls)


def test_strict_evaluation_budget_retains_only_accepted_iterate(monkeypatch):
    calls=mock_linearization(monkeypatch)
    import scipy.optimize
    def fake_optimize(fun,x,callback,**kwargs):
        fun(x)  # cached initial
        fun(x+.1)  # trial, not accepted
        fun(x-.1)  # would exceed strict cap
        pytest.fail("solver passed evaluation cap")
    monkeypatch.setattr(scipy.optimize,"minimize",fake_optimize)
    result=run(config=replace(CONFIG,max_evaluations=2))
    assert result["termination"]=="evaluation_budget"
    assert result["optimizer_converged"] is False
    assert result["objective_evaluations"]==len(calls)==2
    assert result["accepted_iterations"]==0
    assert result["initial_block_model_sha256"]==result["final_block_model_sha256"]


def test_non_descent_callback_fails_closed(monkeypatch):
    mock_linearization(monkeypatch)
    import scipy.optimize
    def fake_optimize(fun,x,callback,**kwargs):
        fun(x)
        callback(np.full_like(x,CONFIG.log_bounds[0]))
        pytest.fail("non-descent accepted")
    monkeypatch.setattr(scipy.optimize,"minimize",fake_optimize)
    with pytest.raises(RuntimeError,match="non-descent"):
        run()


def test_regularized_total_objective_gradient_in_block_space(monkeypatch):
    mock_linearization(monkeypatch)
    import scipy.optimize
    from types import SimpleNamespace
    def fake_optimize(fun,x,callback,**kwargs):
        v,g=fun(x)
        assert v>0
        p=np.array([.7,-.4,.1,-.8])
        vp,_=fun(x+1e-5*p)
        vm,_=fun(x-1e-5*p)
        assert (vp-vm)/(2e-5)==pytest.approx(np.dot(g,p),rel=1e-8)
        return SimpleNamespace(x=x,success=False,status=1,message="unit-test limit")
    monkeypatch.setattr(scipy.optimize,"minimize",fake_optimize)
    result=run()
    assert result["termination"]=="iteration_or_optimizer_limit"
    assert result["optimizer_converged"] is False


def test_benchmark_survey_sets_are_disjoint_and_within_budget():
    from benchmarks import r09c3a_inversion_qualification as bench
    key=bench.reciprocal_class
    groups=[
        {key(bench.LAYOUTS[i]) for i in bench.TRAIN},
        {key(bench.LAYOUTS[i]) for i in bench.HOLDOUT},
        {key(row) for row in bench.ADDITIONAL_LAYOUTS},
        {key(row) for row in bench.FRESH_LAYOUTS},
        {key(row) for row in bench.FINAL_VALIDATION_LAYOUTS},
    ]
    assert [len(g) for g in groups]==[50,17,24,19,19]
    assert sum(map(len,groups))==len(set.union(*groups))
    assert len(groups[0])+len(groups[2])<=inv.MAX_INVERSION_OBSERVATIONS
    assert bench.MESH.total_cells<=inv.MAX_INVERSION_CELLS
    assert bench.CONFIG.block_nx*bench.CONFIG.block_nz<=inv.MAX_PARAMETERS
    assert bench.TRUTH_MESH.cell_size_m<bench.MESH.cell_size_m
    assert bench.LIMITS["max_final_holdout_weighted_rms"]==2.5
    assert bench.FRESH_LIMITS["max_final_fresh_holdout_weighted_rms"]==2.5
    assert bench.FINAL_LIMITS["max_final_validation_weighted_rms"]==2.5
