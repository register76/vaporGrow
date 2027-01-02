"""GJ-003A. Internal manual-entry storage. Authorization belongs to the caller."""
import json
import sqlite3
from contextlib import closing
from datetime import date, datetime
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from backend.garden_migrations import connect

Id = Annotated[int, Field(gt=0, le=2**63 - 1)]
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Day = Annotated[str, StringConstraints(pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")]
Activity = Literal["soil_preparation", "soil_test", "sowing", "transplanting",
                   "watering", "fertilizer", "pruning", "fungicide", "neem_oil",
                   "growth_observation", "harvest", "note"]
Source = Literal["manual", "device", "system"]
VOLUME = {"mL", "L", "fl oz", "gal"}
MASS = {"g", "kg", "oz", "lb"}
APPLICATION = {"product", "amount", "unit", "method"}
SPRAY = APPLICATION | {"dilution"}
FIELDS = {
    "soil_preparation": {"method"},
    "soil_test": {"lab", "sample_id", "method"},
    "sowing": {"variety", "count", "batch"},
    "transplanting": {"position", "batch"},
    "watering": {"amount", "unit", "method"},
    "fertilizer": APPLICATION,
    "pruning": {"material", "count", "reason"},
    "fungicide": SPRAY | {"target_disease"},
    "neem_oil": SPRAY,
    "growth_observation": {"height", "height_unit"},
    "harvest": {"count", "amount", "unit", "flavor"},
    "note": set(),
}


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Details(Model):
    product: Label | None = None
    method: Label | None = None
    amount: float | None = Field(default=None, gt=0)
    unit: Label | None = None
    dilution: Label | None = None
    target_disease: Label | None = None
    material: Label | None = None
    reason: Label | None = None
    count: Id | None = None
    variety: Label | None = None
    batch: Label | None = None
    position: Label | None = None
    lab: Label | None = None
    sample_id: Label | None = None
    height: float | None = Field(default=None, gt=0)
    height_unit: Literal["cm", "in"] | None = None
    flavor: Label | None = None


class Entry(Model):
    site_id: Id
    bed_id: Id
    season_id: Id | None = None
    plant_id: Id | None = None
    activity: Activity
    local_date: Day
    occurred_utc: str | None = Field(default=None, pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}([.][0-9]{1,6})?Z$")
    request_id: Label
    notes: str = Field(default="", max_length=4000)
    details: Details = Field(default_factory=Details)

    @model_validator(mode="after")
    def validate_event(self):
        date.fromisoformat(self.local_date)
        if self.occurred_utc:
            datetime.fromisoformat(self.occurred_utc)
        if self.plant_id and not self.season_id:
            raise ValueError("A plant requires its season")
        d = self.details
        fields = set(d.model_dump(exclude_none=True))
        if fields - FIELDS[self.activity]:
            raise ValueError("Unexpected details for this activity")
        if not fields and not self.notes.strip():
            raise ValueError("Add notes or activity details")
        if (d.amount is None) != (d.unit is None) or (d.height is None) != (d.height_unit is None):
            raise ValueError("Include both measurement and unit")
        if d.unit:
            units = {"harvest": MASS, "fertilizer": MASS | VOLUME}.get(self.activity, VOLUME)
            if d.unit not in units:
                raise ValueError("Invalid unit for this activity")
        return self


class Conflict(ValueError):
    """The same actor already used this request ID for another event."""


def _record(row):
    result = dict(row)
    result["details"] = json.loads(result["details"])
    return result


def _prepare(db, event, data):
    site = db.execute("""
        SELECT s.timezone FROM garden_sites s
        JOIN garden_beds b ON b.site_id=s.id
        WHERE s.id=:site_id AND b.id=:bed_id
        AND (:season_id IS NULL OR EXISTS (
            SELECT 1 FROM garden_seasons WHERE site_id=s.id AND id=:season_id))
        AND (:plant_id IS NULL OR EXISTS (
            SELECT 1 FROM garden_plants WHERE site_id=s.id AND bed_id=b.id
            AND season_id=:season_id AND id=:plant_id))
    """, {k: data[k] for k in ("site_id", "bed_id", "season_id", "plant_id")}).fetchone()
    if not site:
        raise ValueError("Unknown garden target")
    zone = ZoneInfo(site[0])
    if event.occurred_utc:
        instant = datetime.fromisoformat(event.occurred_utc)
        if instant.astimezone(zone).date().isoformat() != event.local_date:
            raise ValueError("Instant and garden date disagree")
    data.update(timezone=site[0], details=json.dumps(data["details"], sort_keys=True))


def _has_edits(db):
    return db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='journal_edits'").fetchone()


def save(path, payload: dict, *, actor: str):
    """Caller supplies a trusted identity separately from the untrusted JSON."""
    event = Entry.model_validate(payload)
    if not isinstance(actor, str) or not actor.strip() or actor != actor.strip():
        raise ValueError("Missing or invalid actor")
    data = event.model_dump()
    data.update(actor=actor, source="manual", details=event.details.model_dump(exclude_none=True))
    with closing(connect(path)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT * FROM garden_entries WHERE actor=? AND request_id=?",
                         (actor, event.request_id)).fetchone()
        if row:
            saved = _record(row)
            original = saved
            if _has_edits(db):
                first = db.execute("SELECT previous FROM journal_edits WHERE entry_id=? AND version=1",
                                   (saved["id"],)).fetchone()
                if first:
                    original = json.loads(first[0])
            if any(original[k] != v for k, v in data.items()):
                raise Conflict("Request ID already used")
            return saved
        _prepare(db, event, data)
        row = db.execute("""
            INSERT INTO garden_entries(site_id,bed_id,season_id,plant_id,activity,local_date,
                occurred_utc,timezone,source,actor,request_id,notes,details)
            VALUES(:site_id,:bed_id,:season_id,:plant_id,:activity,:local_date,
                :occurred_utc,:timezone,:source,:actor,:request_id,:notes,:details)
            RETURNING *
        """, data).fetchone()
        return _record(row)


class History(Model):
    site_id: Id
    bed_id: Id
    season_id: Id | None = None
    plant_id: Id | None = None
    activity: Activity | None = None
    source: Source | None = None
    limit: int = Field(default=50, ge=1, le=100)
    before_date: Day | None = None
    before_id: Id | None = None

    @model_validator(mode="after")
    def validate_cursor(self):
        if (self.before_date is None) != (self.before_id is None):
            raise ValueError("Incomplete cursor")
        if self.before_date:
            date.fromisoformat(self.before_date)
        return self


def history(path, **filters):
    query = History(**filters)
    clauses = []
    params = []
    for key in ("site_id", "bed_id", "season_id", "plant_id", "activity", "source"):
        value = getattr(query, key)
        if value is not None:
            clauses.append(f"{key}=?")
            params.append(value)
    if query.before_date:
        clauses.append("(local_date,id) < (?,?)")
        params.extend([query.before_date, query.before_id])
    with closing(connect(path)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        columns = "*"
        if _has_edits(db):
            columns += """, COALESCE((SELECT MAX(version) FROM journal_edits
                WHERE entry_id=garden_entries.id), 0) AS version"""
        sql = (f"SELECT {columns} FROM garden_entries WHERE " + " AND ".join(clauses)
               + " ORDER BY local_date DESC, id DESC LIMIT ?")
        rows = db.execute(sql, [*params, query.limit + 1]).fetchall()
    items = [_record(row) for row in rows[:query.limit]]
    cursor = None
    if len(rows) > query.limit:
        cursor = {"before_date": items[-1]["local_date"], "before_id": items[-1]["id"]}
    return {"items": items, "next": cursor}


def get_entry(path, entry, site_id, bed_id):
    """Read one scoped entry, independent of its position in the journal."""
    with closing(connect(path)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        columns = "*"
        if _has_edits(db):
            columns += """, COALESCE((SELECT MAX(version) FROM journal_edits
                WHERE entry_id=garden_entries.id), 0) AS version"""
        row = db.execute(f"SELECT {columns} FROM garden_entries WHERE id=? AND site_id=? AND bed_id=?",
                         (entry, site_id, bed_id)).fetchone()
        return _record(row) if row else None


class Edit(Entry):
    entry_id: Id
    version: int = Field(ge=0, le=2**63-2)


def revise(path, event: Edit, *, actor, administrator):
    """Archive and replace one manual record under the same writer lock."""
    with closing(connect(path)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("""SELECT * FROM garden_entries
            WHERE id=? AND site_id=? AND bed_id=? AND source='manual'""",
            (event.entry_id, event.site_id, event.bed_id)).fetchone()
        if not row or (row["actor"] != actor and not administrator):
            raise PermissionError
        db.execute("""CREATE TABLE IF NOT EXISTS journal_edits (
            entry_id INTEGER NOT NULL REFERENCES garden_entries(id),
            version INTEGER NOT NULL,
            editor TEXT NOT NULL,
            edited_utc TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
            request_id TEXT NOT NULL,
            previous TEXT NOT NULL,
            PRIMARY KEY(entry_id, version), UNIQUE(editor, request_id))""")
        version = db.execute("SELECT COALESCE(MAX(version),0) FROM journal_edits WHERE entry_id=?",
                             (event.entry_id,)).fetchone()[0]
        current = _record(row)
        data = event.model_dump(exclude={"request_id", "version"})
        data["details"] = event.details.model_dump(exclude_none=True)
        same = all(current[k] == v for k, v in data.items() if k != "entry_id")
        retry = db.execute("SELECT entry_id, version FROM journal_edits WHERE editor=? AND request_id=?",
                           (actor, event.request_id)).fetchone()
        if retry or version != event.version:
            if same and retry and tuple(retry) == (event.entry_id, version) and version == event.version + 1:
                return current | {"version": version}
            raise Conflict("Entry changed")
        if same:
            return current | {"version": version}
        _prepare(db, event, data)
        db.execute("""INSERT INTO journal_edits(entry_id,version,editor,request_id,previous)
                      VALUES(?,?,?,?,?)""",
                   (event.entry_id, version+1, actor, event.request_id, json.dumps(current)))
        updated = db.execute("""UPDATE garden_entries SET season_id=:season_id,plant_id=:plant_id,
            activity=:activity,local_date=:local_date,occurred_utc=:occurred_utc,
            timezone=:timezone,notes=:notes,details=:details WHERE id=:entry_id RETURNING *""", data)
        return _record(updated.fetchone()) | {"version": version+1}


def revisions(path, entry_id, site_id, bed_id):
    with closing(connect(path)) as db:
        if not _has_edits(db):
            return []
        return [(json.loads(previous), editor, instant) for previous, editor, instant in db.execute("""
            SELECT previous, editor, edited_utc FROM journal_edits JOIN garden_entries ON id=entry_id
            WHERE entry_id=? AND site_id=? AND bed_id=? ORDER BY version DESC""",
            (entry_id, site_id, bed_id))]
