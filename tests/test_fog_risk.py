import unittest

from vaporgrow.weather_intelligence import evaluate_fog_risk


class TestFogRisk(unittest.TestCase):

    def test_low_risk(self):
        result = evaluate_fog_risk(25, 50)
        self.assertEqual(result["risk"], "low")

    def test_elevated_risk(self):
        result = evaluate_fog_risk(20, 90)
        self.assertEqual(result["risk"], "elevated")

    def test_high_risk(self):
        result = evaluate_fog_risk(20, 95)
        self.assertEqual(result["risk"], "high")

    def test_near_saturation(self):
        result = evaluate_fog_risk(20, 99)
        self.assertEqual(
            result["risk"], "near_saturation"
        )

    def test_full_saturation(self):
        result = evaluate_fog_risk(20, 100)
        self.assertAlmostEqual(
            result["spread_c"], 0.0
        )
        self.assertAlmostEqual(
            result["hours_to_saturation"], 0.0
        )

    def test_approaching_saturation(self):
        result = evaluate_fog_risk(20, 95, -0.5)
        self.assertTrue(
            result["approaching_saturation"]
        )
        self.assertAlmostEqual(
            result["hours_to_saturation"],
            1.65,
            delta=0.1,
        )

    def test_moving_away_from_saturation(self):
        result = evaluate_fog_risk(20, 95, 0.5)
        self.assertFalse(
            result["approaching_saturation"]
        )
        self.assertIsNone(
            result["hours_to_saturation"]
        )

    def test_steady_conditions(self):
        result = evaluate_fog_risk(20, 95)
        self.assertIsNone(
            result["hours_to_saturation"]
        )

    def test_invalid_humidity(self):
        with self.assertRaises(ValueError):
            evaluate_fog_risk(20, 101)

    def test_invalid_trend(self):
        with self.assertRaises(ValueError):
            evaluate_fog_risk(
                20, 95, float("nan")
            )

    def test_experimental_flag(self):
        result = evaluate_fog_risk(20, 95)
        self.assertTrue(result["experimental"])


if __name__ == "__main__":
    unittest.main()
