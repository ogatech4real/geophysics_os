"""Prospective synthetic robustness study, not field or uncertainty qualification."""
from __future__ import annotations

import argparse
from dataclasses import asdict, replace
import json
import time

import numpy as np

from benchmarks.r09c2a_forward_qualification import analytic_transfer
from benchmarks.r09c3a_inversion_qualification import encode, reciprocal_class, sha, weighted_rms
from geophos_engine.ert_simpeg_forward import ERTMeshSpec, prepare_ert_forward
from geophos_engine.ert_simpeg_inversion import BlockMap, ERTInversionSpec, invert_ert

# Frozen before evaluating any outcomes. Train and heldout layouts are disjoint
# in signed/reciprocal classes, including the half-metre offset positions.
PAD = tuple(.5 * 1.5**i for i in range(1, 10))
MESH = ERTMeshSpec(-4., .5, 48, 12, PAD)
TRUTH_MESH = ERTMeshSpec(-4., .25, 96, 24, PAD + (PAD[-1]*1.5,))
CONFIG = ERTInversionSpec(24, 6, 10, 300, .3, 6, 6, 100, 150, .08, 5e-5)
TRAIN = [(x,x+3*a,x+a,x+2*a) for a in (2,3,4,5)
         for x in range(0,17-3*a,2)] + [
    (x,x+2,x+2+gap,x+4+gap) for gap in (2,3,4,5,6)
    for x in range(17-4-gap)]
# Balanced out-of-sample spacing and polarity, not reciprocal duplicates.
HOLDOUT = [(x,x+3*a,x+a,x+2*a) for a in (2,3,4)
           for x in (.5,4.5,8.5) if x+3*a<=16] + [
    (x+2,x,x+2+gap,x+4+gap) for gap in (2,4,6)
    for x in (1.5,5.5,9.5) if x+4+gap<=16]
TRAIN = [(b,a,m,n) if i%4==1 else (a,b,m,n)
         for i,(a,b,m,n) in enumerate(TRAIN)]
TRUTHS = ("conductive_body", "resistive_body", "conductive_layer")
# Each scenario alters one factor relative to its nominal counterpart.
CASE_PLAN = (
    ("conductive_nominal", "conductive_body", .03, 9303101, 110., 100., 1.),
    ("resistive_nominal", "resistive_body", .03, 9303102, 110., 100., 1.),
    ("layered_nominal", "conductive_layer", .03, 9303103, 110., 100., 1.),
    ("conductive_high_noise", "conductive_body", .08, 9303101, 110., 100., 1.),
    ("conductive_alt_initial", "conductive_body", .03, 9303101, 45., 100., 1.),
    ("conductive_alt_reference", "conductive_body", .03, 9303101, 110., 45., 1.),
    ("conductive_stronger_regularization", "conductive_body", .03, 9303101, 110., 100., 4.),
)
LIMITS = {
    "max_train_rms": 1.8, "max_holdout_rms": 2.5,
    "max_train_rms_ratio": .65, "max_holdout_rms_ratio": .65,
    "max_accepted_objective_increase": 1e-8, "max_bound_violation": 1e-12,
    "min_nominal_log_contrast": .10, "max_nominal_model_rmse_ratio": .95,
}
# Mesh-sensitivity screen is reported separately; a failure is evidence
# against a mesh-independent claim, never erased or reweighted.
MESH_SCREEN_RMS = 1.0


def validate_design():
    tr = {reciprocal_class(row) for row in TRAIN}
    ho = {reciprocal_class(row) for row in HOLDOUT}
    if tr & ho or len(tr)!=len(TRAIN) or len(ho)!=len(HOLDOUT):
        raise ValueError("Non-unique or overlapping quadrupole groups")
    if len(TRAIN) > 96 or len(HOLDOUT) < 8:
        raise ValueError("Invalid test observation budget")


def truth_grid(kind, mesh):
    if kind not in TRUTHS:
        raise ValueError("Unknown truth model")
    x = mesh.x_min_m + (np.arange(mesh.nx)+.5)*mesh.cell_size_m
    z = (np.arange(mesh.nz)+.5)*mesh.cell_size_m
    xx, zz = np.meshgrid(x,z)
    if kind == "conductive_layer":
        return np.where(zz < 2., 90., 40.)
    target = (xx >= 5.) & (xx < 11.) & (zz >= .75) & (zz < 3.)
    return np.where(target, 30. if kind=="conductive_body" else 180., 80.)


def target_contrast(kind, model):
    """Broad block-average sign check; not recovery of exact boundaries."""
    if kind == "conductive_layer":
        return float(np.mean(model[0,:])-np.mean(model[2:4,:]))
    x = MESH.x_min_m+(np.arange(CONFIG.block_nx)+.5)
    inside = (x>=5)&(x<11)
    flank = ((x>=1)&(x<4))|((x>=12)&(x<15))
    delta = float(np.mean(model[1:3,inside])-np.mean(model[1:3,flank]))
    return -delta if kind=="conductive_body" else delta


def data_pair(kind, fraction, seed, noiseless, layouts, split):
    std = fraction*np.abs(noiseless)+.005
    # Same standardized train noise across the single-factor noise stress test;
    # independent seed for heldout. Neither truth nor holdout enters optimizer.
    noise = np.random.default_rng(seed + (10000 if split=="heldout" else 0)).normal(size=len(layouts))
    observed = noiseless + std*noise
    blob = encode(range(len(layouts)), observed, std,
                  f"R09C.3B1 {kind} {split} seed={seed} noise={fraction}", layouts)
    return blob, observed, std


def prediction(blob, mesh, model):
    return np.asarray(prepare_ert_forward(blob,sha(blob),mesh).predict(model)
                      ["predicted_transfer_resistance_ohm"])


def truth_data(kind, layouts):
    analytic = np.array([analytic_transfer(row,80.) for row in layouts])
    geometry = encode(range(len(layouts)),analytic,.03*np.abs(analytic)+.005,
                      "R09C.3B1 geometry-only truth solve",layouts)
    return prediction(geometry,TRUTH_MESH,truth_grid(kind,TRUTH_MESH))


def compare_case(train, held, train_data, held_data, truth, case):
    name, kind, fraction, seed, initial_rho, ref_rho, strength = case
    config = replace(CONFIG,alpha_smallness=CONFIG.alpha_smallness*strength,
                     alpha_x=CONFIG.alpha_x*strength,alpha_z=CONFIG.alpha_z*strength)
    initial = np.full(config.shape,np.log(initial_rho))
    reference = np.full(config.shape,np.log(ref_rho))
    fit = invert_ert(train,sha(train),MESH,config,initial,reference)
    final = np.asarray(fit["final_log_resistivity"])
    core = np.asarray(fit["final_core_resistivity_ohm_m"])
    obs,sigma=held_data
    held_initial=prediction(held,MESH,np.full((MESH.nz,MESH.nx),initial_rho))
    held_final=prediction(held,MESH,core)
    tr_rms=weighted_rms(np.asarray(fit["final_data"]["forward"]["predicted_transfer_resistance_ohm"]),*train_data)
    ho_rms=weighted_rms(held_final,obs,sigma)
    i_ho=weighted_rms(held_initial,obs,sigma)
    true_block=np.log(truth).reshape(config.block_nz,TRUTH_MESH.nz//config.block_nz,
                                     config.block_nx,TRUTH_MESH.nx//config.block_nx).mean(axis=(1,3))
    initial_error=float(np.sqrt(np.mean((initial-true_block)**2)))
    final_error=float(np.sqrt(np.mean((final-true_block)**2)))
    objectives=np.array([entry["total_objective"] for entry in fit["history"]])
    lo,hi=config.log_bounds
    metrics={
        "train_rms":tr_rms,"holdout_rms":ho_rms,
        "train_rms_ratio":tr_rms/max(fit["initial_weighted_rms"],1e-15),
        "holdout_rms_ratio":ho_rms/max(i_ho,1e-15),
        "accepted_objective_increase":max(0.,float(np.max(np.diff(objectives)))) if len(objectives)>1 else 0.,
        "bound_violation":max(0.,float(np.max(lo-final)),float(np.max(final-hi))),
        "model_rmse_ratio":final_error/max(initial_error,1e-15),
        "log_model_rmse":final_error,"broad_log_contrast":target_contrast(kind,final),
    }
    checks={k:metrics[k]<=LIMITS["max_"+k] for k in (
        "train_rms","holdout_rms","train_rms_ratio","holdout_rms_ratio",
        "accepted_objective_increase","bound_violation")}
    checks["converged"]=bool(fit["optimizer_converged"])
    checks["scope_and_input_identity"]=(fit["field_inversion_qualified"] is False
                                      and fit["final_data"]["forward"]["observation_ids"]==[7000-3*i for i in range(len(TRAIN))])
    checks["recomputed_train_rms_agreement"]=bool(np.isclose(tr_rms,fit["final_weighted_rms"],rtol=1e-12,atol=1e-12))
    if name.endswith("_nominal"):
        checks["nominal_model_improvement"]=metrics["model_rmse_ratio"]<=LIMITS["max_nominal_model_rmse_ratio"]
        checks["nominal_contrast_sign"]=metrics["broad_log_contrast"]>=LIMITS["min_nominal_log_contrast"]
    # Common block model on a distinct finer mesh, no re-fitting or
    # comparing different geological parameters. This is sensitivity only.
    fine=BlockMap(TRUTH_MESH,config).expand(np.exp(final))
    fine_prediction=prediction(held,TRUTH_MESH,fine)
    mesh_delta=weighted_rms(fine_prediction,held_final,sigma)
    return {"case":name,"truth":kind,"noise_fraction":fraction,"train_noise_seed":seed,
            "holdout_noise_seed":seed+10000,"initial_ohm_m":initial_rho,"reference_ohm_m":ref_rho,
            "regularization_multiplier":strength,"train_sha256":sha(train),"holdout_sha256":sha(held),
            "train_package_json":train.decode(),"holdout_package_json":held.decode(),
            "initial_holdout_rms":i_ho,"metrics":metrics,"checks":checks,
            "mesh_screen":{"coarse_vs_fine_weighted_prediction_rms":mesh_delta,
                           "limit":MESH_SCREEN_RMS,"passed":mesh_delta<=MESH_SCREEN_RMS},
            "heldout_predictions":held_final.tolist(),"heldout_finer_mesh_predictions":fine_prediction.tolist(),
            "fit":fit}


def run():
    start=time.monotonic()
    validate_design()
    cases=[]
    cached={}
    for case in CASE_PLAN:
        name,kind,fraction,seed,*_=case
        if kind not in cached:
            cached[kind]=(truth_data(kind,TRAIN),truth_data(kind,HOLDOUT))
        tr,obs,std=data_pair(kind,fraction,seed,cached[kind][0],TRAIN,"train")
        ho,hobs,hstd=data_pair(kind,fraction,seed,cached[kind][1],HOLDOUT,"heldout")
        report=compare_case(tr,ho,(obs,std),(hobs,hstd),truth_grid(kind,TRUTH_MESH),case)
        cases.append(report)
    baseline=cases[0]
    comparisons=[]
    for case in cases[3:]:
        a=np.asarray(baseline["fit"]["final_log_resistivity"])
        b=np.asarray(case["fit"]["final_log_resistivity"])
        same_input=case["train_sha256"]==baseline["train_sha256"] and case["holdout_sha256"]==baseline["holdout_sha256"]
        comparisons.append({"case":case["case"],"same_observation_bytes":same_input,
                            "expected_same_observation_bytes":case["case"]!="conductive_high_noise",
                            "block_log_model_difference_rms":float(np.sqrt(np.mean((a-b)**2))),
                            "nominal_heldout_rms":baseline["metrics"]["holdout_rms"],
                            "variant_heldout_rms":case["metrics"]["holdout_rms"]})
    identity_checks=all(c["same_observation_bytes"]==c["expected_same_observation_bytes"] for c in comparisons)
    return {"audit_revision":"R09C.3B1","field_inversion_qualified":False,
            "calibrated_uncertainty_qualified":False,"training_observations":len(TRAIN),
            "heldout_observations":len(HOLDOUT),"parameter_count":CONFIG.block_nx*CONFIG.block_nz,
            "forward_mesh":asdict(MESH),"truth_mesh":asdict(TRUTH_MESH),"limits":LIMITS,
            "truth_core_resistivity_ohm_m":{k:truth_grid(k,TRUTH_MESH).tolist() for k in TRUTHS},
            "train_layouts":TRAIN,"heldout_layouts":HOLDOUT,"cases":cases,"comparisons":comparisons,
            "same_input_identity_gate":identity_checks,
            "all_mesh_screens_passed":all(c["mesh_screen"]["passed"] for c in cases),
            "synthetic_robustness_gate_passed":identity_checks and all(all(c["checks"].values()) for c in cases),
            "elapsed_seconds":time.monotonic()-start}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    report=run()
    print(json.dumps(report,allow_nan=False,indent=2))
    return 0 if report["synthetic_robustness_gate_passed"] else 1


if __name__=="__main__":
    raise SystemExit(main())
