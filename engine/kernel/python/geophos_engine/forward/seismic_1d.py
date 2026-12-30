"""Straight-ray travel-time approximation in horizontally layered media.

Retains the legacy seismic:seismic_1d_traveltime:1.0.0 registry key.
This is an analytical direct-path approximation, not a refracted
first-arrival, reflection, or tomographic ray-tracing solver.
"""

from typing import Any, Dict, Tuple

import numpy as np

from .base import ForwardModel
from ..types import ModelIdentity
from ..validation import validate_forward_inputs


class Seismic1DForwardModel(ForwardModel):
    """Integrate slowness along straight source-receiver paths."""

    def __init__(self):
        super().__init__(
            ModelIdentity(
                method="seismic",
                model_name="seismic_1d_traveltime",
                model_version="1.0.0",
                inputs_schema_version="1.0",
            )
        )

    def simulate(
        self,
        inputs: Dict[str, Any],
        config: Dict[str, Any] = None,
    ) -> Dict[str, Any]:
        """Predict direct straight-ray travel times, in seconds.

        Geometry uses finite (x, z) coordinates in meters, with z as
        nonnegative depth. Match sources/receivers by index, or broadcast
        a single source or receiver. Other unequal list lengths are
        ambiguous and rejected.

        Optional offsets are total source-receiver distances, in meters
        (the existing API's Euclidean-distance convention). They must
        agree with the coordinates; they are not horizontal offsets for
        oblique paths.

        Subsurface accepts explicit positive layer thicknesses and
        velocities, or the legacy velocity array. A single legacy
        velocity denotes a homogeneous half-space; multiple legacy
        velocities use 10 m layers. Explicit layers and multilayer
        velocity arrays define finite modeled depth.

        Config is accepted for API compatibility; no numerical ray
        tracing or optimization controls are used.
        """
        geometry = inputs.get("geometry", {})
        subsurface = inputs.get("subsurface", {})
        validate_forward_inputs(geometry, ["sources", "receivers"])

        sources = self._coordinates(geometry["sources"], "sources")
        receivers = self._coordinates(geometry["receivers"], "receivers")

        if len(sources) == len(receivers):
            pass
        elif len(sources) == 1:
            sources = np.repeat(sources, len(receivers), axis=0)
        elif len(receivers) == 1:
            receivers = np.repeat(receivers, len(sources), axis=0)
        else:
            raise ValueError(
                "Seismic geometry requires equal source/receiver counts "
                "or a single source or receiver for broadcasting."
            )

        velocities, boundaries = self._velocity_model(subsurface)

        if boundaries is not None:
            max_depth = float(boundaries[-1])
            if np.any(sources[:, 1] > max_depth) or np.any(
                receivers[:, 1] > max_depth
            ):
                raise ValueError("Seismic endpoint is outside the modeled layer depth.")

        differences = receivers - sources
        distances = np.hypot(differences[:, 0], differences[:, 1])
        if not np.all(np.isfinite(distances)):
            raise ValueError("Seismic source-receiver distance must be finite.")

        provided = geometry.get("offsets")
        if provided is not None:
            offsets = np.asarray(provided, dtype=float)
            # Retain the old meaning of an empty offsets list: infer distances.
            if offsets.size:
                if (
                    offsets.shape != distances.shape
                    or not np.all(np.isfinite(offsets))
                    or np.any(offsets < 0)
                    or not np.allclose(offsets, distances, rtol=1e-9, atol=1e-9)
                ):
                    raise ValueError(
                        "Seismic offsets must agree with the Euclidean "
                        "source-receiver distances for every pair."
                    )

        travel_times = []
        for source, receiver, distance in zip(sources, receivers, distances):
            time = self._direct_time(
                float(source[1]), float(receiver[1]), float(distance),
                velocities, boundaries
            )
            if (
                not np.isfinite(time)
                or time < 0.0
                or (distance > 0.0 and time == 0.0)
            ):
                raise ValueError("Seismic travel time is not physically representable.")
            travel_times.append(float(time))

        return {
            "predicted": {
                "travel_times": travel_times,
                "offsets": distances.tolist(),
            },
            "diagnostics": {
                "method": "1d_layered_traveltime",
                "layer_count": len(velocities),
            },
            "units": {
                "travel_times": "s",
                "offsets": "m",
            },
            "provenance": {
                "model": self.identity.to_key(),
                "method": "1d_layered_straight_ray",
                "assumptions": [
                    "Horizontally layered isotropic medium",
                    "Straight direct source-receiver ray paths",
                    "Depth positive downward",
                    "Velocity constant within each layer",
                    "Horizontal rays exactly at an internal interface use the deeper layer",
                ],
                "limitations": [
                    "No refraction, reflection, or head waves",
                    "Not necessarily the fastest physical first arrival in layered media",
                    "No topography, lateral heterogeneity, or ray bending",
                    "Legacy multilayer velocity arrays use 10 m layer thicknesses",
                ],
            },
        }

    @staticmethod
    def _coordinates(values: Any, name: str) -> np.ndarray:
        coordinates = np.asarray(values, dtype=float)
        if (
            coordinates.ndim != 2
            or coordinates.shape[1] != 2
            or len(coordinates) == 0
            or not np.all(np.isfinite(coordinates))
            or np.any(coordinates[:, 1] < 0.0)
        ):
            raise ValueError(
                f"Seismic {name} must contain finite (x, z) pairs "
                "with nonnegative depth."
            )
        return coordinates

    @staticmethod
    def _velocity_model(subsurface: Dict[str, Any]) -> Tuple[np.ndarray, Any]:
        if "layers" in subsurface:
            layers = subsurface["layers"]
            if not isinstance(layers, (list, tuple)) or not layers:
                raise ValueError("Seismic layers must be a nonempty list.")
            try:
                thicknesses = np.asarray([layer["thickness"] for layer in layers], dtype=float)
                velocities = np.asarray([layer["velocity"] for layer in layers], dtype=float)
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(
                    "Each seismic layer must define a thickness and velocity."
                ) from exc
        elif "velocity" in subsurface:
            velocities = np.atleast_1d(np.asarray(subsurface["velocity"], dtype=float))
            thicknesses = np.full(velocities.size, 10.0)
        else:
            raise ValueError("Seismic subsurface must include 'layers' or 'velocity'.")

        if (
            velocities.ndim != 1
            or thicknesses.shape != velocities.shape
            or velocities.size == 0
            or not np.all(np.isfinite(velocities))
            or not np.all(np.isfinite(thicknesses))
            or np.any(velocities <= 0.0)
            or np.any(thicknesses <= 0.0)
        ):
            raise ValueError("Seismic layer thicknesses and velocities must be finite and positive.")

        # A single legacy velocity represents a homogeneous half-space.
        # Explicit thicknesses still define a finite modeled depth.
        if "layers" not in subsurface and len(velocities) == 1:
            return velocities, None

        boundaries = np.concatenate(([0.0], np.cumsum(thicknesses)))
        if not np.all(np.isfinite(boundaries)) or np.any(np.diff(boundaries) <= 0.0):
            raise ValueError("Seismic cumulative layer boundaries must be finite and increasing.")
        return velocities, boundaries

    @staticmethod
    def _direct_time(
        source_depth: float,
        receiver_depth: float,
        distance: float,
        velocities: np.ndarray,
        boundaries: Any,
    ) -> float:
        if distance == 0.0:
            # Coincident source/receiver: physically zero direct-path time.
            return 0.0

        if boundaries is None:
            return distance / float(velocities[0])

        lo, hi = sorted((source_depth, receiver_depth))
        depth_change = hi - lo

        if depth_change == 0.0:
            # At an exact internal interface choose the underlying layer.
            # At the finite bottom boundary choose the last layer.
            index = min(
                int(np.searchsorted(boundaries, lo, side="right")) - 1,
                len(velocities) - 1,
            )
            return distance / float(velocities[index])

        # Fraction of the straight path lying in each horizontal layer.
        # Integrate path-segment length divided by layer velocity.
        overlaps = np.maximum(
            0.0,
            np.minimum(hi, boundaries[1:]) - np.maximum(lo, boundaries[:-1]),
        )
        lengths = distance * (overlaps / depth_change)
        return float(np.sum(lengths / velocities))
