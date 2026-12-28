import json
import re
import sqlite3
import tempfile
import unittest
from contextlib import closing
from html import unescape
from pathlib import Path

from vaporgrow.garden_migrations import migrate
from vaporgrow.garden_panel import panel
from vaporgrow.garden_setup import SPRING, registry, setup


class JournalPanelTests(unittest.TestCase):
    def test_targets_follow_database_ids(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / "garden.db"
            with closing(sqlite3.connect(path)) as db:
                db.executescript("CREATE TABLE readings(id INTEGER PRIMARY KEY, sensor_id, timestamp);"
                                 "CREATE TABLE power_samples(reading_id, phase);")
            migrate(path, root / "original")
            site, bed, season = setup(path, root / "before", plants=["TOM-002"])
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("UPDATE garden_plants SET id=89")
            targets = {}
            html = panel(registry(path, targets=targets), targets)
            data = json.loads(unescape(re.search(r'data-targets="([^"]+)"', html)[1]))
            self.assertEqual((data["site_id"], data["bed_id"]), (site, bed))
            self.assertEqual(data["seasons"][SPRING], {"id": season, "plants": {"TOM-002": 89}})

    def test_escaped_metadata(self):
        name = '"><script>alert(1)</script>'
        html = panel({name: {"TOM-001": name}}, {"seasons": {name: {}}})
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)
