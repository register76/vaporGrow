"""Installation-wide device metadata. Discovery and telemetry remain authoritative."""
from contextlib import closing
from datetime import date
import sqlite3
from typing import Literal

from fastapi import HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, model_validator

from backend import cameras


class Device(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["stations", "cameras"]
    device_id: str = Field(min_length=1, max_length=64)
    version: int = Field(strict=True, ge=0)
    lifecycle: Literal["commissioning", "operational", "standby", "retired"]
    interval: int = Field(strict=True, ge=1, le=86400)
    name: str = Field(default="", max_length=80)
    model: str = Field(default="", max_length=80)
    revision: str = Field(default="", max_length=32)
    firmware: str = Field(default="", max_length=48)
    location: str = Field(default="", max_length=120)
    commissioned: date | None = None
    retired: date | None = None
    notes: str = Field(default="", max_length=2000)

    @model_validator(mode="after")
    def check_dates(self):
        if self.retired and (self.lifecycle != "retired" or
                             (self.commissioned and self.retired < self.commissioned)):
            raise ValueError("Invalid retirement date")
        return self


def initialize(db):
    db.execute("""CREATE TABLE IF NOT EXISTS device_registry (
        kind TEXT NOT NULL, device_id TEXT NOT NULL,
        profile TEXT NOT NULL, after_id INTEGER NOT NULL,
        PRIMARY KEY(kind, device_id))""")


def default_interval(sensor_id):
    return 300 if sensor_id in ("vg-001", "vg-002") else 30


def station_settings(db):
    settings = {}
    for raw, cutoff in db.execute(
            "SELECT profile, after_id FROM device_registry WHERE kind='stations'"):
        item = Device.model_validate_json(raw)
        settings[item.device_id] = (item.interval, item.lifecycle, cutoff)
    return settings


def save(db, item):
    db.execute("BEGIN IMMEDIATE")
    key = (item.kind, item.device_id)
    if item.kind == "stations":
        known = db.execute("SELECT 1 FROM readings WHERE sensor_id=? AND id>1 LIMIT 1",
                           (item.device_id,)).fetchone()
    else:
        known = item.device_id in cameras.keys()
    if not known:
        raise HTTPException(404, "Unknown device")
    row = db.execute("SELECT profile, after_id FROM device_registry WHERE kind=? AND device_id=?",
                     key).fetchone()
    previous = Device.model_validate_json(row[0]) if row else None
    if item.version != (previous.version if previous else 0):
        raise HTTPException(409, "Device changed. Reload before editing.")
    cutoff = row[1] if row else 1
    # Exclude bench and inactive readings on activation without deleting raw history.
    if (item.kind == "stations" and item.lifecycle == "operational" and
            previous and previous.lifecycle != "operational"):
        cutoff = db.execute("SELECT MAX(id) FROM readings WHERE sensor_id=?",
                            (item.device_id,)).fetchone()[0]
    updated = item.model_copy(update={"version": item.version + 1})
    db.execute("""INSERT INTO device_registry VALUES (?,?,?,?)
        ON CONFLICT(kind,device_id) DO UPDATE SET profile=excluded.profile,
        after_id=excluded.after_id""", (*key, updated.model_dump_json(), cutoff))
    db.commit()
    return updated


def install(router, database):
    @router.get("/devices")
    def profiles(request: Request):
        admin = request.state.gardener.role == "administrator"
        with closing(sqlite3.connect(database)) as db:
            items = [Device.model_validate_json(raw).model_dump(exclude=set() if admin else {"notes"})
                     for raw, in db.execute("SELECT profile FROM device_registry")]
        return {"admin": admin, "items": items}

    @router.post("/devices")
    def edit(request: Request, item: Device):
        if request.state.gardener.role != "administrator":
            raise HTTPException(403, "Administrator required")
        with closing(sqlite3.connect(database)) as db:
            return save(db, item)
