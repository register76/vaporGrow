import unittest

from vaporgrow.weather_intelligence import (
    historical_dew_point_spread,
    estimate_saturation,
    validate_historical_window,
    analyze_saturation,
)


class TestHistoricalDewPointSpread(unittest.TestCase):

    def test_saturation(self):
        readings = [(0, 75.0, 100.0, 1015.0)]
        spreads = historical_dew_point_spread(readings)
        self.assertAlmostEqual(spreads[0][1], 0.0)

    def test_decreasing_spread(self):
        readings = [
            (0, 75.0, 70.0, 1015.0),
            (300, 74.0, 80.0, 1015.0),
            (600, 73.0, 90.0, 1015.0),
        ]
        spreads = historical_dew_point_spread(readings)

        self.assertGreater(spreads[0][1], spreads[1][1])
        self.assertGreater(spreads[1][1], spreads[2][1])

    def test_invalid_humidity(self):
        with self.assertRaises(ValueError):
            historical_dew_point_spread([
                (0, 75.0, 0.0, 1015.0)
            ])

    def test_invalid_temperature(self):
        with self.assertRaises(ValueError):
            historical_dew_point_spread([
                (0, 200.0, 70.0, 1015.0)
            ])

    def test_unsorted_readings(self):
        readings = [
            (300, 75.0, 70.0, 1015.0),
            (0, 75.0, 70.0, 1015.0),
        ]
        spreads = historical_dew_point_spread(readings)
        self.assertEqual(spreads[0][0], 0)

    def test_empty_readings(self):
        self.assertEqual(
            historical_dew_point_spread([]), []
        )


class TestSaturationEstimation(unittest.TestCase):

    def test_approaching_saturation(self):
        result = estimate_saturation(2.0, -1.0)

        self.assertEqual(
            result["tendency"],
            "approaching_saturation"
        )
        self.assertAlmostEqual(
            result["hours_to_saturation"], 2.0
        )

    def test_stable_conditions(self):
        result = estimate_saturation(2.0, 0.0)
        self.assertEqual(result["tendency"], "stable")
        self.assertIsNone(result["hours_to_saturation"])

    def test_moving_away(self):
        result = estimate_saturation(2.0, 1.0)
        self.assertEqual(
            result["tendency"],
            "moving_away_from_saturation"
        )
        self.assertIsNone(result["hours_to_saturation"])

    def test_already_saturated(self):
        result = estimate_saturation(0.0, 0.0)
        self.assertEqual(
            result["prediction_status"],
            "already_saturated"
        )
        self.assertEqual(result["hours_to_saturation"], 0.0)

    def test_prediction_horizon(self):
        result = estimate_saturation(4.0, -0.5)
        self.assertEqual(
            result["prediction_status"],
            "beyond_prediction_horizon"
        )
        self.assertIsNone(result["hours_to_saturation"])

    def test_prediction_horizon_boundary(self):
        result = estimate_saturation(3.0, -0.5)
        self.assertEqual(result["hours_to_saturation"], 6.0)

    def test_trend_threshold_boundary(self):
        for slope in (-0.05, 0.05):
            with self.subTest(slope=slope):
                result = estimate_saturation(2.0, slope)
                self.assertEqual(result["tendency"], "stable")

    def test_negative_spread(self):
        with self.assertRaises(ValueError):
            estimate_saturation(-1.0, -1.0)

    def test_nonfinite_input(self):
        with self.assertRaises(ValueError):
            estimate_saturation(2.0, float("nan"))

    def test_invalid_threshold(self):
        with self.assertRaises(ValueError):
            estimate_saturation(
                2.0, -1.0, trend_threshold=0
            )


class TestHistoricalWindow(unittest.TestCase):

    def setUp(self):
        self.readings = [
            (i * 300, 5.0 - i * 0.25)
            for i in range(13)
        ]

    def test_valid_window(self):
        result = validate_historical_window(
            self.readings, now=3600
        )
        self.assertTrue(result["data_valid"])
        self.assertEqual(result["sample_count"], 13)
        self.assertEqual(result["coverage_fraction"], 1.0)

    def test_stale_data(self):
        result = validate_historical_window(
            self.readings[:-3], now=3600
        )
        self.assertEqual(result["status"], "stale_data")

    def test_insufficient_samples(self):
        result = validate_historical_window(
            self.readings[-3:], now=3600
        )
        self.assertEqual(
            result["status"], "insufficient_data"
        )

    def test_internal_gap(self):
        readings = [
            r for i, r in enumerate(self.readings)
            if i not in (5, 6)
        ]
        result = validate_historical_window(
            readings, now=3600
        )
        self.assertEqual(result["status"], "data_gap")

    def test_duplicate_timestamp(self):
        result = validate_historical_window(
            self.readings + [self.readings[-1]],
            now=3600
        )
        self.assertEqual(
            result["status"], "duplicate_timestamp"
        )

    def test_future_timestamp(self):
        result = validate_historical_window(
            self.readings + [(3900, 1.0)],
            now=3600
        )
        self.assertEqual(
            result["status"], "future_timestamp"
        )

    def test_insufficient_coverage(self):
        result = validate_historical_window(
            self.readings[-10:], now=3600
        )
        self.assertEqual(
            result["status"], "insufficient_coverage"
        )

    def test_nonfinite_measurement(self):
        result = validate_historical_window(
            [(0, float("nan"))], now=3600
        )
        self.assertEqual(result["status"], "invalid_data")

    def test_invalid_parameters(self):
        with self.assertRaises(ValueError):
            validate_historical_window(
                self.readings, now=3600, window_hours=0
            )


class TestIntegratedSaturation(unittest.TestCase):

    def setUp(self):
        self.readings = [
            (
                i * 300,
                75.0 - 4.0 * i / 12,
                70.0 + 20.0 * i / 12,
                1015.0,
            )
            for i in range(13)
        ]

    def test_valid_analysis(self):
        result = analyze_saturation(
            self.readings, now=3600
        )
        self.assertTrue(result["data_valid"])
        self.assertEqual(result["status"], "ok")

    def test_saturation_prediction(self):
        result = analyze_saturation(
            self.readings, now=3600
        )
        self.assertAlmostEqual(
            result["saturation"]["hours_to_saturation"],
            0.419117,
            places=5
        )

    def test_fog_risk(self):
        result = analyze_saturation(
            self.readings, now=3600
        )
        self.assertEqual(result["fog"]["risk"], "elevated")

    def test_consistent_prediction(self):
        result = analyze_saturation(
            self.readings, now=3600
        )
        self.assertEqual(
            result["fog"]["hours_to_saturation"],
            result["saturation"]["hours_to_saturation"]
        )

    def test_insufficient_data(self):
        result = analyze_saturation(
            self.readings[-3:], now=3600
        )
        self.assertFalse(result["data_valid"])
        self.assertIsNone(result["saturation"])
        self.assertIsNone(result["fog"])

    def test_stale_data(self):
        result = analyze_saturation(
            self.readings[:-3], now=3600
        )
        self.assertEqual(result["status"], "stale_data")

    def test_stable_conditions(self):
        readings = [
            (i * 300, 75.0, 70.0, 1015.0)
            for i in range(13)
        ]
        result = analyze_saturation(readings, now=3600)
        self.assertEqual(
            result["saturation"]["tendency"], "stable"
        )
        self.assertIsNone(
            result["saturation"]["hours_to_saturation"]
        )

    def test_experimental_flag(self):
        result = analyze_saturation(
            self.readings, now=3600
        )
        self.assertTrue(result["experimental"])


if __name__ == "__main__":
    unittest.main()
