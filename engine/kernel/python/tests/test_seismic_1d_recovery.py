"""Independent analytical recovery tests for the seismic straight-ray model."""

import unittest

import numpy as np

from geophos_engine import get_forward_model


class TestSeismic1DRecovery(unittest.TestCase):
    def setUp(self):
        self.model = get_forward_model("seismic:seismic_1d_traveltime:1.0.0")
        self.assertIsNotNone(self.model)
        self.layers = {
            "layers": [
                {"thickness": 10.0, "velocity": 2000.0},
                {"thickness": 20.0, "velocity": 3000.0},
            ]
        }

    def simulate(self, sources, receivers, subsurface=None, offsets=None):
        geometry = {"sources": sources, "receivers": receivers}
        if offsets is not None:
            geometry["offsets"] = offsets
        return self.model.simulate({
            "geometry": geometry,
            "subsurface": self.layers if subsurface is None else subsurface,
        })

    def check(self, result, expected_times, expected_offsets):
        predicted = result["predicted"]
        self.assertEqual(len(predicted["travel_times"]), len(expected_times))
        self.assertEqual(len(predicted["offsets"]), len(expected_offsets))
        np.testing.assert_allclose(
            predicted["travel_times"], expected_times, rtol=1e-12, atol=1e-14
        )
        np.testing.assert_allclose(
            predicted["offsets"], expected_offsets, rtol=1e-12, atol=1e-14
        )
        self.assertEqual(result["units"]["travel_times"], "s")
        self.assertEqual(result["units"]["offsets"], "m")

    def test_coincident_pairs_zero_time(self):
        self.check(self.simulate([[0, 0], [10, 0]], [[0, 0], [10, 0]]),
                   [0.0, 0.0], [0.0, 0.0])

    def test_horizontal_surface_broadcast_source(self):
        self.check(self.simulate([[0, 0]], [[0, 0], [10, 0], [20, 0]]),
                   [0.0, 10 / 2000, 20 / 2000], [0, 10, 20])

    def test_horizontal_surface_broadcast_receiver(self):
        self.check(self.simulate([[0, 0], [10, 0]], [[20, 0]]),
                   [20 / 2000, 10 / 2000], [20, 10])

    def test_vertical_across_layers(self):
        self.check(self.simulate([[0, 0]], [[0, 25]]),
                   [10 / 2000 + 15 / 3000], [25])

    def test_buried_endpoints_same_layer(self):
        self.check(self.simulate([[0, 15]], [[12, 15]]), [12 / 3000], [12])

    def test_nonzero_source_depth_vertical(self):
        self.check(self.simulate([[0, 5]], [[0, 13]]),
                   [5 / 2000 + 3 / 3000], [8])

    def test_oblique_layer_crossing(self):
        # 6-8-10 triangle. Five eighths of this ray is in layer 1.
        self.check(self.simulate([[0, 5]], [[6, 13]]),
                   [6.25 / 2000 + 3.75 / 3000], [10])

    def test_reciprocal_oblique_path(self):
        self.check(self.simulate([[6, 13]], [[0, 5]]),
                   [6.25 / 2000 + 3.75 / 3000], [10])

    def test_horizontal_interface_convention(self):
        self.check(self.simulate([[0, 10]], [[12, 10]]),
                   [12 / 3000], [12])

    def test_matching_explicit_offsets(self):
        self.check(self.simulate([[0, 5]], [[6, 13]], offsets=[10]),
                   [6.25 / 2000 + 3.75 / 3000], [10])

    def test_invalid_explicit_offsets(self):
        for offsets in ([8], [-1], [float("nan")], [10, 20]):
            with self.subTest(offsets=offsets):
                with self.assertRaisesRegex(ValueError, "Seismic offsets"):
                    self.simulate([[0, 5]], [[6, 13]], offsets=offsets)

    def test_ambiguous_pairing_rejected(self):
        with self.assertRaisesRegex(ValueError, "source/receiver counts"):
            self.simulate([[0, 0], [1, 0]], [[2, 0], [3, 0], [4, 0]])

    def test_invalid_geometry_rejected(self):
        for sources in ([], [[0, -1]], [[float("nan"), 0]], [[0, 0, 0]]):
            with self.subTest(sources=sources):
                with self.assertRaises(ValueError):
                    self.simulate(sources, [[10, 0]])

    def test_invalid_velocity_model_rejected(self):
        for sub in (
            {"velocity": 0}, {"velocity": -100}, {"velocity": []},
            {"velocity": float("nan")},
            {"layers": [{"thickness": 0, "velocity": 2000}]},
            {"layers": [{"thickness": 10}]},
        ):
            with self.subTest(subsurface=sub):
                with self.assertRaises(ValueError):
                    self.simulate([[0, 0]], [[10, 0]], subsurface=sub)

    def test_outside_finite_layers_rejected(self):
        with self.assertRaisesRegex(ValueError, "outside"):
            self.simulate([[0, 0]], [[0, 31]])

    def test_legacy_velocity_models(self):
        self.check(self.simulate([[0, 0]], [[0, 100]], {"velocity": 2000}),
                   [0.05], [100])
        self.check(self.simulate([[0, 0]], [[0, 15]], {"velocity": [2000, 3000]}),
                   [10 / 2000 + 5 / 3000], [15])


if __name__ == "__main__":
    unittest.main()
