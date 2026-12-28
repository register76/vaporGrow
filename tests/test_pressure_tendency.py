import unittest

from vaporgrow.weather_intelligence import (
    pressure_tendency,
    validate_pressure_window,
)

class TestPressureTendency(unittest.TestCase):

    def test_rapidly_falling(self):
        self.assertEqual(
            pressure_tendency(-1.5),
            "rapidly_falling"
        )

    def test_falling(self):
        self.assertEqual(
            pressure_tendency(-0.3),
            "falling"
        )

    def test_steady(self):
        for slope in (-0.29, 0.0, 0.29):
            self.assertEqual(
                pressure_tendency(slope),
                "steady"
            )

    def test_rising(self):
        self.assertEqual(
            pressure_tendency(0.3),
            "rising"
        )

    def test_rapidly_rising(self):
        self.assertEqual(
            pressure_tendency(1.5),
            "rapidly_rising"
        )

    def test_actual_vaporgrow_trend(self):
        self.assertEqual(
            pressure_tendency(0.608),
            "rising"
        )

    def test_invalid_slope(self):
        with self.assertRaises(ValueError):
            pressure_tendency(float("nan"))

class TestPressureWindow(unittest.TestCase):

    def setUp(self):
        self.readings = [
            (t, 1013.0)
            for t in range(0, 3601, 300)
        ]

    def test_valid_window(self):
        self.assertTrue(
            validate_pressure_window(
                self.readings, 1, 3600
            )
        )

    def test_insufficient_samples(self):
        self.assertFalse(
            validate_pressure_window(
                [(0, 1013.0)], 1, 3600
            )
        )

    def test_insufficient_coverage(self):
        self.assertFalse(
            validate_pressure_window(
                self.readings[-4:], 1, 3600
            )
        )

    def test_stale_data(self):
        readings = [
            (t, 1013.0)
            for t in range(0, 2401, 300)
        ]
        self.assertFalse(
            validate_pressure_window(
                readings, 1, 3600
            )
        )

    def test_internal_gap(self):
        readings = [
            (t, p)
            for t, p in self.readings
            if not 900 <= t <= 2100
        ]
        self.assertFalse(
            validate_pressure_window(
                readings, 1, 3600
            )
        )

    def test_future_timestamp(self):
        self.assertFalse(
            validate_pressure_window(
                self.readings, 1, 3500
            )
        )

    def test_invalid_pressure(self):
        readings = self.readings.copy()
        readings[5] = (1500, float("nan"))

        self.assertFalse(
            validate_pressure_window(
                readings, 1, 3600
            )
        )

if __name__ == "__main__":
    unittest.main()
