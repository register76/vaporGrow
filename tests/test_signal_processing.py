import math
import random
import unittest

from vaporgrow.signal_processing import (
    analyze_sampling_intervals,
    resample_time_series,
    analyze_data_continuity,
    extract_contiguous_signals,
    estimate_measurement_noise,
    moving_average,
    detrend_linear,
    detrend_moving_average,
    autocorrelation,
    find_autocorrelation_peaks,
    discrete_fourier_spectrum,
    find_spectral_peaks,
    detect_dominant_oscillations,
    pearson_correlation,
    cross_correlation,
    correlation_matrix,
    assess_signal_quality,
    assess_environmental_telemetry,
)

from vaporgrow.weather_intelligence import (
    saturation_vapor_pressure,
)


START = 1800000000.0
INTERVAL = 300


def make_readings(values):

    return [
        (START + i * INTERVAL, value)
        for i, value in enumerate(values)
    ]


def make_oscillation(
    count=288,
    amplitude=0.5,
    period_samples=8,
):

    return [
        amplitude * math.cos(
            2 * math.pi * i / period_samples
        )
        for i in range(count)
    ]


def make_environmental_readings(count=288):

    rng = random.Random(42)

    vapor_pressure = saturation_vapor_pressure(
        (60.0 - 32.0) * 5.0 / 9.0
    )

    readings = []

    for i in range(count):

        temperature = (
            75.0
            + 0.5 * math.cos(
                2 * math.pi * i / 8
            )
        )

        temperature_c = (
            (temperature - 32.0) * 5.0 / 9.0
        )

        humidity = (
            100.0 * vapor_pressure
            / saturation_vapor_pressure(
                temperature_c
            )
        )

        pressure = (
            1015.0 + rng.gauss(0, 0.05)
        )

        readings.append((
            START + i * INTERVAL,
            temperature,
            humidity,
            pressure,
        ))

    return readings


class TestSamplingIntervals(unittest.TestCase):

    def test_uniform_sampling(self):

        timestamps = [
            START + i * 300
            for i in range(20)
        ]

        result = analyze_sampling_intervals(
            timestamps
        )

        self.assertEqual(
            result["mean_interval_seconds"], 300
        )

        self.assertEqual(
            result["nominal_interval_fraction"], 1
        )

        self.assertEqual(result["gap_count"], 0)

    def test_sampling_gap(self):

        result = analyze_sampling_intervals([
            START,
            START + 300,
            START + 1200,
        ])

        self.assertEqual(result["gap_count"], 1)

    def test_duplicate_timestamp(self):

        with self.assertRaises(ValueError):

            analyze_sampling_intervals([
                START, START
            ])

    def test_invalid_interval(self):

        with self.assertRaises(ValueError):

            analyze_sampling_intervals(
                [START, START + 300],
                nominal_interval=0,
            )


class TestResampling(unittest.TestCase):

    def test_bin_averaging(self):

        result = resample_time_series([
            (START + 15, 74.0),
            (START + 90, 76.0),
        ])

        self.assertEqual(result["bin_count"], 1)

        self.assertAlmostEqual(
            result["bins"][0]["value"], 75.0
        )

    def test_missing_bin_preserved(self):

        result = resample_time_series([
            (START, 74.0),
            (START + 600, 75.0),
        ])

        self.assertEqual(
            result["missing_bin_count"], 1
        )

        self.assertIsNone(
            result["bins"][1]["value"]
        )

    def test_empty_readings(self):

        with self.assertRaises(ValueError):

            resample_time_series([])

    def test_nonfinite_measurement(self):

        with self.assertRaises(ValueError):

            resample_time_series([
                (START, float("nan"))
            ])


class TestContinuity(unittest.TestCase):

    def test_contiguous_signal(self):

        result = analyze_data_continuity(
            resample_time_series(
                make_readings([1, 2, 3, 4])
            )
        )

        self.assertEqual(result["segment_count"], 1)
        self.assertEqual(result["gap_count"], 0)

    def test_gap_detection(self):

        readings = [
            (START + i * 300, float(i))
            for i in [0, 1, 2, 5, 6, 7, 8]
        ]

        result = analyze_data_continuity(
            resample_time_series(readings)
        )

        self.assertEqual(result["segment_count"], 2)
        self.assertEqual(result["gap_count"], 1)

        self.assertEqual(
            result["longest_segment"]["bin_count"],
            4,
        )

    def test_segment_extraction(self):

        readings = [
            (START + i * 300, float(i))
            for i in [0, 1, 2, 5, 6, 7, 8]
        ]

        signals = extract_contiguous_signals(
            resample_time_series(readings),
            minimum_samples=4,
        )

        self.assertEqual(len(signals), 1)
        self.assertEqual(len(signals[0]), 4)


class TestMeasurementNoise(unittest.TestCase):

    def test_constant_signal(self):

        result = estimate_measurement_noise(
            [75.0] * 100
        )

        self.assertEqual(
            result["robust_noise_stddev"], 0
        )

    def test_linear_signal(self):

        result = estimate_measurement_noise([
            75.0 + 0.01 * i
            for i in range(100)
        ])

        self.assertLess(
            result["conventional_noise_stddev"],
            1e-9,
        )

    def test_gaussian_noise(self):

        rng = random.Random(42)

        values = [
            rng.gauss(0, 0.05)
            for _ in range(2000)
        ]

        result = estimate_measurement_noise(values)

        self.assertAlmostEqual(
            result["robust_noise_stddev"],
            0.05,
            delta=0.01,
        )

    def test_outlier_resistance(self):

        rng = random.Random(42)

        values = [
            rng.gauss(0, 0.05)
            for _ in range(2000)
        ]

        baseline = estimate_measurement_noise(
            values
        )

        values[1000] += 5

        result = estimate_measurement_noise(
            values
        )

        self.assertGreater(
            result["conventional_noise_stddev"],
            0.10,
        )

        self.assertAlmostEqual(
            result["robust_noise_stddev"],
            baseline["robust_noise_stddev"],
            delta=0.005,
        )

    def test_insufficient_samples(self):

        with self.assertRaises(ValueError):

            estimate_measurement_noise([1, 2])


class TestFiltering(unittest.TestCase):

    def test_trailing_average(self):

        self.assertEqual(
            moving_average([1, 2, 3, 4, 5], 3),
            [None, None, 2, 3, 4],
        )

    def test_centered_average(self):

        self.assertEqual(
            moving_average(
                [1, 2, 3, 4, 5],
                3,
                centered=True,
            ),
            [None, 2, 3, 4, None],
        )

    def test_invalid_centered_window(self):

        with self.assertRaises(ValueError):

            moving_average(
                [1, 2, 3, 4],
                2,
                centered=True,
            )

    def test_linear_detrending(self):

        result = detrend_linear(
            make_readings([
                75 + 0.1 * i
                for i in range(100)
            ])
        )

        self.assertAlmostEqual(
            result["slope_per_hour"], 1.2
        )

        self.assertLess(
            result["residual_stddev"], 1e-9
        )

    def test_oscillation_preservation(self):

        values = [
            75 + 0.01 * i + value
            for i, value in enumerate(
                make_oscillation()
            )
        ]

        result = detrend_linear(
            make_readings(values)
        )

        self.assertAlmostEqual(
            result["residual_stddev"],
            0.5 / math.sqrt(2),
            delta=0.005,
        )

    def test_moving_average_detrending(self):

        result = detrend_moving_average(
            [1, 2, 3, 4, 5], 3
        )

        self.assertEqual(
            result["residuals"],
            [None, 0, 0, 0, None],
        )


class TestAutocorrelation(unittest.TestCase):

    def test_zero_lag(self):

        result = autocorrelation(
            make_oscillation(),
            max_lag=48,
        )

        self.assertAlmostEqual(
            result["correlations"][0]["correlation"],
            1.0,
        )

    def test_period_detection(self):

        result = autocorrelation(
            make_oscillation(),
            max_lag=48,
        )

        peaks = find_autocorrelation_peaks(
            result
        )

        self.assertEqual(
            peaks[0]["lag_samples"], 8
        )

        self.assertEqual(
            peaks[0]["period_minutes"], 40
        )

    def test_constant_signal(self):

        result = autocorrelation(
            [75.0] * 100,
            max_lag=10,
        )

        self.assertEqual(
            result["status"],
            "constant_signal",
        )

        self.assertEqual(
            find_autocorrelation_peaks(result),
            [],
        )

    def test_invalid_lag(self):

        with self.assertRaises(ValueError):

            autocorrelation(
                [1, 2, 3],
                max_lag=3,
            )


class TestFourierSpectrum(unittest.TestCase):

    def test_frequency_and_amplitude(self):

        result = discrete_fourier_spectrum(
            make_oscillation()
        )

        peak = max(
            result["spectrum"][1:],
            key=lambda item: item["power"],
        )

        self.assertEqual(
            peak["frequency_bin"], 36
        )

        self.assertAlmostEqual(
            peak["period_minutes"], 40
        )

        self.assertAlmostEqual(
            peak["amplitude"], 0.5
        )

    def test_parseval_conservation(self):

        result = discrete_fourier_spectrum(
            make_oscillation()
        )

        self.assertAlmostEqual(
            result["signal_mean_square"],
            result["total_spectral_power"],
        )

    def test_constant_signal(self):

        result = discrete_fourier_spectrum(
            [75.0] * 32
        )

        self.assertEqual(
            result["total_spectral_power"], 0
        )

    def test_nyquist_normalization(self):

        result = discrete_fourier_spectrum([
            0.5 * (-1)**i
            for i in range(32)
        ])

        peak = result["spectrum"][-1]

        self.assertAlmostEqual(
            peak["amplitude"], 0.5
        )

        self.assertAlmostEqual(
            peak["power"], 0.25
        )

    def test_spectral_peak_detection(self):

        result = discrete_fourier_spectrum(
            make_oscillation()
        )

        peaks = find_spectral_peaks(result)

        self.assertAlmostEqual(
            peaks[0]["period_minutes"], 40
        )

    def test_odd_length_parseval(self):

        result = discrete_fourier_spectrum(
            make_oscillation(count=101)
        )

        self.assertAlmostEqual(
            result["signal_mean_square"],
            result["total_spectral_power"],
        )

    def test_dc_normalization(self):

        result = discrete_fourier_spectrum(
            [75.0] * 32,
            remove_mean=False,
        )

        self.assertAlmostEqual(
            result["spectrum"][0]["amplitude"],
            75.0,
        )

        self.assertAlmostEqual(
            result["total_spectral_power"],
            75.0**2,
        )

    def test_sample_limit(self):

        with self.assertRaises(ValueError):

            discrete_fourier_spectrum(
                [1.0] * 100,
                max_samples=50,
            )


class TestOscillationDetection(unittest.TestCase):

    def test_noisy_oscillation(self):

        rng = random.Random(42)

        values = [
            75 + 0.01 * i + value
            + rng.gauss(0, 0.05)
            for i, value in enumerate(
                make_oscillation()
            )
        ]

        result = detect_dominant_oscillations(
            make_readings(values)
        )

        self.assertEqual(
            result["status"],
            "oscillation_detected",
        )

        dominant = result["dominant_oscillation"]

        self.assertAlmostEqual(
            dominant["period_minutes"], 40
        )

        self.assertTrue(
            dominant["autocorrelation_corroborated"]
        )

    def test_random_noise(self):

        rng = random.Random(42)

        result = detect_dominant_oscillations(
            make_readings([
                rng.gauss(0, 0.05)
                for _ in range(288)
            ])
        )

        self.assertEqual(
            result["status"],
            "no_dominant_oscillation",
        )

    def test_linear_signal(self):

        result = detect_dominant_oscillations(
            make_readings([
                75 + 0.01 * i
                for i in range(288)
            ])
        )

        self.assertEqual(
            result["status"],
            "constant_or_linear_signal",
        )

    def test_insufficient_data(self):

        result = detect_dominant_oscillations(
            make_readings([1.0] * 20)
        )

        self.assertEqual(
            result["status"],
            "insufficient_data",
        )

    def test_nonuniform_sampling(self):

        readings = make_readings(
            make_oscillation()
        )

        timestamp, value = readings[100]

        readings[100] = (
            timestamp + 10, value
        )

        with self.assertRaises(ValueError):

            detect_dominant_oscillations(
                readings
            )


class TestCorrelation(unittest.TestCase):

    def test_positive_correlation(self):

        self.assertAlmostEqual(
            pearson_correlation(
                [1, 2, 3],
                [2, 4, 6],
            ),
            1.0,
        )

    def test_negative_correlation(self):

        self.assertAlmostEqual(
            pearson_correlation(
                [1, 2, 3],
                [6, 4, 2],
            ),
            -1.0,
        )

    def test_constant_signal(self):

        self.assertIsNone(
            pearson_correlation(
                [1, 2, 3],
                [5, 5, 5],
            )
        )

    def test_positive_delay(self):

        rng = random.Random(42)

        source = [
            rng.gauss(0, 1)
            for _ in range(288)
        ]

        delayed = [0.0] * 3 + source[:-3]

        result = cross_correlation(
            source, delayed, max_lag=12
        )

        self.assertEqual(
            result["strongest_correlation"]
            ["lag_samples"],
            3,
        )

    def test_negative_delay(self):

        rng = random.Random(42)

        source = [
            rng.gauss(0, 1)
            for _ in range(288)
        ]

        delayed = [0.0] * 3 + source[:-3]

        result = cross_correlation(
            delayed, source, max_lag=12
        )

        self.assertEqual(
            result["strongest_correlation"]
            ["lag_samples"],
            -3,
        )

    def test_correlation_matrix(self):

        result = correlation_matrix({
            "x": [1, 2, 3],
            "y": [6, 4, 2],
        })

        self.assertAlmostEqual(
            result["matrix"]["x"]["y"], -1
        )

        self.assertAlmostEqual(
            result["matrix"]["x"]["y"],
            result["matrix"]["y"]["x"],
        )

    def test_length_mismatch(self):

        with self.assertRaises(ValueError):

            pearson_correlation(
                [1, 2, 3],
                [1, 2],
            )


class TestTelemetryAssessment(unittest.TestCase):

    def test_excellent_quality(self):

        result = assess_signal_quality(
            make_readings(make_oscillation())
        )

        self.assertEqual(result["status"], "ok")

        self.assertEqual(
            result["quality"], "excellent"
        )

    def test_gapped_signal(self):

        readings = [
            (START + i * 300, float(i))
            for i in range(288)
            if not 100 <= i < 120
        ]

        result = assess_signal_quality(readings)

        self.assertEqual(result["quality"], "fair")

        self.assertEqual(
            result["analysis_sample_count"], 168
        )

    def test_empty_signal(self):

        result = assess_signal_quality([])

        self.assertEqual(
            result["status"], "insufficient_data"
        )

    def test_analysis_truncation(self):

        result = assess_signal_quality(
            make_readings(make_oscillation()),
            maximum_analysis_samples=100,
        )

        self.assertTrue(
            result["analysis_truncated"]
        )

        self.assertEqual(
            result["analysis_sample_count"], 100
        )

    def test_environmental_assessment(self):

        result = assess_environmental_telemetry(
            make_environmental_readings()
        )

        self.assertEqual(result["status"], "ok")

        self.assertEqual(
            result["correlation_sample_count"],
            288,
        )

        signals = result["signals"]

        for name in signals:

            self.assertEqual(
                signals[name]["quality"],
                "excellent",
            )

        self.assertEqual(
            signals["temperature_f"]
            ["oscillations"]["status"],
            "oscillation_detected",
        )

        self.assertEqual(
            signals["humidity_pct"]
            ["oscillations"]["status"],
            "oscillation_detected",
        )

        self.assertEqual(
            signals["dew_point_f"]
            ["oscillations"]["status"],
            "constant_or_linear_signal",
        )

        self.assertEqual(
            signals["pressure_hpa"]
            ["oscillations"]["status"],
            "no_dominant_oscillation",
        )

        self.assertLess(
            result["raw_correlation"]["matrix"]
            ["temperature_f"]["humidity_pct"],
            -0.99,
        )

    def test_insufficient_environmental_data(self):

        result = assess_environmental_telemetry(
            make_environmental_readings(count=20)
        )

        self.assertEqual(
            result["status"], "insufficient_data"
        )

    def test_invalid_humidity(self):

        with self.assertRaises(ValueError):

            assess_environmental_telemetry([
                (START, 75.0, 105.0, 1015.0)
            ])


if __name__ == "__main__":
    unittest.main()
