"""Scoped, shared garden plans, separate from historical journal records."""
import argparse
import re
import sqlite3
from contextlib import closing
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from fastapi import HTTPException, Request
from pydantic import Field, StringConstraints, model_validator

from backend.garden_journal import Day, Model, Conflict
from backend.garden_migrations import check, connect, snapshot
from backend.garden_photos import add_counts

SCHEMA = (
    """CREATE TABLE garden_tasks (
        site_id INTEGER NOT NULL,
        bed_id INTEGER NOT NULL,
        id TEXT NOT NULL,
        due_date TEXT NOT NULL CHECK(date(due_date, '+0 days') IS due_date),
        title TEXT NOT NULL CHECK(length(trim(title)) BETWEEN 1 AND 120),
        category TEXT NOT NULL CHECK(category IN ('planting','watering','maintenance','fertilizer','harvest','other')),
        notes TEXT NOT NULL CHECK(length(notes) <= 2000),
        status TEXT NOT NULL CHECK(status IN ('planned','completed','cancelled')),
        version INTEGER NOT NULL DEFAULT 0 CHECK(version >= 0),
        created_by TEXT NOT NULL,
        updated_by TEXT NOT NULL,
        created_utc TEXT NOT NULL,
        updated_utc TEXT NOT NULL,
        completed_utc TEXT,
        PRIMARY KEY(site_id, bed_id, id),
        FOREIGN KEY(site_id, bed_id) REFERENCES garden_beds(site_id, id),
        CHECK((status='completed') = (completed_utc IS NOT NULL))
    )""",
    "CREATE INDEX garden_task_dates ON garden_tasks(site_id, bed_id, due_date, id)",
)
CATEGORIES = Literal["planting", "watering", "maintenance", "fertilizer", "harvest", "other"]
Status = Literal["planned", "completed", "cancelled"]
MAX_MONTH_ITEMS = 1000
MUTABLE = ("due_date", "title", "category", "notes", "status")


def migrate(path, backup):
    """Explicit offline migration; never called from application startup or writes."""
    with closing(connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        check(db)
        if db.execute("SELECT version FROM garden_migrations ORDER BY version").fetchall() != [(1,)]:
            raise ValueError("Unexpected journal migration history")
        db.execute("SELECT site_id, bed_id, local_date FROM garden_entries LIMIT 0")
        existing = [db.execute("SELECT sql FROM sqlite_master WHERE name=?",
                               (statement.split()[2],)).fetchone() for statement in SCHEMA]
        if existing == [(statement,) for statement in SCHEMA]:
            return False
        if any(existing):
            raise ValueError("Unexpected or incomplete calendar schema")
        snapshot(path, backup)
        for statement in SCHEMA:
            db.execute(statement)
        check(db)
        return True


class Task(Model):
    id: Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$")]
    version: int | None = Field(default=None, ge=0, le=2**53-2)
    due_date: Day
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    category: CATEGORIES
    notes: str = Field(default="", max_length=2000)
    status: Status = "planned"

    @model_validator(mode="after")
    def valid_date(self):
        day = date.fromisoformat(self.due_date)
        if not 1900 <= day.year <= 9998:
            raise ValueError("Unsupported date")
        return self


def month_bounds(month):
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}", month):
        raise ValueError("Use YYYY-MM")
    first = date.fromisoformat(month + "-01")
    if not 1900 <= first.year <= 9998:
        raise ValueError("Unsupported month")
    end = date(first.year + (first.month == 12), first.month % 12 + 1, 1)
    return first.isoformat(), end.isoformat()


def _zone(db, scope):
    row = db.execute("""SELECT s.timezone FROM garden_sites s
        JOIN garden_beds b ON b.site_id=s.id WHERE s.id=? AND b.id=?""", scope).fetchone()
    if row is None:
        raise HTTPException(403, "Garden access denied")
    return ZoneInfo(row[0])


def _public(row):
    return {k: row[k] for k in ("id", "version", *MUTABLE, "completed_utc")}


def month_calendar(path, scope, month, *, now=None):
    start, end = month_bounds(month)
    with closing(connect(path)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        zone = _zone(db, scope)
        today = (now or datetime.now(timezone.utc)).astimezone(zone).date().isoformat()
        tasks = db.execute("""SELECT * FROM garden_tasks WHERE site_id=? AND bed_id=?
            AND due_date>=? AND due_date<? ORDER BY due_date, id LIMIT ?""",
            (*scope, start, end, MAX_MONTH_ITEMS + 1)).fetchall()
        rows = [dict(row) for row in db.execute("""SELECT id, site_id, bed_id, actor, request_id,
            local_date, activity, substr(notes,1,240) AS notes FROM garden_entries
            WHERE site_id=? AND bed_id=? AND local_date>=? AND local_date<?
            ORDER BY local_date, id LIMIT ?""",
            (*scope, start, end, MAX_MONTH_ITEMS + 1))]
    truncated = len(tasks) > MAX_MONTH_ITEMS or len(rows) > MAX_MONTH_ITEMS
    rows = rows[:MAX_MONTH_ITEMS]
    add_counts(rows)
    entries = []
    for row in rows:
        item = {k: row[k] for k in ("id", "local_date", "activity")}
        item["summary"] = " ".join(row["notes"].split())[:160]
        # Missing count is unknown, not zero (e.g. media unavailable).
        item["photo_count"] = row.get("photo_count")
        entries.append(item)
    return {"month": month, "timezone": zone.key, "today": today,
            "tasks": [_public(t) for t in tasks[:MAX_MONTH_ITEMS]], "entries": entries,
            "truncated": truncated}


def save_task(path, scope, task, actor):
    values = task.model_dump()
    instant = datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    with closing(connect(path)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN IMMEDIATE")
        _zone(db, scope)
        previous = db.execute("SELECT * FROM garden_tasks WHERE site_id=? AND bed_id=? AND id=?",
                              (*scope, task.id)).fetchone()
        if previous is not None:
            same = all(previous[k] == values[k] for k in MUTABLE)
            # Allow an unchanged retry after a lost response, never duplicate the task.
            if same and ((task.version is None and previous["version"] == 0) or
                         (task.version is not None and previous["version"] in (task.version, task.version + 1))):
                return _public(previous)
            if task.version != previous["version"]:
                raise Conflict("Task changed")
            completed = (previous["completed_utc"] or instant) if task.status == "completed" else None
            row = db.execute("""UPDATE garden_tasks SET due_date=?, title=?, category=?, notes=?, status=?,
                updated_by=?, updated_utc=?, completed_utc=?, version=version+1
                WHERE site_id=? AND bed_id=? AND id=? RETURNING *""",
                (*(values[k] for k in MUTABLE), actor, instant, completed, *scope, task.id)).fetchone()
        else:
            if task.version is not None:
                raise HTTPException(404, "Task unavailable")
            row = db.execute("""INSERT INTO garden_tasks(site_id, bed_id, id, due_date, title, category,
                notes, status, created_by, updated_by, created_utc, updated_utc, completed_utc)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?) RETURNING *""",
                (*scope, task.id, *(values[k] for k in MUTABLE), actor, actor, instant, instant,
                 instant if task.status == "completed" else None)).fetchone()
        return _public(row)


def install(router, database):
    @router.get("/calendar")
    def calendar(request: Request, month: str):
        user = request.state.gardener
        result = month_calendar(database, (user.access.site_id, user.access.bed_id), month)
        result["can_write"] = user.can_write
        return result

    @router.post("/calendar")
    def submit(request: Request, task: Task):
        user = request.state.gardener
        try:
            return save_task(database, (user.access.site_id, user.access.bed_id), task, user.email)
        except Conflict:
            raise HTTPException(409, "Task changed. Refresh the calendar before editing again.") from None


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Offline, additive garden calendar migration")
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--backup", type=Path, required=True)
    args = parser.parse_args()
    if migrate(args.database, args.backup):
        print("Calendar applied. Verified backup:", args.backup)
    else:
        print("Calendar already present. No changes.")
