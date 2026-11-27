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
