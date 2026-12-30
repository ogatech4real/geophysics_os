"""Independent analytical regression checks for the R02 ERT correction.

Run from the engine/kernel/python directory with pytest or unittest.
No new dependency is needed beyond the existing engine dependencies.
"""

import unittest

import numpy as np

from geophos_engine import get_forward_model


class TestERT2DRecovery(unittest.TestCase):
    def setUp(self):
        self.model = get_forward_model("ert:ert_2d_fdm:1.0.0")
        self.assertIsNotNone(self.model)

    @staticmethod
    def inputs(rho=10.0, spacing=1.0, depth=0.0):
        return {
            "geometry": {
                "electrodes": [[i * spacing, depth] for i in range(4)],
                "measurements": [{"a": 0, "b": 1, "m": 2, "n": 3}],
            },
            "subsurface": {
                "resistivity": rho,
                "domain": {
                    "x_min": -50.0, "x_max": 50.0,
                    "z_min": 0.0, "z_max": 50.0,
                },
            },
        }

    def assert_close(self, actual, expected):
        self.assertTrue(
            np.isclose(actual, expected, rtol=1e-10, atol=1e-14),
            f"{actual!r} != {expected!r}",
        )

    def check_surface(self, rho, spacing, indices, polarity):
        inputs = self.inputs(rho, spacing)
        inputs["geometry"]["measurements"] = [
            dict(zip(("a", "b", "m", "n"), indices))
        ]
        predicted = self.model.simulate(inputs)["predicted"]
        self.assertEqual(len(predicted["apparent_resistivity"]), 1)
        self.assertEqual(len(predicted["potentials"]), 1)
        self.assert_close(predicted["apparent_resistivity"][0], rho)

        # Independent analytical result for this electrode geometry.
        expected = -polarity * rho / (6.0 * np.pi * spacing)
        potential = predicted["potentials"][0]
        self.assert_close(potential["delta_V"], expected)
        self.assert_close(potential["V_m"] - potential["V_n"], expected)

    def test_10_ohm_m_normal_polarity(self):
        self.check_surface(10.0, 1.0, (0, 1, 2, 3), 1)

    def test_10_ohm_m_reverse_current(self):
        self.check_surface(10.0, 1.0, (1, 0, 2, 3), -1)

    def test_10_ohm_m_reverse_receiver(self):
        self.check_surface(10.0, 1.0, (0, 1, 3, 2), -1)

    def test_10_ohm_m_reverse_both(self):
        self.check_surface(10.0, 1.0, (1, 0, 3, 2), 1)

    def test_50_ohm_m_normal_polarity(self):
        self.check_surface(50.0, 5.0, (0, 1, 2, 3), 1)

    def test_50_ohm_m_reverse_current(self):
        self.check_surface(50.0, 5.0, (1, 0, 2, 3), -1)

    def test_50_ohm_m_reverse_receiver(self):
        self.check_surface(50.0, 5.0, (0, 1, 3, 2), -1)

    def test_50_ohm_m_reverse_both(self):
        self.check_surface(50.0, 5.0, (1, 0, 3, 2), 1)

    def test_buried_electrodes(self):
        predicted = self.model.simulate(
            self.inputs(50.0, 1.0, 2.0)
        )["predicted"]
        geometry_term = (
            -1.0 / 3.0
            + 2.0 / np.sqrt(20.0)
            - 1.0 / np.sqrt(17.0)
            - 1.0 / 5.0
        )
        expected = 50.0 / (4.0 * np.pi) * geometry_term
        self.assert_close(predicted["apparent_resistivity"][0], 50.0)
        self.assert_close(predicted["potentials"][0]["delta_V"], expected)

    def test_coincident_electrodes_rejected(self):
        inputs = self.inputs()
        inputs["geometry"]["electrodes"][2] = [0.0, 0.0]
        with self.assertRaisesRegex(ValueError, "Invalid ERT geometry"):
            self.model.simulate(inputs)

    def test_zero_sensitivity_array_rejected(self):
        inputs = self.inputs()
        inputs["geometry"]["electrodes"] = [
            [-1.0, 0.0], [1.0, 0.0], [0.0, 1.0], [0.0, 2.0]
        ]
        with self.assertRaisesRegex(ValueError, "Invalid ERT geometry"):
            self.model.simulate(inputs)

    def test_measurement_cardinality_and_order(self):
        inputs = self.inputs()
        inputs["geometry"]["measurements"].append(
            {"a": 1, "b": 0, "m": 2, "n": 3}
        )
        predicted = self.model.simulate(inputs)["predicted"]
        self.assertEqual(len(predicted["apparent_resistivity"]), 2)
        self.assertEqual(len(predicted["potentials"]), 2)
        for rho in predicted["apparent_resistivity"]:
            self.assert_close(rho, 10.0)
        self.assert_close(
            predicted["potentials"][0]["delta_V"],
            -predicted["potentials"][1]["delta_V"],
        )

    def test_legacy_resistivity_representations(self):
        for representation, expected in (
            (10.0, 10.0),
            ([10.0, 20.0], 10.0),
            ([[10.0, 20.0], [30.0, 40.0]], 25.0),
            ({"values": [[10.0, 30.0]]}, 20.0),
        ):
            with self.subTest(representation=representation):
                predicted = self.model.simulate(self.inputs(representation))["predicted"]
                self.assert_close(predicted["apparent_resistivity"][0], expected)

    def test_invalid_resistivity_rejected(self):
        for rho in (0.0, -10.0, [], [np.nan], [np.inf], {}, [10.0, -1.0]):
            with self.subTest(rho=rho):
                with self.assertRaises(ValueError):
                    self.model.simulate(self.inputs(rho))

    def test_invalid_indices_rejected(self):
        for idx in (-1, 4, 1.5, True, None):
            with self.subTest(idx=idx):
                inputs = self.inputs()
                inputs["geometry"]["measurements"][0]["a"] = idx
                with self.assertRaisesRegex(ValueError, "Invalid ERT measurement"):
                    self.model.simulate(inputs)

    def test_cross_boundary_array_rejected(self):
        inputs = self.inputs(depth=2.0)
        inputs["geometry"]["electrodes"][2][1] = -2.0
        with self.assertRaisesRegex(ValueError, "Invalid ERT geometry"):
            self.model.simulate(inputs)


if __name__ == "__main__":
    unittest.main()
