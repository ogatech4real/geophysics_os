"""Analytical ERT forward response for 2D survey coordinates.

The legacy registry key ert:ert_2d_fdm:1.0.0 is retained for
compatibility. This is NOT a finite-difference solver: it evaluates
point-electrode potentials in a homogeneous half-space with a planar
insulating boundary at z = 0, using physical and image sources.
"""

from typing import Any, Dict, Tuple

import numpy as np

from .base import ForwardModel
from ..types import ModelIdentity
from ..validation import validate_forward_inputs
from ..spatial import (
    create_spatial_metadata,
    infer_bounds_from_geometry,
    infer_bounds_from_subsurface,
)


class ERT2DForwardModel(ForwardModel):
    """Homogeneous half-space approximation for (x, z) surveys."""

    def __init__(self):
        super().__init__(
            ModelIdentity(
                method="ert",
                model_name="ert_2d_fdm",
                model_version="1.0.0",
                inputs_schema_version="1.0",
            )
        )

    def simulate(
        self,
        inputs: Dict[str, Any],
        config: Dict[str, Any] = None,
    ) -> Dict[str, Any]:
        """Return signed electrode potentials and apparent resistivities.

        Geometry: electrodes in meters as (x, z) pairs, with zero-based
        a, b, m, n measurement indices. The electrodes in each measurement
        must lie in the same half-space bounded by z = 0.

        Subsurface: positive resistivity (ohm-m), a legacy 1D parameter
        vector (first element), or a 2D grid (effective arithmetic mean),
        and a domain. A dictionary with "values" is also accepted.

        Config is retained for API compatibility. Numerical mesh and
        iteration controls are not used by this analytical approximation.
        """
        geometry = inputs.get("geometry", {})
        subsurface = inputs.get("subsurface", {})
        validate_forward_inputs(geometry, ["electrodes", "measurements"])
        validate_forward_inputs(subsurface, ["resistivity", "domain"])

        electrodes = np.asarray(geometry["electrodes"], dtype=float)
        if (
            electrodes.ndim != 2
            or electrodes.shape[1] != 2
            or len(electrodes) < 4
            or not np.all(np.isfinite(electrodes))
        ):
            raise ValueError(
                "ERT electrodes must contain at least four finite (x, z) pairs."
            )

        measurements = geometry["measurements"]
        rho_eff = self._effective_resistivity(subsurface["resistivity"])

        current = 1.0  # Unit injection current (A).
        coefficient = current * rho_eff / (4.0 * np.pi)
        if not np.isfinite(coefficient) or coefficient <= 0:
            raise ValueError("ERT resistivity gives an unrepresentable potential scale.")

        apparent_resistivities = []
        potentials = []

        for measurement_number, meas in enumerate(measurements):
            if not isinstance(meas, dict):
                raise ValueError(
                    f"Invalid ERT measurement {measurement_number}: expected a dictionary."
                )

            # Negative indexing must not silently select a different electrode.
            indices = []
            for name in ("a", "b", "m", "n"):
                idx = meas.get(name)
                if (
                    isinstance(idx, (bool, np.bool_))
                    or not isinstance(idx, (int, np.integer))
                    or idx < 0
                    or idx >= len(electrodes)
                ):
                    raise ValueError(
                        f"Invalid ERT measurement {measurement_number}: "
                        f"invalid electrode index {name}={idx!r}."
                    )
                indices.append(int(idx))

            pos_a, pos_b, pos_m, pos_n = (electrodes[idx] for idx in indices)

            g_m, g_n, K = self._compute_halfspace_geometry(
                pos_a, pos_b, pos_m, pos_n
            )
            V_m = coefficient * g_m
            V_n = coefficient * g_n

            # Algebraically V_m - V_n, evaluated from the geometric
            # difference to avoid extra cancellation in scaled potentials.
            delta_V = coefficient * (g_m - g_n)

            # Both K and delta_V can be negative. Preserve their signs.
            rho_app = K * delta_V / current

            if (
                not np.all(np.isfinite((V_m, V_n, delta_V, rho_app)))
                or rho_app <= 0
            ):
                raise ValueError(
                    f"Invalid ERT prediction at measurement {measurement_number}: "
                    "non-finite output or non-positive apparent resistivity."
                )

            # Output arrays must align with input measurement order.
            apparent_resistivities.append(float(rho_app))
            potentials.append({
                "V_m": float(V_m),
                "V_n": float(V_n),
                "delta_V": float(delta_V),
            })

        # The shared spatial helper expects coordinate lists, not numpy arrays.
        metadata_geometry = dict(geometry)
        metadata_geometry["electrodes"] = electrodes.tolist()
        bounds = infer_bounds_from_geometry(metadata_geometry, "2d")
        if bounds is None:
            bounds = infer_bounds_from_subsurface(subsurface, "2d")

        spatial_metadata = create_spatial_metadata(
            dimensionality="2d",
            bounds=bounds,
            approximation="analytical_halfspace_approximation",
        )

        return {
            "predicted": {
                "apparent_resistivity": apparent_resistivities,
                "potentials": potentials,
            },
            "diagnostics": {
                "converged": True,
                "iterations": 0,
                "residual": 0.0,
            },
            "units": {
                "apparent_resistivity": "ohm_m",
                "potentials": "V",
            },
            "provenance": {
                "model": self.identity.to_key(),
                "method": "analytical_halfspace_approximation",
                "assumptions": [
                    "Homogeneous half-space approximation",
                    "Point source electrodes",
                    "Planar insulating boundary at z = 0",
                    "Image source method for boundary conditions",
                    "Unit injection current (1 A)",
                ],
                "limitations": [
                    "No full FDM solution (MVP implementation)",
                    "No topography or irregular boundary modelling",
                    "Effective resistivity approximation for heterogeneous grids",
                    "Legacy 1D model vectors use the first resistivity value",
                ],
                "spatial": spatial_metadata,
            },
        }

    @staticmethod
    def _effective_resistivity(resistivity: Any) -> float:
        """Retain legacy scalar/vector/grid mapping without fabricating data."""
        if isinstance(resistivity, dict):
            if "values" not in resistivity:
                raise ValueError("ERT resistivity dictionary must contain 'values'.")
            resistivity = resistivity["values"]

        values = np.asarray(resistivity, dtype=float)
        if (
            values.size == 0
            or values.ndim > 2
            or not np.all(np.isfinite(values))
            or np.any(values <= 0)
        ):
            raise ValueError(
                "ERT resistivity must be a nonempty scalar, vector or "
                "2D grid containing finite positive values."
            )

        if values.ndim == 0:
            effective = float(values)
        elif values.ndim == 1:
            # Preserve the existing legacy parameter-vector convention.
            effective = float(values[0])
        else:
            # Scaling before averaging avoids overflow.
            scale = float(np.max(values))
            effective = float(np.mean(values / scale) * scale)

        if not np.isfinite(effective) or effective <= 0:
            raise ValueError("ERT effective resistivity is not finite and positive.")
        return effective

    @staticmethod
    def _compute_halfspace_geometry(
        pos_a: np.ndarray,
        pos_b: np.ndarray,
        pos_m: np.ndarray,
        pos_n: np.ndarray,
    ) -> Tuple[float, float, float]:
        """Return signed potential terms g_m, g_n and geometric factor K.

        V = I * rho / (4*pi) * g, where g is the signed sum of inverse
        distances to physical and image injection electrodes.
        K = 4*pi / (g_m - g_n), reducing to the signed 2*pi surface factor.
        """
        positions = tuple(
            np.asarray(p, dtype=float)
            for p in (pos_a, pos_b, pos_m, pos_n)
        )
        if any(p.shape != (2,) or not np.all(np.isfinite(p)) for p in positions):
            raise ValueError("Invalid ERT geometry: expected finite (x, z) pairs.")

        pos_a, pos_b, pos_m, pos_n = positions
        depths = np.array([p[1] for p in positions])
        if np.any(depths > 0.0) and np.any(depths < 0.0):
            raise ValueError(
                "Invalid ERT geometry: electrodes cross the planar boundary at z=0."
            )

        pos_a_img = np.array([pos_a[0], -pos_a[1]])
        pos_b_img = np.array([pos_b[0], -pos_b[1]])

        def reciprocal_distances(receiver: np.ndarray) -> np.ndarray:
            distances = np.array([
                np.linalg.norm(receiver - pos_a),
                np.linalg.norm(receiver - pos_b),
                np.linalg.norm(receiver - pos_a_img),
                np.linalg.norm(receiver - pos_b_img),
            ])
            # Reject coincidence/near-coincidence; threshold is in meters.
            if not np.all(np.isfinite(distances)) or np.any(distances <= 1e-10):
                raise ValueError(
                    "Invalid ERT geometry: receiver coincides with or is too close "
                    "to a physical or image current electrode."
                )
            return 1.0 / distances

        terms_m = reciprocal_distances(pos_m)
        terms_n = reciprocal_distances(pos_n)

        g_m = float(terms_m[0] - terms_m[1] + terms_m[2] - terms_m[3])
        g_n = float(terms_n[0] - terms_n[1] + terms_n[2] - terms_n[3])
        denominator = g_m - g_n
        scale = float(np.sum(terms_m) + np.sum(terms_n))

        # Relative conditioning guard: never fabricate a response for
        # an undefined geometric factor.
        if (
            not np.isfinite(denominator)
            or not np.isfinite(scale)
            or scale <= 0.0
            or abs(denominator) <= 1e-12 * scale
        ):
            raise ValueError(
                "Invalid ERT geometry: geometric factor is undefined "
                "or numerically ill-conditioned."
            )

        K = 4.0 * np.pi / denominator
        if not np.isfinite(K):
            raise ValueError("Invalid ERT geometry: geometric factor is not finite.")
        return g_m, g_n, float(K)

    def _compute_geometric_factor(
        self,
        pos_a: np.ndarray,
        pos_b: np.ndarray,
        pos_m: np.ndarray,
        pos_n: np.ndarray,
    ) -> float:
        """Preserve the legacy private signed geometric-factor interface."""
        _, _, K = self._compute_halfspace_geometry(pos_a, pos_b, pos_m, pos_n)
        return K
