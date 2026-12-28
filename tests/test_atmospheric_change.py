import unittest

from vaporgrow.weather_intelligence import detect_atmospheric_change


class TestAtmosphericChange(unittest.TestCase):

    def test_stable_conditions(self):
        result = detect_atmospheric_change(0.1, 0.2, 0.5)
        self.assertEqual(
            result["classification"],
            "no_rapid_change"
        )
        self.assertEqual(result["indicators"], [])

    def test_rapid_pressure_fall(self):
        result = detect_atmospheric_change(-2.5, 0, 0)
        self.assertEqual(
            result["classification"],
            "rapid_pressure_decline"
        )
        self.assertIn(
            "rapid_pressure_fall", result["indicators"]
        )

    def test_rapid_pressure_rise(self):
        result = detect_atmospheric_change(2.5, 0, 0)
        self.assertIn(
            "rapid_pressure_rise", result["indicators"]
        )

    def test_rapid_cooling(self):
        result = detect_atmospheric_change(0, -8, 0)
        self.assertIn(
            "rapid_cooling", result["indicators"]
        )

    def test_rapid_humidity_rise(self):
        result = detect_atmospheric_change(0, 0, 12)
        self.assertIn(
            "rapid_humidity_rise", result["indicators"]
        )

    def test_possible_outflow(self):
        result = detect_atmospheric_change(3.2, -9.5, 14)
        self.assertEqual(
            result["classification"],
            "possible_outflow_or_front"
        )
        self.assertEqual(len(result["indicators"]), 3)

    def test_outflow_without_humidity_rise(self):
        result = detect_atmospheric_change(3, -8, -2)
        self.assertEqual(
            result["classification"],
            "possible_outflow_or_front"
        )

    def test_threshold_boundaries(self):
        result = detect_atmospheric_change(2, -6, 10)
        self.assertEqual(len(result["indicators"]), 3)

    def test_pressure_fall_boundary(self):
        result = detect_atmospheric_change(-2, 0, 0)
        self.assertIn(
            "rapid_pressure_fall", result["indicators"]
        )

    def test_below_thresholds(self):
        result = detect_atmospheric_change(1.99, -5.99, 9.99)
        self.assertEqual(result["indicators"], [])

    def test_custom_thresholds(self):
        result = detect_atmospheric_change(
            1.5, -4, 6,
            pressure_threshold=1,
            temperature_threshold=3,
            humidity_threshold=5,
        )
        self.assertEqual(len(result["indicators"]), 3)

    def test_invalid_input(self):
        with self.assertRaises(ValueError):
            detect_atmospheric_change(float("nan"), 0, 0)

    def test_infinite_input(self):
        with self.assertRaises(ValueError):
            detect_atmospheric_change(0, float("inf"), 0)

    def test_invalid_threshold(self):
        with self.assertRaises(ValueError):
            detect_atmospheric_change(
                0, 0, 0,
                pressure_threshold=0
            )

    def test_experimental_flag(self):
        result = detect_atmospheric_change(0, 0, 0)
        self.assertTrue(result["experimental"])


if __name__ == "__main__":
    unittest.main()
