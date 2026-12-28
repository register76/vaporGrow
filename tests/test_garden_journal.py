import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

from vaporgrow.garden_journal import Conflict, Entry, FIELDS, history, save
from vaporgrow.garden_migrations import connect, migrate
from vaporgrow.garden_setup import setup


class JournalTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.path = root / "test.db"
        with closing(sqlite3.connect(self.path)) as db:
            db.executescript("""
                CREATE TABLE readings(id INTEGER PRIMARY KEY, sensor_id, timestamp);
                CREATE TABLE power_samples(reading_id, phase);
            """)
        migrate(self.path, root / "legacy")
        site, bed, season = setup(self.path, root / "empty", plants=["TOM-001"])
        self.scope = dict(site_id=site, bed_id=bed)
        self.entry = dict(**self.scope, season_id=season, activity="soil_preparation",
                          local_date="2026-12-15", notes="Cut back grass", request_id="one")

    def add(self, actor="gardener", **changes):
        return save(self.path, self.entry | changes, actor=actor)

    def test_date_only_without_sensors(self):
        saved = self.add(season_id=None)
        self.assertIsNone(saved["occurred_utc"])
        self.assertEqual(saved["timezone"], "America/New_York")
        self.assertEqual(saved["source"], "manual")
        self.assertEqual(history(self.path, **self.scope)["items"], [saved])

    def test_local_boundary(self):
        self.add(occurred_utc="2026-12-16T04:59:59Z")
        with self.assertRaises(ValueError):
            self.add(request_id="two", occurred_utc="2026-12-16T05:00:00Z")

    def test_retries(self):
        with ThreadPoolExecutor(2) as pool:
            a, b = pool.map(lambda _: self.add(), range(2))
        self.assertEqual(a, b)
        with self.assertRaises(Conflict):
            self.add(notes="changed")
        self.assertNotEqual(self.add(actor="another")["id"], a["id"])
        self.assertEqual(len(history(self.path, **self.scope)["items"]), 2)

    def test_no_spoofing(self):
        for key in ("actor", "source", "created_utc", "timezone", "id"):
            with self.assertRaises(ValueError):
                save(self.path, self.entry | {key: "fake"}, actor="real")

    def test_wrong_target(self):
        with closing(connect(self.path)) as db, db:
            db.execute("INSERT INTO garden_seasons(site_id,name) VALUES(1,'Other')")
            db.execute("INSERT INTO garden_beds(site_id,code) VALUES(1,'Other')")
        for changes in (dict(plant_id=2), dict(site_id=2), dict(season_id=3),
                        dict(plant_id=1, season_id=2), dict(plant_id=1, bed_id=2),
                        dict(plant_id=1, season_id=None)):
            with self.assertRaises(ValueError):
                self.add(**changes)
        self.assertEqual(history(self.path, **self.scope)["items"], [])

    def test_pages(self):
        self.add()
        second = self.add(request_id="two", activity="pruning", plant_id=1)
        self.add(request_id="three", local_date="2026-12-12")
        args = dict(**self.scope, limit=1)
        seen = []
        for _ in range(3):
            page = history(self.path, **args)
            seen.append(page["items"][0]["request_id"])
            args.update(page["next"] or {})
        self.assertIsNone(page["next"])
        self.assertEqual(seen, ["two", "one", "three"])
        selected = history(self.path, **self.scope, activity="pruning", plant_id=1,
                           source="manual", season_id=1)
        self.assertEqual(selected["items"], [second])
        self.assertFalse(history(self.path, **self.scope, source="device")["items"])
        self.assertFalse(history(self.path, site_id=1, bed_id=2)["items"])
        for invalid in (dict(limit=101), dict(before_id=1), dict(limit=True)):
            with self.assertRaises(ValueError):
                history(self.path, **self.scope, **invalid)

    def test_activity_details(self):
        examples = {
            "soil_preparation": dict(method="mulch"), "soil_test": dict(lab="local"),
            "sowing": dict(batch="A", count=3), "transplanting": dict(position="north"),
            "watering": dict(amount=2, unit="L"), "fertilizer": dict(amount=1, unit="oz"),
            "pruning": dict(material="leaf", count=1, reason="damage"),
            "fungicide": dict(product="sample", target_disease="spot"),
            "neem_oil": dict(dilution="as labeled", method="spray", amount=30, unit="mL"),
            "growth_observation": dict(height=10, height_unit="cm"),
            "harvest": dict(amount=1, unit="lb"), "note": {},
        }
        self.assertEqual(set(examples), set(FIELDS))
        for activity, details in examples.items():
            saved = self.add(request_id=activity, activity=activity, details=details)
            self.assertEqual(saved["details"], details)

    def test_rejected_values(self):
        for bad in (dict(notes=" "), dict(request_id=""), dict(local_date="2027-02-29"),
                    dict(activity="unknown"), dict(occurred_utc="12:30"),
                    dict(details={"material": "leaf"}), dict(details={"unknown": 1}),
                    dict(activity="pruning", details={"count": True})):
            with self.assertRaises(ValueError):
                Entry.model_validate(self.entry | bad)
        for amount, unit in [(0, "L"), (-1, "gal"), (float("nan"), "L"),
                             (True, "L"), (2, "kg"), (1, None), (None, "L")]:
            with self.assertRaises(ValueError):
                self.add(activity="watering", details=dict(amount=amount, unit=unit))
