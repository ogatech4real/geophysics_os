"""R09C.3B2: numerical nullspace witness and conditional noise diagnostics."""
from __future__ import annotations

from dataclasses import asdict
import json
import sys
import time

import numpy as np

from benchmarks import r09c3b1_robustness as b
from benchmarks.r09c3a_inversion_qualification import sha, weighted_rms
from geophos_engine.ert_simpeg_inversion import BlockMap, invert_ert
from geophos_engine.ert_simpeg_sensitivity import linearize_ert
from geophos_engine.ert_linearized_diagnostics import (
    conditional_noise_study, linearized_estimator, local_spectrum,
    project_null_direction, regularization_hessian,
)

# Declared before evaluating outcomes. The perturbation has fixed RMS in
# natural-log rho, and both signs must meet the nonlinear prediction gates.
NULL_AMPLITUDE = .12
NOISE_DRAWS = 4096
NOISE_SEED = 9303201
LIMITS = {"max_adjoint_product_relative_error":1e-8,
          "max_linearized_null_relative_error":1e-8,
          "min_pair_log_model_rms":.23,
          "max_nonlinear_pair_train_prediction_rms":1.,
          "max_nonlinear_pair_holdout_prediction_rms":1.,
          "max_alternative_train_weighted_rms":1.8,
          "max_alternative_holdout_weighted_rms":2.5,
          "max_estimator_normal_equation_relative_error":1e-9,
          "min_variance_ratio":.90,"max_variance_ratio":1.10,
          "max_absolute_standardized_mean":.08,
          "min_mean_centered_95_coverage":.935,
          "max_mean_centered_95_coverage":.965,
          "max_truth_coverage_theory_error":.04}


def relative_error(a, reference):
    return float(np.linalg.norm(a-reference)/max(np.linalg.norm(reference),1e-15))


def rms(x):
    return float(np.sqrt(np.mean(np.asarray(x)**2)))


def evaluate_limits(metrics):
    checks={}
    for key,limit in LIMITS.items():
        op,metric=key.split("_",1)
        if key in metrics:
            metric=key
        checks[key]=metrics[metric]<=limit if op=="max" else metrics[metric]>=limit
    return checks


def jsonable(x):
    if isinstance(x,np.ndarray):
        return x.tolist()
    if isinstance(x,np.generic):
        return x.item()
    if isinstance(x,dict):
        return {k:jsonable(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)):
        return [jsonable(v) for v in x]
    return x


def run():
    start=time.monotonic()
    b.validate_design()
    # Reconstruct the actual accepted nominal B1 case (no cached report or
    # assumed model). Holdout is never supplied to inversion or null design.
    name,kind,fraction,seed,initial,reference,_=b.CASE_PLAN[0]
    tr,obs,std=b.data_pair(kind,fraction,seed,b.truth_data(kind,b.TRAIN),b.TRAIN,"train")
    ho,hobs,hstd=b.data_pair(kind,fraction,seed,b.truth_data(kind,b.HOLDOUT),b.HOLDOUT,"heldout")
    print("Refitting accepted nominal conductive case",file=sys.stderr,flush=True)
    fit=invert_ert(tr,sha(tr),b.MESH,b.CONFIG,
                   np.full(b.CONFIG.shape,np.log(initial)),np.full(b.CONFIG.shape,np.log(reference)))
    m=np.asarray(fit["final_log_resistivity"])
    mapping=BlockMap(b.MESH,b.CONFIG)
    lin=linearize_ert(tr,sha(tr),b.MESH,mapping.expand(m))
    print("Constructing bounded block-space Jacobian via weighted adjoint",file=sys.stderr,flush=True)
    identity=np.eye(len(b.TRAIN))
    a=np.stack([mapping.adjoint(lin.weighted_jtvec(row)).ravel() for row in identity])
    spectrum=local_spectrum(a)
    # Independent Jv through backend checks the assembled transpose operator.
    v=np.random.default_rng(9303202).standard_normal(m.shape)
    jv=lin.weighted_jvec(mapping.expand(v))
    relative=relative_error(a@v.ravel(),jv)
    # Predeclared smooth deep central target, projected using training A only.
    x=b.MESH.x_min_m+(np.arange(b.CONFIG.block_nx)+.5)
    z=np.arange(b.CONFIG.block_nz)+.5
    xx,zz=np.meshgrid(x,z)
    target=np.exp(-.5*((xx-8.)/2.5)**2-.5*((zz-5.)/1.)**2)
    direction=project_null_direction(a,target.ravel()).reshape(m.shape)
    actual_jv=lin.weighted_jvec(mapping.expand(direction))
    null_relative=float(np.linalg.norm(actual_jv)/max(np.linalg.norm(a,ord=2)*np.linalg.norm(direction),1e-15))
    lo,hi=b.CONFIG.log_bounds
    models=[m-NULL_AMPLITUDE*direction,m+NULL_AMPLITUDE*direction]
    # Reject, never clip; clipping would break the null direction.
    feasible=all(np.all(v>=lo) and np.all(v<=hi) for v in models)
    if not feasible:
        raise ValueError("Predeclared null perturbation exceeds physical log bounds")
    baseline_train=np.asarray(fit["final_data"]["forward"]["predicted_transfer_resistance_ohm"])
    baseline_held=b.prediction(ho,b.MESH,mapping.expand(np.exp(m)))
    baseline_held_rms=weighted_rms(baseline_held,hobs,hstd)
    pairs=[]
    for sign,model in zip((-1,1),models):
        pred=b.prediction(tr,b.MESH,mapping.expand(np.exp(model)))
        held=b.prediction(ho,b.MESH,mapping.expand(np.exp(model)))
        pairs.append({"sign":sign,"log_model":model,"train_predictions":pred,
                      "holdout_predictions":held,"train_weighted_rms":weighted_rms(pred,obs,std),
                      "holdout_weighted_rms":weighted_rms(held,hobs,hstd),
                      "train_prediction_rms_from_baseline":rms((pred-baseline_train)/std),
                      "heldout_prediction_rms_from_baseline":rms((held-baseline_held)/hstd)})
    # Actual full nonlinear difference, not a Jv prediction or data refit.
    train_pair=rms((pairs[1]["train_predictions"]-pairs[0]["train_predictions"])/std)
    hold_pair=rms((pairs[1]["holdout_predictions"]-pairs[0]["holdout_predictions"])/hstd)
    r=regularization_hessian(b.CONFIG.block_nz,b.CONFIG.block_nx,b.CONFIG.alpha_smallness,b.CONFIG.alpha_x,b.CONFIG.alpha_z)
    g, resolution, covariance=linearized_estimator(a,r)
    # Linear diagnostic only: known increment relative to the expansion
    # point, with the same injected perturbation's null component. No
    # assumption that a Gaussian prior or posterior is calibrated.
    truth_increment=(.30*target-.20*np.exp(-.5*((xx-8.)/2.)**2-.5*((zz-1.5)/.8)**2)).ravel()
    print("Checking conditional Gaussian sampling using fixed linearized estimator",file=sys.stderr,flush=True)
    noise=conditional_noise_study(a,r,truth_increment,seed=NOISE_SEED,draws=NOISE_DRAWS)
    normal_equation_error=relative_error((a.T@a+r)@g,a.T)
    metrics={"adjoint_product_relative_error":relative,
             "linearized_null_relative_error":null_relative,
             "pair_log_model_rms":rms(models[1]-models[0]),
             "nonlinear_pair_train_prediction_rms":train_pair,
             "nonlinear_pair_holdout_prediction_rms":hold_pair,
             "alternative_train_weighted_rms":max(p["train_weighted_rms"] for p in pairs),
             "alternative_holdout_weighted_rms":max(p["holdout_weighted_rms"] for p in pairs),
             "estimator_normal_equation_relative_error":normal_equation_error,
             **{k:noise[k] for k in ("min_variance_ratio","max_variance_ratio","max_absolute_standardized_mean","mean_centered_95_coverage","max_truth_coverage_theory_error")}}
    checks=evaluate_limits(metrics)
    checks.update({"accepted_nominal_fit":bool(fit["optimizer_converged"]) and fit["final_weighted_rms"]<=b.LIMITS["max_train_rms"] and baseline_held_rms<=b.LIMITS["max_holdout_rms"],
                   "structural_nullity":spectrum["nullity"]>=a.shape[1]-a.shape[0]>0,
                   "bounds_preserved":feasible,
                   "effective_dof_bounded":0<=noise["effective_data_degrees_of_freedom"]<=spectrum["rank"]+1e-8,
                   "field_scope_preserved":fit["field_inversion_qualified"] is False})
    return jsonable({"audit_revision":"R09C.3B2","field_inversion_qualified":False,
            "calibrated_field_uncertainty_qualified":False,"nonlinear_uncertainty_qualified":False,
            "nonuniqueness_and_conditional_sampling_gate_passed":all(checks.values()),
            "training_observations":a.shape[0],"heldout_observations":len(b.HOLDOUT),"parameters":a.shape[1],
            "train_package_json":tr.decode(),"holdout_package_json":ho.decode(),"train_sha256":sha(tr),"holdout_sha256":sha(ho),
            "mesh":asdict(b.MESH),"config":asdict(b.CONFIG),"fit":fit,"spectrum":spectrum,
            "whitened_jacobian":a,"penalty_hessian":r,"linearized_sampling_covariance":covariance,
            "model_resolution_operator":resolution,"target":target,"unit_rms_null_direction":direction,
            "nominal_holdout_weighted_rms":baseline_held_rms,"nominal_holdout_predictions":baseline_held,
            "nonlinear_alternatives":pairs,"conditional_noise_study":noise,"metrics":metrics,"limits":LIMITS,
            "checks":checks,"elapsed_seconds":time.monotonic()-start})


def main():
    r=run()
    print(json.dumps(r,allow_nan=False,indent=2))
    return 0 if r["nonuniqueness_and_conditional_sampling_gate_passed"] else 1


if __name__=="__main__":
    raise SystemExit(main())
