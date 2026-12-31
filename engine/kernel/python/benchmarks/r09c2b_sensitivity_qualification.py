"""Independent finite-difference, adjoint and whitening qualification.

Fixed synthetic fixture; no inversion or field-data claim. Run only with the
pinned optional backend. Retains vectors, errors and thresholds as CI evidence.
"""
from __future__ import annotations

import hashlib
import json
import time

import numpy as np

from benchmarks.r09c2a_forward_qualification import (
    WENNER, LAYOUTS, analytic_transfer, make_package, mesh_spec, models,
)
from geophos_engine.ert_simpeg_forward import prepare_ert_forward
from geophos_engine.ert_simpeg_sensitivity import linearize_ert

STEPS = (1e-2, 1e-3, 1e-4)
# All polarity/reciprocity/repeat variants plus different separations.
INDICES = [0, 23, 44, 62, 77, *range(len(WENNER), len(LAYOUTS)), 7, 35]
LAYOUT = [LAYOUTS[i] for i in INDICES]
BASE = 5  # first appended reversal family in selected rows
LIMITS = {
    "max_fine_directional_derivative_relative_error": 1e-4,
    "max_fine_whitened_derivative_relative_error": 1e-4,
    "max_finite_difference_error_reduction_ratio": 0.2,
    "max_raw_adjoint_relative_error": 1e-8,
    "max_weighted_adjoint_relative_error": 1e-8,
    "max_uniform_scaling_derivative_relative_error": 1e-8,
    "max_objective_gradient_relative_error": 1e-4,
    "max_polarity_reciprocity_relative_error": 1e-8,
    "max_equivalent_representation_relative_error": 1e-9,
    "max_repeated_linearization_relative_error": 1e-12,
    "min_edge_direction_norm_ohm": 1e-5,
}


def fixture():
    data = json.loads(make_package())
    doc = data["observation_document"]
    doc["observations"] = [doc["observations"][i] for i in INDICES]
    # Nonuniform absolute uncertainties and deliberately nonzero residuals.
    # Each row has the same sign as its analytic resistance.
    for i, row in enumerate(doc["observations"]):
        row["value"] *= 1.12 + 0.01*(i % 4)
        row["standard_deviation"] *= 1.0 + 0.35*(i % 5)
    blob = json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
    observations = np.array([row["value"] for row in doc["observations"]])
    sigma = np.array([row["standard_deviation"] for row in doc["observations"]])
    # Independently convert signed resistance and absolute uncertainty to
    # apparent resistivity, including negative geometric factors.
    doc.update(measurement_kind="apparent_resistivity", measurement_unit="ohm_m")
    for layout, row in zip(LAYOUT, doc["observations"]):
        factor = 1.0/analytic_transfer(layout, 1.0)
        row["value"] *= factor
        row["standard_deviation"] *= abs(factor)
    equivalent = json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
    return blob, equivalent, observations, sigma


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def rel(actual, expected):
    a, b = np.asarray(actual), np.asarray(expected)
    if a.shape != b.shape or not np.all(np.isfinite(a)) or not np.all(np.isfinite(b)):
        raise ValueError("Invalid comparison")
    norm = float(np.linalg.norm(b.ravel()))
    if norm <= 1e-14:
        raise ValueError("Degenerate reference vector")
    return float(np.linalg.norm((a-b).ravel())/norm)


def scalar_rel(a, b):
    if not np.isfinite(a) or not np.isfinite(b) or max(abs(a), abs(b)) <= 1e-14:
        raise ValueError("Degenerate scalar comparison")
    return float(abs(a-b)/max(abs(a), abs(b)))


def directions(spec):
    rng = np.random.default_rng(90202)
    x, z = np.meshgrid(np.linspace(0, 1, spec.nx), np.linspace(0, 1, spec.nz))
    edge = np.zeros((spec.nz, spec.nx))
    edge[:, 0] = 0.8
    edge[:, -1] = -0.4
    edge[-1, :] = 0.5 + 0.3*x[-1, :]
    return {"smooth": np.cos(2*np.pi*x)*np.exp(-2*z)+0.25,
            "random": rng.uniform(-1, 1, (spec.nz, spec.nx)),
            "edge": edge}


def run():
    started = time.monotonic()
    blob, equivalent, observed, std = fixture()
    spec = mesh_spec(0.5)
    forward = prepare_ert_forward(blob, sha(blob), spec)
    dirs = directions(spec)
    w = np.linspace(0.4, 1.7, len(observed))*np.where(np.arange(len(observed)) % 3, 1, -1)
    metrics_by_model = {}
    for name in ("halfspace", "two_layer", "left_body"):
        m = np.log(models(spec)[name])
        linear = linearize_ert(blob, sha(blob), spec, m)
        report = linear.report()
        pred = np.asarray(report["forward"]["predicted_transfer_resistance_ohm"])
        if report["field_inversion_qualified"] is not False:
            raise ValueError("Inversion qualification must remain disabled")
        if report["forward"]["observation_ids"] != [9000-3*i for i in INDICES]:
            raise ValueError("Observation IDs shifted")
        np.testing.assert_allclose(report["weighted_residual"], (pred-observed)/std,
                                   rtol=1e-12, atol=1e-12)
        np.testing.assert_allclose(report["data_objective"], 0.5*np.sum(((pred-observed)/std)**2),
                                   rtol=1e-12, atol=1e-12)
        result = {"directions": {}}
        gradient = linear.gradient()
        jtw, wjtw = linear.jtvec(w), linear.weighted_jtvec(w)
        raw_errors, weighted_errors, reductions, adjoints, weighted_adjoints, grad_errors, polarity = [], [], [], [], [], [], []
        uniform = rel(linear.jvec(np.ones_like(m)), pred)
        for direction_name, direction in dirs.items():
            jv, wjv = linear.jvec(direction), linear.weighted_jvec(direction)
            raw_fd, white_fd, objective_fd, vector_errors, white_errors = [], [], [], [], []
            for h in STEPS:
                pp = np.array(forward.predict(np.exp(m+h*direction))["predicted_transfer_resistance_ohm"])
                pm = np.array(forward.predict(np.exp(m-h*direction))["predicted_transfer_resistance_ohm"])
                fd = (pp-pm)/(2*h)
                wf = fd/std
                phi_p = .5*np.sum(((pp-observed)/std)**2)
                phi_m = .5*np.sum(((pm-observed)/std)**2)
                df = (phi_p-phi_m)/(2*h)
                raw_fd.append(fd.tolist())
                white_fd.append(wf.tolist())
                objective_fd.append(float(df))
                vector_errors.append(rel(jv, fd))
                white_errors.append(rel(wjv, wf))
            raw_errors.append(vector_errors[-1])
            weighted_errors.append(white_errors[-1])
            reductions.append(vector_errors[1]/max(vector_errors[0], 1e-14))
            a = scalar_rel(np.dot(w, jv), np.sum(jtw*direction))
            wa = scalar_rel(np.dot(w, wjv), np.sum(wjtw*direction))
            g = scalar_rel(np.sum(gradient*direction), objective_fd[-1])
            adjoints.append(a)
            weighted_adjoints.append(wa)
            grad_errors.append(g)
            # All five polarity/reciprocity and repeated orientations.
            pol = rel(jv[BASE+np.array([1,2,3,4,8])],
                      jv[BASE]*np.array([-1,-1,1,1,1]))
            polarity.append(pol)
            result["directions"][direction_name] = {
                "jvec": jv.tolist(), "weighted_jvec": wjv.tolist(),
                "central_difference_vectors": raw_fd,
                "weighted_central_difference_vectors": white_fd,
                "raw_relative_errors": vector_errors, "weighted_relative_errors": white_errors,
                "objective_central_differences": objective_fd,
                "objective_gradient_product": float(np.sum(gradient*direction)),
                "raw_adjoint_error": a, "weighted_adjoint_error": wa,
                "gradient_error": g, "polarity_error": pol,
            }
        # Interleave distinct directions and repeat: no hidden solver state drift.
        repeated = rel(linear.jvec(dirs["smooth"]), result["directions"]["smooth"]["jvec"])
        linear2 = linearize_ert(equivalent, sha(equivalent), spec, m)
        equiv = max(rel(linear2.weighted_jvec(dirs["smooth"]), linear.weighted_jvec(dirs["smooth"])),
                    rel(linear2.gradient(), gradient),
                    rel(linear2.report()["weighted_residual"], report["weighted_residual"]))
        result["metrics"] = {
            "max_fine_directional_derivative_relative_error": max(raw_errors),
            "max_fine_whitened_derivative_relative_error": max(weighted_errors),
            "max_finite_difference_error_reduction_ratio": max(reductions),
            "max_raw_adjoint_relative_error": max(adjoints),
            "max_weighted_adjoint_relative_error": max(weighted_adjoints),
            "max_uniform_scaling_derivative_relative_error": uniform,
            "max_objective_gradient_relative_error": max(grad_errors),
            "max_polarity_reciprocity_relative_error": max(polarity),
            "max_equivalent_representation_relative_error": equiv,
            "max_repeated_linearization_relative_error": repeated,
            "min_edge_direction_norm_ohm": float(np.linalg.norm(result["directions"]["edge"]["jvec"])),
        }
        result["linearization"] = report
        result["gradient"] = gradient.tolist()
        metrics_by_model[name] = result
        del linear, linear2
    metrics = {k: (min if k.startswith("min_") else max)
               (v["metrics"][k] for v in metrics_by_model.values()) for k in LIMITS}
    checks = {k: bool(v >= LIMITS[k] if k.startswith("min_") else v <= LIMITS[k])
              for k, v in metrics.items()}
    return {"audit_revision": "R09C.2B", "fixture_kind": "synthetic_sensitivity_only",
            "mesh_cells": spec.total_cells, "core_shape": [spec.nz,spec.nx],
            "observations": len(observed), "observation_ids": [9000-3*i for i in INDICES],
            "abmn_coordinates_m": LAYOUT, "finite_difference_steps": STEPS,
            "package_sha256": sha(blob), "equivalent_package_sha256": sha(equivalent),
            "metrics": metrics, "limits": LIMITS, "checks": checks,
            "by_model": metrics_by_model, "synthetic_sensitivity_gate_passed": all(checks.values()),
            "field_inversion_qualified": False, "elapsed_seconds": time.monotonic()-started}


def main():
    report = run()
    print(json.dumps(report, indent=2, allow_nan=False))
    return 0 if report["synthetic_sensitivity_gate_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
