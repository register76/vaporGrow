"""Local solar estimates for eastern US gardens. Input instants are Unix seconds."""
import os
from datetime import datetime, time, timedelta
from functools import lru_cache
from math import asin, atan2, cos, degrees, radians, sin
from zoneinfo import ZoneInfo

ZONE = ZoneInfo("America/New_York")
HORIZON = -0.833  # geometric centre at conventional apparent sunrise/sunset


def location():
    lat = os.getenv("VAPORGROW_LATITUDE")
    lon = os.getenv("VAPORGROW_LONGITUDE")
    if lat is None and lon is None:
        return 27.95, -82.46
    if lat is None or lon is None:
        raise ValueError("Configure both garden coordinates")
    lat, lon = float(lat), float(lon)
    if not (24 <= lat <= 50 and -90 <= lon <= -66):
        raise ValueError("Outside supported eastern US range")
    return lat, lon


def elevation(stamp, lat, lon):
    # US Naval Observatory approximate solar coordinates, days since J2000.
    days = stamp / 86400 - 10957.5
    anomaly = radians(357.529 + 0.98560028 * days)
    mean = 280.459 + 0.98564736 * days
    longitude = radians(mean + 1.915*sin(anomaly) + 0.020*sin(2*anomaly))
    tilt = radians(23.439 - 0.00000036 * days)
    ra = atan2(cos(tilt)*sin(longitude), cos(longitude))
    dec = asin(sin(tilt)*sin(longitude))
    hour = radians(stamp % 86400 / 240 - 180 + lon + mean) - ra
    phi = radians(lat)
    altitude = sin(phi)*sin(dec) + cos(phi)*cos(dec)*cos(hour)
    return degrees(asin(max(-1, min(1, altitude))))


@lru_cache(maxsize=64)
def daylight(day, lat, lon):
    """First daylight second and first night second on a Tampa calendar day."""
    def crossing(start, stop, rising):
        # Bisect absolute time so a clock change cannot shift the event.
        while stop - start > 1:
            middle = (start + stop) // 2
            if (elevation(middle, lat, lon) >= HORIZON) == rising:
                stop = middle
            else:
                start = middle
        return stop

    midnight = datetime.combine(day, time.min, ZONE)
    start, noon, end = (int((midnight + timedelta(hours=h)).timestamp())
                        for h in (0, 12, 24))
    return crossing(start, noon, True), crossing(noon, end, False)


def report(stamp):
    site = location()
    today = datetime.fromtimestamp(stamp, ZONE).date()
    rise, setting = daylight(today, *site)
    previous = daylight(today - timedelta(days=1), *site)
    upcoming = rise if stamp < rise else daylight(today + timedelta(days=1), *site)[0]
    altitude = elevation(stamp, *site)
    phase = "Daylight" if rise <= stamp < setting else "Night"
    if phase == "Night" and altitude >= -6:
        phase = "Dawn" if stamp < rise else "Dusk"
    duration = setting - rise
    return dict(timezone=ZONE.key, phase=phase, elevation_deg=round(altitude, 1),
                sunrise_ms=rise*1000, sunset_ms=setting*1000,
                daylight_seconds=duration, change_seconds=duration-(previous[1]-previous[0]),
                next_sunrise_ms=upcoming*1000, as_of_ms=int(stamp*1000))
