from fastapi import FastAPI
from pydantic import BaseModel, Field
from datetime import datetime, timezone
from contextlib import closing
from pathlib import Path
from fastapi import HTTPException, Query

from backend.weather_service import (
    generate_cached_weather_report,
    SensorNotFoundError,
    TelemetryDataError,
)

import sqlite3
import logging
import json
import os

from backend import devices, solar
from backend.garden_api import garden_router
from backend.cameras import router as camera_router

app = FastAPI(title="VaporGrow API", version="0.3")
app.include_router(camera_router)
logger = logging.getLogger("vaporgrow.weather")

DB_PATH = Path(
    os.environ.get(
        "VAPORGROW_DB_PATH",
        str(Path(__file__).resolve().parents[1] / "vaporgrow.db"),
    )
)

app.include_router(garden_router(DB_PATH))

# Sensor-specific weather configuration

DEFAULT_SENSOR_ELEVATION_M = 3.0

SENSOR_ELEVATIONS_M = {
    "vg-001": 3.0,
}

class PowerSample(BaseModel):
    voltage_v: float = Field(ge=2, le=4.35)
    current_ma: float = Field(ge=-15000, le=15000)
    age_ms: int = Field(ge=0, le=900000)


class PowerReport(BaseModel):
    sleep_entry: PowerSample | None = None
    wifi_connected: PowerSample | None = None


class SensorReading(BaseModel):
    sensor_id: str = Field(min_length=1, max_length=64)
    temperature_f: float = Field(ge=-40, le=185)
    humidity: float = Field(ge=0, le=100)
    pressure_hpa: float = Field(ge=300, le=1100)
    power: PowerReport | None = None


def init_db():
    with closing(sqlite3.connect(DB_PATH)) as conn:
        devices.initialize(conn)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS readings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sensor_id TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                temperature_f REAL NOT NULL,
                humidity REAL NOT NULL,
                pressure_hpa REAL NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS power_samples (
                reading_id INTEGER NOT NULL REFERENCES readings(id),
                phase TEXT NOT NULL,
                voltage_v REAL NOT NULL,
                current_ma REAL NOT NULL,
                age_ms INTEGER NOT NULL,
                PRIMARY KEY (reading_id, phase)
            )
        """)
        conn.commit()


init_db()


@app.get("/")
def home():
    return {
        "project": "VaporGrow",
        "version": "0.3",
        "status": "online",
        "timestamp": datetime.now(timezone.utc).isoformat()
    }


@app.post("/api/readings")
def receive_reading(reading: SensorReading):
    timestamp = datetime.now(timezone.utc).isoformat()

    with closing(sqlite3.connect(DB_PATH)) as conn:
        cursor = conn.execute("""
            INSERT INTO readings (
                sensor_id, timestamp, temperature_f,
                humidity, pressure_hpa
            ) VALUES (?, ?, ?, ?, ?)
        """, (
            reading.sensor_id,
            timestamp,
            reading.temperature_f,
            reading.humidity,
            reading.pressure_hpa
        ))
        reading_id = cursor.lastrowid
        if reading.power:
            for phase in ("sleep_entry", "wifi_connected"):
                sample = getattr(reading.power, phase)
                if sample is not None:
                    conn.execute("""
                        INSERT INTO power_samples
                        (reading_id, phase, voltage_v, current_ma, age_ms)
                        VALUES (?, ?, ?, ?, ?)
                    """, (reading_id, phase, sample.voltage_v,
                          sample.current_ma, sample.age_ms))
        conn.commit()

    print(f"Stored reading: {reading}", flush=True)

    return {"status": "stored", "id": reading_id}


@app.get("/api/readings")
def get_readings():
    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("""
            SELECT * FROM readings
            ORDER BY id DESC
            LIMIT 100
        """).fetchall()

    return [dict(row) for row in rows]

@app.get("/api/power")
def power_history(sensor_id: str = "vg-001", hours: int = Query(24, ge=1, le=168)):
    """Filter by VM receipt time. Age is relative to firmware payload creation."""
    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("""
            SELECT r.sensor_id, r.timestamp AS received_at, p.*
            FROM readings r JOIN power_samples p ON p.reading_id = r.id
            WHERE r.sensor_id = ?
              AND julianday(r.timestamp) >= julianday('now', ?)
            ORDER BY r.id, p.age_ms DESC
        """, (sensor_id, f"-{hours} hours")).fetchall()

    result = []
    for row in rows:
        current = row["current_ma"]
        direction = "near_zero"
        if abs(current) > 2.5:
            direction = "charging" if current < 0 else "discharging"
        result.append(dict(row, power_mw=round(row["voltage_v"] * current, 3),
                           direction=direction))
    return result


@app.get("/api/history")
def get_history(
    hours: int = 24,
    sensor_id: str = "vg-001"
):
    hours = max(1, min(hours, 168))

    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.row_factory = sqlite3.Row

        rows = conn.execute("""
            SELECT *
            FROM readings
            WHERE sensor_id = ?
            AND julianday(timestamp) >=
                julianday('now', ?)
            AND id > 1
            ORDER BY timestamp ASC
        """, (
            sensor_id,
            f"-{hours} hours"
        )).fetchall()

    return [dict(row) for row in rows]

from pathlib import Path
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from backend.garden_setup import registry
from backend.garden_panel import panel
from backend.dashboard_assets import version_assets

STATIC_DIR = Path(__file__).resolve().parents[1] / "static"

app.mount(
    "/static",
    StaticFiles(directory=STATIC_DIR),
    name="static"
)

@app.get("/dashboard")
def dashboard():
    page = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
    page = version_assets(page, STATIC_DIR)
    try:
        targets = {}
        garden = panel(registry(DB_PATH, targets=targets), targets)
    except (sqlite3.Error, ValueError):
        logger.warning("Garden setup unavailable", exc_info=True)
        garden = '<p role="status">Garden setup unavailable</p>'
    return HTMLResponse(page.replace("<!-- garden-panel -->", garden),
                        headers={"Cache-Control": "no-store"})


@app.get("/api/sensors")
def get_sensors():
    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.row_factory = sqlite3.Row
        profiles = devices.station_settings(conn)

        rows = conn.execute("""
            SELECT r.*
            FROM readings r
            INNER JOIN (
                SELECT sensor_id, MAX(id) AS latest_id
                FROM readings
                WHERE id > 1
                GROUP BY sensor_id
            ) latest
            ON r.id = latest.latest_id
            ORDER BY r.sensor_id
        """).fetchall()

    now = datetime.now(timezone.utc)
    sensors = []

    for row in rows:
        sensor = dict(row)

        key = sensor["sensor_id"]
        interval, lifecycle, _ = profiles.get(key, (devices.default_interval(key), "operational", 1))
        sensor["lifecycle"] = lifecycle
        sensor["reporting_interval_seconds"] = interval

        try:

            last_seen = datetime.fromisoformat(
                sensor["timestamp"]
            )

            if last_seen.tzinfo is None:
                raise ValueError(
                    "Timestamp lacks timezone information"
                )

            age = (now - last_seen).total_seconds()

            sensor["age_seconds"] = round(age, 1)
            sensor["online"] = 0 <= age < interval * 3

        except (ValueError, TypeError, OverflowError):

            sensor["age_seconds"] = None
            sensor["online"] = False

            logger.warning(
                "Invalid observation timestamp for sensor %s",
                sensor["sensor_id"],
            )

        sensors.append(sensor)

    return sensors

@app.get("/api/weather")
def get_weather(
    sensor_id: str = Query(
        default="vg-001",
        min_length=1,
        max_length=64,
    ),
):
    """
    Return a cached unified weather intelligence report
    for the requested environmental sensor.
    """

    try:
        with closing(sqlite3.connect(DB_PATH)) as db:
            reporting_interval, lifecycle, cutoff = devices.station_settings(db).get(
                sensor_id, (devices.default_interval(sensor_id), "operational", 1))
    except sqlite3.Error as error:
        raise HTTPException(503, "Telemetry database unavailable") from error
    if lifecycle != "operational":
        raise HTTPException(409, f"Analysis paused ({lifecycle})")

    elevation_m = SENSOR_ELEVATIONS_M.get(
        sensor_id,
        DEFAULT_SENSOR_ELEVATION_M,
    )

    try:

        report = generate_cached_weather_report(
            DB_PATH,
            sensor_id,
            reporting_interval=reporting_interval,
            after_id=cutoff,
            elevation_m=elevation_m,
        )

        # Ensure the computational report contains
        # only valid JSON-compatible values.

        json.dumps(
            report,
            allow_nan=False,
        )

        return report

    except SensorNotFoundError as error:

        raise HTTPException(
            status_code=404,
            detail="Sensor not found",
        ) from error

    except TelemetryDataError as error:

        logger.exception(
            "Stored telemetry decoding failed for sensor %s",
            sensor_id,
        )

        raise HTTPException(
            status_code=500,
            detail="Stored telemetry could not be decoded",
        ) from error

    except sqlite3.Error as error:

        logger.exception(
            "Telemetry database failure for sensor %s",
            sensor_id,
        )

        raise HTTPException(
            status_code=503,
            detail="Telemetry database unavailable",
        ) from error

    except Exception as error:

        logger.exception(
            "Weather report generation failed for sensor %s",
            sensor_id,
        )

        raise HTTPException(
            status_code=500,
            detail="Weather report generation failed",
        ) from error


@app.get("/api/solar")
def solar_conditions():
    """Garden-wide estimates independent of sensor availability."""
    try:
        return solar.report(datetime.now(timezone.utc).timestamp())
    except ValueError:
        raise HTTPException(503, "Check garden solar coordinates") from None
