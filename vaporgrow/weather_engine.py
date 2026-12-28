"""
VaporGrow Unified Weather Intelligence Engine.

Provides a deterministic computational interface
for atmospheric analysis, environmental risk
assessment and telemetry signal intelligence.

This module is independent of database access,
network services and presentation interfaces.
"""

import math

from dataclasses import dataclass
from datetime import datetime, timezone


ENGINE_VERSION = "0.1.0"
REPORT_SCHEMA_VERSION = "1.0.0"


REPORT_SECTIONS = (
    "current_conditions",
    "thermodynamics",
    "pressure_intelligence",
    "forecast",
    "environmental_risks",
    "atmospheric_dynamics",
    "saturation_prediction",
    "atmospheric_tides",
    "signal_intelligence",
    "data_quality",
)


def create_analysis_section(
    status: str = "not_evaluated",
    data: dict | None = None,
    warnings: list[str] | None = None,
    experimental: bool = False,
) -> dict:
    """
    Create a standardized analysis section.
    """

    valid_statuses = (
        "not_evaluated",
        "ok",
        "partial",
        "insufficient_data",
        "invalid_data",
        "stale_data",
        "unavailable",
        "disabled",
        "error",
    )

    if status not in valid_statuses:
        raise ValueError("Invalid analysis status")

    return {
        "status": status,
        "data": data,
        "warnings": (
            list(warnings)
            if warnings is not None
            else []
        ),
        "experimental": experimental,
    }


def create_weather_report(
    now: float,
) -> dict:
    """
    Create an empty, versioned weather
    intelligence report.
    """

    if not math.isfinite(now):
        raise ValueError("Invalid analysis timestamp")

    report = {
        "metadata": {
            "engine_version": ENGINE_VERSION,
            "schema_version": REPORT_SCHEMA_VERSION,
            "analysis_timestamp": now,
            "analysis_time_utc": (
                datetime.fromtimestamp(
                    now,
                    tz=timezone.utc,
                ).isoformat()
            ),
            "status": "not_evaluated",
            "input_sample_count": 0,
            "configuration": None,
        },
    }

    experimental_sections = {
        "forecast",
        "environmental_risks",
        "atmospheric_dynamics",
        "saturation_prediction",
        "atmospheric_tides",
        "signal_intelligence",
        "data_quality",
    }

    for section in REPORT_SECTIONS:

        report[section] = create_analysis_section(
            experimental=(
                section in experimental_sections
            ),
        )

    report["diagnostics"] = {
        "warnings": [],
        "errors": [],
        "completed_sections": [],
        "unavailable_sections": [],
    }

    return report

@dataclass(frozen=True)
class WeatherEngineConfig:
    """
    Immutable weather intelligence configuration.
    """

    elevation_m: float = 3.0

    reporting_interval: float = 300.0

    max_age_intervals: float = 3.0

    pressure_windows_hours: tuple[float, ...] = (
        1.0,
        3.0,
        6.0,
        12.0,
        24.0,
    )

    forecast_window_hours: float = 3.0

    disturbance_window_hours: float = 0.5

    saturation_window_hours: float = 1.0

    signal_window_hours: float = 24.0

    minimum_tide_training_hours: float = 168.0

    minimum_signal_samples: int = 48

    maximum_signal_samples: int = 4096

    enable_tide_compensation: bool = False

    enable_signal_analysis: bool = True

    timezone_name: str = "America/New_York"

    def __post_init__(self):

        from zoneinfo import ZoneInfo

        numeric_parameters = (
            self.elevation_m,
            self.reporting_interval,
            self.max_age_intervals,
            self.forecast_window_hours,
            self.disturbance_window_hours,
            self.saturation_window_hours,
            self.signal_window_hours,
            self.minimum_tide_training_hours,
        )

        if not all(
            math.isfinite(value)
            for value in numeric_parameters
        ):
            raise ValueError(
                "Configuration parameters must be finite"
            )

        if not -500 <= self.elevation_m <= 9000:
            raise ValueError("Invalid elevation")

        positive_parameters = (
            self.reporting_interval,
            self.max_age_intervals,
            self.forecast_window_hours,
            self.disturbance_window_hours,
            self.saturation_window_hours,
            self.signal_window_hours,
            self.minimum_tide_training_hours,
        )

        if not all(
            value > 0
            for value in positive_parameters
        ):
            raise ValueError(
                "Time parameters must be positive"
            )

        if not isinstance(
            self.pressure_windows_hours, tuple
        ):
            raise ValueError(
                "Pressure windows must be a tuple"
            )

        if not self.pressure_windows_hours:
            raise ValueError(
                "Pressure windows cannot be empty"
            )

        if not all(
            math.isfinite(window) and window > 0
            for window in self.pressure_windows_hours
        ):
            raise ValueError(
                "Invalid pressure analysis window"
            )

        if len(set(self.pressure_windows_hours)) != len(
            self.pressure_windows_hours
        ):
            raise ValueError(
                "Duplicate pressure analysis windows"
            )

        if (
            self.forecast_window_hours
            not in self.pressure_windows_hours
        ):
            raise ValueError(
                "Forecast window must be a pressure window"
            )

        if self.minimum_tide_training_hours < 168:
            raise ValueError(
                "Tide training requires at least 168 hours"
            )

        if (
            not isinstance(
                self.minimum_signal_samples, int
            )
            or self.minimum_signal_samples < 48
        ):
            raise ValueError(
                "Invalid minimum signal sample count"
            )

        if (
            not isinstance(
                self.maximum_signal_samples, int
            )
            or self.maximum_signal_samples
            < self.minimum_signal_samples
            or self.maximum_signal_samples > 4096
        ):
            raise ValueError(
                "Invalid maximum signal sample count"
            )

        if not isinstance(
            self.enable_tide_compensation, bool
        ):
            raise ValueError(
                "Invalid tide compensation setting"
            )

        if not isinstance(
            self.enable_signal_analysis, bool
        ):
            raise ValueError(
                "Invalid signal analysis setting"
            )

        ZoneInfo(self.timezone_name)

    @property
    def maximum_reading_age_seconds(self) -> float:

        return (
            self.reporting_interval
            * self.max_age_intervals
        )

    def to_dict(self) -> dict:

        from dataclasses import asdict

        result = asdict(self)

        result["pressure_windows_hours"] = list(
            self.pressure_windows_hours
        )

        result["maximum_reading_age_seconds"] = (
            self.maximum_reading_age_seconds
        )

        return result

def prepare_telemetry(
    readings: list[tuple[float, float, float, float]],
    now: float,
    config: WeatherEngineConfig,
) -> dict:
    """
    Validate and prepare environmental telemetry.

    Preserves original observations while establishing
    chronological ordering and freshness metadata.

    Invalid observations are rejected rather than
    silently discarded or modified.
    """

    if not math.isfinite(now):
        raise ValueError("Invalid analysis timestamp")

    result = {
        "status": "insufficient_data",
        "data_valid": False,
        "current_data_available": False,
        "input_sample_count": len(readings),
        "sample_count": 0,
        "first_timestamp": None,
        "latest_timestamp": None,
        "latest_age_seconds": None,
        "historical_span_hours": None,
        "maximum_reading_age_seconds": (
            config.maximum_reading_age_seconds
        ),
        "input_was_sorted": None,
        "readings": [],
        "warnings": [],
    }

    if not readings:

        result["warnings"].append(
            "No telemetry observations available"
        )

        return result

    validated = []

    for index, reading in enumerate(readings):

        if not isinstance(reading, (tuple, list)):
            raise ValueError(
                f"Invalid reading structure at index {index}"
            )

        if len(reading) != 4:
            raise ValueError(
                f"Invalid reading length at index {index}"
            )

        if not all(
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and math.isfinite(value)
            for value in reading
        ):
            raise ValueError(
                f"Invalid numeric value at index {index}"
            )

        timestamp, temperature, humidity, pressure = reading

        if timestamp > now:
            raise ValueError(
                f"Future timestamp at index {index}"
            )

        if not -40 <= temperature <= 185:
            raise ValueError(
                f"Invalid temperature at index {index}"
            )

        if not 0 < humidity <= 100:
            raise ValueError(
                f"Invalid humidity at index {index}"
            )

        if not 300 <= pressure <= 1100:
            raise ValueError(
                f"Invalid pressure at index {index}"
            )

        validated.append((
            float(timestamp),
            float(temperature),
            float(humidity),
            float(pressure),
        ))

    ordered = sorted(
        validated,
        key=lambda reading: reading[0],
    )

    result["input_was_sorted"] = (
        validated == ordered
    )

    timestamps = [
        reading[0]
        for reading in ordered
    ]

    if len(set(timestamps)) != len(timestamps):
        raise ValueError(
            "Duplicate telemetry timestamps"
        )

    first_timestamp = timestamps[0]
    latest_timestamp = timestamps[-1]

    latest_age = now - latest_timestamp

    historical_span = (
        latest_timestamp - first_timestamp
    ) / 3600.0

    result.update({
        "status": "ok",
        "data_valid": True,
        "current_data_available": True,
        "sample_count": len(ordered),
        "first_timestamp": first_timestamp,
        "latest_timestamp": latest_timestamp,
        "latest_age_seconds": latest_age,
        "historical_span_hours": historical_span,
        "readings": ordered,
    })

    if not result["input_was_sorted"]:

        result["warnings"].append(
            "Input telemetry reordered chronologically"
        )

    if latest_age > config.maximum_reading_age_seconds:

        result["status"] = "stale_data"

        result["current_data_available"] = False

        result["warnings"].append(
            "Latest observation exceeds freshness limit"
        )

    return result


def select_historical_window(
    readings: list[tuple[float, float, float, float]],
    now: float,
    window_hours: float,
) -> list[tuple[float, float, float, float]]:
    """
    Select observations from a validated,
    chronologically ordered telemetry dataset.

    Both historical window boundaries are inclusive.
    """

    if not math.isfinite(now):
        raise ValueError("Invalid analysis timestamp")

    if (
        not math.isfinite(window_hours)
        or window_hours <= 0
    ):
        raise ValueError("Invalid historical window")

    start_timestamp = now - window_hours * 3600.0

    return [
        reading
        for reading in readings
        if start_timestamp <= reading[0] <= now
    ]

def analyze_current_conditions(
    telemetry: dict,
) -> dict:
    """
    Generate the current environmental conditions
    section from validated telemetry.
    """

    if not telemetry["data_valid"]:

        return create_analysis_section(
            status=telemetry["status"],
            warnings=telemetry["warnings"],
        )

    if not telemetry["current_data_available"]:

        return create_analysis_section(
            status="stale_data",
            warnings=[
                "Current environmental conditions unavailable "
                "because the latest observation is stale"
            ],
        )

    timestamp, temperature_f, humidity, pressure = (
        telemetry["readings"][-1]
    )

    temperature_c = (
        (temperature_f - 32.0) * 5.0 / 9.0
    )

    return create_analysis_section(
        status="ok",
        data={
            "observation_timestamp": timestamp,
            "observation_time_utc": (
                datetime.fromtimestamp(
                    timestamp,
                    tz=timezone.utc,
                ).isoformat()
            ),
            "observation_age_seconds": (
                telemetry["latest_age_seconds"]
            ),
            "temperature_f": temperature_f,
            "temperature_c": temperature_c,
            "humidity_pct": humidity,
            "station_pressure_hpa": pressure,
        },
    )

def analyze_thermodynamics(
    current_conditions: dict,
) -> dict:
    """
    Generate thermodynamic intelligence using
    the existing atmospheric physics algorithms.
    """

    from vaporgrow.weather_intelligence import (
        dew_point,
        saturation_vapor_pressure,
        vapor_pressure_deficit,
    )

    if current_conditions["status"] != "ok":

        return create_analysis_section(
            status=current_conditions["status"],
            warnings=[
                "Thermodynamic analysis requires "
                "valid current conditions"
            ],
        )

    conditions = current_conditions["data"]

    temperature_c = conditions["temperature_c"]

    humidity = conditions["humidity_pct"]

    dew_point_c = dew_point(
        temperature_c,
        humidity,
    )

    dew_point_f = (
        dew_point_c * 9.0 / 5.0 + 32.0
    )

    spread_c = max(
        0.0,
        temperature_c - dew_point_c,
    )

    spread_f = spread_c * 9.0 / 5.0

    saturation_pressure = (
        saturation_vapor_pressure(
            temperature_c
        )
    )

    actual_pressure = (
        saturation_pressure * humidity / 100.0
    )

    vpd = vapor_pressure_deficit(
        temperature_c,
        humidity,
    )

    return create_analysis_section(
        status="ok",
        data={
            "observation_timestamp": (
                conditions["observation_timestamp"]
            ),
            "dew_point_c": dew_point_c,
            "dew_point_f": dew_point_f,
            "dew_point_spread_c": spread_c,
            "dew_point_spread_f": spread_f,
            "saturation_vapor_pressure_hpa": (
                saturation_pressure
            ),
            "actual_vapor_pressure_hpa": (
                actual_pressure
            ),
            "vapor_pressure_deficit_kpa": vpd,
        },
    )

def analyze_pressure_intelligence(
    telemetry: dict,
    now: float,
    config: WeatherEngineConfig,
) -> dict:
    """
    Generate sea-level pressure and multi-window
    atmospheric pressure intelligence.

    Historical trends use measured station pressure.
    Each observation window is evaluated independently.
    """

    from vaporgrow.weather_intelligence import (
        sea_level_pressure,
        pressure_trend,
        pressure_tendency,
        validate_historical_window,
    )

    if not telemetry["data_valid"]:

        return create_analysis_section(
            status=telemetry["status"],
            warnings=telemetry["warnings"],
        )

    readings = telemetry["readings"]

    timestamp, temperature_f, humidity, pressure = (
        readings[-1]
    )

    temperature_c = (
        (temperature_f - 32.0) * 5.0 / 9.0
    )

    current_available = (
        telemetry["current_data_available"]
    )

    corrected_pressure = None

    if current_available:

        corrected_pressure = sea_level_pressure(
            pressure,
            config.elevation_m,
            temperature_c,
        )

    result = {
        "observation_timestamp": timestamp,
        "observation_age_seconds": (
            telemetry["latest_age_seconds"]
        ),
        "station_pressure_hpa": (
            pressure if current_available else None
        ),
        "sea_level_pressure_hpa": corrected_pressure,
        "elevation_m": config.elevation_m,
        "trend_pressure_basis": "station_pressure",
        "window_count": len(
            config.pressure_windows_hours
        ),
        "valid_window_count": 0,
        "windows": {},
    }

    warnings = []

    for hours in config.pressure_windows_hours:

        window_key = f"{hours:g}h"

        selected = select_historical_window(
            readings,
            now,
            hours,
        )

        pressure_readings = [
            (reading[0], reading[3])
            for reading in selected
        ]

        quality = validate_historical_window(
            pressure_readings,
            now,
            window_hours=hours,
            reporting_interval=(
                config.reporting_interval
            ),
            minimum_samples=3,
            minimum_coverage=0.8,
            max_gap_intervals=3.0,
            max_age_intervals=(
                config.max_age_intervals
            ),
        )

        window = {
            "status": quality["status"],
            "window_hours": hours,
            "sample_count": len(selected),
            "data_valid": quality["data_valid"],
            "data_quality": quality,
            "slope_hpa_hr": None,
            "tendency": None,
            "observed_change_hpa": None,
            "minimum_pressure_hpa": None,
            "maximum_pressure_hpa": None,
            "mean_pressure_hpa": None,
            "first_timestamp": None,
            "latest_timestamp": None,
        }

        if quality["data_valid"]:

            slope = pressure_trend(
                pressure_readings
            )

            pressures = [
                value
                for _, value in pressure_readings
            ]

            window.update({
                "slope_hpa_hr": slope,
                "tendency": pressure_tendency(slope),
                "observed_change_hpa": (
                    pressures[-1] - pressures[0]
                ),
                "minimum_pressure_hpa": min(
                    pressures
                ),
                "maximum_pressure_hpa": max(
                    pressures
                ),
                "mean_pressure_hpa": (
                    math.fsum(pressures)
                    / len(pressures)
                ),
                "first_timestamp": (
                    pressure_readings[0][0]
                ),
                "latest_timestamp": (
                    pressure_readings[-1][0]
                ),
            })

            result["valid_window_count"] += 1

        else:

            warnings.append(
                f"{window_key} pressure trend unavailable: "
                f"{quality['status']}"
            )

        result["windows"][window_key] = window

    if not current_available:

        status = "stale_data"

        warnings.append(
            "Current pressure unavailable because "
            "the latest observation is stale"
        )

    elif (
        result["valid_window_count"]
        == result["window_count"]
    ):

        status = "ok"

    else:

        status = "partial"

    return create_analysis_section(
        status=status,
        data=result,
        warnings=warnings,
    )

def analyze_forecast(
    pressure_intelligence: dict,
    now: float,
    config: WeatherEngineConfig,
) -> dict:
    """
    Generate an experimental atmospheric forecast
    using validated pressure intelligence and the
    existing Zambretti forecasting algorithm.
    """

    from zoneinfo import ZoneInfo

    from vaporgrow.weather_intelligence import (
        zambretti_forecast,
    )

    if pressure_intelligence["status"] not in (
        "ok",
        "partial",
    ):

        return create_analysis_section(
            status=pressure_intelligence["status"],
            warnings=[
                "Forecast requires valid pressure intelligence"
            ],
            experimental=True,
        )

    pressure_data = pressure_intelligence["data"]

    sea_level = pressure_data[
        "sea_level_pressure_hpa"
    ]

    window_key = (
        f"{config.forecast_window_hours:g}h"
    )

    window = pressure_data["windows"].get(
        window_key
    )

    if sea_level is None:

        return create_analysis_section(
            status="unavailable",
            warnings=[
                "Sea-level pressure unavailable"
            ],
            experimental=True,
        )

    if window is None or not window["data_valid"]:

        window_status = (
            window["status"]
            if window is not None
            else "unavailable"
        )

        return create_analysis_section(
            status=(
                "stale_data"
                if window_status == "stale_data"
                else "insufficient_data"
            ),
            warnings=[
                f"Forecast pressure window "
                f"{window_key} unavailable: "
                f"{window_status}"
            ],
            experimental=True,
        )

    if not 950 <= sea_level <= 1050:

        return create_analysis_section(
            status="unavailable",
            warnings=[
                "Sea-level pressure outside "
                "Zambretti model operating range"
            ],
            experimental=True,
        )

    local_time = datetime.fromtimestamp(
        now,
        tz=ZoneInfo(config.timezone_name),
    )

    slope = window["slope_hpa_hr"]

    forecast = zambretti_forecast(
        sea_level,
        slope,
        local_time.month,
    )

    return create_analysis_section(
        status="ok",
        data={
            "model": "Zambretti",
            "forecast_code": forecast["code"],
            "forecast": forecast["forecast"],
            "forecast_tendency": forecast["tendency"],
            "pressure_tendency": window["tendency"],
            "sea_level_pressure_hpa": sea_level,
            "pressure_slope_hpa_hr": slope,
            "pressure_window_hours": (
                config.forecast_window_hours
            ),
            "pressure_sample_count": (
                window["sample_count"]
            ),
            "trend_pressure_basis": (
                pressure_data["trend_pressure_basis"]
            ),
            "observation_timestamp": (
                pressure_data["observation_timestamp"]
            ),
            "forecast_timestamp": now,
            "local_month": local_time.month,
            "local_time": local_time.isoformat(),
            "timezone": config.timezone_name,
            "tide_compensation_applied": False,
        },
        warnings=[
            "Experimental pressure-based forecast",
            "Forecast does not incorporate wind, "
            "radar or regional weather observations",
        ],
        experimental=True,
    )

def analyze_environmental_risks(
    current_conditions: dict,
) -> dict:
    """
    Assess current condensation and fog risks
    using validated environmental conditions.
    """

    from vaporgrow.weather_intelligence import (
        condensation_risk,
        evaluate_fog_risk,
    )

    if current_conditions["status"] != "ok":

        return create_analysis_section(
            status=current_conditions["status"],
            warnings=[
                "Environmental risk assessment requires "
                "valid current conditions"
            ],
            experimental=True,
        )

    conditions = current_conditions["data"]

    temperature_c = conditions["temperature_c"]

    humidity = conditions["humidity_pct"]

    condensation = condensation_risk(
        temperature_c,
        humidity,
    )

    fog = evaluate_fog_risk(
        temperature_c,
        humidity,
    )

    # Historical saturation predictions are reported
    # separately. Do not imply that an instantaneous
    # observation establishes a historical trend.

    fog.pop("hours_to_saturation", None)
    fog.pop("approaching_saturation", None)

    return create_analysis_section(
        status="ok",
        data={
            "observation_timestamp": (
                conditions["observation_timestamp"]
            ),
            "temperature_c": temperature_c,
            "humidity_pct": humidity,
            "assessment_basis": "current_observation",
            "condensation": condensation,
            "fog": fog,
        },
        warnings=[
            "Condensation assessment is based on "
            "ambient air conditions, not surface temperature",
            "Fog assessment does not incorporate "
            "wind or visibility observations",
        ],
        experimental=True,
    )

def analyze_saturation_prediction(
    telemetry: dict,
    now: float,
    config: WeatherEngineConfig,
) -> dict:
    """
    Integrate historical dew point spread analysis
    and experimental saturation prediction.
    """

    from vaporgrow.weather_intelligence import (
        analyze_saturation,
    )

    if not telemetry["data_valid"]:

        return create_analysis_section(
            status=telemetry["status"],
            warnings=telemetry["warnings"],
            experimental=True,
        )

    if not telemetry["current_data_available"]:

        return create_analysis_section(
            status="stale_data",
            warnings=[
                "Saturation prediction requires "
                "fresh environmental telemetry"
            ],
            experimental=True,
        )

    selected = select_historical_window(
        telemetry["readings"],
        now,
        config.saturation_window_hours,
    )

    expected_samples = (
        config.saturation_window_hours
        * 3600.0
        / config.reporting_interval
    )

    minimum_samples = max(
        3,
        math.ceil(expected_samples * 0.8),
    )

    analysis = analyze_saturation(
        selected,
        now,
        window_hours=config.saturation_window_hours,
        reporting_interval=config.reporting_interval,
        minimum_samples=minimum_samples,
    )

    source_status = analysis["status"]

    status_mapping = {
        "ok": "ok",
        "insufficient_data": "insufficient_data",
        "insufficient_coverage": "insufficient_data",
        "stale_data": "stale_data",
        "data_gap": "insufficient_data",
        "invalid_data": "invalid_data",
        "duplicate_timestamp": "invalid_data",
    }

    status = status_mapping.get(
        source_status,
        "unavailable",
    )

    result = {
        "analysis_timestamp": now,
        "observation_timestamp": (
            telemetry["latest_timestamp"]
        ),
        "observation_age_seconds": (
            telemetry["latest_age_seconds"]
        ),
        "window_hours": (
            config.saturation_window_hours
        ),
        "minimum_samples": minimum_samples,
        "sample_count": len(selected),
        "source_status": source_status,
        "data_quality": analysis.get("data_quality"),
        "saturation": analysis.get("saturation"),
        "fog": analysis.get("fog"),
        "prediction_reference": "latest_observation",
        "estimated_saturation_timestamp": None,
    }

    warnings = []

    if status == "ok":

        saturation = result["saturation"]

        hours_to_saturation = saturation.get(
            "hours_to_saturation"
        )

        if hours_to_saturation is not None:

            result["estimated_saturation_timestamp"] = (
                telemetry["latest_timestamp"]
                + hours_to_saturation * 3600.0
            )

        warnings.append(
            "Saturation prediction assumes the "
            "observed dew point spread trend continues"
        )

    else:

        warnings.append(
            f"Saturation prediction unavailable: "
            f"{source_status}"
        )

    return create_analysis_section(
        status=status,
        data=result,
        warnings=warnings,
        experimental=True,
    )

def analyze_atmospheric_dynamics(
    telemetry: dict,
    now: float,
    config: WeatherEngineConfig,
) -> dict:
    """
    Integrate rapid atmospheric change detection
    into the unified weather intelligence engine.
    """

    from vaporgrow.weather_intelligence import (
        analyze_atmospheric_change,
    )

    if not telemetry["data_valid"]:

        return create_analysis_section(
            status=telemetry["status"],
            warnings=telemetry["warnings"],
            experimental=True,
        )

    if not telemetry["current_data_available"]:

        return create_analysis_section(
            status="stale_data",
            warnings=[
                "Atmospheric dynamics requires "
                "fresh environmental telemetry"
            ],
            experimental=True,
        )

    selected = select_historical_window(
        telemetry["readings"],
        now,
        config.disturbance_window_hours,
    )

    analysis = analyze_atmospheric_change(
        selected,
        now,
        window_hours=config.disturbance_window_hours,
        reporting_interval=config.reporting_interval,
    )

    source_status = analysis["status"]

    status_mapping = {
        "ok": "ok",
        "insufficient_data": "insufficient_data",
        "insufficient_coverage": "insufficient_data",
        "data_gap": "insufficient_data",
        "stale_data": "stale_data",
        "invalid_data": "invalid_data",
        "duplicate_timestamp": "invalid_data",
    }

    status = status_mapping.get(
        source_status,
        "unavailable",
    )

    result = {
        "analysis_timestamp": now,
        "observation_timestamp": (
            telemetry["latest_timestamp"]
        ),
        "observation_age_seconds": (
            telemetry["latest_age_seconds"]
        ),
        "window_hours": (
            config.disturbance_window_hours
        ),
        "sample_count": len(selected),
        "source_status": source_status,
        "data_valid": analysis["data_valid"],
        "pressure_basis": "station_pressure",
        "classification": None,
        "indicators": [],
        "analysis": analysis.get("analysis"),
        "tide_compensation_applied": False,
    }

    warnings = []

    if status == "ok":

        disturbance = analysis["analysis"]

        result["classification"] = (
            disturbance["classification"]
        )

        result["indicators"] = list(
            disturbance["indicators"]
        )

        warnings.append(
            "Atmospheric disturbance classifications "
            "are experimental indicators"
        )

        warnings.append(
            "Local environmental effects may produce "
            "similar measurement patterns"
        )

    else:

        warnings.append(
            f"Atmospheric dynamics unavailable: "
            f"{source_status}"
        )

    return create_analysis_section(
        status=status,
        data=result,
        warnings=warnings,
        experimental=True,
    )

def analyze_atmospheric_tides(
    telemetry: dict,
    now: float,
    config: WeatherEngineConfig,
    tide_model: dict | None = None,
) -> dict:
    """
    Report atmospheric tide training readiness,
    harmonic model characteristics and optional
    experimental pressure compensation.

    Model training is intentionally performed
    outside the unified weather engine.
    """

    from vaporgrow.weather_intelligence import (
        characterize_atmospheric_tides,
        compensate_atmospheric_pressure,
    )

    if not telemetry["data_valid"]:

        return create_analysis_section(
            status=telemetry["status"],
            warnings=telemetry["warnings"],
            experimental=True,
        )

    historical_span = (
        telemetry["historical_span_hours"]
    )

    required_hours = (
        config.minimum_tide_training_hours
    )

    remaining_hours = max(
        0.0,
        required_hours - historical_span,
    )

    span_requirement_met = (
        historical_span >= required_hours
    )

    result = {
        "analysis_timestamp": now,
        "observation_timestamp": (
            telemetry["latest_timestamp"]
        ),
        "training": {
            "sample_count": telemetry["sample_count"],
            "historical_span_hours": historical_span,
            "minimum_training_hours": required_hours,
            "remaining_span_hours": remaining_hours,
            "span_requirement_met": span_requirement_met,
            "span_progress_pct": min(
                100.0,
                historical_span / required_hours * 100.0,
            ),
            "training_data_validated": False,
        },
        "model_available": False,
        "model_status": "not_supplied",
        "model_characteristics": None,
        "model_metadata": None,
        "compensation_enabled": (
            config.enable_tide_compensation
        ),
        "compensation_applied": False,
        "compensation": None,
        "operational_forecast_compensation": False,
    }

    warnings = [
        "Atmospheric tide modeling remains experimental",
        "Historical duration alone does not establish "
        "training data suitability",
    ]

    if tide_model is None:

        if not span_requirement_met:

            warnings.append(
                "Minimum atmospheric tide training "
                "duration has not been reached"
            )

            status = "insufficient_data"

        else:

            warnings.append(
                "Minimum historical span reached; "
                "model training and validation required"
            )

            status = "unavailable"

        return create_analysis_section(
            status=status,
            data=result,
            warnings=warnings,
            experimental=True,
        )

    try:

        required_fields = (
            "reference_timestamp",
            "training_start_timestamp",
            "training_end_timestamp",
            "training_duration_hours",
            "sample_count",
            "baseline_pressure_hpa",
            "pressure_trend_hpa_hr",
            "cosine_24h",
            "sine_24h",
            "cosine_12h",
            "sine_12h",
        )

        for field in required_fields:

            value = tide_model[field]

            if (
                not isinstance(value, (int, float))
                or isinstance(value, bool)
                or not math.isfinite(value)
            ):
                raise ValueError(
                    f"Invalid model field: {field}"
                )

        start = tide_model[
            "training_start_timestamp"
        ]

        end = tide_model[
            "training_end_timestamp"
        ]

        duration = (end - start) / 3600.0

        if end <= start:
            raise ValueError(
                "Invalid model training interval"
            )

        if end > now:
            raise ValueError(
                "Model training extends into the future"
            )

        if not start <= tide_model[
            "reference_timestamp"
        ] <= end:
            raise ValueError(
                "Invalid model reference timestamp"
            )

        if duration < required_hours:
            raise ValueError(
                "Insufficient model training duration"
            )

        if not math.isclose(
            duration,
            tide_model["training_duration_hours"],
            rel_tol=1e-9,
            abs_tol=1e-9,
        ):
            raise ValueError(
                "Inconsistent model training duration"
            )

        if (
            not isinstance(tide_model["sample_count"], int)
            or tide_model["sample_count"] < 6
        ):
            raise ValueError(
                "Insufficient model training samples"
            )

        characteristics = (
            characterize_atmospheric_tides(
                tide_model
            )
        )

    except (KeyError, TypeError, ValueError) as error:

        result["model_status"] = "invalid"

        warnings.append(
            f"Atmospheric tide model rejected: {error}"
        )

        return create_analysis_section(
            status="invalid_data",
            data=result,
            warnings=warnings,
            experimental=True,
        )

    result["model_available"] = True

    result["model_status"] = "structurally_valid"

    result["model_characteristics"] = (
        characteristics
    )

    result["model_metadata"] = {
        field: tide_model[field]
        for field in required_fields
    }

    warnings.append(
        "Model structure validated; scientific "
        "accuracy and sensor identity not established"
    )

    if not config.enable_tide_compensation:

        warnings.append(
            "Atmospheric tide compensation disabled"
        )

        return create_analysis_section(
            status="ok",
            data=result,
            warnings=warnings,
            experimental=True,
        )

    if not telemetry["current_data_available"]:

        warnings.append(
            "Current pressure compensation requires "
            "fresh telemetry"
        )

        return create_analysis_section(
            status="stale_data",
            data=result,
            warnings=warnings,
            experimental=True,
        )

    timestamp, _, _, pressure = (
        telemetry["readings"][-1]
    )

    if timestamp < end:

        warnings.append(
            "Observation predates completion "
            "of model training"
        )

        return create_analysis_section(
            status="unavailable",
            data=result,
            warnings=warnings,
            experimental=True,
        )

    compensation = compensate_atmospheric_pressure(
        tide_model,
        timestamp,
        pressure,
    )

    result["compensation"] = compensation

    result["compensation_applied"] = True

    warnings.append(
        "Compensated pressure is diagnostic only "
        "and is not used by operational forecasts"
    )

    return create_analysis_section(
        status="ok",
        data=result,
        warnings=warnings,
        experimental=True,
    )

def analyze_signal_intelligence(
    telemetry: dict,
    now: float,
    config: WeatherEngineConfig,
) -> dict:
    """
    Integrate environmental signal processing
    and telemetry quality assessment into the
    unified weather intelligence engine.
    """

    from vaporgrow.signal_processing import (
        assess_environmental_telemetry,
    )

    if not config.enable_signal_analysis:

        return create_analysis_section(
            status="disabled",
            warnings=[
                "Environmental signal analysis disabled"
            ],
            experimental=True,
        )

    if not telemetry["data_valid"]:

        return create_analysis_section(
            status=telemetry["status"],
            warnings=telemetry["warnings"],
            experimental=True,
        )

    selected = select_historical_window(
        telemetry["readings"],
        now,
        config.signal_window_hours,
    )

    requested_duration = (
        config.signal_window_hours * 3600.0
    )

    observed_duration = (
        selected[-1][0] - selected[0][0]
        if len(selected) >= 2
        else 0.0
    )

    analysis = assess_environmental_telemetry(
        selected,
        interval_seconds=config.reporting_interval,
        minimum_analysis_samples=(
            config.minimum_signal_samples
        ),
        maximum_analysis_samples=(
            config.maximum_signal_samples
        ),
    )

    source_status = analysis["status"]

    status_mapping = {
        "ok": "ok",
        "insufficient_data": "insufficient_data",
        "unsynchronized_signals": "unavailable",
        "invalid_data": "invalid_data",
    }

    status = status_mapping.get(
        source_status,
        "unavailable",
    )

    result = {
        "analysis_timestamp": now,
        "observation_timestamp": (
            telemetry["latest_timestamp"]
        ),
        "observation_age_seconds": (
            telemetry["latest_age_seconds"]
        ),
        "current_data_available": (
            telemetry["current_data_available"]
        ),
        "window_hours": config.signal_window_hours,
        "requested_duration_seconds": requested_duration,
        "observed_duration_seconds": observed_duration,
        "requested_window_coverage_fraction": min(
            1.0,
            observed_duration / requested_duration,
        ),
        "input_sample_count": len(selected),
        "reporting_interval_seconds": (
            config.reporting_interval
        ),
        "minimum_analysis_samples": (
            config.minimum_signal_samples
        ),
        "maximum_analysis_samples": (
            config.maximum_signal_samples
        ),
        "source_status": source_status,
        "signal_summary": {},
        "analysis": analysis,
    }

    warnings = []

    for name, signal in analysis["signals"].items():

        oscillations = signal.get("oscillations") or {}

        dominant = oscillations.get(
            "dominant_oscillation"
        )

        noise = signal.get("noise") or {}

        trend = signal.get("trend") or {}

        continuity = signal.get("continuity") or {}

        result["signal_summary"][name] = {
            "status": signal["status"],
            "quality": signal["quality"],
            "analysis_sample_count": (
                signal["analysis_sample_count"]
            ),
            "analysis_start_timestamp": (
                signal["analysis_start_timestamp"]
            ),
            "analysis_end_timestamp": (
                signal["analysis_end_timestamp"]
            ),
            "coverage_fraction": (
                continuity.get("coverage_fraction")
            ),
            "gap_count": continuity.get("gap_count"),
            "robust_variability_stddev": (
                noise.get("robust_noise_stddev")
            ),
            "trend_slope_per_hour": (
                trend.get("slope_per_hour")
            ),
            "oscillation_status": (
                oscillations.get("status")
            ),
            "dominant_oscillation": dominant,
        }

    if status != "ok":

        warnings.append(
            f"Signal analysis unavailable: {source_status}"
        )

    if result["requested_window_coverage_fraction"] < 0.8:

        warnings.append(
            "Observed telemetry span covers less than "
            "80 percent of the requested analysis window"
        )

        if status == "ok":
            status = "partial"

    if not telemetry["current_data_available"]:

        warnings.append(
            "Latest telemetry is stale; signal analysis "
            "represents historical observations only"
        )

        if status in ("ok", "partial"):
            status = "stale_data"

    warnings.extend([
        "Estimated measurement variability may include "
        "real environmental changes",
        "Detected oscillations and correlations do not "
        "establish physical causation",
        "Signal analysis may select an older contiguous "
        "segment when historical gaps are present",
    ])

    return create_analysis_section(
        status=status,
        data=result,
        warnings=warnings,
        experimental=True,
    )

def analyze_data_quality(
    telemetry: dict,
    report: dict,
) -> dict:
    """
    Consolidate telemetry quality and individual
    capability availability into a unified report.
    """

    capability_status = {}

    for name in REPORT_SECTIONS:

        if name == "data_quality":
            continue

        capability_status[name] = (
            report[name]["status"]
        )

    counts = {}

    for status in capability_status.values():

        counts[status] = counts.get(status, 0) + 1

    result = {
        "telemetry_status": telemetry["status"],
        "telemetry_valid": telemetry["data_valid"],
        "current_data_available": (
            telemetry["current_data_available"]
        ),
        "input_sample_count": (
            telemetry["input_sample_count"]
        ),
        "validated_sample_count": (
            telemetry["sample_count"]
        ),
        "first_timestamp": (
            telemetry["first_timestamp"]
        ),
        "latest_timestamp": (
            telemetry["latest_timestamp"]
        ),
        "latest_age_seconds": (
            telemetry["latest_age_seconds"]
        ),
        "historical_span_hours": (
            telemetry["historical_span_hours"]
        ),
        "maximum_reading_age_seconds": (
            telemetry["maximum_reading_age_seconds"]
        ),
        "input_was_sorted": (
            telemetry["input_was_sorted"]
        ),
        "capability_status": capability_status,
        "capability_status_counts": counts,
        "available_capability_count": (
            counts.get("ok", 0)
            + counts.get("partial", 0)
        ),
        "total_capability_count": len(
            capability_status
        ),
    }

    warnings = list(
        telemetry["warnings"]
    )

    if not telemetry["data_valid"]:

        status = telemetry["status"]

    elif not telemetry["current_data_available"]:

        status = "stale_data"

    elif all(
        value in ("ok", "disabled")
        for value in capability_status.values()
    ):

        status = "ok"

    else:

        status = "partial"

        warnings.append(
            "One or more weather intelligence "
            "capabilities are partially available "
            "or unavailable"
        )

    return create_analysis_section(
        status=status,
        data=result,
        warnings=warnings,
    )

def finalize_weather_report(
    report: dict,
) -> dict:
    """
    Consolidate capability diagnostics and determine
    the overall weather report status.
    """

    diagnostics = {
        "warnings": [],
        "errors": [],
        "completed_sections": [],
        "unavailable_sections": [],
    }

    for name in REPORT_SECTIONS:

        section = report[name]

        status = section["status"]

        for warning in section["warnings"]:

            diagnostics["warnings"].append({
                "section": name,
                "message": warning,
            })

        if status in (
            "invalid_data",
            "error",
        ):

            diagnostics["errors"].append({
                "section": name,
                "status": status,
                "messages": list(
                    section["warnings"]
                ),
            })

        if status in ("ok", "partial"):

            diagnostics[
                "completed_sections"
            ].append(name)

        elif status != "disabled":

            diagnostics[
                "unavailable_sections"
            ].append(name)

    quality_status = report[
        "data_quality"
    ]["status"]

    if quality_status == "invalid_data":

        overall_status = "invalid_data"

    elif quality_status == "insufficient_data":

        overall_status = "insufficient_data"

    elif quality_status == "stale_data":

        overall_status = "stale_data"

    elif diagnostics["errors"]:

        overall_status = "partial"

    elif quality_status == "ok":

        overall_status = "ok"

    else:

        overall_status = "partial"

    report["metadata"]["status"] = (
        overall_status
    )

    report["diagnostics"] = diagnostics

    return report

def analyze_weather(
    readings: list,
    *,
    now: float,
    config: WeatherEngineConfig | None = None,
    tide_model: dict | None = None,
) -> dict:
    """
    Generate a complete VaporGrow weather
    intelligence report.

    This function is deterministic and independent
    of databases, network services and user interfaces.

    Input readings contain:

        timestamp
        temperature_f
        humidity_pct
        station_pressure_hpa
    """

    if config is None:

        config = WeatherEngineConfig()

    report = create_weather_report(now)

    report["metadata"]["configuration"] = (
        config.to_dict()
    )

    report["metadata"]["input_sample_count"] = (
        len(readings)
    )

    try:

        telemetry = prepare_telemetry(
            readings,
            now,
            config,
        )

    except ValueError as error:

        for name in REPORT_SECTIONS:

            experimental = report[name][
                "experimental"
            ]

            report[name] = create_analysis_section(
                status="invalid_data",
                warnings=[str(error)],
                experimental=experimental,
            )

        return finalize_weather_report(
            report
        )

    report["current_conditions"] = (
        analyze_current_conditions(
            telemetry
        )
    )

    report["thermodynamics"] = (
        analyze_thermodynamics(
            report["current_conditions"]
        )
    )

    report["pressure_intelligence"] = (
        analyze_pressure_intelligence(
            telemetry,
            now,
            config,
        )
    )

    report["forecast"] = (
        analyze_forecast(
            report["pressure_intelligence"],
            now,
            config,
        )
    )

    report["environmental_risks"] = (
        analyze_environmental_risks(
            report["current_conditions"]
        )
    )

    report["atmospheric_dynamics"] = (
        analyze_atmospheric_dynamics(
            telemetry,
            now,
            config,
        )
    )

    report["saturation_prediction"] = (
        analyze_saturation_prediction(
            telemetry,
            now,
            config,
        )
    )

    report["atmospheric_tides"] = (
        analyze_atmospheric_tides(
            telemetry,
            now,
            config,
            tide_model=tide_model,
        )
    )

    report["signal_intelligence"] = (
        analyze_signal_intelligence(
            telemetry,
            now,
            config,
        )
    )

    report["data_quality"] = (
        analyze_data_quality(
            telemetry,
            report,
        )
    )

    return finalize_weather_report(
        report
    )
