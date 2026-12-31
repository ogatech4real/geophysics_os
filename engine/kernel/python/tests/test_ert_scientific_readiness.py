"""Scientific baseline evidence, not a claim of inversion qualification."""
import contextlib
import io
import json
import math
import unittest

import numpy as np

from geophos_engine.ert_scientific_readiness import (
    LEGACY_MODEL_KEY, audit_legacy_ert, main, two_layer_wenner_reference,
)


class TestERTScientificReadiness(unittest.TestCase):
    def test_independent_reference_homogeneous(self):
        for spacing in (0.01, 1.0, 10.0, 100.0):
            self.assertAlmostEqual(two_layer_wenner_reference(spacing, 50, 50, 5), 50)

    def test_reference_depth_sensitivity_both_contrast_signs(self):
        for upper, lower in ((20, 100), (100, 20)):
            self.assertAlmostEqual(
                two_layer_wenner_reference(0.01, upper, lower, 5), upper, delta=0.01
            )
            self.assertAlmostEqual(
                two_layer_wenner_reference(1e5, upper, lower, 5), lower, delta=0.01
            )
        curve = [two_layer_wenner_reference(a, 20, 100, 5) for a in (1, 2, 4, 8, 16, 32, 64)]
        self.assertTrue(all(a < b for a, b in zip(curve, curve[1:])))
        self.assertGreater(curve[-1] - curve[0], 30)

    def test_invalid_analytic_inputs(self):
        for args in ((0, 20, 100, 5), (1, -20, 100, 5),
                     (1, 20, math.nan, 5), (1, 20, 100, 0), (1, 1, 1000, 5)):
            with self.assertRaises(ValueError):
                two_layer_wenner_reference(*args)

    def test_legacy_spatial_nonidentifiability_is_reproduced(self):
        report = audit_legacy_ert()
        self.assertEqual(report["model_key"], LEGACY_MODEL_KEY)
        self.assertTrue(report["expected_legacy_limitation_reproduced"])
        self.assertFalse(report["field_inversion_qualified"])
        self.assertEqual(report["jacobian_shape"], [5, 4])
        self.assertEqual(report["jacobian_rank"], 1)
        self.assertEqual(report["jacobian_insensitive_columns"], 3)
        self.assertLessEqual(report["max_anomaly_response_difference_ohm_m"], 1e-8)
        np.testing.assert_allclose(report["left_anomaly_apparent_resistivity_ohm_m"], 50)
        np.testing.assert_allclose(report["right_anomaly_apparent_resistivity_ohm_m"], 50)
        np.testing.assert_allclose(report["legacy_two_layer_sounding_ohm_m"], 20)
        self.assertGreater(report["two_layer_reference_ohm_m"][-1], 60)

    def test_cli_never_treats_blocked_baseline_as_qualified(self):
        for flags, expected_exit in (([], 2), (["--expect-blocked"], 0)):
            with contextlib.redirect_stdout(io.StringIO()) as buffer:
                self.assertEqual(main(flags), expected_exit)
            report = json.loads(buffer.getvalue())
            self.assertFalse(report["field_inversion_qualified"])
            self.assertTrue(report["expected_legacy_limitation_reproduced"])


if __name__ == "__main__":
    unittest.main()
