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

ZAMBRETTI_FORECASTS = {
    "A": "Settled clear conditions",
    "B": "Generally fair weather",
    "C": "Conditions improving",
    "D": "Fair but becoming variable",
    "E": "Possible isolated showers",
    "F": "Improving, with fair intervals",
    "G": "Early showers possible",
    "H": "Showers possible later",
    "I": "Showers followed by improvement",
    "J": "Variable but improving",
    "K": "Sunshine between showers",
    "L": "Unsettled, with later clearing",
    "M": "Unsettled but improving",
    "N": "Variable with occasional rain",
    "O": "Becoming increasingly unsettled",
    "P": "Intermittent rain",
    "Q": "Unsettled with brief clear periods",
    "R": "Deteriorating, rain expected",
    "S": "Rain alternating with dry periods",
    "T": "Predominantly unsettled",
    "U": "Occasional rain, deteriorating",
    "V": "Intermittent rain, very unsettled",
    "W": "Frequent rainfall",
    "X": "Persistently unsettled and rainy",
    "Y": "Stormy conditions may improve",
    "Z": "Stormy with substantial rainfall",
}

def zambretti_forecast(
    pressure_hpa: float,
    slope_hpa_hr: float,
    month: int,
) -> dict:
    """
    Generate an experimental Zambretti outlook.

    Pressure must be corrected to sea level.
    Slope should represent the three-hour trend.
    Northern Hemisphere seasonal correction.
    """

    if not math.isfinite(pressure_hpa):
        raise ValueError("Pressure must be finite")

    if not 950 <= pressure_hpa <= 1050:
        raise ValueError("Pressure outside model range")

    if not math.isfinite(slope_hpa_hr):
        raise ValueError("Slope must be finite")

    if not 1 <= month <= 12:
        raise ValueError("Month must be 1 through 12")

    pressure = pressure_hpa
    summer = 4 <= month <= 9

    if slope_hpa_hr >= 0.1:
        tendency = "rising"

        if summer:
            pressure += 3.2

        index = 0.1740 * (1031.40 - pressure)
        lookup = "ABBCFGIJLMMQTY"

    elif slope_hpa_hr <= -0.1:
        tendency = "falling"

        if summer:
            pressure -= 3.2

        index = 0.1553 * (1029.95 - pressure)
        lookup = "BDHORUVXXZ"

    else:
        tendency = "steady"

        index = 0.2314 * (1030.81 - pressure)
        lookup = "ABBBEKNNPPSWWXXXZ"

    index = max(
        0,
        min(int(index + 0.5), len(lookup) - 1)
    )

    code = lookup[index]

    return {
        "code": code,
        "forecast": ZAMBRETTI_FORECASTS[code],
        "tendency": tendency,
        "pressure_hpa": pressure_hpa,
        "slope_hpa_hr": slope_hpa_hr,
        "experimental": True,
    }

def condensation_risk(
    temp_c: float,
    relative_humidity: float,
) -> dict:
    """
    Estimate near-saturation risk from
    air temperature and relative humidity.

    All temperatures are in degrees Celsius.
    """

    if not math.isfinite(temp_c):
        raise ValueError("Temperature must be finite")

    if not math.isfinite(relative_humidity):
        raise ValueError("Humidity must be finite")

    if not -40 <= temp_c <= 85:
        raise ValueError("Temperature outside sensor range")

    dp = dew_point(temp_c, relative_humidity)
    spread = max(0.0, temp_c - dp)

    if spread <= 1.0:
        risk = "high"
    elif spread <= 2.0:
        risk = "elevated"
    elif spread <= 3.0:
        risk = "moderate"
    else:
        risk = "low"

    return {
        "temperature_c": temp_c,
        "dew_point_c": dp,
        "dew_point_spread_c": spread,
        "relative_humidity": relative_humidity,
        "risk": risk,
        "near_saturation_alert": risk == "high",
        "experimental": True,
    }

def evaluate_fog_risk(
    temp_c: float,
    relative_humidity: float,
    spread_trend_c_hr: float = 0.0,
) -> dict:
    """
    Estimate local fog and saturation potential.

    spread_trend_c_hr:
        Rate of change of dew point depression.
        Negative means approaching saturation.
    """

    if not all(math.isfinite(v) for v in (
        temp_c,
        relative_humidity,
        spread_trend_c_hr,
    )):
        raise ValueError("Inputs must be finite")

    dp_c = dew_point(temp_c, relative_humidity)

    spread_c = max(0.0, temp_c - dp_c)
    spread_f = spread_c * 9.0 / 5.0

    if spread_f <= 0.5:
        risk = "near_saturation"
    elif spread_f <= 2.0:
        risk = "high"
    elif spread_f <= 5.0:
        risk = "elevated"
    else:
        risk = "low"

    hours_to_saturation = None

    if spread_c == 0:
        hours_to_saturation = 0.0
    elif spread_trend_c_hr < -0.05:
        hours_to_saturation = (
            spread_c / -spread_trend_c_hr
        )

    return {
        "risk": risk,
        "dew_point_c": dp_c,
        "dew_point_f": dp_c * 9 / 5 + 32,
        "spread_c": spread_c,
        "spread_f": spread_f,
        "approaching_saturation": (
            spread_trend_c_hr < -0.05
        ),
        "hours_to_saturation": hours_to_saturation,
        "experimental": True,
    }
