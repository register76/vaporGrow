import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from vaporgrow.garden_migrations import connect, migrate
from vaporgrow.garden_panel import panel
from vaporgrow.garden_setup import SPRING, TOMATOES, registry, setup


class SetupTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = self.root / "garden db"
        with closing(sqlite3.connect(self.path)) as db:
            db.executescript("""
                CREATE TABLE readings(id INTEGER PRIMARY KEY, sensor_id, timestamp);
                CREATE TABLE power_samples(reading_id, phase);
                INSERT INTO readings VALUES(1,'vg-001','yesterday');
                INSERT INTO power_samples VALUES(1,'awake');
            """)
        migrate(self.path, self.root / "original")

    def test_setup_and_repeat(self):
        self.assertEqual(panel(registry(self.path)), "")
        ids = setup(self.path, self.root / "first")
        self.assertEqual(registry(self.root / "first"), {})
        self.assertEqual(ids, setup(self.path, self.root / "second"))
        self.assertEqual(registry(self.path), {SPRING: {}})
        with closing(connect(self.path)) as db:
            for table in ("readings", "power_samples", "garden_sites", "garden_beds", "garden_seasons"):
                self.assertEqual(db.execute(f"SELECT count(*) FROM {table}").fetchone(), (1,))
            self.assertEqual(db.execute("SELECT count(*) FROM garden_entries").fetchone(), (0,))
        self.assertIn("TOM-001", panel(registry(self.path)))

    def test_season_reuse(self):
        site, bed, season = setup(self.path, self.root / "first", plants=(*TOMATOES, "BAS-001"))
        with closing(connect(self.path)) as db, db:
            db.execute("""INSERT INTO garden_entries
                (site_id,bed_id,season_id,plant_id,activity,local_date,timezone,source,actor,request_id)
                VALUES(?,?,?,1,'note','2027-03-12','America/New_York','manual','test','one')""",
                       (site, bed, season))
        self.assertEqual(setup(self.path, self.root / "next", "Summer 2027")[:2], (site, bed))
        seasons = registry(self.path)
        self.assertEqual(seasons["Summer 2027"], {})
        self.assertEqual(len(seasons[SPRING]), 4)
        self.assertIn('value="TOM-002"', panel(seasons))
        with closing(connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT season_id,plant_id FROM garden_entries").fetchall(), [(season, 1)])

    def test_conflict_rolls_back(self):
        setup(self.path, self.root / "first", plants=["BAS-001"])
        with self.assertRaises(ValueError):
            setup(self.path, self.root / "next", "Summer", ["BAS-002", "BAS-001"])
        self.assertEqual(registry(self.path), {SPRING: {"BAS-001": "Genovese Basil"}})

    def test_guards(self):
        with self.assertRaises(FileExistsError):
            setup(self.path, self.root / "original")
        with self.assertRaises(ValueError):
            setup(self.path, self.root / "bad", plants=["TOM-004"])
        with self.assertRaises(sqlite3.Error):
            setup(self.root / "missing", self.root / "unused")
        self.assertFalse((self.root / "missing").exists())
        self.assertEqual(registry(self.path), {})

    def test_legacy_and_escaping(self):
        self.assertEqual(registry(self.root / "original"), {})
        html = panel({'"><script>': {'<img>': '<svg>'}})
        for tag in ("<script>", "<img>", "<svg>"):
            self.assertNotIn(tag, html)
