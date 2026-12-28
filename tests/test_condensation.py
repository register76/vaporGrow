import unittest

from vaporgrow.weather_intelligence import condensation_risk


class TestCondensationRisk(unittest.TestCase):

    def test_low_risk(self):
        result = condensation_risk(20, 50)
        self.assertEqual(result["risk"], "low")

    def test_moderate_risk(self):
        result = condensation_risk(20, 85)
        self.assertEqual(result["risk"], "moderate")

    def test_elevated_risk(self):
        result = condensation_risk(20, 90)
        self.assertEqual(result["risk"], "elevated")

    def test_high_risk(self):
        result = condensation_risk(20, 97)
        self.assertEqual(result["risk"], "high")
        self.assertTrue(result["near_saturation_alert"])

    def test_saturation(self):
        result = condensation_risk(20, 100)
        self.assertAlmostEqual(
            result["dew_point_spread_c"], 0.0
        )
        self.assertTrue(result["near_saturation_alert"])

    def test_no_alert(self):
        result = condensation_risk(20, 60)
        self.assertFalse(result["near_saturation_alert"])

    def test_actual_vaporgrow_reading(self):
        result = condensation_risk(
            (69.4 - 32) * 5 / 9, 61.2
        )
        self.assertEqual(result["risk"], "low")

    def test_invalid_humidity(self):
        for rh in (-1, 0, 101, float("nan")):
            with self.assertRaises(ValueError):
                condensation_risk(20, rh)

    def test_invalid_temperature(self):
        for temp in (-50, 100, float("nan")):
            with self.assertRaises(ValueError):
                condensation_risk(temp, 80)

    def test_experimental_flag(self):
        result = condensation_risk(20, 80)
        self.assertTrue(result["experimental"])


if __name__ == "__main__":
    unittest.main()
