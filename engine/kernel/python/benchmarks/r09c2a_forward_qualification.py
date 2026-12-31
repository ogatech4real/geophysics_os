"""Independent numerical qualification of the reusable R09C.2A forward adapter.

Run in the isolated pinned Python 3.12 environment. Fixed synthetic models,
analytic references and predeclared limits are independent of solver output.
No field inversion or workflow publication.
"""
from __future__ import annotations

import hashlib
import json
import math
import time

import numpy as np

from geophos_engine.ert_simpeg_forward import ERTMeshSpec, prepare_ert_forward

LIMITS = {
    "max_fine_halfspace_relative_error": 0.05,
    "max_fine_two_layer_relative_error": 0.05,
    "max_core_refinement_relative_difference": 0.07,
    "max_outer_boundary_relative_difference": 0.02,
    "max_polarity_reciprocity_relative_error": 1e-7,
    "max_resistivity_scaling_relative_error": 1e-8,
    "max_measurement_representation_relative_difference": 1e-10,
    "min_relocated_body_difference_ohm_m": 2.0,
}

# Coordinates (metres), not electrode identifiers or mesh indices.
WENNER = [(x, x+3*a, x+a, x+2*a) for a in (1, 2, 4, 8, 16)
          for x in range(0, 49-3*a, 2)]
BASE = (4, 16, 8, 12)
EXTRA = [
    BASE, (16, 4, 8, 12),  # reversed current
    (4, 16, 12, 8),        # reversed potential
    (16, 4, 12, 8),        # both reversed
    (8, 12, 4, 16),        # reciprocal
    (2, 6, 10, 14),        # dipole-dipole, negative signed R
    (4, 24, 12, 16),       # Schlumberger-like
    (2, 22, 8, 16),        # nonuniform spacing
    BASE,                  # repeated, noncontiguous source group
]
LAYOUTS = WENNER + EXTRA
PAD = tuple(0.5 * 1.5**i for i in range(1, 11))


def analytic_transfer(layout, rho1, rho2=None, thickness=None):
    """Independent surface point-current Green function in ohms per 1 A.

    Two horizontal layers: sum reflected image terms for moderate contrast.
    With rho2 omitted this reduces to the exact homogeneous half-space.
    """
    a, b, m, n = layout
    distances = (abs(a-m), abs(a-n), abs(b-m), abs(b-n))
    if rho2 is None:
        values = [1/r for r in distances]
    else:
        k = (rho2-rho1)/(rho2+rho1)
        if abs(k) > 0.9:
            raise ValueError("Reference supports moderate contrast only")
        values = [1/r + 2*math.fsum(k**i / math.hypot(r, 2*i*thickness)
                                    for i in range(1,257)) for r in distances]
    return rho1 / (2*math.pi) * math.fsum(v*s for v,s in zip(values,(1,-1,-1,1)))


def make_package(kind="transfer_resistance", multiplier=1.0):
    positions = sorted({v for layout in LAYOUTS for v in layout})
    # Nonconsecutive IDs (including zero), reversed electrode table, and
    # nonmonotone observation IDs expose accidental index/sort conventions.
    ids = {v: 7*i for i,v in enumerate(positions)}
    rows = []
    for i, layout in enumerate(LAYOUTS):
        r = analytic_transfer(layout, 50.0)
        value = r if kind == "transfer_resistance" else 50.0
        rows.append({"id": 9000-3*i, **dict(zip(("a","b","m","n"),
                                               (ids[x] for x in layout))),
                     "value": value * multiplier, "standard_deviation": abs(value)*0.01})
    return json.dumps({
        "schema_version": "ert-observation-package/v1",
        "acquisition": {"data_origin":"synthetic", "source_reference":"R09C.2A independent analytic fixture",
                        "coordinate_reference":"local x metres, z=0",
                        "uncertainty":{"method":"synthetic_model","reference":"illustrative 1 percent of analytic magnitude"}},
        "observation_document": {
            "schema_version":"ert-observations/v1","method":"ert",
            "geometry":{"dimension":"2.5d","axis_convention":"x_horizontal_z_elevation_positive_up",
                        "coordinate_unit":"m",
                        "electrodes":[{"id":ids[x],"x_m":x,"z_m":0} for x in reversed(positions)]},
            "measurement_kind":kind,"measurement_unit":"ohm" if kind=="transfer_resistance" else "ohm_m",
            "observations":rows,
        }
    }, sort_keys=True, separators=(",",":")).encode()


def mesh_spec(dx, pad=PAD):
    return ERTMeshSpec(-8.0, dx, round(64/dx), round(15/dx), pad)


def models(spec):
    x = spec.x_min_m + (np.arange(spec.nx)+0.5)*spec.cell_size_m
    depth = (np.arange(spec.nz)+0.5)*spec.cell_size_m
    xx, dd = np.meshgrid(x, depth)
    uniform = np.full((spec.nz,spec.nx),50.0)
    layer = np.where(dd < 5,20.0,100.0)
    left = np.where((xx>=3)&(xx<6)&(dd>=1)&(dd<3),150.0,50.0)
    right = np.where((xx>=15)&(xx<18)&(dd>=1)&(dd<3),150.0,50.0)
    return {"halfspace":uniform,"two_layer":layer,"left_body":left,"right_body":right}


def relative_difference(actual, reference):
    actual, reference = np.asarray(actual), np.asarray(reference)
    if actual.shape != reference.shape or not np.all(np.isfinite(actual)) or not np.all(np.isfinite(reference)) or np.any(reference==0):
        raise ValueError("Invalid numerical comparison")
    return float(np.max(np.abs(actual-reference)/np.abs(reference)))


def values(response):
    return np.asarray(response["predicted_transfer_resistance_ohm"])


def run():
    start = time.monotonic()
    package = make_package()
    digest = hashlib.sha256(package).hexdigest()
    references = {
        "halfspace": np.array([analytic_transfer(row,50.0) for row in LAYOUTS]),
        "two_layer": np.array([analytic_transfer(row,20.0,100.0,5.0) for row in LAYOUTS]),
    }
    expected_ids = [9000-3*i for i in range(len(LAYOUTS))]
    mesh_results, responses = {}, {}
    for name, dx in (("coarse",0.5),("fine",0.25)):
        spec = mesh_spec(dx)
        problem = prepare_ert_forward(package,digest,spec)
        grid = models(spec)
        response = {k:problem.predict(v) for k,v in grid.items()}
        for data in response.values():
            if data["observation_ids"] != expected_ids or data["field_inversion_qualified"] is not False:
                raise ValueError("Prediction identity or qualification status changed")
        mesh_results[name] = {
            "cell_size_m":dx,"cells":spec.total_cells,
            "source_count":response["halfspace"]["source_count"],
            "halfspace_max_relative_error":relative_difference(values(response["halfspace"]),references["halfspace"]),
            "two_layer_max_relative_error":relative_difference(values(response["two_layer"]),references["two_layer"]),
            "mesh_sha256":response["halfspace"]["mesh_sha256"],
            "model_sha256":{k:v["model_sha256"] for k,v in response.items()},
            "prediction_vectors":{k:v["predicted_transfer_resistance_ohm"] for k,v in response.items()},
        }
        responses[name] = response
        if name == "fine":
            # Same numerical object, distinct model; cannot use old fields.
            scaled = problem.predict(grid["halfspace"]*2)
            scaling = relative_difference(values(scaled),2*values(response["halfspace"]))
            # Predictions must also be invariant to data representation/value.
            changed = make_package("apparent_resistivity", multiplier=1.7)
            other_problem = prepare_ert_forward(changed,hashlib.sha256(changed).hexdigest(),spec)
            representation = relative_difference(values(other_problem.predict(grid["halfspace"])),
                                                 values(response["halfspace"]))

    fine, coarse = responses["fine"], responses["coarse"]
    refinement = {k:relative_difference(values(coarse[k]),values(v)) for k,v in fine.items()}
    # Vary only the outer boundary, not the core or physical resistivity.
    wide_spec = mesh_spec(0.25, PAD + (PAD[-1]*1.5, PAD[-1]*2.25))
    wide_problem = prepare_ert_forward(package,digest,wide_spec)
    wide_models = models(wide_spec)
    boundary = {k:relative_difference(values(wide_problem.predict(wide_models[k])),values(fine[k]))
                for k in ("halfspace","two_layer","left_body")}
    # Signed reversal/reciprocity across heterogeneous models too.
    polarity = {}
    for k,v in fine.items():
        r = values(v)[len(WENNER):]
        polarity[k] = relative_difference(r[[1,2,3,4,8]],r[0]*np.array([-1,-1,1,1,1]))
    lateral = float(np.max(np.abs(np.array(fine["left_body"]["predicted_apparent_resistivity_ohm_m"])
                                 -np.array(fine["right_body"]["predicted_apparent_resistivity_ohm_m"]))))
    metrics = {
        "max_fine_halfspace_relative_error":mesh_results["fine"]["halfspace_max_relative_error"],
        "max_fine_two_layer_relative_error":mesh_results["fine"]["two_layer_max_relative_error"],
        "max_core_refinement_relative_difference":max(refinement.values()),
        "max_outer_boundary_relative_difference":max(boundary.values()),
        "max_polarity_reciprocity_relative_error":max(polarity.values()),
        "max_resistivity_scaling_relative_error":scaling,
        "max_measurement_representation_relative_difference":representation,
        "min_relocated_body_difference_ohm_m":lateral,
    }
    checks = {k: bool(v>=LIMITS[k] if k.startswith("min_") else v<=LIMITS[k])
              for k,v in metrics.items()}
    return {
        "audit_revision":"R09C.2A","fixture_kind":"synthetic_forward_only",
        "backend":fine["halfspace"]["backend"],"versions":fine["halfspace"]["backend_versions"],
        "observation_package_sha256":digest,"observations":len(LAYOUTS),
        "observation_ids":expected_ids,"abmn_coordinates_m":LAYOUTS,
        "coarse":mesh_results["coarse"],"fine":mesh_results["fine"],
        "wide_cells":wide_spec.total_cells,
        "analytic_transfer_resistance_ohm":{k:v.tolist() for k,v in references.items()},
        "relative_refinement_differences":refinement,"relative_boundary_differences":boundary,
        "relative_polarity_reciprocity_errors":polarity,
        "metrics":metrics,"limits":LIMITS,"checks":checks,
        "synthetic_forward_gate_passed":all(checks.values()),
        "field_inversion_qualified":False,"elapsed_seconds":time.monotonic()-start,
    }


def main():
    report = run()
    print(json.dumps(report,indent=2,allow_nan=False))
    return 0 if report["synthetic_forward_gate_passed"] else 1


if __name__=="__main__":
    raise SystemExit(main())
