import unittest

from vaporgrow.weather_intelligence import analyze_atmospheric_change


class TestHistoricalAtmosphericChange(unittest.TestCase):

    def setUp(self):
        self.readings = [
            (i * 300, 80.0 - i, 60 + 2 * i, 1015 + 0.3 * i)
            for i in range(7)
        ]

    def test_valid_window(self):
        result = analyze_atmospheric_change(
            self.readings, now=1800
        )
        self.assertEqual(result["status"], "ok")
        self.assertTrue(result["data_valid"])
        self.assertEqual(result["sample_count"], 7)

    def test_outflow_detection(self):
        result = analyze_atmospheric_change(
            self.readings, now=1800
        )
        self.assertEqual(
            result["analysis"]["classification"],
            "possible_outflow_or_front"
        )

    def test_calculated_slopes(self):
        result = analyze_atmospheric_change(
            self.readings, now=1800
        )
        analysis = result["analysis"]

        self.assertAlmostEqual(
            analysis["pressure_slope_hpa_hr"], 3.6
        )
        self.assertAlmostEqual(
            analysis["temperature_slope_f_hr"], -12.0
        )
        self.assertAlmostEqual(
            analysis["humidity_slope_pct_hr"], 24.0
        )

    def test_stable_conditions(self):
        readings = [
            (i * 300, 75.0, 60.0, 1015.0)
            for i in range(7)
        ]
        result = analyze_atmospheric_change(
            readings, now=1800
        )
        self.assertEqual(
            result["analysis"]["classification"],
            "no_rapid_change"
        )

    def test_insufficient_samples(self):
        result = analyze_atmospheric_change(
            self.readings[-3:], now=1800
        )
        self.assertFalse(result["data_valid"])
        self.assertIsNone(result["analysis"])

    def test_insufficient_coverage(self):
        result = analyze_atmospheric_change(
            self.readings[-5:], now=1800
        )
        self.assertEqual(
            result["status"], "insufficient_coverage"
        )

    def test_internal_data_gap(self):
        readings = [
            self.readings[i]
            for i in (0, 1, 4, 5, 6)
        ]
        result = analyze_atmospheric_change(
            readings, now=1800
        )
        self.assertEqual(result["status"], "data_gap")

    def test_future_timestamp(self):
        result = analyze_atmospheric_change(
            self.readings, now=1700
        )
        self.assertEqual(result["status"], "invalid_data")

    def test_duplicate_timestamp(self):
        readings = self.readings + [self.readings[-1]]
        result = analyze_atmospheric_change(
            readings, now=1800
        )
        self.assertEqual(result["status"], "invalid_data")

    def test_invalid_humidity(self):
        readings = self.readings.copy()
        readings[-1] = (1800, 74, 110, 1016.8)

        result = analyze_atmospheric_change(
            readings, now=1800
        )
        self.assertEqual(result["status"], "invalid_data")

    def test_nonfinite_measurement(self):
        readings = self.readings.copy()
        readings[-1] = (1800, float("nan"), 72, 1016.8)

        result = analyze_atmospheric_change(
            readings, now=1800
        )
        self.assertEqual(result["status"], "invalid_data")

    def test_unsorted_readings(self):
        result = analyze_atmospheric_change(
            list(reversed(self.readings)), now=1800
        )
        self.assertTrue(result["data_valid"])

    def test_empty_readings(self):
        result = analyze_atmospheric_change([], now=1800)
        self.assertFalse(result["data_valid"])
        self.assertIsNone(result["analysis"])

    def test_invalid_window(self):
        with self.assertRaises(ValueError):
            analyze_atmospheric_change(
                self.readings, now=1800, window_hours=0
            )

    def test_experimental_flag(self):
        result = analyze_atmospheric_change(
            self.readings, now=1800
        )
        self.assertTrue(result["experimental"])


if __name__ == "__main__":
    unittest.main()
