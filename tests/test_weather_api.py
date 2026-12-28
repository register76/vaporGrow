import json
import os
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest

from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

from vaporgrow.weather_engine import REPORT_SECTIONS


PROJECT_ROOT = Path(__file__).resolve().parents[1]

VENV_PYTHON = PROJECT_ROOT / ".venv" / "bin" / "python"


class TestWeatherAPI(unittest.TestCase):

    @classmethod
    def setUpClass(cls):

        cls.temp_directory = tempfile.TemporaryDirectory()

        cls.addClassCleanup(
            cls.temp_directory.cleanup
        )

        cls.db_path = (
            Path(cls.temp_directory.name)
            / "test_api.db"
        )

        cls.log_path = (
            Path(cls.temp_directory.name)
            / "uvicorn.log"
        )

        cls.initialize_database()

        # Select an available local port.

        with socket.socket(
            socket.AF_INET,
            socket.SOCK_STREAM,
        ) as sock:

            sock.bind(("127.0.0.1", 0))

            cls.port = sock.getsockname()[1]

        cls.base_url = (
            f"http://127.0.0.1:{cls.port}"
        )

        environment = os.environ.copy()

        environment["VAPORGROW_DB_PATH"] = str(
            cls.db_path
        )

        python_executable = (
            str(VENV_PYTHON)
            if VENV_PYTHON.exists()
            else sys.executable
        )

        cls.log_file = open(cls.log_path, "w")

        cls.addClassCleanup(cls.log_file.close)

        cls.server = subprocess.Popen(
            [
                python_executable,
                "-m",
                "uvicorn",
                "vaporgrow.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(cls.port),
            ],
            cwd=PROJECT_ROOT,
            env=environment,
            stdout=cls.log_file,
            stderr=subprocess.STDOUT,
        )

        cls.addClassCleanup(cls.stop_server)

        cls.wait_for_server()

    @classmethod
    def initialize_database(cls):

        with closing(
            sqlite3.connect(cls.db_path)
        ) as conn:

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

            now = time.time()

            def insert(
                sensor_id,
                timestamp,
                temperature=75.0,
                humidity=65.0,
                pressure=1015.0,
            ):

                if not isinstance(timestamp, str):

                    timestamp = datetime.fromtimestamp(
                        timestamp,
                        tz=timezone.utc,
                    ).isoformat()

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

            # Reserved observation.

            insert("reserved", now)

            # Generate 24 hours of synthetic telemetry.

            for index in range(289):

                timestamp = (
                    now - 86400 + index * 300
                )

                insert(
                    "vg-001",
                    timestamp,
                    temperature=75.0,
                    humidity=65.0,
                    pressure=1015.0 + index * 0.001,
                )

            # Independent secondary sensor.

            insert(
                "vg-002",
                now,
                temperature=82.0,
            )

            # Stale telemetry.

            insert(
                "vg-stale",
                now - 7200,
            )

            # Scientifically invalid telemetry.

            insert(
                "vg-invalid",
                now,
                humidity=0.0,
            )

            # Undecodable stored telemetry.

            insert(
                "vg-malformed",
                "invalid-timestamp",
            )

            conn.commit()

    @classmethod
    def wait_for_server(cls):

        deadline = time.monotonic() + 15

        while time.monotonic() < deadline:

            if cls.server.poll() is not None:

                raise RuntimeError(
                    "Test server terminated:\n"
                    + cls.log_path.read_text()
                )

            try:

                with urlopen(
                    cls.base_url + "/",
                    timeout=1,
                ) as response:

                    if response.status == 200:
                        return

            except (URLError, TimeoutError):

                time.sleep(0.1)

        raise RuntimeError(
            "Test server startup timed out:\n"
            + cls.log_path.read_text()
        )

    @classmethod
    def stop_server(cls):

        if cls.server.poll() is None:

            cls.server.terminate()

            try:

                cls.server.wait(timeout=5)

            except subprocess.TimeoutExpired:

                cls.server.kill()
                cls.server.wait(timeout=5)

    def request(self, path):

        try:

            with urlopen(
                self.base_url + path,
                timeout=15,
            ) as response:

                return (
                    response.status,
                    json.load(response),
                )

        except HTTPError as error:

            with error:

                return (
                    error.code,
                    json.load(error),
                )

    def post_power_test(self, **extra):
        data = dict(sensor_id="test-power", temperature_f=72, humidity=55,
                    pressure_hpa=1012, **extra)
        req = Request(self.base_url + "/api/readings", json.dumps(data).encode(),
                      {"Content-Type": "application/json"})
        with urlopen(req, timeout=5) as response:
            return json.load(response)["id"]

    def test_power_history(self):
        legacy = self.post_power_test()
        sleep = dict(voltage_v=4.18, current_ma=-25, age_ms=290000)
        wifi = dict(voltage_v=4.17, current_ma=30, age_ms=110)
        pair = self.post_power_test(power=dict(sleep_entry=sleep, wifi_connected=wifi))
        single = self.post_power_test(power=dict(wifi_connected=dict(wifi, current_ma=2.5)))
        with urlopen(self.base_url + "/api/power?sensor_id=test-power") as response:
            rows = json.load(response)
        self.assertEqual([r["reading_id"] for r in rows], [pair, pair, single])
        self.assertNotIn(legacy, [r["reading_id"] for r in rows])
        self.assertEqual([r["direction"] for r in rows],
                         ["charging", "discharging", "near_zero"])
        self.assertEqual(rows[0]["power_mw"], -104.5)
        self.assertEqual(rows[0]["age_ms"], 290000)
        self.assertEqual(rows[1]["phase"], "wifi_connected")
        with urlopen(self.base_url + "/api/power?sensor_id=other") as response:
            self.assertEqual(json.load(response), [])

    def test_power_out_of_range(self):
        with self.assertRaises(HTTPError) as error:
            self.post_power_test(power={"wifi_connected": {
                "voltage_v": 11.28, "current_ma": 1, "age_ms": 110}})
        self.assertEqual(error.exception.code, 422)

    def test_weather_endpoint(self):

        status, report = self.request(
            "/api/weather?sensor_id=vg-001"
        )

        self.assertEqual(status, 200)

        self.assertEqual(
            report["metadata"]["sensor_id"],
            "vg-001",
        )

    def test_default_sensor(self):

        status, report = self.request(
            "/api/weather"
        )

        self.assertEqual(status, 200)

        self.assertEqual(
            report["metadata"]["sensor_id"],
            "vg-001",
        )

    def test_report_schema(self):

        status, report = self.request(
            "/api/weather"
        )

        self.assertEqual(status, 200)

        self.assertIn("metadata", report)
        self.assertIn("diagnostics", report)

        for section in REPORT_SECTIONS:

            self.assertIn(section, report)
            self.assertIn("status", report[section])
            self.assertIn("data", report[section])

    def test_current_conditions(self):

        status, report = self.request(
            "/api/weather"
        )

        self.assertEqual(status, 200)

        self.assertEqual(
            report["current_conditions"]["status"],
            "ok",
        )

        self.assertEqual(
            report["current_conditions"]["data"][
                "temperature_f"
            ],
            75.0,
        )

    def test_sensor_isolation(self):

        status, report = self.request(
            "/api/weather?sensor_id=vg-002"
        )

        self.assertEqual(status, 200)

        self.assertEqual(
            report["metadata"]["sensor_id"],
            "vg-002",
        )

        self.assertEqual(
            report["current_conditions"]["data"][
                "temperature_f"
            ],
            82.0,
        )

    def test_unknown_sensor(self):

        status, payload = self.request(
            "/api/weather?sensor_id=unknown"
        )

        self.assertEqual(status, 404)

        self.assertEqual(
            payload["detail"],
            "Sensor not found",
        )

    def test_empty_sensor_id(self):

        status, _ = self.request(
            "/api/weather?sensor_id="
        )

        self.assertEqual(status, 422)

    def test_oversized_sensor_id(self):

        status, _ = self.request(
            "/api/weather?sensor_id=" + "x" * 65
        )

        self.assertEqual(status, 422)

    def test_stale_telemetry(self):

        status, report = self.request(
            "/api/weather?sensor_id=vg-stale"
        )

        self.assertEqual(status, 200)

        self.assertEqual(
            report["metadata"]["status"],
            "stale_data",
        )

    def test_invalid_telemetry(self):

        status, report = self.request(
            "/api/weather?sensor_id=vg-invalid"
        )

        self.assertEqual(status, 200)

        self.assertEqual(
            report["metadata"]["status"],
            "invalid_data",
        )

    def test_malformed_telemetry(self):

        status, payload = self.request(
            "/api/weather?sensor_id=vg-malformed"
        )

        self.assertEqual(status, 500)

        self.assertEqual(
            payload["detail"],
            "Stored telemetry could not be decoded",
        )

    def test_database_unavailable(self):

        unavailable_path = self.db_path.with_suffix(
            ".unavailable"
        )

        self.db_path.rename(unavailable_path)

        try:

            # Use an uncached sensor ID so the request
            # must attempt database access.

            status, payload = self.request(
                "/api/weather?sensor_id=vg-db-test"
            )

            self.assertEqual(status, 503)

            self.assertEqual(
                payload["detail"],
                "Telemetry database unavailable",
            )

        finally:

            unavailable_path.rename(self.db_path)

    def test_cached_report_consistency(self):

        first_status, first = self.request(
            "/api/weather"
        )

        second_status, second = self.request(
            "/api/weather"
        )

        self.assertEqual(first_status, 200)
        self.assertEqual(second_status, 200)

        self.assertEqual(first, second)

    def test_strict_json_serialization(self):

        status, report = self.request(
            "/api/weather"
        )

        self.assertEqual(status, 200)

        serialized = json.dumps(
            report,
            allow_nan=False,
        )

        self.assertEqual(
            json.loads(serialized),
            report,
        )

    def test_tide_compensation_disabled(self):

        status, report = self.request(
            "/api/weather"
        )

        self.assertEqual(status, 200)

        tides = report["atmospheric_tides"]["data"]

        self.assertFalse(
            tides["compensation_enabled"]
        )

        self.assertFalse(
            tides["compensation_applied"]
        )

    def test_existing_endpoints(self):

        for path in (
            "/",
            "/api/sensors",
            "/api/readings",
            "/api/history?hours=1",
            "/dashboard",
            "/docs",
        ):

            with self.subTest(path=path):

                with urlopen(
                    self.base_url + path,
                    timeout=15,
                ) as response:

                    self.assertEqual(
                        response.status,
                        200,
                    )

    def test_sensor_discovery_malformed_timestamp(self):

        status, sensors = self.request(
            "/api/sensors"
        )

        self.assertEqual(status, 200)

        malformed = next(
            sensor
            for sensor in sensors
            if sensor["sensor_id"] == "vg-malformed"
        )

        self.assertFalse(malformed["online"])
        self.assertIsNone(malformed["age_seconds"])

    def test_sensor_discovery_fault_isolation(self):

        status, sensors = self.request(
            "/api/sensors"
        )

        self.assertEqual(status, 200)

        valid = next(
            sensor
            for sensor in sensors
            if sensor["sensor_id"] == "vg-001"
        )

        self.assertTrue(valid["online"])
        self.assertIsNotNone(valid["age_seconds"])

        self.assertEqual(
            valid["reporting_interval_seconds"],
            300,
        )

    def test_sensor_discovery_stale_sensor(self):

        status, sensors = self.request(
            "/api/sensors"
        )

        self.assertEqual(status, 200)

        stale = next(
            sensor
            for sensor in sensors
            if sensor["sensor_id"] == "vg-stale"
        )

        self.assertFalse(stale["online"])

        self.assertGreater(
            stale["age_seconds"],
            3600,
        )

if __name__ == "__main__":

    unittest.main()
