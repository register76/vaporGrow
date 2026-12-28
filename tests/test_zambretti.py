import unittest

from vaporgrow.weather_intelligence import zambretti_forecast

class TestZambretti(unittest.TestCase):

    def test_rising_pressure(self):
        result = zambretti_forecast(1018, 0.608, 11)
        self.assertEqual(result["code"], "B")
        self.assertEqual(result["tendency"], "rising")

    def test_falling_pressure(self):
        result = zambretti_forecast(1000, -0.5, 1)
        self.assertEqual(result["code"], "U")
        self.assertEqual(result["tendency"], "falling")

    def test_steady_pressure(self):
        result = zambretti_forecast(1015, 0.0, 7)
        self.assertEqual(result["code"], "E")
        self.assertEqual(result["tendency"], "steady")

    def test_summer_rising_correction(self):
        winter = zambretti_forecast(1010, 0.5, 1)
        summer = zambretti_forecast(1010, 0.5, 7)

        self.assertEqual(winter["code"], "F")
        self.assertEqual(summer["code"], "C")

    def test_summer_falling_correction(self):
        winter = zambretti_forecast(1010, -0.5, 1)
        summer = zambretti_forecast(1010, -0.5, 7)

        self.assertEqual(winter["code"], "O")
        self.assertEqual(summer["code"], "R")

    def test_steady_season_independence(self):
        winter = zambretti_forecast(1015, 0.0, 1)
        summer = zambretti_forecast(1015, 0.0, 7)

        self.assertEqual(winter["code"], summer["code"])

    def test_high_pressure_boundary(self):
        result = zambretti_forecast(1050, 0.5, 1)
        self.assertEqual(result["code"], "A")

    def test_low_pressure_boundary(self):
        result = zambretti_forecast(950, -0.5, 1)
        self.assertEqual(result["code"], "Z")

    def test_tendency_boundaries(self):
        for slope, expected in (
            (0.1, "rising"),
            (-0.1, "falling"),
            (0.09, "steady"),
            (-0.09, "steady"),
        ):
            with self.subTest(slope=slope):
                result = zambretti_forecast(
                    1015, slope, 1
                )
                self.assertEqual(
                    result["tendency"], expected
                )

    def test_invalid_pressure(self):
        for pressure in (949, 1051, float("nan")):
            with self.assertRaises(ValueError):
                zambretti_forecast(pressure, 0.0, 1)

    def test_invalid_slope(self):
        with self.assertRaises(ValueError):
            zambretti_forecast(1015, float("nan"), 1)

    def test_invalid_month(self):
        for month in (0, 13):
            with self.assertRaises(ValueError):
                zambretti_forecast(1015, 0.0, month)

    def test_experimental_flag(self):
        result = zambretti_forecast(1015, 0.0, 1)
        self.assertTrue(result["experimental"])

if __name__ == "__main__":
    unittest.main()
