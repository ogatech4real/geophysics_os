"""Optional, synthetic-only SimPEG forward feasibility spike.

Run from engine/kernel/python with the isolated benchmark dependencies:
    python -m benchmarks.r09c0_simpeg_forward_spike
This does not import the worker, register a solver or certify field inversion.
"""
from __future__ import annotations

import importlib.metadata
import json
import time

import numpy as np
from discretize import TensorMesh
from pymatsolver import SolverLU
from simpeg import maps
from simpeg.electromagnetics.static import resistivity as dc

from geophos_engine.ert_scientific_readiness import two_layer_wenner_reference

# Preliminary acceptance limits for this small, flat synthetic fixture.
# These are not field accuracy guarantees or formal solver certification.
MAX_FINE_RELATIVE_ERROR = 0.05
MAX_REFINEMENT_RELATIVE_DIFFERENCE = 0.07
MIN_LATERAL_MAX_DIFFERENCE_OHM_M = 2.0


def simulate_fixture(dx: float) -> tuple[dict, list[np.ndarray]]:
    # Keep the physical computational domain and exterior padding identical
    # between resolutions; refine only the core cells.
    pad = 0.5 * 1.5 ** np.arange(1, 11)
    hx = np.r_[pad[::-1], np.full(round(64 / dx), dx), pad]
    hz = np.r_[pad[::-1], np.full(round(15 / dx), dx)]
    mesh = TensorMesh([hx, hz], x0=[-8.0 - pad.sum(), -hz.sum()])

    def location(x: float) -> np.ndarray:
        return np.array([float(x), 0.0])

    # Ordered Wenner arrays: A=x, B=x+3a, M=x+a, N=x+2a.
    # Electrode nodes coincide with the surface nodes of both meshes.
    layouts = [(x, a) for a in (1, 2, 4, 8, 16) for x in range(0, 49 - 3*a, 2)]
    sources = []
    for x, a in layouts:
        rx = dc.receivers.Dipole(
            location(x+a)[None, :], location(x+2*a)[None, :], data_type="volt"
        )
        sources.append(dc.sources.Dipole(
            [rx], location(x), location(x+3*a), current=1.0
        ))
    simulation = dc.Simulation2DNodal(
        mesh, survey=dc.Survey(sources), sigmaMap=maps.IdentityMap(nP=mesh.nC),
        solver=SolverLU, nky=11,
    )
    geometric_factors = 2 * np.pi * np.array([a for _, a in layouts])
    cells = mesh.cell_centers
    background = np.full(mesh.nC, 50.0)
    left, right = background.copy(), background.copy()
    left[(cells[:, 0] >= 3) & (cells[:, 0] < 6)
         & (cells[:, 1] >= -3) & (cells[:, 1] < -1)] = 150.0
    right[(cells[:, 0] >= 15) & (cells[:, 0] < 18)
          & (cells[:, 1] >= -3) & (cells[:, 1] < -1)] = 150.0
    layered = np.where(cells[:, 1] >= -5, 20.0, 100.0)

    # SimPEG expects conductivity (S/m), not resistivity. Unit injection
    # current and signed Wenner geometric factor convert voltage to ohm-m.
    responses = [
        np.asarray(simulation.dpred(1.0 / rho)) * geometric_factors
        for rho in (background, left, right, layered)
    ]
    if any(r.shape != (len(layouts),) or not np.all(np.isfinite(r))
           or np.any(r <= 0) for r in responses):
        raise ValueError("Invalid candidate response; no qualification")
    reference = np.array([
        two_layer_wenner_reference(a, 20.0, 100.0, 5.0) for _, a in layouts
    ])
    uniform_error = float(np.max(np.abs(responses[0] - 50.0)) / 50.0)
    layer_error = float(np.max(np.abs(responses[3] - reference) / reference))
    lateral_difference = float(np.max(np.abs(responses[1] - responses[2])))
    return {
        "cell_size_m": dx,
        "cells": mesh.nC,
        "observations": len(layouts),
        "domain_bounds_xz_m": [[float(mesh.nodes_x[0]), float(mesh.nodes_x[-1])],
                               [float(mesh.nodes_y[0]), float(mesh.nodes_y[-1])]],
        "homogeneous_max_relative_error": uniform_error,
        "two_layer_max_relative_error": layer_error,
        "max_lateral_difference_ohm_m": lateral_difference,
    }, responses


def main() -> int:
    start = time.monotonic()
    coarse, coarse_responses = simulate_fixture(0.5)
    fine, fine_responses = simulate_fixture(0.25)
    refinement = [
        float(np.max(np.abs(a - b) / np.abs(b)))
        for a, b in zip(coarse_responses, fine_responses)
    ]
    passed = (
        fine["homogeneous_max_relative_error"] <= MAX_FINE_RELATIVE_ERROR
        and fine["two_layer_max_relative_error"] <= MAX_FINE_RELATIVE_ERROR
        and fine["max_lateral_difference_ohm_m"] >= MIN_LATERAL_MAX_DIFFERENCE_OHM_M
        and max(refinement) <= MAX_REFINEMENT_RELATIVE_DIFFERENCE
    )
    result = {
        "audit_revision": "R09C.0A",
        "fixture_kind": "synthetic_forward_only",
        "backend": "simpeg.electromagnetics.static.resistivity.Simulation2DNodal",
        "versions": {
            name: importlib.metadata.version(name)
            for name in ("simpeg", "discretize", "pymatsolver", "geoana", "libdlf",
                         "numpy", "scipy")
        },
        "coarse": coarse,
        "fine": fine,
        "relative_refinement_differences": dict(zip(
            ("homogeneous", "left_anomaly", "right_anomaly", "two_layer"), refinement
        )),
        "limits": {
            "max_fine_relative_error": MAX_FINE_RELATIVE_ERROR,
            "max_refinement_relative_difference": MAX_REFINEMENT_RELATIVE_DIFFERENCE,
            "min_lateral_max_difference_ohm_m": MIN_LATERAL_MAX_DIFFERENCE_OHM_M,
        },
        "preliminary_forward_spike_passed": bool(passed),
        "field_inversion_qualified": False,
        "elapsed_seconds": time.monotonic() - start,
    }
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
