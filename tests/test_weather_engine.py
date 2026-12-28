import json
import math
import unittest

from dataclasses import replace

from vaporgrow.weather_engine import (
    WeatherEngineConfig,
    ENGINE_VERSION,
    REPORT_SCHEMA_VERSION,
    REPORT_SECTIONS,
    create_analysis_section,
    create_weather_report,
    prepare_telemetry,
    select_historical_window,
    analyze_weather,
)

from vaporgrow.weather_intelligence import (
    fit_atmospheric_tides,
)


NOW = 1800000000.0


def generate_readings(hours=24):

    intervals = int(hours * 12)

    return [
        (
            NOW - intervals * 300 + i * 300,
            75 + 0.5 * math.cos(
                2 * math.pi * i / 8
            ),
            70 - math.cos(
                2 * math.pi * i / 8
            ),
            1005 + 0.4 * i / 12,
        )
        for i in range(intervals + 1)
    ]


class TestWeatherEngineConfiguration(
    unittest.TestCase
):

    def test_default_configuration(self):

        config = WeatherEngineConfig()

        self.assertEqual(
            config.reporting_interval, 300
        )

        self.assertEqual(
            config.forecast_window_hours, 3
        )

        self.assertEqual(
            config.maximum_reading_age_seconds,
            900,
        )

        self.assertFalse(
            config.enable_tide_compensation
        )

        self.assertTrue(
            config.enable_signal_analysis
        )

    def test_invalid_reporting_interval(self):

        with self.assertRaises(ValueError):

            WeatherEngineConfig(
                reporting_interval=0
            )

    def test_invalid_elevation(self):

        with self.assertRaises(ValueError):

            WeatherEngineConfig(
                elevation_m=10000
            )

    def test_invalid_forecast_window(self):

        with self.assertRaises(ValueError):

            WeatherEngineConfig(
                forecast_window_hours=2
            )

    def test_invalid_tide_training_duration(self):

        with self.assertRaises(ValueError):

            WeatherEngineConfig(
                minimum_tide_training_hours=24
            )

    def test_invalid_signal_sample_limits(self):

        with self.assertRaises(ValueError):

            WeatherEngineConfig(
                minimum_signal_samples=10
            )

    def test_configuration_serialization(self):

        config = WeatherEngineConfig()

        data = config.to_dict()

        self.assertEqual(
            json.loads(
                json.dumps(data, allow_nan=False)
            ),
            data,
        )


class TestWeatherReportSchema(
    unittest.TestCase
):

    def test_report_versions(self):

        report = create_weather_report(NOW)

        self.assertEqual(
            report["metadata"]["engine_version"],
            ENGINE_VERSION,
        )

        self.assertEqual(
            report["metadata"]["schema_version"],
            REPORT_SCHEMA_VERSION,
        )

    def test_all_sections_present(self):

        report = create_weather_report(NOW)

        for name in REPORT_SECTIONS:

            self.assertIn(name, report)

            self.assertEqual(
                report[name]["status"],
                "not_evaluated",
            )

    def test_section_structure(self):

        section = create_analysis_section()

        self.assertEqual(
            set(section),
            {
                "status",
                "data",
                "warnings",
                "experimental",
            },
        )

    def test_independent_warning_lists(self):

        first = create_analysis_section()

        second = create_analysis_section()

        first["warnings"].append("test")

        self.assertEqual(
            second["warnings"], []
        )

    def test_invalid_section_status(self):

        with self.assertRaises(ValueError):

            create_analysis_section(
                status="invalid_status"
            )


class TestTelemetryPreparation(
    unittest.TestCase
):

    def setUp(self):

        self.config = WeatherEngineConfig()

    def test_valid_telemetry(self):

        readings = generate_readings(1)

        result = prepare_telemetry(
            readings, NOW, self.config
        )

        self.assertTrue(result["data_valid"])

        self.assertTrue(
            result["current_data_available"]
        )

        self.assertEqual(
            result["sample_count"], 13
        )

    def test_unsorted_telemetry(self):

        readings = generate_readings(1)

        reversed_readings = list(
            reversed(readings)
        )

        result = prepare_telemetry(
            reversed_readings,
            NOW,
            self.config,
        )

        self.assertFalse(
            result["input_was_sorted"]
        )

        self.assertEqual(
            result["readings"], readings
        )

    def test_empty_telemetry(self):

        result = prepare_telemetry(
            [], NOW, self.config
        )

        self.assertFalse(result["data_valid"])

        self.assertEqual(
            result["status"],
            "insufficient_data",
        )

    def test_stale_telemetry(self):

        result = prepare_telemetry(
            generate_readings(1),
            NOW + 1200,
            self.config,
        )

        self.assertTrue(result["data_valid"])

        self.assertFalse(
            result["current_data_available"]
        )

        self.assertEqual(
            result["status"], "stale_data"
        )

    def test_freshness_boundary(self):

        result = prepare_telemetry(
            generate_readings(1),
            NOW + 900,
            self.config,
        )

        self.assertTrue(
            result["current_data_available"]
        )

    def test_invalid_observations(self):

        invalid_readings = [
            (NOW + 1, 75, 70, 1015),
            (NOW, 200, 70, 1015),
            (NOW, 75, 105, 1015),
            (NOW, 75, 0, 1015),
            (NOW, 75, 70, 200),
            (NOW, float("nan"), 70, 1015),
            (float("inf"), 75, 70, 1015),
            (NOW, 75, 70),
            (NOW, True, 70, 1015),
        ]

        for reading in invalid_readings:

            with self.subTest(reading=reading):

                with self.assertRaises(ValueError):

                    prepare_telemetry(
                        [reading],
                        NOW,
                        self.config,
                    )

    def test_duplicate_timestamps(self):

        reading = (NOW, 75, 70, 1015)

        with self.assertRaises(ValueError):

            prepare_telemetry(
                [reading, reading],
                NOW,
                self.config,
            )

    def test_historical_window_selection(self):

        readings = generate_readings(1)

        selected = select_historical_window(
            readings, NOW, 0.5
        )

        self.assertEqual(len(selected), 7)


class TestUnifiedWeatherEngine(
    unittest.TestCase
):

    @classmethod
    def setUpClass(cls):

        cls.readings = generate_readings()

        cls.report = analyze_weather(
            cls.readings,
            now=NOW,
        )

    def test_complete_report(self):

        self.assertEqual(
            self.report["metadata"]["status"],
            "partial",
        )

        for name in REPORT_SECTIONS:

            with self.subTest(section=name):

                if name == "atmospheric_tides":

                    expected = "insufficient_data"

                elif name == "data_quality":

                    expected = "partial"

                else:

                    expected = "ok"

                self.assertEqual(
                    self.report[name]["status"],
                    expected,
                )

    def test_current_conditions(self):

        data = self.report[
            "current_conditions"
        ]["data"]

        self.assertAlmostEqual(
            data["temperature_f"], 75.5
        )

        self.assertAlmostEqual(
            data["humidity_pct"], 69
        )

        self.assertAlmostEqual(
            data["station_pressure_hpa"], 1014.6
        )

    def test_thermodynamics(self):

        data = self.report[
            "thermodynamics"
        ]["data"]

        self.assertGreater(
            data["dew_point_spread_c"], 0
        )

        self.assertGreater(
            data["vapor_pressure_deficit_kpa"], 0
        )

    def test_pressure_windows(self):

        data = self.report[
            "pressure_intelligence"
        ]["data"]

        self.assertEqual(
            data["valid_window_count"], 5
        )

        for window in data["windows"].values():

            self.assertAlmostEqual(
                window["slope_hpa_hr"],
                0.4,
                places=9,
            )

            self.assertEqual(
                window["tendency"], "rising"
            )

    def test_forecast(self):

        data = self.report["forecast"]["data"]

        self.assertEqual(
            data["model"], "Zambretti"
        )

        self.assertEqual(
            data["forecast_code"], "C"
        )

        self.assertFalse(
            data["tide_compensation_applied"]
        )

    def test_environmental_risks(self):

        data = self.report[
            "environmental_risks"
        ]["data"]

        self.assertEqual(
            data["condensation"]["risk"], "low"
        )

        self.assertEqual(
            data["fog"]["risk"], "low"
        )

    def test_saturation_prediction(self):

        readings = [
            (
                NOW - 3600 + i * 300,
                75 - 4 * i / 12,
                70 + 20 * i / 12,
                1015,
            )
            for i in range(13)
        ]

        report = analyze_weather(
            readings, now=NOW
        )

        data = report[
            "saturation_prediction"
        ]["data"]["saturation"]

        self.assertEqual(
            data["tendency"],
            "approaching_saturation",
        )

        self.assertAlmostEqual(
            data["hours_to_saturation"],
            0.4191172646485898,
            places=8,
        )

    def test_atmospheric_disturbance(self):

        readings = [
            (
                NOW - 1800 + i * 300,
                80 - i,
                60 + 2 * i,
                1015 + 0.3 * i,
            )
            for i in range(7)
        ]

        report = analyze_weather(
            readings, now=NOW
        )

        data = report[
            "atmospheric_dynamics"
        ]["data"]

        self.assertEqual(
            data["classification"],
            "possible_outflow_or_front",
        )

        self.assertEqual(
            len(data["indicators"]), 3
        )

    def test_tide_training_progress(self):

        training = self.report[
            "atmospheric_tides"
        ]["data"]["training"]

        self.assertEqual(
            training["historical_span_hours"],
            24,
        )

        self.assertEqual(
            training["remaining_span_hours"],
            144,
        )

        self.assertFalse(
            training["span_requirement_met"]
        )

    def test_signal_intelligence(self):

        summary = self.report[
            "signal_intelligence"
        ]["data"]["signal_summary"]

        temperature = summary["temperature_f"]

        self.assertEqual(
            temperature["quality"], "excellent"
        )

        self.assertEqual(
            temperature["oscillation_status"],
            "oscillation_detected",
        )

        self.assertAlmostEqual(
            temperature[
                "dominant_oscillation"
            ]["period_minutes"],
            40,
            delta=1,
        )

    def test_data_quality(self):

        data = self.report[
            "data_quality"
        ]["data"]

        self.assertTrue(
            data["telemetry_valid"]
        )

        self.assertEqual(
            data["available_capability_count"],
            8,
        )

        self.assertEqual(
            data["total_capability_count"],
            9,
        )

    def test_diagnostics(self):

        diagnostics = self.report["diagnostics"]

        self.assertEqual(
            diagnostics["errors"], []
        )

        self.assertIn(
            "atmospheric_tides",
            diagnostics["unavailable_sections"],
        )

    def test_single_observation(self):

        report = analyze_weather(
            [(NOW, 75, 70, 1015)],
            now=NOW,
        )

        self.assertEqual(
            report["metadata"]["status"],
            "partial",
        )

        self.assertEqual(
            report["current_conditions"]["status"],
            "ok",
        )

        self.assertEqual(
            report["forecast"]["status"],
            "insufficient_data",
        )

    def test_empty_observations(self):

        report = analyze_weather([], now=NOW)

        self.assertEqual(
            report["metadata"]["status"],
            "insufficient_data",
        )

        self.assertEqual(
            report["diagnostics"]["errors"], []
        )

    def test_invalid_observations(self):

        report = analyze_weather(
            [(NOW, 75, 105, 1015)],
            now=NOW,
        )

        self.assertEqual(
            report["metadata"]["status"],
            "invalid_data",
        )

        self.assertTrue(
            report["diagnostics"]["errors"]
        )

    def test_stale_observations(self):

        report = analyze_weather(
            self.readings,
            now=NOW + 1200,
        )

        self.assertEqual(
            report["metadata"]["status"],
            "stale_data",
        )

        self.assertEqual(
            report["forecast"]["status"],
            "stale_data",
        )

        self.assertEqual(
            report["signal_intelligence"]["status"],
            "stale_data",
        )

    def test_disabled_signal_analysis(self):

        config = replace(
            WeatherEngineConfig(),
            enable_signal_analysis=False,
        )

        report = analyze_weather(
            self.readings,
            now=NOW,
            config=config,
        )

        self.assertEqual(
            report["signal_intelligence"]["status"],
            "disabled",
        )

        self.assertEqual(
            report["forecast"]["status"],
            "ok",
        )

        self.assertNotIn(
            "signal_intelligence",
            report["diagnostics"][
                "unavailable_sections"
            ],
        )

    def test_historical_gap(self):

        readings = [
            reading
            for reading in self.readings
            if not (
                NOW - 1800
                <= reading[0]
                <= NOW - 600
            )
        ]

        report = analyze_weather(
            readings, now=NOW
        )

        self.assertEqual(
            report["current_conditions"]["status"],
            "ok",
        )

        self.assertEqual(
            report["forecast"]["status"],
            "insufficient_data",
        )

    def test_deterministic_execution(self):

        repeated = analyze_weather(
            self.readings,
            now=NOW,
        )

        self.assertEqual(
            repeated, self.report
        )

    def test_input_not_modified(self):

        readings = list(
            reversed(self.readings)
        )

        original = list(readings)

        analyze_weather(
            readings, now=NOW
        )

        self.assertEqual(
            readings, original
        )

    def test_json_serialization(self):

        serialized = json.dumps(
            self.report,
            allow_nan=False,
        )

        self.assertEqual(
            json.loads(serialized),
            self.report,
        )


class TestUnifiedAtmosphericTides(
    unittest.TestCase
):

    @classmethod
    def setUpClass(cls):

        cls.readings = []

        for i in range(2017):

            hours = i / 12

            pressure = (
                1018
                - 0.025 * hours
                + 0.4 * math.cos(
                    2 * math.pi * hours / 24
                )
                + 0.3 * math.sin(
                    2 * math.pi * hours / 24
                )
                + 0.8 * math.cos(
                    2 * math.pi * hours / 12
                )
                + 0.6 * math.sin(
                    2 * math.pi * hours / 12
                )
            )

            cls.readings.append((
                NOW - 168 * 3600 + i * 300,
                75,
                70,
                pressure,
            ))

        cls.model = fit_atmospheric_tides([
            (reading[0], reading[3])
            for reading in cls.readings
        ])

        cls.config = replace(
            WeatherEngineConfig(),
            enable_signal_analysis=False,
        )

    def test_training_span_reached(self):

        report = analyze_weather(
            self.readings,
            now=NOW,
            config=self.config,
        )

        section = report["atmospheric_tides"]

        self.assertEqual(
            section["status"], "unavailable"
        )

        self.assertTrue(
            section["data"]["training"][
                "span_requirement_met"
            ]
        )

    def test_model_available(self):

        report = analyze_weather(
            self.readings,
            now=NOW,
            config=self.config,
            tide_model=self.model,
        )

        data = report["atmospheric_tides"]["data"]

        self.assertTrue(
            data["model_available"]
        )

        self.assertFalse(
            data["compensation_applied"]
        )

        self.assertEqual(
            report["metadata"]["status"],
            "ok",
        )

    def test_experimental_compensation(self):

        config = replace(
            self.config,
            enable_tide_compensation=True,
        )

        report = analyze_weather(
            self.readings,
            now=NOW,
            config=config,
            tide_model=self.model,
        )

        data = report["atmospheric_tides"]["data"]

        self.assertTrue(
            data["compensation_applied"]
        )

        self.assertAlmostEqual(
            data["compensation"][
                "compensated_pressure_hpa"
            ],
            1013.8,
            places=8,
        )

    def test_forecast_isolation(self):

        uncompensated = analyze_weather(
            self.readings,
            now=NOW,
            config=self.config,
            tide_model=self.model,
        )

        compensated = analyze_weather(
            self.readings,
            now=NOW,
            config=replace(
                self.config,
                enable_tide_compensation=True,
            ),
            tide_model=self.model,
        )

        for section in (
            "current_conditions",
            "pressure_intelligence",
            "forecast",
            "atmospheric_dynamics",
        ):

            self.assertEqual(
                uncompensated[section],
                compensated[section],
            )

    def test_invalid_model_isolation(self):

        report = analyze_weather(
            self.readings,
            now=NOW,
            config=self.config,
            tide_model={},
        )

        self.assertEqual(
            report["atmospheric_tides"]["status"],
            "invalid_data",
        )

        self.assertEqual(
            report["forecast"]["status"],
            "ok",
        )

        self.assertEqual(
            report["metadata"]["status"],
            "partial",
        )


if __name__ == "__main__":

    unittest.main()
