import unittest

from vaporgrow.weather_intelligence import pressure_trend

class TestPressureTrend(unittest.TestCase):

    def test_falling_pressure(self):
        readings = [
            (0, 1018.0),
            (3600, 1017.0),
            (7200, 1016.0),
        ]
        self.assertAlmostEqual(
            pressure_trend(readings), -1.0
        )

    def test_rising_pressure(self):
        readings = [
            (0, 1010.0),
            (3600, 1012.0),
            (7200, 1014.0),
        ]
        self.assertAlmostEqual(
            pressure_trend(readings), 2.0
        )

    def test_steady_pressure(self):
        readings = [
            (0, 1013.0),
            (3600, 1013.0),
            (7200, 1013.0),
        ]
        self.assertAlmostEqual(
            pressure_trend(readings), 0.0
        )

    def test_irregular_intervals(self):
        readings = [
            (0, 1018.0),
            (1800, 1017.5),
            (7200, 1016.0),
        ]
        self.assertAlmostEqual(
            pressure_trend(readings), -1.0
        )

    def test_noisy_pressure(self):
        readings = [
            (0, 1018.0),
            (3600, 1017.2),
            (7200, 1015.8),
            (10800, 1015.0),
        ]
        self.assertAlmostEqual(
            pressure_trend(readings),
            -1.0,
            delta=0.1,
        )

    def test_unix_timestamps(self):
        t0 = 1795734000

        readings = [
            (t0, 1018.0),
            (t0 + 3600, 1017.0),
            (t0 + 7200, 1016.0),
        ]
        self.assertAlmostEqual(
            pressure_trend(readings), -1.0
        )

    def test_insufficient_data(self):
        with self.assertRaises(ValueError):
            pressure_trend([(0, 1013.0)])

    def test_identical_timestamps(self):
        with self.assertRaises(ValueError):
            pressure_trend([
                (0, 1013.0),
                (0, 1014.0),
            ])

    def test_invalid_measurement(self):
        with self.assertRaises(ValueError):
            pressure_trend([
                (0, 1013.0),
                (3600, float("nan")),
            ])

if __name__ == "__main__":
    unittest.main()
