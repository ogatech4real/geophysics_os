"""R09C.0A: reproducible, synthetic-only ERT baseline diagnostics.

This module is a scientific audit, not an inversion solver. It compares the
legacy homogeneous forward approximation with independent analytic fixtures
and measures the sensitivity of the actual legacy Gauss-Newton Jacobian.
Running it never reads survey files, accesses the network or publishes data.
"""
from __future__ import annotations

import argparse
import json
import math
from typing import Any

import numpy as np

from .forward.ert_2d import ERT2DForwardModel
from .inversion.gauss_newton import GaussNewtonSolver

LEGACY_MODEL_KEY = "ert:ert_2d_fdm:1.0.0"
BLOCK_REASON = "ERT_INVERSION_NOT_QUALIFIED"
_SPATIAL_ATOL = 1e-8


def two_layer_wenner_reference(
    spacing_m: float, upper_rho_ohm_m: float, lower_rho_ohm_m: float,
    thickness_m: float,
) -> float:
    """Surface Wenner apparent resistivity for two horizontal layers.

    For an insulating air boundary and point electrodes on a flat surface,
    the surface Green function (omitting rho1/(2*pi)) is
    f(r) = 1/r + 2 sum_{n>=1} k**n / sqrt(r**2 + (2*n*h)**2),
    k = (rho2-rho1)/(rho2+rho1). Wenner rho_a = 2*rho1*a*(f(a)-f(2*a)).
    The reference is deliberately bounded to moderate contrasts |k|<=0.9,
    using 256 image terms. Use only as an independent analytic test fixture;
    it is not a heterogeneous inversion backend.
    """
    a, rho1, rho2, h = map(
        float, (spacing_m, upper_rho_ohm_m, lower_rho_ohm_m, thickness_m)
    )
    if not all(math.isfinite(v) and v > 0 for v in (a, rho1, rho2, h)):
        raise ValueError("Reference parameters must be finite and positive")
    # Scale before the reflection coefficient to avoid overflow in the sum.
    scale = max(rho1, rho2)
    k = (rho2 / scale - rho1 / scale) / (rho2 / scale + rho1 / scale)
    if abs(k) > 0.9:
        raise ValueError("Reference supports moderate contrasts only (|k| <= 0.9)")
    # Evaluate the dimensionless, combined difference directly.
    corrections = math.fsum(
        4.0 * k**n * (
            1.0 / math.hypot(1.0, 2.0 * n * h / a)
            - 1.0 / math.hypot(2.0, 2.0 * n * h / a)
        )
        for n in range(1, 257)
    )
    apparent = rho1 * (1.0 + corrections)
    if not math.isfinite(apparent) or apparent <= 0:
        raise ValueError("Unrepresentable reference response")
    return apparent


def _survey_inputs() -> dict[str, Any]:
    return {
        "geometry": {
            "electrodes": [[float(i), 0.0] for i in range(8)],
            "measurements": [
                {"a": i, "b": i + 3, "m": i + 1, "n": i + 2}
                for i in range(5)
            ],
        },
        "subsurface": {
            "domain": {"x_min": 0.0, "x_max": 7.0, "z_min": 0.0, "z_max": 5.0}
        },
    }


def _predict(model: ERT2DForwardModel, rho: Any,
             inputs: dict[str, Any]) -> np.ndarray:
    request = {**inputs, "subsurface": {**inputs["subsurface"], "resistivity": rho}}
    response = model.simulate(request)
    values = np.asarray(response["predicted"]["apparent_resistivity"], dtype=float)
    if values.shape != (len(inputs["geometry"]["measurements"]),):
        raise ValueError("Legacy forward returned an invalid observation shape")
    if not np.all(np.isfinite(values)) or np.any(values <= 0):
        raise ValueError("Legacy forward returned invalid apparent resistivities")
    return values


def audit_legacy_ert() -> dict[str, Any]:
    """Characterise the legacy baseline; never confer scientific approval."""
    model = ERT2DForwardModel()
    inputs = _survey_inputs()
    uniform = _predict(model, 50.0, inputs)
    vector = _predict(model, [50.0, 100.0, 200.0, 400.0], inputs)
    left = _predict(model, [[10.0, 90.0], [50.0, 50.0]], inputs)
    right = _predict(model, [[90.0, 10.0], [50.0, 50.0]], inputs)
    jac = GaussNewtonSolver()._compute_jacobian(
        np.array([50.0, 100.0, 200.0, 400.0]), model.simulate,
        inputs, {}, False,
    )
    if jac.shape != (5, 4) or not np.all(np.isfinite(jac)):
        raise ValueError("Invalid legacy Jacobian")
    rank = int(np.linalg.matrix_rank(jac, tol=_SPATIAL_ATOL))
    norms = np.linalg.norm(jac, axis=0)
    insensitive = int(np.count_nonzero(norms <= _SPATIAL_ATOL))
    lateral_delta = float(np.max(np.abs(left - right)))

    # Independent depth-sensitive fixture: an upper 20 ohm-m layer over a
    # 100 ohm-m half-space, interface at 5 m. Different spacings see
    # different mixtures of the layers. The legacy homogeneous model cannot
    # reproduce this curve using its first-element vector convention.
    spacings = [1.0, 2.0, 4.0, 8.0, 16.0, 32.0, 64.0]
    reference = [two_layer_wenner_reference(a, 20.0, 100.0, 5.0) for a in spacings]
    legacy_sounding = []
    for a in spacings:
        sounding = {
            "geometry": {
                "electrodes": [[i * a, 0.0] for i in range(4)],
                "measurements": [{"a": 0, "b": 3, "m": 1, "n": 2}],
            },
            "subsurface": {
                "domain": {
                    "x_min": 0.0, "x_max": 3.0 * a, "z_min": 0.0,
                    "z_max": max(5.0, a),
                }
            },
        }
        legacy_sounding.append(float(_predict(model, [20.0, 100.0], sounding)[0]))

    # Do not confuse a successfully reproduced limitation with eligibility.
    # Even if the numeric signatures change, a future candidate needs its
    # own qualification and cannot be whitelisted by this legacy diagnostic.
    expected_signature = (
        bool(np.allclose(uniform, 50.0, rtol=0.0, atol=_SPATIAL_ATOL))
        and bool(np.allclose(vector, uniform, rtol=0.0, atol=_SPATIAL_ATOL))
        and bool(np.allclose(left, uniform, rtol=0.0, atol=_SPATIAL_ATOL))
        and bool(np.allclose(right, uniform, rtol=0.0, atol=_SPATIAL_ATOL))
        and rank == 1
        and insensitive == 3
        and lateral_delta <= _SPATIAL_ATOL
        and bool(np.allclose(legacy_sounding, 20.0, rtol=0.0, atol=_SPATIAL_ATOL))
        and reference[-1] > reference[0] + 30.0
    )
    return {
        "audit_revision": "R09C.0A",
        "fixture_kind": "synthetic_analytic_only",
        "model_key": model.identity.to_key(),
        "field_inversion_qualified": False,
        "reason": BLOCK_REASON,
        "expected_legacy_limitation_reproduced": expected_signature,
        "homogeneous_apparent_resistivity_ohm_m": uniform.tolist(),
        "vector_apparent_resistivity_ohm_m": vector.tolist(),
        "left_anomaly_apparent_resistivity_ohm_m": left.tolist(),
        "right_anomaly_apparent_resistivity_ohm_m": right.tolist(),
        "max_anomaly_response_difference_ohm_m": lateral_delta,
        "jacobian_shape": list(jac.shape),
        "jacobian_rank": rank,
        "jacobian_insensitive_columns": insensitive,
        "jacobian_column_norms": norms.tolist(),
        "rank_absolute_tolerance": _SPATIAL_ATOL,
        "two_layer_spacing_m": spacings,
        "two_layer_reference_ohm_m": reference,
        "legacy_two_layer_sounding_ohm_m": legacy_sounding,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--expect-blocked", action="store_true",
        help="CI baseline check: exit 0 only if the expected blocker is reproduced.",
    )
    args = parser.parse_args(argv)
    report = audit_legacy_ert()
    print(json.dumps(report, indent=2, allow_nan=False))
    if args.expect_blocked:
        return 0 if report["expected_legacy_limitation_reproduced"] else 1
    # Default mode is a qualification gate: this legacy model is blocked.
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
