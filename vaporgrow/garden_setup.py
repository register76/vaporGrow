"""Explicit local setup of Home Garden. No writes on startup."""
import argparse
import re
import sqlite3
from contextlib import closing
from pathlib import Path

from vaporgrow.garden_migrations import V1, check, connect, snapshot

SITE = "Home Garden"
ZONE = "America/New_York"
BED = "BED-001"
SPRING = "Spring 2027"
TOMATOES = ("TOM-001", "TOM-002", "TOM-003")


def site_id(db):
    rows = db.execute("SELECT id, timezone FROM garden_sites WHERE name=?", (SITE,)).fetchall()
    if not rows:
        return None
    if len(rows) != 1 or rows[0][1] != ZONE:
        raise ValueError("Ambiguous site or unexpected timezone")
    return rows[0][0]


def setup(path, backup, season=SPRING, plants=()):
    if not season.strip() or season != season.strip():
        raise ValueError("Expected a season name without surrounding whitespace")
    with closing(connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        check(db)
        if db.execute("SELECT version FROM garden_migrations").fetchall() != [(1,)]:
            raise ValueError("Expected GJ-001")
        for ddl in V1:
            name = ddl.split()[2]
            if db.execute("SELECT sql FROM sqlite_master WHERE name=?", (name,)).fetchone() != (ddl,):
                raise ValueError(f"Unexpected schema for {name}")
        site = site_id(db)
        snapshot(path, backup)
        if site is None:
            site = db.execute("INSERT INTO garden_sites(name,timezone) VALUES (?,?)",
                              (SITE, ZONE)).lastrowid
        db.execute("INSERT INTO garden_beds(site_id,code) VALUES (?,?) ON CONFLICT(site_id,code) DO NOTHING",
                   (site, BED))
        bed = db.execute("SELECT id FROM garden_beds WHERE site_id=? AND code=?", (site, BED)).fetchone()[0]
        db.execute("INSERT INTO garden_seasons(site_id,name) VALUES (?,?) ON CONFLICT(site_id,name) DO NOTHING",
                   (site, season))
        sid = db.execute("SELECT id FROM garden_seasons WHERE site_id=? AND name=?", (site, season)).fetchone()[0]
        for code in plants:
            if code in TOMATOES and season == SPRING:
                variety = "Italian Heirloom"
            elif re.fullmatch(r"BAS-[0-9]{3}", code) and code != "BAS-000":
                variety = "Genovese Basil"
            else:
                raise ValueError(f"Unexpected plant for this season: {code}")
            expected = (site, bed, sid, variety)
            row = db.execute("SELECT site_id,bed_id,season_id,variety FROM garden_plants WHERE code=?",
                             (code,)).fetchone()
            if row is None:
                db.execute("INSERT INTO garden_plants(site_id,bed_id,season_id,variety,code) VALUES (?,?,?,?,?)",
                           (*expected, code))
            elif row != expected:
                raise ValueError(f"Plant ID already assigned: {code}")
        check(db)
        return site, bed, sid


def registry(path, *, targets=None):
    """Return newest configured season first. Optionally collect IDs in the same snapshot."""
    uri = Path(path).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True, timeout=0.25)) as db:
        db.execute("BEGIN")
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='garden_sites'").fetchone():
            return {}
        rows = db.execute("""
            SELECT s.name, p.code, p.variety, s.site_id, b.id, s.id, p.id FROM garden_seasons s
            JOIN garden_beds b ON b.site_id=s.site_id
            LEFT JOIN garden_plants p ON p.bed_id=b.id AND p.season_id=s.id
            WHERE s.site_id=? AND b.code=? ORDER BY s.id DESC,p.code
        """, (site_id(db), BED))
        seasons = {}
        for season, code, variety, site, bed, sid, pid in rows:
            if targets is not None:
                targets.update(site_id=site, bed_id=bed, timezone=ZONE)
                item = targets.setdefault("seasons", {}).setdefault(season, {"id": sid, "plants": {}})
                if code:
                    item["plants"][code] = pid
            plants = seasons.setdefault(season, {})
            if code:
                plants[code] = variety
        return seasons


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--backup", type=Path, required=True)
    parser.add_argument("--season", default=SPRING)
    parser.add_argument("--plant", action="append", default=[], help="Register a confirmed transplant")
    args = parser.parse_args()
    print("Site, bed, season IDs:", setup(args.database, args.backup, args.season, args.plant))
    print("Verified snapshot:", args.backup)
    print("Registered plants:", registry(args.database)[args.season])
