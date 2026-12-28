import os
import unittest
from datetime import date, datetime
from unittest.mock import patch

from fastapi.testclient import TestClient

from vaporgrow import solar


class Sun(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {}))
        for key in ("VAPORGROW_LATITUDE", "VAPORGROW_LONGITUDE"):
            os.environ.pop(key, None)

    def test_tampa_seasons_and_dst(self):
        for day, rise, setting in [
            ("2026-12-22", "07:17", "17:40"), ("2026-06-21", "06:34", "20:29"),
            ("2026-03-08", "07:47", "19:35"), ("2026-11-01", "06:41", "17:45")
        ]:
            events = solar.daylight(date.fromisoformat(day), *solar.location())
            for event, clock in zip(events, (rise, setting)):
                expected = datetime.fromisoformat(day+"T"+clock).replace(tzinfo=solar.ZONE)
                self.assertLess(abs(event-expected.timestamp()), 120)

    def test_phase_boundaries_and_year_rollover(self):
        rise, setting = solar.daylight(date(2026, 12, 31), *solar.location())
        for stamp, phase in [(rise-1, "Dawn"), (rise, "Daylight"),
                             (setting, "Dusk"), (setting+7200, "Night")]:
            data = solar.report(stamp)
            self.assertEqual(data["phase"], phase)
            self.assertEqual(data["daylight_seconds"], setting-rise)
            self.assertGreater(data["next_sunrise_ms"], stamp*1000)
            self.assertGreater(data["change_seconds"], 0)

    def test_api_and_configuration(self):
        with patch.dict(os.environ, VAPORGROW_DB_PATH=":memory:"):
            from vaporgrow.main import app
            with TestClient(app) as client:
                data = client.get("/api/solar").json()
                self.assertEqual(data["timezone"], "America/New_York")
                self.assertNotIn("latitude", data)
                os.environ["VAPORGROW_LATITUDE"] = "28"
                self.assertEqual(client.get("/api/solar").status_code, 503)
                os.environ["VAPORGROW_LONGITUDE"] = "-80"
                self.assertEqual(solar.location(), (28, -80))
                os.environ["VAPORGROW_LATITUDE"] = "nan"
                self.assertEqual(client.get("/api/solar").status_code, 503)
