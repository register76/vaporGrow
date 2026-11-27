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

def linear_trend(
    readings: list[tuple[float, float]],
) -> float:
    """
    Estimate rate of change using least-squares regression.

    Input:
        List of (Unix timestamp seconds, measurement).

    Output:
        Measurement units per hour.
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

    measurements = [p for _, p in readings]

    mean_t = sum(times) / len(times)
    mean_p = sum(measurements) / len(measurements)

    numerator = sum(
        (t - mean_t) * (p - mean_p)
        for t, p in zip(times, measurements)
    )

    denominator = sum(
        (t - mean_t) ** 2
        for t in times
    )

    if denominator == 0:
        raise ValueError("Readings must span time")

    return numerator / denominator

def pressure_trend(
    readings: list[tuple[float, float]],
) -> float:
    """Return atmospheric pressure trend in hPa/hour."""
    return linear_trend(readings)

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

def detect_atmospheric_change(
    pressure_slope_hpa_hr: float,
    temperature_slope_f_hr: float,
    humidity_slope_pct_hr: float,
    *,
    pressure_threshold: float = 2.0,
    temperature_threshold: float = 6.0,
    humidity_threshold: float = 10.0,
) -> dict:
    """
    Detect experimental atmospheric disturbance signatures.

    Slopes should represent a validated short-term
    observation window, initially 30 minutes.

    Humidity slope is expressed in percentage points/hour.
    """

    values = (
        pressure_slope_hpa_hr,
        temperature_slope_f_hr,
        humidity_slope_pct_hr,
        pressure_threshold,
        temperature_threshold,
        humidity_threshold,
    )

    if not all(math.isfinite(v) for v in values):
        raise ValueError("Inputs must be finite")

    if min(
        pressure_threshold,
        temperature_threshold,
        humidity_threshold,
    ) <= 0:
        raise ValueError("Thresholds must be positive")

    rapid_pressure_fall = (
        pressure_slope_hpa_hr <= -pressure_threshold
    )

    rapid_pressure_rise = (
        pressure_slope_hpa_hr >= pressure_threshold
    )

    rapid_cooling = (
        temperature_slope_f_hr <= -temperature_threshold
    )

    rapid_humidity_rise = (
        humidity_slope_pct_hr >= humidity_threshold
    )

    indicators = []

    if rapid_pressure_fall:
        indicators.append("rapid_pressure_fall")

    if rapid_pressure_rise:
        indicators.append("rapid_pressure_rise")

    if rapid_cooling:
        indicators.append("rapid_cooling")

    if rapid_humidity_rise:
        indicators.append("rapid_humidity_rise")

    if rapid_pressure_rise and rapid_cooling:
        classification = "possible_outflow_or_front"

    elif rapid_pressure_fall:
        classification = "rapid_pressure_decline"

    elif indicators:
        classification = "rapid_environmental_change"

    else:
        classification = "no_rapid_change"

    return {
        "classification": classification,
        "indicators": indicators,
        "pressure_slope_hpa_hr": pressure_slope_hpa_hr,
        "temperature_slope_f_hr": temperature_slope_f_hr,
        "humidity_slope_pct_hr": humidity_slope_pct_hr,
        "experimental": True,
    }

def analyze_atmospheric_change(
    readings: list[tuple[float, float, float, float]],
    now: float,
    window_hours: float = 0.5,
    reporting_interval: float = 300.0,
) -> dict:
    """
    Analyze historical atmospheric measurements.

    Each reading contains:
        Unix timestamp seconds
        Temperature in degrees F
        Relative humidity in percent
        Station pressure in hPa
    """

    if not all(math.isfinite(v) for v in (
        now, window_hours, reporting_interval
    )):
        raise ValueError("Parameters must be finite")

    if window_hours <= 0 or reporting_interval <= 0:
        raise ValueError("Intervals must be positive")

    window_seconds = window_hours * 3600.0

    result = {
        "status": "insufficient_data",
        "window_hours": window_hours,
        "sample_count": 0,
        "data_valid": False,
        "analysis": None,
        "experimental": True,
    }

    if not all(
        math.isfinite(v)
        for reading in readings
        for v in reading
    ):
        result["status"] = "invalid_data"
        return result

    if any(t > now for t, _, _, _ in readings):
        result["status"] = "invalid_data"
        return result

    selected = sorted(
        reading for reading in readings
        if now - window_seconds <= reading[0] <= now
    )

    result["sample_count"] = len(selected)

    if len(selected) < 5:
        return result

    timestamps = [r[0] for r in selected]

    if len(set(timestamps)) != len(timestamps):
        result["status"] = "invalid_data"
        return result

    if any(
        not (-40 <= temp <= 185
             and 0 <= rh <= 100
             and 300 <= pressure <= 1100)
        for _, temp, rh, pressure in selected
    ):
        result["status"] = "invalid_data"
        return result

    span = timestamps[-1] - timestamps[0]
    age = now - timestamps[-1]

    if span < window_seconds * 0.8:
        result["status"] = "insufficient_coverage"
        return result

    if age > reporting_interval * 2:
        result["status"] = "stale_data"
        return result

    for previous, current in zip(
        timestamps, timestamps[1:]
    ):
        if current - previous > reporting_interval * 2:
            result["status"] = "data_gap"
            return result

    pressure_slope = linear_trend([
        (t, p) for t, _, _, p in selected
    ])

    temperature_slope = linear_trend([
        (t, temp) for t, temp, _, _ in selected
    ])

    humidity_slope = linear_trend([
        (t, rh) for t, _, rh, _ in selected
    ])

    result["analysis"] = detect_atmospheric_change(
        pressure_slope,
        temperature_slope,
        humidity_slope,
    )

    result["status"] = "ok"
    result["data_valid"] = True

    return result

def historical_dew_point_spread(
    readings: list[tuple[float, float, float, float]],
) -> list[tuple[float, float]]:
    """
    Convert historical environmental readings into
    a dew point spread time series.

    Input:
        Unix timestamp seconds
        Temperature in degrees F
        Relative humidity in percent
        Station pressure in hPa

    Output:
        List of (timestamp, dew point spread in C)
    """

    spreads = []

    for timestamp, temp_f, humidity, _ in readings:

        if not all(math.isfinite(v) for v in (
            timestamp, temp_f, humidity
        )):
            raise ValueError("Inputs must be finite")

        if not -40 <= temp_f <= 185:
            raise ValueError("Temperature outside sensor range")

        if not 0 < humidity <= 100:
            raise ValueError("Invalid relative humidity")

        temp_c = (temp_f - 32.0) * 5.0 / 9.0

        dp_c = dew_point(temp_c, humidity)

        spread_c = max(0.0, temp_c - dp_c)

        spreads.append((timestamp, spread_c))

    return sorted(spreads)

def estimate_saturation(
    spread_c: float,
    spread_slope_c_hr: float,
    *,
    trend_threshold: float = 0.05,
    max_prediction_hours: float = 6.0,
) -> dict:
    """
    Classify saturation tendency and estimate time
    until saturation using linear extrapolation.
    """

    values = (
        spread_c,
        spread_slope_c_hr,
        trend_threshold,
        max_prediction_hours,
    )

    if not all(math.isfinite(v) for v in values):
        raise ValueError("Inputs must be finite")

    if spread_c < 0:
        raise ValueError("Spread cannot be negative")

    if trend_threshold <= 0 or max_prediction_hours <= 0:
        raise ValueError("Thresholds must be positive")

    if spread_slope_c_hr < -trend_threshold:
        tendency = "approaching_saturation"

    elif spread_slope_c_hr > trend_threshold:
        tendency = "moving_away_from_saturation"

    else:
        tendency = "stable"

    hours_to_saturation = None
    prediction_status = "not_approaching"

    if spread_c == 0:
        hours_to_saturation = 0.0
        prediction_status = "already_saturated"

    elif tendency == "approaching_saturation":

        estimated_hours = spread_c / -spread_slope_c_hr

        if estimated_hours <= max_prediction_hours:
            hours_to_saturation = estimated_hours
            prediction_status = "estimated"

        else:
            prediction_status = "beyond_prediction_horizon"

    return {
        "tendency": tendency,
        "spread_c": spread_c,
        "spread_f": spread_c * 1.8,
        "spread_slope_c_hr": spread_slope_c_hr,
        "spread_slope_f_hr": spread_slope_c_hr * 1.8,
        "hours_to_saturation": hours_to_saturation,
        "prediction_status": prediction_status,
        "experimental": True,
    }

def validate_historical_window(
    readings: list[tuple[float, float]],
    now: float,
    window_hours: float = 1.0,
    reporting_interval: float = 300.0,
    minimum_samples: int = 10,
    minimum_coverage: float = 0.8,
    max_gap_intervals: float = 2.0,
    max_age_intervals: float = 2.0,
) -> dict:
    """
    Validate a historical measurement time series.

    Each reading contains:
        Unix timestamp seconds
        Measurement value
    """

    parameters = (
        now,
        window_hours,
        reporting_interval,
        minimum_samples,
        minimum_coverage,
        max_gap_intervals,
        max_age_intervals,
    )

    if not all(math.isfinite(v) for v in parameters):
        raise ValueError("Parameters must be finite")

    if (
        window_hours <= 0
        or reporting_interval <= 0
        or minimum_samples < 2
        or not 0 < minimum_coverage <= 1
        or max_gap_intervals <= 0
        or max_age_intervals <= 0
    ):
        raise ValueError("Invalid validation parameters")

    window_seconds = window_hours * 3600.0

    result = {
        "status": "insufficient_data",
        "data_valid": False,
        "sample_count": 0,
        "coverage_fraction": 0.0,
        "latest_age_seconds": None,
        "max_gap_seconds": None,
    }

    if not all(
        math.isfinite(t) and math.isfinite(v)
        for t, v in readings
    ):
        result["status"] = "invalid_data"
        return result

    if any(t > now for t, _ in readings):
        result["status"] = "future_timestamp"
        return result

    selected = sorted(
        (t, v) for t, v in readings
        if now - window_seconds <= t <= now
    )

    result["sample_count"] = len(selected)

    if not selected:
        return result

    timestamps = [t for t, _ in selected]

    age = now - timestamps[-1]
    span = timestamps[-1] - timestamps[0]
    coverage = span / window_seconds

    result["latest_age_seconds"] = age
    result["coverage_fraction"] = coverage

    if len(set(timestamps)) != len(timestamps):
        result["status"] = "duplicate_timestamp"
        return result

    if len(timestamps) >= 2:
        result["max_gap_seconds"] = max(
            current - previous
            for previous, current in zip(
                timestamps, timestamps[1:]
            )
        )

    if age > reporting_interval * max_age_intervals:
        result["status"] = "stale_data"
        return result

    if len(selected) < minimum_samples:
        return result

    if coverage < minimum_coverage:
        result["status"] = "insufficient_coverage"
        return result

    if (
        result["max_gap_seconds"]
        > reporting_interval * max_gap_intervals
    ):
        result["status"] = "data_gap"
        return result

    result["status"] = "ok"
    result["data_valid"] = True

    return result

def analyze_saturation(
    readings: list[tuple[float, float, float, float]],
    now: float,
    window_hours: float = 1.0,
    reporting_interval: float = 300.0,
    minimum_samples: int = 10,
) -> dict:
    """
    Analyze historical saturation tendency and fog risk.

    Each reading contains:
        Unix timestamp seconds
        Temperature in degrees F
        Relative humidity in percent
        Station pressure in hPa
    """

    if not all(math.isfinite(v) for v in (
        now, window_hours, reporting_interval
    )):
        raise ValueError("Parameters must be finite")

    if window_hours <= 0 or reporting_interval <= 0:
        raise ValueError("Intervals must be positive")

    if minimum_samples < 2:
        raise ValueError("Minimum samples must be at least two")

    result = {
        "status": "insufficient_data",
        "window_hours": window_hours,
        "data_valid": False,
        "data_quality": None,
        "saturation": None,
        "fog": None,
        "experimental": True,
    }

    if any(not math.isfinite(r[0]) for r in readings):
        result["status"] = "invalid_data"
        return result

    if any(r[0] > now for r in readings):
        result["status"] = "future_timestamp"
        return result

    window_seconds = window_hours * 3600.0

    selected = sorted(
        r for r in readings
        if now - window_seconds <= r[0] <= now
    )

    try:
        spreads = historical_dew_point_spread(selected)

    except ValueError:
        result["status"] = "invalid_data"
        return result

    quality = validate_historical_window(
        spreads,
        now=now,
        window_hours=window_hours,
        reporting_interval=reporting_interval,
        minimum_samples=minimum_samples,
    )

    result["data_quality"] = quality
    result["status"] = quality["status"]

    if not quality["data_valid"]:
        return result

    slope = linear_trend(spreads)

    current_spread = spreads[-1][1]

    saturation = estimate_saturation(
        current_spread,
        slope,
    )

    _, temp_f, humidity, _ = selected[-1]

    temp_c = (temp_f - 32.0) * 5.0 / 9.0

    fog = evaluate_fog_risk(
        temp_c,
        humidity,
        slope,
    )

    # Use the bounded saturation prediction as
    # the authoritative time-to-saturation estimate.
    fog["hours_to_saturation"] = (
        saturation["hours_to_saturation"]
    )

    fog["prediction_status"] = (
        saturation["prediction_status"]
    )

    result["saturation"] = saturation
    result["fog"] = fog
    result["status"] = "ok"
    result["data_valid"] = True

    return result
