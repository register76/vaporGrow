"""
VaporGrow Weather Intelligence Service.

Provides sensor-specific telemetry acquisition and
integration with the unified weather intelligence engine.
"""

import math
import sqlite3
import time
import json

from collections import OrderedDict
from copy import deepcopy
from threading import Lock
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from backend.weather_engine import WeatherEngineConfig


DEFAULT_SENSOR_ID = "vg-001"

DEFAULT_ELEVATION_M = 3.0

DEFAULT_HISTORY_HOURS = 720.0

MAXIMUM_HISTORY_HOURS = 720.0


class SensorNotFoundError(LookupError):
    """Requested sensor has no stored observations."""


class TelemetryDataError(ValueError):
    """Stored telemetry could not be decoded."""


def load_sensor_telemetry(
    db_path: Path,
    sensor_id: str,
    *,
    now: float,
    history_hours: float = DEFAULT_HISTORY_HOURS,
    after_id: int = 1,
) -> list[tuple[float, float, float, float]]:
    """
    Retrieve historical telemetry for one sensor.

    Returns observations containing:

        timestamp (Unix seconds)
        temperature (degrees Fahrenheit)
        relative humidity (percent)
        station pressure (hPa)

    Database access is strictly read-only.
    """

    if not isinstance(sensor_id, str):
        raise ValueError("Sensor ID must be a string")

    if not 1 <= len(sensor_id) <= 64:
        raise ValueError("Invalid sensor ID length")

    if not math.isfinite(now):
        raise ValueError("Analysis timestamp must be finite")

    if (
        not math.isfinite(history_hours)
        or history_hours <= 0
        or history_hours > MAXIMUM_HISTORY_HOURS
    ):
        raise ValueError("Invalid historical retrieval duration")

    cutoff = now - history_hours * 3600

    cutoff_iso = datetime.fromtimestamp(
        cutoff,
        tz=timezone.utc,
    ).isoformat()

    database_uri = (
        Path(db_path).resolve().as_uri()
        + "?mode=ro"
    )

    with closing(
        sqlite3.connect(
            database_uri,
            uri=True,
            timeout=5.0,
        )
    ) as connection:

        connection.execute("BEGIN")

        sensor_exists = connection.execute("""
            SELECT 1
            FROM readings
            WHERE sensor_id = ?
              AND id > 1
            LIMIT 1
        """, (sensor_id,)).fetchone()

        if sensor_exists is None:

            raise SensorNotFoundError(
                f"Unknown sensor: {sensor_id}"
            )

        rows = connection.execute("""
            SELECT
                timestamp,
                temperature_f,
                humidity,
                pressure_hpa
            FROM readings
            WHERE sensor_id = ?
              AND id > ?
              AND (
                  julianday(timestamp) >= julianday(?)
                  OR julianday(timestamp) IS NULL
              )
            ORDER BY timestamp ASC
        """, (
            sensor_id,
            after_id,
            cutoff_iso,
        )).fetchall()

    readings = []

    for index, row in enumerate(rows):

        try:

            timestamp = datetime.fromisoformat(
                row[0].replace("Z", "+00:00")
            )

            if timestamp.tzinfo is None:

                raise ValueError(
                    "Timestamp lacks timezone"
                )

            reading = (
                timestamp.timestamp(),
                float(row[1]),
                float(row[2]),
                float(row[3]),
            )

        except (
            ValueError,
            TypeError,
            AttributeError,
            OverflowError,
        ) as error:

            raise TelemetryDataError(
                f"Invalid stored observation at index {index}"
            ) from error

        if reading[0] >= cutoff:

            readings.append(reading)

    readings.sort(key=lambda reading: reading[0])

    return readings


def create_sensor_weather_config(
    reporting_interval: float,
    elevation_m: float = DEFAULT_ELEVATION_M,
) -> WeatherEngineConfig:
    """
    Construct the weather engine configuration for a sensor.
    """

    return WeatherEngineConfig(
        elevation_m=elevation_m,
        reporting_interval=reporting_interval,
        enable_tide_compensation=False,
        enable_signal_analysis=True,
    )

def generate_weather_report(
    db_path: Path,
    sensor_id: str = DEFAULT_SENSOR_ID,
    *,
    reporting_interval: float = 300.0,
    elevation_m: float = DEFAULT_ELEVATION_M,
    history_hours: float = DEFAULT_HISTORY_HOURS,
    after_id: int = 1,
    now: float | None = None,
) -> dict:
    """
    Generate a unified weather intelligence report
    for an individual sensor.

    Coordinates sensor configuration, historical
    telemetry acquisition and computational analysis.

    Does not modify the telemetry database.
    """

    from backend.weather_engine import analyze_weather

    config = create_sensor_weather_config(
        reporting_interval=reporting_interval,
        elevation_m=elevation_m,
    )

    if now is None:

        # Acquire the telemetry before establishing
        # the final analysis timestamp.

        retrieval_time = datetime.now(
            timezone.utc
        ).timestamp()

        readings = load_sensor_telemetry(
            db_path,
            sensor_id,
            now=retrieval_time,
            history_hours=history_hours,
            after_id=after_id,
        )

        analysis_time = datetime.now(
            timezone.utc
        ).timestamp()

    else:

        if not math.isfinite(now):

            raise ValueError(
                "Analysis timestamp must be finite"
            )

        analysis_time = now

        readings = load_sensor_telemetry(
            db_path,
            sensor_id,
            now=analysis_time,
            history_hours=history_hours,
            after_id=after_id,
        )

        # Explicit historical analysis must not
        # incorporate future observations.

        readings = [
            reading
            for reading in readings
            if reading[0] <= analysis_time
        ]

    report = analyze_weather(
        readings,
        now=analysis_time,
        config=config,
    )

    report["metadata"]["sensor_id"] = sensor_id

    return report

# --------------------------------------------------
# Weather report caching
# --------------------------------------------------

DEFAULT_CACHE_TTL_SECONDS = 60.0

MAXIMUM_CACHE_ENTRIES = 32


class WeatherReportCache:
    """
    Thread-safe, bounded, in-memory weather report cache.

    Cached reports are isolated by sensor and configuration.
    """

    def __init__(
        self,
        ttl_seconds: float = DEFAULT_CACHE_TTL_SECONDS,
        maximum_entries: int = MAXIMUM_CACHE_ENTRIES,
    ):

        if (
            not math.isfinite(ttl_seconds)
            or ttl_seconds <= 0
        ):
            raise ValueError("Invalid cache lifetime")

        if (
            type(maximum_entries) is not int
            or maximum_entries < 1
        ):
            raise ValueError("Invalid cache capacity")

        self.ttl_seconds = ttl_seconds
        self.maximum_entries = maximum_entries

        self._entries = OrderedDict()
        self._lock = Lock()

        self._hits = 0
        self._misses = 0
        self._evictions = 0

    def get_or_generate(
        self,
        key: tuple,
        generator,
    ) -> dict:

        with self._lock:

            now = time.monotonic()

            expired_keys = [
                entry_key
                for entry_key, entry in self._entries.items()
                if now >= entry["expires_at"]
            ]

            for expired_key in expired_keys:
                del self._entries[expired_key]

            entry = self._entries.get(key)

            if entry is not None:

                self._hits += 1

                self._entries.move_to_end(key)

                return deepcopy(entry["report"])

            self._misses += 1

            report = generator()

            # Validate JSON before admitting the report
            # into the cache.

            json.dumps(
                report,
                allow_nan=False,
            )

            # Cache only successful or legitimately
            # incomplete analyses.

            if report["metadata"]["status"] not in (
                "ok",
                "partial",
            ):
                return report

            if report.get("diagnostics", {}).get("errors"):
                return report

            self._entries[key] = {
                "report": deepcopy(report),
                "expires_at": (
                    time.monotonic()
                    + self.ttl_seconds
                ),
            }

            self._entries.move_to_end(key)

            while (
                len(self._entries)
                > self.maximum_entries
            ):

                self._entries.popitem(last=False)

                self._evictions += 1

            return report

    def clear(self):

        with self._lock:

            self._entries.clear()

            self._hits = 0
            self._misses = 0
            self._evictions = 0

    def statistics(self) -> dict:

        with self._lock:

            requests = self._hits + self._misses

            now = time.monotonic()

            active_entries = sum(
                now < entry["expires_at"]
                for entry in self._entries.values()
            )

            return {
                "hits": self._hits,
                "misses": self._misses,
                "evictions": self._evictions,
                "requests": requests,
                "active_entries": active_entries,
                "maximum_entries": self.maximum_entries,
                "ttl_seconds": self.ttl_seconds,
                "hit_rate_pct": (
                    100.0 * self._hits / requests
                    if requests
                    else 0.0
                ),
            }


weather_report_cache = WeatherReportCache()


def generate_cached_weather_report(
    db_path: Path,
    sensor_id: str = DEFAULT_SENSOR_ID,
    *,
    reporting_interval: float = 300.0,
    elevation_m: float = DEFAULT_ELEVATION_M,
    history_hours: float = DEFAULT_HISTORY_HOURS,
    after_id: int = 1,
) -> dict:
    """
    Generate or retrieve a cached live weather report.
    """

    cache_key = (
        str(Path(db_path).resolve()),
        sensor_id,
        reporting_interval,
        elevation_m,
        history_hours,
        after_id,
    )

    return weather_report_cache.get_or_generate(
        cache_key,
        lambda: generate_weather_report(
            db_path,
            sensor_id,
            reporting_interval=reporting_interval,
            elevation_m=elevation_m,
            history_hours=history_hours,
            after_id=after_id,
        ),
    )
