import math
import random
import unittest

from vaporgrow.weather_intelligence import (
    atmospheric_tide_basis,
    least_squares_qr,
    fit_atmospheric_tides,
    characterize_harmonic,
    characterize_atmospheric_tides,
    evaluate_atmospheric_tides,
    compensate_atmospheric_pressure,
    compensate_pressure_history,
    regression_fit_metrics,
    assess_atmospheric_tide_model,
    linear_trend,
)


START = 1800000000.0
REFERENCE = START + 84 * 3600


def synthetic_readings(
    noise=0.0,
    start=START,
    count=2017,
    seed=42,
):
    rng = random.Random(seed)
    readings = []

    for i in range(count):
        timestamp = start + i * 300
        t = (timestamp - REFERENCE) / 3600

        pressure = (
            1018.0
            - 0.025 * t
            + 0.4 * math.cos(2 * math.pi * t / 24)
            + 0.3 * math.sin(2 * math.pi * t / 24)
            + 0.8 * math.cos(2 * math.pi * t / 12)
            + 0.6 * math.sin(2 * math.pi * t / 12)
            + rng.gauss(0.0, noise)
        )

        readings.append((timestamp, pressure))

    return readings


class TestAtmosphericTideBasis(unittest.TestCase):

    def test_basis_length(self):
        self.assertEqual(
            len(atmospheric_tide_basis(0)), 6
        )

    def test_reference_basis(self):
        self.assertEqual(
            atmospheric_tide_basis(0),
            [1.0, 0.0, 1.0, 0.0, 1.0, 0.0],
        )

    def test_diurnal_periodicity(self):
        a = atmospheric_tide_basis(3)
        b = atmospheric_tide_basis(27)

        for i in range(2, 6):
            self.assertAlmostEqual(a[i], b[i])

    def test_semidiurnal_periodicity(self):
        a = atmospheric_tide_basis(3)
        b = atmospheric_tide_basis(15)

        self.assertAlmostEqual(a[4], b[4])
        self.assertAlmostEqual(a[5], b[5])

    def test_negative_elapsed_time(self):
        basis = atmospheric_tide_basis(-6)

        self.assertAlmostEqual(basis[3], -1.0)
        self.assertAlmostEqual(basis[4], -1.0)

    def test_nonfinite_time(self):
        with self.assertRaises(ValueError):
            atmospheric_tide_basis(float("nan"))


class TestLeastSquaresQR(unittest.TestCase):

    def test_exact_solution(self):
        matrix = [[1.0, x] for x in range(10)]
        observed = [5.0 + 2.0 * x for x in range(10)]

        result = least_squares_qr(matrix, observed)

        self.assertAlmostEqual(result[0], 5.0)
        self.assertAlmostEqual(result[1], 2.0)

    def test_noisy_solution(self):
        result = least_squares_qr(
            [[1, 0], [1, 1], [1, 2]],
            [6, 5, 10],
        )

        self.assertAlmostEqual(result[0], 5.0)
        self.assertAlmostEqual(result[1], 2.0)

    def test_rank_deficiency(self):
        with self.assertRaises(ValueError):
            least_squares_qr(
                [[1, 2], [2, 4], [3, 6]],
                [1, 2, 3],
            )

    def test_underdetermined_system(self):
        with self.assertRaises(ValueError):
            least_squares_qr(
                [[1, 2, 3], [4, 5, 6]],
                [1, 2],
            )

    def test_empty_matrix(self):
        with self.assertRaises(ValueError):
            least_squares_qr([], [])

    def test_inconsistent_dimensions(self):
        with self.assertRaises(ValueError):
            least_squares_qr(
                [[1, 2], [1]],
                [1, 2],
            )

    def test_observation_count(self):
        with self.assertRaises(ValueError):
            least_squares_qr(
                [[1], [2]],
                [1],
            )

    def test_nonfinite_input(self):
        with self.assertRaises(ValueError):
            least_squares_qr(
                [[float("nan")]],
                [1],
            )

    def test_input_preservation(self):
        matrix = [[1, 0], [1, 1], [1, 2]]
        observed = [5, 7, 9]

        least_squares_qr(matrix, observed)

        self.assertEqual(
            matrix,
            [[1, 0], [1, 1], [1, 2]],
        )
        self.assertEqual(observed, [5, 7, 9])


class TestAtmosphericTideFit(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.readings = synthetic_readings()
        cls.model = fit_atmospheric_tides(cls.readings)

    def test_baseline(self):
        self.assertAlmostEqual(
            self.model["baseline_pressure_hpa"],
            1018.0,
            places=8,
        )

    def test_pressure_trend(self):
        self.assertAlmostEqual(
            self.model["pressure_trend_hpa_hr"],
            -0.025,
            places=8,
        )

    def test_diurnal_coefficients(self):
        self.assertAlmostEqual(
            self.model["cosine_24h"], 0.4
        )
        self.assertAlmostEqual(
            self.model["sine_24h"], 0.3
        )

    def test_semidiurnal_coefficients(self):
        self.assertAlmostEqual(
            self.model["cosine_12h"], 0.8
        )
        self.assertAlmostEqual(
            self.model["sine_12h"], 0.6
        )

    def test_training_metadata(self):
        self.assertEqual(
            self.model["sample_count"], 2017
        )
        self.assertEqual(
            self.model["training_duration_hours"], 168
        )
        self.assertEqual(
            self.model["reference_timestamp"], REFERENCE
        )
        self.assertEqual(
            self.model["time_scale_hours"], 84
        )

    def test_insufficient_samples(self):
        with self.assertRaises(ValueError):
            fit_atmospheric_tides(self.readings[:3])

    def test_insufficient_duration(self):
        with self.assertRaises(ValueError):
            fit_atmospheric_tides(self.readings[:100])

    def test_duplicate_timestamp(self):
        with self.assertRaises(ValueError):
            fit_atmospheric_tides(
                self.readings + [self.readings[0]]
            )

    def test_invalid_pressure(self):
        readings = self.readings.copy()
        readings[0] = (START, 2000)

        with self.assertRaises(ValueError):
            fit_atmospheric_tides(readings)

    def test_unsorted_measurements(self):
        model = fit_atmospheric_tides(
            list(reversed(self.readings))
        )

        self.assertAlmostEqual(
            model["cosine_24h"], 0.4
        )

    def test_experimental_flag(self):
        self.assertTrue(self.model["experimental"])


class TestHarmonicCharacterization(unittest.TestCase):

    def test_amplitude(self):
        result = characterize_harmonic(0.4, 0.3, 24)

        self.assertAlmostEqual(
            result["amplitude_hpa"], 0.5
        )
        self.assertAlmostEqual(
            result["peak_to_peak_hpa"], 1.0
        )

    def test_phase(self):
        result = characterize_harmonic(0.4, 0.3, 24)

        self.assertAlmostEqual(
            result["phase_degrees"],
            36.86989764584402,
        )

    def test_peak_timing(self):
        result = characterize_harmonic(0, 1, 24)

        self.assertAlmostEqual(
            result["peak_offset_hours"], 6
        )
        self.assertAlmostEqual(
            result["trough_offset_hours"], 18
        )

    def test_negative_phase(self):
        result = characterize_harmonic(0, -1, 24)

        self.assertAlmostEqual(
            result["phase_degrees"], 270
        )

    def test_zero_amplitude(self):
        result = characterize_harmonic(0, 0, 24)

        self.assertEqual(result["amplitude_hpa"], 0)
        self.assertIsNone(result["phase_degrees"])
        self.assertIsNone(result["peak_offset_hours"])

    def test_invalid_period(self):
        with self.assertRaises(ValueError):
            characterize_harmonic(1, 1, 0)

    def test_combined_characterization(self):
        model = fit_atmospheric_tides(
            synthetic_readings()
        )

        result = characterize_atmospheric_tides(model)

        self.assertAlmostEqual(
            result["combined_amplitude_upper_bound_hpa"],
            1.5,
        )


class TestPressureCompensation(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.readings = synthetic_readings()
        cls.model = fit_atmospheric_tides(cls.readings)

    def test_tide_reconstruction(self):
        result = evaluate_atmospheric_tides(
            self.model, REFERENCE
        )

        self.assertAlmostEqual(
            result["diurnal_hpa"], 0.4
        )
        self.assertAlmostEqual(
            result["semidiurnal_hpa"], 0.8
        )
        self.assertAlmostEqual(
            result["combined_tide_hpa"], 1.2
        )

    def test_single_compensation(self):
        result = compensate_atmospheric_pressure(
            self.model, REFERENCE, 1019.2
        )

        self.assertAlmostEqual(
            result["compensated_pressure_hpa"],
            1018.0,
        )

    def test_history_compensation(self):
        result = compensate_pressure_history(
            self.model, self.readings
        )

        self.assertEqual(len(result), 2017)

        for timestamp, pressure in result:
            hours = (timestamp - REFERENCE) / 3600
            expected = 1018.0 - 0.025 * hours

            self.assertAlmostEqual(
                pressure, expected, places=8
            )

    def test_trend_preservation(self):
        result = compensate_pressure_history(
            self.model, self.readings
        )

        self.assertAlmostEqual(
            linear_trend(result), -0.025
        )

    def test_invalid_pressure(self):
        with self.assertRaises(ValueError):
            compensate_atmospheric_pressure(
                self.model, REFERENCE, 2000
            )

    def test_input_preservation(self):
        original = self.readings.copy()

        compensate_pressure_history(
            self.model, self.readings
        )

        self.assertEqual(self.readings, original)

    def test_independent_validation_window(self):
        validation = synthetic_readings(
            start=START + 169 * 3600,
            count=289,
        )

        result = compensate_pressure_history(
            self.model, validation
        )

        for timestamp, pressure in result:
            hours = (timestamp - REFERENCE) / 3600

            self.assertAlmostEqual(
                pressure,
                1018.0 - 0.025 * hours,
                places=8,
            )


class TestAtmosphericModelQuality(unittest.TestCase):

    def test_perfect_fit(self):
        result = regression_fit_metrics(
            [1, 2, 3], [1, 2, 3], 2
        )

        self.assertEqual(result["rmse"], 0)
        self.assertEqual(result["r_squared"], 1)

    def test_known_residuals(self):
        result = regression_fit_metrics(
            [1, 2, 3], [0, 2, 4], 1
        )

        self.assertAlmostEqual(
            result["rmse"], math.sqrt(2 / 3)
        )
        self.assertAlmostEqual(
            result["mae"], 2 / 3
        )
        self.assertAlmostEqual(
            result["mean_residual"], 0
        )

    def test_constant_observations(self):
        result = regression_fit_metrics(
            [5, 5, 5], [5, 5, 5], 1
        )

        self.assertIsNone(result["r_squared"])
        self.assertIsNone(
            result["adjusted_r_squared"]
        )

    def test_mismatched_observations(self):
        with self.assertRaises(ValueError):
            regression_fit_metrics(
                [1, 2], [1], 1
            )

    def test_noisy_harmonic_model(self):
        readings = synthetic_readings(noise=0.05)
        model = fit_atmospheric_tides(readings)

        result = assess_atmospheric_tide_model(
            model, readings
        )

        self.assertTrue(
            result["harmonic_model_better_fit"]
        )

        self.assertGreater(
            result["rmse_improvement_pct"], 90
        )

        rmse = result["harmonic_model"]["rmse"]

        self.assertGreater(rmse, 0.04)
        self.assertLess(rmse, 0.06)

    def test_adjusted_r_squared(self):
        readings = synthetic_readings(noise=0.05)
        model = fit_atmospheric_tides(readings)

        result = assess_atmospheric_tide_model(
            model, readings
        )

        self.assertGreater(
            result["harmonic_model"]["adjusted_r_squared"],
            result["linear_model"]["adjusted_r_squared"],
        )


if __name__ == "__main__":
    unittest.main()
