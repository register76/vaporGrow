import math


def saturation_vapor_pressure(temp_c: float) -> float:
    """Return saturation vapor pressure in hPa."""
    return 6.112 * math.exp((17.62 * temp_c) / (243.12 + temp_c))


def dew_point(temp_c: float, relative_humidity: float) -> float:
    """Return dew point in degrees C using the Magnus approximation."""
    if not 0 < relative_humidity <= 100:
        raise ValueError("relative_humidity must be > 0 and <= 100")

    a = 17.62
    b = 243.12

    gamma = (
        math.log(relative_humidity / 100.0)
        + (a * temp_c) / (b + temp_c)
    )

    return (b * gamma) / (a - gamma)


def vapor_pressure_deficit(temp_c: float, relative_humidity: float) -> float:
    """Return air vapor pressure deficit in kPa."""
    if not 0 <= relative_humidity <= 100:
        raise ValueError("relative_humidity must be between 0 and 100")

    es_hpa = saturation_vapor_pressure(temp_c)
    ea_hpa = es_hpa * relative_humidity / 100.0

    return (es_hpa - ea_hpa) / 10.0


def sea_level_pressure(
    pressure_hpa: float,
    elevation_m: float,
    temp_c: float,
) -> float:
    """Estimate sea-level pressure from station pressure."""
    return pressure_hpa * (
        1.0
        - (0.0065 * elevation_m)
        / (temp_c + 0.0065 * elevation_m + 273.15)
    ) ** -5.257

def pressure_trend(
    readings: list[tuple[float, float]],
) -> float:
    """
    Estimate pressure trend using least-squares regression.

    Input:
        List of (Unix timestamp seconds, pressure hPa).

    Output:
        Pressure rate of change in hPa/hour.
    """
    if len(readings) < 2:
        raise ValueError("At least two readings required")

    if not all(
        math.isfinite(t) and math.isfinite(p)
        for t, p in readings
    ):
        raise ValueError("Readings must be finite")

    t0 = min(t for t, _ in readings)

    times = [
        (t - t0) / 3600.0
        for t, _ in readings
    ]

    pressures = [p for _, p in readings]

    mean_t = sum(times) / len(times)
    mean_p = sum(pressures) / len(pressures)

    numerator = sum(
        (t - mean_t) * (p - mean_p)
        for t, p in zip(times, pressures)
    )

    denominator = sum(
        (t - mean_t) ** 2
        for t in times
    )

    if denominator == 0:
        raise ValueError("Readings must span time")

    return numerator / denominator

def pressure_tendency(slope: float) -> str:
    """
    Classify pressure tendency.

    Input: pressure rate in hPa/hour.
    """
    if not math.isfinite(slope):
        raise ValueError("Slope must be finite")

    if slope <= -1.5:
        return "rapidly_falling"

    if slope <= -0.3:
        return "falling"

    if slope >= 1.5:
        return "rapidly_rising"

    if slope >= 0.3:
        return "rising"

    return "steady"

def validate_pressure_window(
    readings: list[tuple[float, float]],
    window_hours: float,
    now: float,
    reporting_interval: float = 300.0,
) -> bool:
    """Validate pressure data freshness and coverage."""

    if not all(math.isfinite(v) for v in (
        window_hours, now, reporting_interval
    )):
        return False

    if window_hours <= 0 or reporting_interval <= 0:
        return False

    if len(readings) < 3:
        return False

    if not all(
        math.isfinite(t) and math.isfinite(p)
        for t, p in readings
    ):
        return False

    timestamps = sorted(t for t, _ in readings)

    window_seconds = window_hours * 3600.0

    if timestamps[0] < now - window_seconds:
        return False

    span = timestamps[-1] - timestamps[0]
    age = now - timestamps[-1]

    max_age = reporting_interval * 3
    max_gap = reporting_interval * 3

    if age < 0 or age > max_age:
        return False

    if span < window_seconds * 0.8:
        return False

    for previous, current in zip(
        timestamps, timestamps[1:]
    ):
        if current - previous > max_gap:
            return False

    return True
