import sqlite3
import tempfile
import unittest

from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from vaporgrow.weather_service import (
    load_sensor_telemetry,
    create_sensor_weather_config,
    generate_weather_report,
    SensorNotFoundError,
    TelemetryDataError,
)


class TestWeatherService(unittest.TestCase):

    def setUp(self):

        self.temp_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_directory.cleanup)

        self.db_path = (
            Path(self.temp_directory.name)
            / "test_weather.db"
        )

        self.now = 1800000000.0

        with closing(sqlite3.connect(self.db_path)) as conn:

            conn.execute("""
                CREATE TABLE readings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    sensor_id TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    temperature_f REAL NOT NULL,
                    humidity REAL NOT NULL,
                    pressure_hpa REAL NOT NULL
                )
            """)

            conn.commit()

        # Reserved observation ID 1.
        self.insert_reading(
            sensor_id="vg-001",
            timestamp=self.now - 300,
            temperature=99.0,
        )

    def insert_reading(
        self,
        sensor_id="vg-001",
        timestamp=None,
        temperature=75.0,
        humidity=65.0,
        pressure=1015.0,
    ):

        if timestamp is None:
            timestamp = self.now

        if not isinstance(timestamp, str):

            timestamp = datetime.fromtimestamp(
                timestamp,
                tz=timezone.utc,
            ).isoformat()

        with closing(sqlite3.connect(self.db_path)) as conn:

            conn.execute("""
                INSERT INTO readings (
                    sensor_id,
                    timestamp,
                    temperature_f,
                    humidity,
                    pressure_hpa
                )
                VALUES (?, ?, ?, ?, ?)
            """, (
                sensor_id,
                timestamp,
                temperature,
                humidity,
                pressure,
            ))

            conn.commit()

    def load(self, sensor_id="vg-001", **kwargs):

        return load_sensor_telemetry(
            self.db_path,
            sensor_id,
            now=self.now,
            **kwargs,
        )

    def report(self, sensor_id="vg-001", **kwargs):

        return generate_weather_report(
            self.db_path,
            sensor_id,
            now=self.now,
            **kwargs,
        )

    def test_reserved_observation_excluded(self):

        self.insert_reading()

        readings = self.load()

        self.assertEqual(len(readings), 1)
        self.assertEqual(readings[0][1], 75.0)

    def test_sensor_isolation(self):

        self.insert_reading(sensor_id="vg-001")
        self.insert_reading(sensor_id="vg-002")

        self.assertEqual(len(self.load("vg-001")), 1)
        self.assertEqual(len(self.load("vg-002")), 1)

    def test_chronological_ordering(self):

        self.insert_reading(timestamp=self.now - 300)
        self.insert_reading(timestamp=self.now - 900)
        self.insert_reading(timestamp=self.now - 600)

        readings = self.load()

        timestamps = [row[0] for row in readings]

        self.assertEqual(timestamps, sorted(timestamps))

    def test_history_filtering(self):

        self.insert_reading(timestamp=self.now - 7200)
        self.insert_reading(timestamp=self.now - 300)

        readings = self.load(history_hours=1)

        self.assertEqual(len(readings), 1)

    def test_unknown_sensor(self):

        with self.assertRaises(SensorNotFoundError):

            self.load("unknown")

    def test_known_sensor_without_recent_data(self):

        self.insert_reading(timestamp=self.now - 7200)

        readings = self.load(history_hours=1)

        self.assertEqual(readings, [])

    def test_invalid_sensor_id(self):

        with self.assertRaises(ValueError):

            self.load("")

    def test_invalid_history_duration(self):

        for duration in (0, -1, 721, float("nan")):

            with self.subTest(duration=duration):

                with self.assertRaises(ValueError):

                    self.load(history_hours=duration)

    def test_malformed_timestamp(self):

        self.insert_reading(timestamp="invalid")

        with self.assertRaises(TelemetryDataError):

            self.load()

    def test_naive_timestamp(self):

        timestamp = datetime.fromtimestamp(
            self.now,
            tz=timezone.utc,
        ).replace(tzinfo=None).isoformat()

        self.insert_reading(timestamp=timestamp)

        with self.assertRaises(TelemetryDataError):

            self.load()

    def test_missing_database_not_created(self):

        missing_path = (
            Path(self.temp_directory.name)
            / "missing.db"
        )

        with self.assertRaises(sqlite3.Error):

            load_sensor_telemetry(
                missing_path,
                "vg-001",
                now=self.now,
            )

        self.assertFalse(missing_path.exists())

    def test_sensor_configuration(self):

        config = create_sensor_weather_config(
            reporting_interval=300,
            elevation_m=10.0,
        )

        self.assertEqual(config.reporting_interval, 300)
        self.assertEqual(config.elevation_m, 10.0)
        self.assertFalse(config.enable_tide_compensation)
        self.assertTrue(config.enable_signal_analysis)

    def test_report_sensor_metadata(self):

        self.insert_reading()

        report = self.report()

        self.assertEqual(
            report["metadata"]["sensor_id"],
            "vg-001",
        )

    def test_report_current_conditions(self):

        self.insert_reading(temperature=78.0)

        report = self.report()

        self.assertEqual(
            report["current_conditions"]["status"],
            "ok",
        )

        self.assertEqual(
            report["current_conditions"]["data"][
                "temperature_f"
            ],
            78.0,
        )

    def test_historical_future_exclusion(self):

        self.insert_reading(timestamp=self.now - 300)

        self.insert_reading(
            timestamp=self.now + 300,
            temperature=90.0,
        )

        report = self.report()

        self.assertEqual(
            report["metadata"]["input_sample_count"],
            1,
        )

        self.assertLessEqual(
            report["data_quality"]["data"][
                "latest_timestamp"
            ],
            self.now,
        )

    def test_deterministic_report(self):

        self.insert_reading()

        self.assertEqual(
            self.report(),
            self.report(),
        )

    def test_stale_report(self):

        self.insert_reading(timestamp=self.now - 3600)

        report = self.report()

        self.assertEqual(
            report["metadata"]["status"],
            "stale_data",
        )

    def test_invalid_humidity_report(self):

        self.insert_reading(humidity=0.0)

        report = self.report()

        self.assertEqual(
            report["metadata"]["status"],
            "invalid_data",
        )

    def test_tide_compensation_disabled(self):

        self.insert_reading()

        report = self.report()

        self.assertFalse(
            report["atmospheric_tides"]["data"][
                "compensation_enabled"
            ]
        )


if __name__ == "__main__":

    unittest.main()
