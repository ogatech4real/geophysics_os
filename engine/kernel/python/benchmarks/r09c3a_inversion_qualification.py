"""R09C.3A synthetic regularized inverse-problem benchmark.

Distinct finer truth discretization, frozen train/holdout split, seeded noise,
explicit prior and coarse parameter grid. No field or production claims.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time

import numpy as np

from benchmarks.r09c2a_forward_qualification import analytic_transfer
from geophos_engine.ert_simpeg_forward import ERTMeshSpec, prepare_ert_forward
from geophos_engine.ert_simpeg_inversion import ERTInversionSpec, BlockMap, _Objective, invert_ert

LIMITS = {
    "max_train_rms_ratio": 0.40,
    "max_holdout_rms_ratio": 0.50,
    "max_final_train_weighted_rms": 1.8,
    "max_final_holdout_weighted_rms": 2.5,
    "max_final_objective_ratio": 0.18,
    "max_log_model_rmse_ratio": 0.90,
    "min_target_flank_log_contrast": 0.15,
    "max_lateral_centroid_error_m": 5.0,
    "max_accepted_objective_increase": 1e-8,
    "max_bound_violation_log": 1e-12,
    "min_accepted_iterations": 2,
    "min_optimizer_converged": 1,
}
# Fixed spacing and layouts, alternating signed polarities. The split is
# independent of observed values and uses unique reciprocity classes.
WENNER = [(x,x+3*a,x+a,x+2*a) for a in (2,4,6,8)
          for x in range(25-3*a)]
DIPOLE = [(x,x+2,x+2+gap,x+4+gap) for gap in (2,4,6)
          for x in range(0,25-4-gap,2)]
LAYOUTS = [(b,a,m,n) if i%5 == 1 else (a,b,n,m) if i%5 == 3 else (a,b,m,n)
           for i,(a,b,m,n) in enumerate(WENNER+DIPOLE)]
TRAIN = [i for i in range(len(LAYOUTS)) if i%4 != 2]
HOLDOUT = [i for i in range(len(LAYOUTS)) if i%4 == 2]
PAD = tuple(.5*1.5**i for i in range(1,10))
MESH = ERTMeshSpec(-4.0,.5,64,16,PAD)
TRUTH_MESH = ERTMeshSpec(-4.0,.25,128,32,PAD+(PAD[-1]*1.5,))
INITIAL_COARSE_CONFIG = ERTInversionSpec(
    block_nx=16,block_nz=4,rho_min_ohm_m=10,rho_max_ohm_m=300,
    alpha_smallness=0.6,alpha_x=3.0,alpha_z=3.0,
    max_iterations=100,max_evaluations=160,gradient_tolerance=.04,
    relative_objective_tolerance=2e-6,
)
REFINED_CONFIG = ERTInversionSpec(
    block_nx=32,block_nz=8,rho_min_ohm_m=10,rho_max_ohm_m=300,
    alpha_smallness=0.15,alpha_x=3.0,alpha_z=3.0,
    max_iterations=120,max_evaluations=190,gradient_tolerance=.08,
    relative_objective_tolerance=1e-5,
)
CONFIG = ERTInversionSpec(
    block_nx=32,block_nz=8,rho_min_ohm_m=10,rho_max_ohm_m=300,
    alpha_smallness=0.3,alpha_x=6.0,alpha_z=6.0,
    max_iterations=120,max_evaluations=190,gradient_tolerance=.08,
    relative_objective_tolerance=2e-5,
)
# Interleave distinct odd-x dipole-dipole acquisition positions; no
# previous holdout or fresh validation quadrupole is moved into training.
ADDITIONAL_LAYOUTS = [(x,x+2,x+2+gap,x+4+gap)
                      for gap in (2,4,6) for x in range(1,25-4-gap,2)]
ADDITIONAL_SEED = 90304
NOISE_SEED = 90301
FRESH_SEED = 90302
# Prospective independent configurations, offset by half a metre, covering
# both sides of the line, deeper spacings and signed dipole-dipole arrays.
FRESH_LAYOUTS = [
    (x,x+3*a,x+a,x+2*a) for a in (2,4,6) for x in (0.5,4.5,8.5,12.5)
    if x+3*a<=24.5
] + [(x+2,x,x+2+gap,x+4+gap) for gap in (2,4,6) for x in (1.5,7.5,13.5)
     if x+4+gap<=24.5]
FINAL_VALIDATION_SEED = 90303
FINAL_VALIDATION_LAYOUTS = [
    (x,x+width,x+width/2-1,x+width/2+1)
    for width in (10,14,18) for x in (0.5,3.5,6.5,9.5)
    if x+width<=24.5
] + [(x,x+3,x+3+gap,x+5+gap)
     for gap in (2,4,6) for x in (2.5,8.5,14.5) if x+5+gap<=24.5]
FINAL_LIMITS={"max_final_validation_rms_ratio":.5,
              "max_final_validation_weighted_rms":2.5,
              "max_analytic_homogeneous_relative_error":.05,
              "max_analytic_homogeneous_weighted_rms":1.5,
              "min_analytic_homogeneous_converged":1}
FRESH_LIMITS = {"max_fresh_holdout_rms_ratio":0.50,
                "max_final_fresh_holdout_weighted_rms":2.5,
                "max_regularized_gradient_relative_error":1e-4}
TARGET = {"x_min_m":8.5,"x_max_m":15.5,"depth_min_m":0.75,"depth_max_m":3.25,
          "background_ohm_m":80.0,"body_ohm_m":20.0}


def encode(indices, measurements, deviations, reference, layouts=LAYOUTS):
    positions=sorted({p for row in layouts for p in row})
    ids={x:11*i for i,x in enumerate(positions)}
    rows = [{"id": 7000-3*i, **dict(zip(("a","b","m","n"), (ids[x] for x in layouts[i]))),
             "value":float(measurements[i]),"standard_deviation":float(deviations[i])}
            for i in indices]
    return json.dumps({
        "schema_version":"ert-observation-package/v1",
        "acquisition":{"data_origin":"synthetic","source_reference":reference,
                       "coordinate_reference":"local x m, flat z=0",
                       "uncertainty":{"method":"synthetic_model","reference":"declared independent Gaussian standard deviations"}},
        "observation_document":{"schema_version":"ert-observations/v1","method":"ert",
            "geometry":{"dimension":"2.5d","axis_convention":"x_horizontal_z_elevation_positive_up",
                        "coordinate_unit":"m","electrodes":[{"id":ids[x],"x_m":x,"z_m":0} for x in reversed(positions)]},
            "measurement_kind":"transfer_resistance","measurement_unit":"ohm","observations":rows}
    },sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def reciprocal_class(row):
    a,b,m,n=row
    return tuple(sorted((tuple(sorted((a,b))),tuple(sorted((m,n))))))


def truth_model():
    spec=TRUTH_MESH
    x=spec.x_min_m+(np.arange(spec.nx)+.5)*spec.cell_size_m
    z=(np.arange(spec.nz)+.5)*spec.cell_size_m
    xx,zz=np.meshgrid(x,z)
    body=(xx>=TARGET["x_min_m"])&(xx<TARGET["x_max_m"])&(
        zz>=TARGET["depth_min_m"])&(zz<TARGET["depth_max_m"])
    return np.where(body,TARGET["body_ohm_m"],TARGET["background_ohm_m"])


def weighted_rms(pred, observed, std):
    return float(np.sqrt(np.mean(((pred-observed)/std)**2)))


def analytic_homogeneous_case():
    # Closed-form physics, not a discretized truth run. A single shared
    # parameter tests absolute recovery and signed row handling independently.
    layouts=[(0,12,4,8),(12,0,4,8),(4,20,8,16),(2,8,12,18),(2,18,8,12)]
    true_rho=65.
    observed=np.array([analytic_transfer(row,true_rho) for row in layouts])
    std=.02*np.abs(observed)+.005
    blob=encode(range(len(layouts)),observed,std,"Independent analytic homogeneous synthetic recovery",layouts)
    config=ERTInversionSpec(1,1,10,300,.3,0,0,30,50,1e-5,1e-10)
    result=invert_ert(blob,sha(blob),MESH,config,[[np.log(110.)]],[[np.log(100.)]])
    recovered=float(result["final_block_resistivity_ohm_m"][0][0])
    metrics={"max_analytic_homogeneous_relative_error":abs(recovered-true_rho)/true_rho,
             "max_analytic_homogeneous_weighted_rms":result["final_weighted_rms"],
             "min_analytic_homogeneous_converged":int(result["optimizer_converged"])}
    return {"true_resistivity_ohm_m":true_rho,"recovered_resistivity_ohm_m":recovered,
            "package_sha256":sha(blob),"package_json_utf8":blob.decode(),
            "inversion":result,"metrics":metrics}


def run(variant="interleaved"):
    initial_coarse=variant=="initial_coarse"
    extended=variant=="interleaved"
    config=INITIAL_COARSE_CONFIG if initial_coarse else CONFIG if extended else REFINED_CONFIG
    start=time.monotonic()
    # Independent split in reciprocity classes; no same-quadrupole data leakage.
    train_keys={reciprocal_class(LAYOUTS[i]) for i in TRAIN}
    held_keys={reciprocal_class(LAYOUTS[i]) for i in HOLDOUT}
    if train_keys & held_keys or len(train_keys)!=len(TRAIN) or len(held_keys)!=len(HOLDOUT):
        raise ValueError("Train/holdout reciprocity group overlap or duplicates")
    analytic=np.array([analytic_transfer(row,80.0) for row in LAYOUTS])
    geometry=encode(range(len(LAYOUTS)),analytic,.03*np.abs(analytic)+.005,"Geometry-only synthetic truth generation")
    truth=truth_model()
    truth_response=prepare_ert_forward(geometry,sha(geometry),TRUTH_MESH).predict(truth)
    noiseless=np.array(truth_response["predicted_transfer_resistance_ohm"])
    std=.03*np.abs(noiseless)+.005
    noise=np.random.default_rng(NOISE_SEED).normal(size=len(LAYOUTS))*std
    observed=noiseless+noise
    layouts=list(LAYOUTS)
    train_indices=list(TRAIN)
    additional_report=None
    # Original data, seed and heldout are preserved exactly. Additional
    # training configurations have separate truth solves and noise seed.
    held=encode(HOLDOUT,observed,std,"R09C.3A fine-mesh synthetic HELDOUT only")
    if extended:
        additional_keys={reciprocal_class(row) for row in ADDITIONAL_LAYOUTS}
        if additional_keys & (train_keys|held_keys) or len(additional_keys)!=len(ADDITIONAL_LAYOUTS):
            raise ValueError("Additional survey overlaps original train/holdout")
        additional_analytic=np.array([analytic_transfer(row,80.) for row in ADDITIONAL_LAYOUTS])
        additional_geometry=encode(range(len(ADDITIONAL_LAYOUTS)),additional_analytic,
                                   .03*np.abs(additional_analytic)+.005,
                                   "Additional training geometry-only truth generation",ADDITIONAL_LAYOUTS)
        additional_truth=prepare_ert_forward(additional_geometry,sha(additional_geometry),TRUTH_MESH).predict(truth)
        additional_noiseless=np.asarray(additional_truth["predicted_transfer_resistance_ohm"])
        additional_std=.03*np.abs(additional_noiseless)+.005
        additional_noise=np.random.default_rng(ADDITIONAL_SEED).normal(size=len(ADDITIONAL_LAYOUTS))*additional_std
        train_indices.extend(range(len(layouts),len(layouts)+len(ADDITIONAL_LAYOUTS)))
        layouts.extend(ADDITIONAL_LAYOUTS)
        train_keys.update(additional_keys)
        noiseless=np.r_[noiseless,additional_noiseless]
        std=np.r_[std,additional_std]
        noise=np.r_[noise,additional_noise]
        observed=noiseless+noise
        additional_report={"observations":len(ADDITIONAL_LAYOUTS),"noise_seed":ADDITIONAL_SEED,
                           "geometry_sha256":sha(additional_geometry),"truth_model_sha256":additional_truth["model_sha256"]}
    train=encode(train_indices,observed,std,"R09C.3A fine-mesh synthetic TRAIN only",layouts)
    # Neither initial/reference nor regularization sees truth or held-out data.
    initial=np.full(config.shape,np.log(110.0))
    reference=np.full(config.shape,np.log(100.0))
    result=invert_ert(train,sha(train),MESH,config,initial,reference)
    # Benchmark-only holdout scoring (not an optimization input).
    held_problem=prepare_ert_forward(held,sha(held),MESH)
    initial_core=np.full((MESH.nz,MESH.nx),110.0)
    final_core=np.array(result["final_core_resistivity_ohm_m"])
    hold_initial=held_problem.predict(initial_core)
    hold_final=held_problem.predict(final_core)
    held_observed,held_std=observed[HOLDOUT],std[HOLDOUT]
    initial_held_rms=weighted_rms(np.array(hold_initial["predicted_transfer_resistance_ohm"]),held_observed,held_std)
    final_held_rms=weighted_rms(np.array(hold_final["predicted_transfer_resistance_ohm"]),held_observed,held_std)
    if result["field_inversion_qualified"] is not False or result["final_data"]["forward"]["observation_ids"] != [7000-3*i for i in train_indices]:
        raise ValueError("Invalid fit qualification or observation identity")
    if hold_final["observation_ids"] != [7000-3*i for i in HOLDOUT]:
        raise ValueError("Held-out row identity changed")
    train_final_pred=np.asarray(result["final_data"]["forward"]["predicted_transfer_resistance_ohm"])
    np.testing.assert_allclose(result["final_weighted_rms"],weighted_rms(train_final_pred,observed[train_indices],std[train_indices]),rtol=1e-12)
    # Compare on parameter-grid block means of log truth, not by resampling
    # the inversion onto the truth grid and demanding pointwise agreement.
    rz=TRUTH_MESH.nz//config.block_nz
    rx=TRUTH_MESH.nx//config.block_nx
    true_block=np.log(truth).reshape(config.block_nz,rz,config.block_nx,rx).mean(axis=(1,3))
    final=np.asarray(result["final_log_resistivity"])
    initial_rmse=float(np.sqrt(np.mean((initial-true_block)**2)))
    final_rmse=float(np.sqrt(np.mean((final-true_block)**2)))
    x=MESH.x_min_m+(np.arange(config.block_nx)+.5)*MESH.nx*MESH.cell_size_m/config.block_nx
    depths=(np.arange(config.block_nz)+.5)*MESH.nz*MESH.cell_size_m/config.block_nz
    xx,zz=np.meshgrid(x,depths)
    target=(xx>=TARGET["x_min_m"])&(xx<TARGET["x_max_m"])&(zz<=3.0)
    flanks=((xx<5)|(xx>19))&(zz<=3.0)&(xx>=0)&(xx<=24)
    target_mean=float(np.mean(final[target]))
    flank_mean=float(np.mean(final[flanks]))
    # A broad shallow contrast centroid, not an exact boundary/depth claim.
    shallow=(zz<=3.0)&(xx>=0)&(xx<=24)
    deficit=np.maximum(flank_mean-final,0)*shallow
    mass=float(np.sum(deficit))
    centroid=float(np.sum(deficit*xx)/mass) if mass>0 else 1e6
    objective=np.array([h["total_objective"] for h in result["history"]])
    increase=max(0.,float(np.max(np.diff(objective)))) if len(objective)>1 else 0.
    lo,hi=config.log_bounds
    metrics={
        "max_train_rms_ratio":result["final_weighted_rms"]/result["initial_weighted_rms"],
        "max_holdout_rms_ratio":final_held_rms/initial_held_rms,
        "max_final_train_weighted_rms":result["final_weighted_rms"],
        "max_final_holdout_weighted_rms":final_held_rms,
        "max_final_objective_ratio":result["final_total_objective"]/result["initial_total_objective"],
        "max_log_model_rmse_ratio":final_rmse/initial_rmse,
        "min_target_flank_log_contrast":flank_mean-target_mean,
        "max_lateral_centroid_error_m":abs(centroid-.5*(TARGET["x_min_m"]+TARGET["x_max_m"])),
        "max_accepted_objective_increase":increase,
        "max_bound_violation_log":max(0.,float(lo-final.min()),float(final.max()-hi)),
        "min_accepted_iterations":result["accepted_iterations"],
        "min_optimizer_converged":int(result["optimizer_converged"]),
    }
    if result["objective_evaluations"]>config.max_evaluations or result["accepted_iterations"]>config.max_iterations:
        raise ValueError("Optimization budget exceeded")
    fresh_report=None
    limits=dict(LIMITS)
    if not initial_coarse:
        fresh_keys={reciprocal_class(row) for row in FRESH_LAYOUTS}
        if fresh_keys & (train_keys|held_keys) or len(fresh_keys)!=len(FRESH_LAYOUTS):
            raise ValueError("Fresh validation configurations overlap development data")
        # Generated/scored only after fitting. No fresh values reach the optimizer.
        fresh_analytic=np.array([analytic_transfer(row,80.0) for row in FRESH_LAYOUTS])
        fresh_idx=range(len(FRESH_LAYOUTS))
        fresh_geometry=encode(fresh_idx,fresh_analytic,.03*np.abs(fresh_analytic)+.005,
                              "Fresh geometry-only truth generation",FRESH_LAYOUTS)
        fresh_truth=prepare_ert_forward(fresh_geometry,sha(fresh_geometry),TRUTH_MESH).predict(truth)
        fresh_noiseless=np.array(fresh_truth["predicted_transfer_resistance_ohm"])
        fresh_std=.03*np.abs(fresh_noiseless)+.005
        fresh_obs=fresh_noiseless+np.random.default_rng(FRESH_SEED).normal(size=len(FRESH_LAYOUTS))*fresh_std
        fresh=encode(fresh_idx,fresh_obs,fresh_std,"R09C.3A fresh validation only",FRESH_LAYOUTS)
        fresh_problem=prepare_ert_forward(fresh,sha(fresh),MESH)
        fresh_initial=fresh_problem.predict(initial_core)
        fresh_final=fresh_problem.predict(final_core)
        fresh_rms0=weighted_rms(np.asarray(fresh_initial["predicted_transfer_resistance_ohm"]),fresh_obs,fresh_std)
        fresh_rms1=weighted_rms(np.asarray(fresh_final["predicted_transfer_resistance_ohm"]),fresh_obs,fresh_std)
        # Independent central difference of the *complete* regularized
        # objective in block coordinates at the prior, separate from the fit.
        mapper=BlockMap(MESH,config)
        objective_checker=_Objective(train,sha(train),MESH,config,mapper,reference)
        _,gradient=objective_checker.value_gradient(initial.ravel())
        zz,xx=np.meshgrid(np.linspace(0,1,config.block_nz),
                          np.linspace(0,1,config.block_nx),indexing="ij")
        direction=.3+np.cos(2*np.pi*xx)*np.exp(-zz)
        train_problem=prepare_ert_forward(train,sha(train),MESH)
        def independently_evaluate(m):
            data=np.asarray(train_problem.predict(np.exp(mapper.expand(m)))["predicted_transfer_resistance_ohm"])
            residual=(data-observed[train_indices])/std[train_indices]
            return .5*float(np.sum(residual**2)+config.alpha_smallness*np.sum((m-reference)**2)
                            +config.alpha_x*np.sum(np.diff(m,axis=1)**2)
                            +config.alpha_z*np.sum(np.diff(m,axis=0)**2))
        h=1e-4
        fd=(independently_evaluate(initial+h*direction)-independently_evaluate(initial-h*direction))/(2*h)
        slope=float(np.dot(gradient,direction.ravel()))
        if max(abs(fd),abs(slope))<=1e-12:
            raise ValueError("Degenerate regularized gradient direction")
        gradient_error=abs(fd-slope)/max(abs(fd),abs(slope))
        metrics.update(max_fresh_holdout_rms_ratio=fresh_rms1/fresh_rms0,
                       max_final_fresh_holdout_weighted_rms=fresh_rms1,
                       max_regularized_gradient_relative_error=gradient_error)
        limits.update(FRESH_LIMITS)
        fresh_report={"observations":len(FRESH_LAYOUTS),"abmn_coordinates_m":FRESH_LAYOUTS,
                      "noise_seed":FRESH_SEED,"package_sha256":sha(fresh),
                      "package_json_utf8":fresh.decode(),"initial":fresh_initial,"final":fresh_final,
                      "initial_weighted_rms":fresh_rms0,"final_weighted_rms":fresh_rms1,
                      "noiseless_signed_ohm":fresh_noiseless.tolist(),
                      "regularized_gradient_check":{"model":"initial","step":h,"central_difference":fd,"adjoint_product":slope}}
    final_validation=None
    analytic_case=None
    if extended:
        keys={reciprocal_class(row) for row in FINAL_VALIDATION_LAYOUTS}
        if keys & (train_keys|held_keys|fresh_keys) or len(keys)!=len(FINAL_VALIDATION_LAYOUTS):
            raise ValueError("Final prospective validation overlaps development configurations")
        v_idx=range(len(FINAL_VALIDATION_LAYOUTS))
        v_analytic=np.array([analytic_transfer(row,80.) for row in FINAL_VALIDATION_LAYOUTS])
        v_geometry=encode(v_idx,v_analytic,.03*np.abs(v_analytic)+.005,
                          "Final prospective geometry-only truth generation",FINAL_VALIDATION_LAYOUTS)
        v_truth=prepare_ert_forward(v_geometry,sha(v_geometry),TRUTH_MESH).predict(truth)
        v_noiseless=np.asarray(v_truth["predicted_transfer_resistance_ohm"])
        v_std=.03*np.abs(v_noiseless)+.005
        v_obs=v_noiseless+np.random.default_rng(FINAL_VALIDATION_SEED).normal(size=len(FINAL_VALIDATION_LAYOUTS))*v_std
        v_blob=encode(v_idx,v_obs,v_std,"R09C.3A final prospective validation only",FINAL_VALIDATION_LAYOUTS)
        v_problem=prepare_ert_forward(v_blob,sha(v_blob),MESH)
        v_initial=v_problem.predict(initial_core)
        v_final=v_problem.predict(final_core)
        v_rms0=weighted_rms(np.asarray(v_initial["predicted_transfer_resistance_ohm"]),v_obs,v_std)
        v_rms1=weighted_rms(np.asarray(v_final["predicted_transfer_resistance_ohm"]),v_obs,v_std)
        metrics.update(max_final_validation_rms_ratio=v_rms1/v_rms0,
                       max_final_validation_weighted_rms=v_rms1)
        limits.update(FINAL_LIMITS)
        analytic_case=analytic_homogeneous_case()
        metrics.update(analytic_case["metrics"])
        final_validation={"observations":len(FINAL_VALIDATION_LAYOUTS),"noise_seed":FINAL_VALIDATION_SEED,
                          "abmn_coordinates_m":FINAL_VALIDATION_LAYOUTS,"package_sha256":sha(v_blob),
                          "package_json_utf8":v_blob.decode(),"initial":v_initial,"final":v_final,
                          "initial_weighted_rms":v_rms0,"final_weighted_rms":v_rms1,
                          "noiseless_signed_ohm":v_noiseless.tolist()}
    checks={k:bool(v>=limits[k] if k.startswith("min_") else v<=limits[k]) for k,v in metrics.items()}
    return {"audit_revision":"R09C.3A","fixture_kind":"synthetic_inverse_only",
            "development_variant":variant,
            "fresh_validation":fresh_report,"additional_training":additional_report,
            "final_prospective_validation":final_validation,"analytic_homogeneous_recovery":analytic_case,
            "truth_mesh":truth_response["mesh_spec"],"truth_mesh_sha256":truth_response["mesh_sha256"],
            "truth_model_sha256":truth_response["model_sha256"],"truth_geometry_sha256":sha(geometry),
            "target":TARGET,"truth_resistivity_ohm_m":truth.tolist(),"true_block_log_resistivity":true_block.tolist(),
            "train_package_sha256":sha(train),"heldout_package_sha256":sha(held),
            "train_package_json_utf8":train.decode(),"heldout_package_json_utf8":held.decode(),
            "training_observations":len(train_indices),"heldout_observations":len(HOLDOUT),
            "training_row_indices":train_indices,"heldout_row_indices":HOLDOUT,
            "abmn_coordinates_m":layouts,"noise_seed":NOISE_SEED,"noiseless_signed_ohm":noiseless.tolist(),
            "observed_signed_ohm":observed.tolist(),"standard_deviation_ohm":std.tolist(),
            "noise_ohm":noise.tolist(),"heldout_initial":hold_initial,"heldout_final":hold_final,
            "initial_heldout_weighted_rms":initial_held_rms,"final_heldout_weighted_rms":final_held_rms,
            "initial_log_model_rmse":initial_rmse,"final_log_model_rmse":final_rmse,
            "target_geometric_mean_ohm_m":float(np.exp(target_mean)),
            "flank_geometric_mean_ohm_m":float(np.exp(flank_mean)),"shallow_contrast_centroid_m":centroid,
            "inversion":result,"metrics":metrics,"limits":limits,"checks":checks,
            "synthetic_inversion_gate_passed":all(checks.values()),"field_inversion_qualified":False,
            "elapsed_seconds":time.monotonic()-start}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--initial-coarse",action="store_true",
                        help="Reproduce initial developmental fixture (expected holdout failure)")
    parser.add_argument("--refined-grid",action="store_true",
                        help="Reproduce second developmental fixture (expected heldout failure)")
    args=parser.parse_args()
    if args.initial_coarse and args.refined_grid:
        parser.error("Select only one developmental variant")
    report=run("initial_coarse" if args.initial_coarse else "refined_grid" if args.refined_grid else "interleaved")
    print(json.dumps(report,indent=2,allow_nan=False))
    return 0 if report["synthetic_inversion_gate_passed"] else 1


if __name__=="__main__":
    raise SystemExit(main())
