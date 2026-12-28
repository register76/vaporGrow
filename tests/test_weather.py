import unittest

from vaporgrow.weather_intelligence import (
    saturation_vapor_pressure,
    dew_point,
    vapor_pressure_deficit,
    sea_level_pressure,
)

class TestWeatherIntelligence(unittest.TestCase):

    def test_saturation_vapor_pressure(self):
        self.assertAlmostEqual(
            saturation_vapor_pressure(20.0),
            23.3,
            delta=0.1,
        )

    def test_dew_point(self):
        self.assertAlmostEqual(
            dew_point(25.0, 50.0),
            13.85,
            delta=0.1,
        )

    def test_dew_point_at_saturation(self):
        self.assertAlmostEqual(
            dew_point(25.0, 100.0),
            25.0,
            places=5,
        )

    def test_invalid_humidity(self):
        for rh in (-1, 0, 101):
            with self.subTest(rh=rh):
                with self.assertRaises(ValueError):
                    dew_point(25.0, rh)

    def test_vpd(self):
        self.assertAlmostEqual(
            vapor_pressure_deficit(25.0, 50.0),
            1.58,
            delta=0.02,
        )

    def test_vpd_at_saturation(self):
        self.assertAlmostEqual(
            vapor_pressure_deficit(25.0, 100.0),
            0.0,
            places=5,
        )

    def test_invalid_vpd_humidity(self):
        for rh in (-1, 101):
            with self.subTest(rh=rh):
                with self.assertRaises(ValueError):
                    vapor_pressure_deficit(25.0, rh)

    def test_pressure_at_sea_level(self):
        self.assertAlmostEqual(
            sea_level_pressure(1013.0, 0.0, 25.0),
            1013.0,
            places=5,
        )

    def test_pressure_elevation_correction(self):
        self.assertAlmostEqual(
            sea_level_pressure(1013.0, 3.0, 25.0),
            1013.35,
            delta=0.02,
        )

if __name__ == "__main__":
    unittest.main()
