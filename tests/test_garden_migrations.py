import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from vaporgrow.garden_migrations import check, connect, migrate


class MigrationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "old db.sqlite"
        self.backup = self.path.with_suffix(".bak")
        with closing(sqlite3.connect(self.path)) as db:
            db.executescript("""
                CREATE TABLE readings(id INTEGER PRIMARY KEY, sensor_id, timestamp);
                CREATE TABLE power_samples(reading_id REFERENCES readings, phase);
                INSERT INTO readings VALUES(1, 'VG-001', '2026-12-24');
                INSERT INTO power_samples VALUES(1, 'awake');
                PRAGMA user_version=7;
            """)

    def test_repeat_and_restore_snapshot(self):
        for wal in (False, True):
            with self.subTest(wal=wal), closing(connect(self.path)) as db:
                if wal:
                    db.execute("PRAGMA journal_mode=WAL")
                    db.execute("INSERT INTO readings VALUES(2,'VG-002','2026-12-25')")
                    db.commit()
                before = list(db.iterdump())
                self.assertTrue(migrate(self.path, self.backup))
                after = list(db.iterdump())
                self.assertFalse(migrate(self.path, self.backup))
                self.assertEqual(after, list(db.iterdump()))
                self.assertEqual(db.execute("PRAGMA user_version").fetchone(), (7,))
                self.assertEqual(db.execute("SELECT count(*) FROM garden_entries").fetchone(), (0,))
                with closing(connect(self.backup)) as copy:
                    check(copy)
                    self.assertEqual(before, list(copy.iterdump()))
                    for table in ("readings", "power_samples"):
                        query = f"SELECT * FROM {table}"
                        self.assertEqual(list(db.execute(query)), list(copy.execute(query)))
            self.backup.replace(self.path)

    def test_conflict_rolls_back_all_new_tables(self):
        with closing(connect(self.path)) as db:
            db.execute("CREATE TABLE garden_entries(dummy)")
            before = list(db.iterdump())
            with self.assertRaises(sqlite3.OperationalError):
                migrate(self.path, self.backup)
            self.assertEqual(before, list(db.iterdump()))

    def test_never_overwrite_or_create_source(self):
        self.backup.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            migrate(self.path, self.backup)
        self.assertEqual(self.backup.read_bytes(), b"keep")
        self.path.unlink()
        with self.assertRaises(sqlite3.OperationalError):
            migrate(self.path, self.backup)
        self.assertFalse(self.path.exists())

    def test_future_version_and_drift(self):
        migrate(self.path, self.backup)
        with closing(connect(self.path)) as db:
            db.execute("DROP INDEX garden_history")
            with self.assertRaisesRegex(ValueError, "schema"):
                migrate(self.path, self.backup)
            db.execute("INSERT INTO garden_migrations(version) VALUES(2)")
            db.commit()
            with self.assertRaisesRegex(ValueError, "history"):
                migrate(self.path, self.backup)

    def test_targets_and_retries(self):
        migrate(self.path, self.backup)
        with closing(connect(self.path)) as db:
            db.executescript("""
                INSERT INTO garden_sites VALUES(1,'Backyard','America/New_York');
                INSERT INTO garden_beds VALUES(1,1,'BED-001'),(2,1,'BED-002');
                INSERT INTO garden_seasons VALUES(1,1,'Spring 2027');
                INSERT INTO garden_plants VALUES(1,1,1,1,'TOM-001','Italian heirloom');
            """)
            sql = """INSERT INTO garden_entries
                (site_id,bed_id,season_id,plant_id,request_id,activity,local_date,timezone,source,actor)
                VALUES(1,?,?,?,?,?,'2026-12-24','America/New_York','manual','owner')"""
            db.execute(sql, (1, None, None, 'a', 'soil preparation'))
            db.execute(sql, (1, 1, 1, 'b', 'pruning'))
            for args in [(1,1,1,'b'), (2,1,1,'c'), (1,None,1,'d'), (1,1,99,'e')]:
                with self.assertRaises(sqlite3.IntegrityError):
                    db.execute(sql, (*args, 'pruning'))
            self.assertEqual(db.execute("SELECT count(occurred_utc) FROM garden_entries").fetchone(), (0,))
