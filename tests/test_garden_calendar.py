import os
import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from backend.garden_access import Access, User
from backend.garden_api import garden_router
from backend.garden_calendar import migrate, month_bounds, month_calendar
from backend.garden_migrations import migrate as journal_migrate
from backend.garden_setup import setup

URL = "/api/garden/calendar"
ORIGIN = "https://garden.example.org"
HEADERS = {"Origin": ORIGIN, "X-VaporGrow-Journal": "1"}
TASK = dict(id="12345678-1234-4123-8123-123456789abc", due_date="2027-01-02",
            title="Check seedlings", category="planting", notes="Tray 1")
ENTRY = dict(site_id=1, bed_id=1, activity="sowing", local_date="2027-01-02",
             notes="Italian Heirloom", request_id="seed")


class CalendarTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.db = self.root / "db"
        with closing(sqlite3.connect(self.db)) as db:
            db.executescript("""CREATE TABLE readings(id INTEGER PRIMARY KEY,sensor_id,timestamp);
                CREATE TABLE power_samples(reading_id,phase);
                INSERT INTO readings VALUES(1,'vg-001','2027-01-01');""")
        journal_migrate(self.db, self.root / "legacy")
        setup(self.db, self.root / "setup")
        self.access = Access("https://example.cloudflareaccess.com", "a"*64, ORIGIN, 1, 1, {})
        self.user = User("helper@example.org", "gardener", self.access)
        app = FastAPI()
        app.include_router(garden_router(self.db))
        self.client = self.enterContext(TestClient(app))
        self.enterContext(patch("backend.garden_api.identify", side_effect=lambda request: self.user))
        self.enterContext(patch.dict(os.environ, VAPORGROW_GARDEN_PHOTOS=""))
        self.backup = self.root / "calendar-backup"

    def apply(self):
        self.assertTrue(migrate(self.db, self.backup))

    def post(self, body):
        return self.client.post(URL, json=body, headers=HEADERS)

    def get(self, month="2027-01"):
        return self.client.get(URL, params={"month": month})

    def test_migration_explicit_backup_preserves_data_and_repeat(self):
        self.assertEqual(self.get().status_code, 503)
        self.assertEqual(self.client.post("/api/garden/entries", headers=HEADERS, json=ENTRY).status_code, 200)
        self.apply()
        self.assertFalse(migrate(self.db, self.root / "unused"))
        self.assertFalse((self.root / "unused").exists())
        with closing(sqlite3.connect(self.backup)) as old, closing(sqlite3.connect(self.db)) as new:
            self.assertEqual(old.execute("SELECT * FROM readings").fetchall(), new.execute("SELECT * FROM readings").fetchall())
            self.assertEqual(old.execute("SELECT * FROM garden_entries").fetchall(), new.execute("SELECT * FROM garden_entries").fetchall())
            self.assertIsNone(old.execute("SELECT name FROM sqlite_master WHERE name='garden_tasks'").fetchone())
            self.assertEqual(new.execute("PRAGMA integrity_check").fetchone(), ("ok",))
            self.assertEqual(new.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_migration_existing_backup_and_partial_schema_fail_closed(self):
        self.backup.write_text("do not overwrite")
        with self.assertRaises(FileExistsError):
            migrate(self.db, self.backup)
        self.assertEqual(self.backup.read_text(), "do not overwrite")
        self.assertEqual(self.get().status_code, 503)
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("CREATE TABLE garden_tasks(id TEXT)")
        with self.assertRaises(ValueError):
            migrate(self.db, self.root / "new")

    def test_create_retry_update_complete_reopen_cancel_and_stale_conflict(self):
        self.apply()
        first = self.post(TASK)
        self.assertEqual(first.status_code, 200, first.text)
        original = first.json()
        self.assertEqual(original["version"], 0)
        self.assertEqual(self.post(TASK).json(), original)
        self.assertEqual(self.post(TASK | {"title": "Other"}).status_code, 409)
        updated = TASK | {"version": 0, "status": "completed"}
        completed = self.post(updated).json()
        self.assertEqual(completed["version"], 1)
        self.assertIsNotNone(completed["completed_utc"])
        self.assertEqual(self.post(updated).json(), completed)
        self.assertEqual(self.post(TASK | {"version": 0, "title": "Stale"}).status_code, 409)
        reopened = self.post(TASK | {"version": 1}).json()
        self.assertEqual(reopened["version"], 2)
        self.assertIsNone(reopened["completed_utc"])
        cancelled = self.post(TASK | {"version": 2, "status": "cancelled"}).json()
        self.assertEqual(cancelled["status"], "cancelled")
        self.assertEqual(self.get().json()["tasks"], [cancelled])
        self.assertEqual(self.get().json()["entries"], [])

    def test_read_scope_timezone_journal_and_photo_count(self):
        self.apply()
        self.post(TASK)
        result = self.client.post("/api/garden/entries", headers=HEADERS, json=ENTRY)
        self.assertEqual(result.status_code, 200)
        def count(rows):
            rows[0]["photo_count"] = 2
        with patch("backend.garden_calendar.add_counts", side_effect=count):
            data = self.get().json()
        self.assertEqual(data["entries"], [{"id": result.json()["id"], "local_date": "2027-01-02",
            "activity": "sowing", "summary": "Italian Heirloom", "photo_count": 2}])
        self.assertNotIn("created_by", data["tasks"][0])
        self.assertNotIn("request_id", data["entries"][0])
        self.assertTrue(self.get().headers["cache-control"].endswith("no-store"))
        self.assertIsNone(self.get().json()["entries"][0]["photo_count"])
        self.assertEqual(self.get("2026-12").json()["tasks"], [])
        self.assertEqual(self.get("2027-02").json()["entries"], [])
        near_midnight = datetime(2027, 1, 2, 2, tzinfo=timezone.utc)
        self.assertEqual(month_calendar(self.db, (1, 1), "2027-01", now=near_midnight)["today"], "2027-01-01")
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("INSERT INTO garden_beds(site_id,code) VALUES(1,'other')")
        self.user = User("other@example.org", "gardener", Access(
            self.access.issuer, self.access.audience, ORIGIN, 1, 2, {}))
        self.assertEqual(self.get().json()["tasks"], [])
        self.assertEqual(self.get().json()["entries"], [])
        self.assertEqual(self.post(TASK | {"version": 0}).status_code, 404)
        self.assertEqual(self.post(TASK).status_code, 200)
        self.user = User("helper@example.org", "gardener", self.access)
        self.assertEqual(len(self.get().json()["tasks"]), 1)

    def test_roles_and_write_guards(self):
        self.apply()
        self.user = User("reader@example.org", "viewer", self.access)
        self.assertFalse(self.get().json()["can_write"])
        self.assertEqual(self.post(TASK).status_code, 403)
        self.user = User("helper@example.org", "gardener", self.access)
        self.assertEqual(self.client.post(URL, json=TASK).status_code, 403)
        self.assertEqual(self.client.post(URL, headers=HEADERS | {"Origin":"https://other.example.org"}, json=TASK).status_code, 403)
        self.assertEqual(self.client.post(URL, headers=HEADERS, content="test").status_code, 415)
        self.assertEqual(self.client.post(URL, headers=HEADERS, json={"notes":"x"*66000}).status_code, 413)
        with patch("backend.garden_api.identify", side_effect=HTTPException(401, "Required")):
            self.assertEqual(self.get().status_code, 401)
            self.assertEqual(self.post(TASK).status_code, 401)
        self.assertEqual(self.get().json()["tasks"], [])

    def test_bad_input_and_month_bounds(self):
        self.apply()
        for changes in ({"due_date":"2027-02-29"}, {"due_date":"1899-12-31"}, {"due_date":"2027-1-2"},
                        {"category":"unknown"}, {"status":"invalid"}, {"title":" "}, {"title":"x"*121},
                        {"id":"invalid"}, {"version": True}, {"site_id":2}, {"notes":"x"*2001}):
            with self.subTest(changes=str(changes)[:100]):
                self.assertEqual(self.post(TASK | changes).status_code, 422)
        for month in ("2027-00", "2027-13", "2027-1", "1899-12", "9999-01", "2027-01-01"):
            self.assertEqual(self.get(month).status_code, 422)
        self.assertEqual(month_bounds("2028-02"), ("2028-02-01", "2028-03-01"))
        self.assertEqual(month_bounds("2027-12"), ("2027-12-01", "2028-01-01"))

    def test_truncation_explicit(self):
        self.apply()
        self.post(TASK)
        self.post(TASK | {"id": "22345678-1234-4123-8123-123456789abc"})
        with patch("backend.garden_calendar.MAX_MONTH_ITEMS", 1):
            result = self.get().json()
        self.assertTrue(result["truncated"])
        self.assertEqual(len(result["tasks"]), 1)
