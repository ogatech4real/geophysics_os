"""Regression coverage for inclusive acquisition extents and valid 3D origins."""

import unittest

from worker.canonical.core.survey import SurveyGeometry, validate_survey_geometry
from worker.canonical.validation import validate_bounds, validate_coordinate_shapes


class TestSurveyGeometryRecovery(unittest.TestCase):
    def test_planar_3d_geometry_including_origin(self):
        sensors = [{"x": 0., "y": 0., "z": 0.},
                   {"x": 10., "y": 5., "z": 0.}]
        geom = SurveyGeometry(dimensionality="3d", sensors=sensors)
        self.assertEqual(geom.bounds["z_min"], geom.bounds["z_max"])
        self.assertEqual(validate_survey_geometry(geom), [])
        self.assertEqual(validate_coordinate_shapes(sensors, "3d"), [])
        self.assertEqual(validate_bounds(geom.bounds, "3d"), [])

    def test_single_station_extent(self):
        geom = SurveyGeometry(dimensionality="3d",
                              sensors=[{"x": 0., "y": 0., "z": 0.}])
        self.assertEqual(validate_survey_geometry(geom), [])
        self.assertEqual(validate_bounds(geom.bounds, "3d"), [])

    def test_flat_2d_profile(self):
        geom = SurveyGeometry(dimensionality="2d",
                              sensors=[{"x": 0., "y": 0., "z": 0.},
                                       {"x": 10., "y": 0., "z": 0.}])
        self.assertEqual(validate_survey_geometry(geom), [])
        self.assertEqual(validate_bounds(geom.bounds, "2d"), [])

    def test_missing_3d_y_rejected(self):
        for sensor in ({"x": 0., "z": 0.}, {"x": 0., "y": None, "z": 0.}):
            with self.subTest(sensor=sensor):
                geom = SurveyGeometry(dimensionality="3d", sensors=[sensor])
                self.assertTrue(validate_survey_geometry(geom))
                self.assertTrue(validate_coordinate_shapes([sensor], "3d"))

    def test_invalid_coordinates_rejected(self):
        for axis in ("x", "y", "z"):
            for value in (float("nan"), float("inf"), -float("inf"), "1", True, None):
                with self.subTest(axis=axis, value=value):
                    sensor = {"x": 0., "y": 0., "z": 0.}
                    sensor[axis] = value
                    geom = SurveyGeometry(dimensionality="3d", sensors=[sensor])
                    self.assertTrue(validate_survey_geometry(geom))
                    self.assertTrue(validate_coordinate_shapes([sensor], "3d"))

    def test_explicit_2d_coordinate_contract(self):
        self.assertEqual(validate_coordinate_shapes([{"x": 1., "z": 0.}], "2d"), [])
        self.assertEqual(validate_coordinate_shapes([{"x": 1., "y": None, "z": 0.}], "2d"), [])
        self.assertTrue(validate_coordinate_shapes([{"x": 1., "y": 2., "z": 0.}], "2d"))

    def test_reversed_bounds_rejected_all_axes(self):
        for axis in ("x", "y", "z"):
            bounds = {f"{a}_{end}": 0. for a in ("x", "y", "z")
                      for end in ("min", "max")}
            bounds[f"{axis}_min"] = 1.
            with self.subTest(axis=axis):
                geom = SurveyGeometry(dimensionality="3d", bounds=bounds)
                self.assertTrue(validate_survey_geometry(geom))
                self.assertTrue(validate_bounds(bounds, "3d"))

    def test_missing_or_invalid_required_bounds_rejected(self):
        base = {f"{a}_{end}": 0. for a in ("x", "y", "z")
                for end in ("min", "max")}
        for key in base:
            for value in (None, float("nan"), float("inf"), "0", True):
                with self.subTest(key=key, value=value):
                    bounds = dict(base, **{key: value})
                    geom = SurveyGeometry(dimensionality="3d", bounds=bounds)
                    self.assertTrue(validate_survey_geometry(geom))
                    self.assertTrue(validate_bounds(bounds, "3d"))
            incomplete = dict(base)
            del incomplete[key]
            self.assertTrue(validate_bounds(incomplete, "3d"))

    def test_optional_y_bounds_and_negative_coordinates(self):
        bounds = {"x_min": -5., "x_max": -1., "z_min": -2., "z_max": -2.,
                  "y_min": None, "y_max": None}
        geom = SurveyGeometry(dimensionality="2d", bounds=bounds)
        self.assertEqual(validate_survey_geometry(geom), [])
        self.assertEqual(validate_bounds(bounds, "2d"), [])
        self.assertTrue(validate_bounds(dict(bounds, y_min=0.), "2d"))

    def test_malformed_sensor_and_bounds_are_rejected(self):
        for sensors in ([None], [{"x": 0.}], "invalid"):
            geom = SurveyGeometry(dimensionality="3d", sensors=sensors)
            self.assertTrue(validate_survey_geometry(geom))
        self.assertTrue(validate_bounds({}, "3d"))
        self.assertTrue(validate_bounds(None, "3d"))


if __name__ == "__main__":
    unittest.main()
