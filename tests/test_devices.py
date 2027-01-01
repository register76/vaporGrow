"""Exercise the real API against a temporary database with a stubbed Access identity."""
from contextlib import closing
from datetime import datetime, timezone
import os
from pathlib import Path
import sqlite3
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend import devices, garden_api
from backend.weather_service import load_sensor_telemetry

URL = "/api/garden/devices"
ORIGIN = "https://garden.example.org"
HEADERS = {"Origin": ORIGIN, "X-VaporGrow-Journal": "1"}


class Devices(unittest.TestCase):
    def setUp(self):
        root = self.enterContext(tempfile.TemporaryDirectory())
        self.db = Path(root) / "devices.db"
        with patch.dict(os.environ, VAPORGROW_DB_PATH=str(self.db)):
            from backend import main
        self.main = main
        self.enterContext(patch.object(main, "DB_PATH", self.db))
        main.init_db()
        self.reading = main.SensorReading(sensor_id="vg-002", temperature_f=70,
                                           humidity=52, pressure_hpa=1010)
        main.receive_reading(self.reading)  # legacy row 1 is ignored
        main.receive_reading(self.reading)
        self.user = SimpleNamespace(access=SimpleNamespace(origin=ORIGIN),
                                    role="administrator", can_write=True)
        self.enterContext(patch.object(garden_api, "identify", return_value=self.user))
        app = FastAPI()
        app.include_router(garden_api.garden_router(self.db))
        app.get("/weather")(main.get_weather)
        self.client = self.enterContext(TestClient(app))
        self.item = dict(kind="stations", device_id="vg-002", lifecycle="commissioning",
                         version=0, interval=300, notes="private")

    def save(self, **changes):
        return self.client.post(URL, headers=HEADERS, json=self.item | changes)

    def test_guard_and_version(self):
        self.assertEqual(self.client.post(URL, json=self.item).status_code, 403)
        self.user.role = "gardener"
        self.assertEqual(self.save().status_code, 403)
        self.user.role = "administrator"
        self.assertEqual(self.save().json()["version"], 1)
        self.assertEqual(self.save().status_code, 409)
        self.main.init_db()
        self.assertEqual(self.client.get(URL).json()["items"][0]["notes"], "private")
        self.user.role = "viewer"
        self.user.can_write = False
        result = self.client.get(URL)
        self.assertNotIn("notes", result.json()["items"][0])
        self.assertFalse(result.json()["admin"])
        self.assertIn("no-store", result.headers["cache-control"])
        self.assertEqual(self.save().status_code, 403)

    def test_invalid_edits(self):
        for bad in [dict(interval=0), dict(interval=True), dict(interval=86401),
                    dict(lifecycle="missing"), dict(retired="2027-01-01"),
                    dict(lifecycle="retired", commissioned="2027-02-01", retired="2027-01-01"),
                    dict(notes="x"*2001), dict(kind="unknown"), dict(extra=True)]:
            self.assertEqual(self.save(**bad).status_code, 422)
        self.assertEqual(self.save(device_id="unseen").status_code, 404)

    def test_camera_isolation(self):
        with patch.object(devices.cameras, "keys", return_value={"VL-001": "secret"}):
            self.assertEqual(self.save(kind="cameras", device_id="VL-001").status_code, 200)
            self.assertEqual(self.save(kind="cameras", device_id="VL-002").status_code, 404)
        self.assertNotIn("secret", self.client.get(URL).text)
        self.assertEqual(self.main.get_sensors()[0]["lifecycle"], "operational")

    def test_activation_preserves_history_excludes_bench_and_changes_cache_key(self):
        url = "/weather?sensor_id=vg-002"
        self.assertEqual(self.main.get_sensors()[0]["reporting_interval_seconds"], 300)
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.save().status_code, 200)
        for version, state in enumerate(["commissioning", "standby", "retired"]):
            if version:
                self.assertEqual(self.save(version=version, lifecycle=state).status_code, 200)
            self.assertTrue(self.main.get_sensors()[0]["online"])
            self.assertEqual(self.client.get(url).status_code, 409)
            self.assertEqual(len(self.main.get_history(sensor_id="vg-002")), 1)
        self.assertEqual(self.save(version=3, lifecycle="operational").status_code, 200)
        self.assertEqual(self.client.get(url).status_code, 200)
        from backend.weather_service import weather_report_cache
        weather_report_cache.clear()
        self.main.receive_reading(self.reading.model_copy(update={"temperature_f": 80}))
        self.assertEqual(len(self.main.get_history(sensor_id="vg-002")), 2)
        report = self.client.get(url).json()
        self.assertEqual(report["current_conditions"]["data"]["temperature_f"], 80)
        self.assertEqual(self.save(version=4, lifecycle="operational", interval=120).status_code, 200)
        self.assertEqual(self.main.get_sensors()[0]["reporting_interval_seconds"], 120)
        with closing(sqlite3.connect(self.db)) as db:
            cutoff = devices.station_settings(db)["vg-002"][2]
        self.assertEqual(len(load_sensor_telemetry(self.db, "vg-002", after_id=cutoff,
                             now=datetime.now(timezone.utc).timestamp())), 1)
