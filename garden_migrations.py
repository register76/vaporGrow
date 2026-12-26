"""Explicit, offline Garden Journal migration. Never runs on server startup."""

import argparse
import os
import sqlite3
from contextlib import closing
from pathlib import Path


V1 = (
    """CREATE TABLE garden_sites (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL CHECK(trim(name) <> ''),
        timezone TEXT NOT NULL CHECK(trim(timezone) <> '')
    )""",
    """CREATE TABLE garden_beds (
        id INTEGER PRIMARY KEY,
        site_id INTEGER NOT NULL REFERENCES garden_sites,
        code TEXT NOT NULL CHECK(trim(code) <> ''),
        UNIQUE(site_id, code), UNIQUE(site_id, id)
    )""",
    """CREATE TABLE garden_seasons (
        id INTEGER PRIMARY KEY,
        site_id INTEGER NOT NULL REFERENCES garden_sites,
        name TEXT NOT NULL CHECK(trim(name) <> ''),
        UNIQUE(site_id, name), UNIQUE(site_id, id)
    )""",
    """CREATE TABLE garden_plants (
        id INTEGER PRIMARY KEY,
        site_id INTEGER NOT NULL,
        bed_id INTEGER NOT NULL,
        season_id INTEGER NOT NULL,
        code TEXT NOT NULL UNIQUE CHECK(trim(code) <> ''),
        variety TEXT NOT NULL CHECK(trim(variety) <> ''),
        FOREIGN KEY(site_id, bed_id) REFERENCES garden_beds(site_id, id),
        FOREIGN KEY(site_id, season_id) REFERENCES garden_seasons(site_id, id),
        UNIQUE(bed_id, season_id, id)
    )""",
    """CREATE TABLE garden_entries (
        id INTEGER PRIMARY KEY,
        site_id INTEGER NOT NULL,
        bed_id INTEGER NOT NULL,
        season_id INTEGER,
        plant_id INTEGER,
        activity TEXT NOT NULL CHECK(trim(activity) <> ''),
        local_date TEXT NOT NULL CHECK(date(local_date, '+0 days') IS local_date),
        occurred_utc TEXT,
        timezone TEXT NOT NULL CHECK(trim(timezone) <> ''),
        created_utc TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
        source TEXT NOT NULL CHECK(source IN ('manual','device','system')),
        actor TEXT NOT NULL CHECK(trim(actor) <> ''),
        request_id TEXT NOT NULL CHECK(trim(request_id) <> ''),
        notes TEXT NOT NULL DEFAULT '',
        details TEXT NOT NULL DEFAULT '{}' CHECK(json_valid(details) AND json_type(details)='object'),
        UNIQUE(actor, request_id),
        CHECK(plant_id IS NULL OR season_id IS NOT NULL),
        FOREIGN KEY(site_id, bed_id) REFERENCES garden_beds(site_id, id),
        FOREIGN KEY(site_id, season_id) REFERENCES garden_seasons(site_id, id),
        FOREIGN KEY(bed_id, season_id, plant_id)
            REFERENCES garden_plants(bed_id, season_id, id)
    )""",
    "CREATE INDEX garden_history ON garden_entries(bed_id, local_date DESC, id DESC)",
    "CREATE INDEX garden_plant_history ON garden_entries(plant_id, local_date DESC, id DESC)",
)


def connect(path):
    """Callers own the connection. Never create a missing application DB."""
    db = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=rw", uri=True)
    db.execute("PRAGMA foreign_keys=ON")
    return db


def check(db):
    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError("Database integrity check failed")
    if db.execute("PRAGMA foreign_key_check").fetchone():
        raise ValueError("Foreign key violation")


def snapshot(source, destination):
    # Exclusive creation prevents reuse of an old backup, including the source.
    fd = os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(fd)
    try:
        with closing(connect(source)) as reader, closing(connect(destination)) as copy:
            reader.backup(copy)
            check(copy)
    except BaseException:
        Path(destination).unlink(missing_ok=True)
        raise


def migrate(source, destination):
    with closing(connect(source)) as db, db:
        # Reserve the writer before checking the version and taking the snapshot.
        db.execute("BEGIN IMMEDIATE")
        db.execute("SELECT id, sensor_id, timestamp FROM readings LIMIT 0")
        db.execute("SELECT reading_id, phase FROM power_samples LIMIT 0")
        check(db)
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='garden_migrations'").fetchone():
            versions = db.execute("SELECT version FROM garden_migrations ORDER BY version").fetchall()
            if versions != [(1,)]:
                raise ValueError("Unknown journal migration history")
            for statement in V1:
                name = statement.split()[2]
                if db.execute("SELECT sql FROM sqlite_master WHERE name=?", (name,)).fetchone() != (statement,):
                    raise ValueError(f"Unexpected journal schema for {name}")
            return False

        snapshot(source, destination)
        db.execute("""CREATE TABLE garden_migrations (
            version INTEGER PRIMARY KEY,
            applied_utc TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""")
        for statement in V1:
            db.execute(statement)
        db.execute("INSERT INTO garden_migrations(version) VALUES (1)")
        check(db)
        return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--backup", type=Path, required=True)
    args = parser.parse_args()
    if migrate(args.database, args.backup):
        print("Journal v1 applied. Verified backup:", args.backup)
    else:
        print("Journal v1 already present. No changes.")
