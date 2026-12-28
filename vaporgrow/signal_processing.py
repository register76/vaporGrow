"""
VaporGrow Signal Processing Engine.

General-purpose telemetry analysis and
digital signal processing algorithms.
"""

import math
import statistics


def analyze_sampling_intervals(
    timestamps: list[float],
    nominal_interval: float = 300.0,
    jitter_tolerance_fraction: float = 0.10,
    gap_threshold_intervals: float = 2.0,
) -> dict:
    """
    Characterize the sampling intervals
    of a telemetry time series.

    Timestamps are Unix seconds.
    All interval measurements are in seconds.
    """

    parameters = (
        nominal_interval,
        jitter_tolerance_fraction,
        gap_threshold_intervals,
    )

    if not all(math.isfinite(v) for v in parameters):
        raise ValueError("Parameters must be finite")

    if nominal_interval <= 0:
        raise ValueError("Nominal interval must be positive")

    if not 0 < jitter_tolerance_fraction < 1:
        raise ValueError("Invalid jitter tolerance")

    if gap_threshold_intervals <= 1:
        raise ValueError("Invalid gap threshold")

    if len(timestamps) < 2:
        raise ValueError("At least two timestamps required")

    if not all(math.isfinite(t) for t in timestamps):
        raise ValueError("Timestamps must be finite")

    ordered = sorted(timestamps)

    intervals = [
        current - previous
        for previous, current in zip(
            ordered, ordered[1:]
        )
    ]

    if any(interval == 0 for interval in intervals):
        raise ValueError("Duplicate timestamps")

    tolerance = (
        nominal_interval
        * jitter_tolerance_fraction
    )

    gap_threshold = (
        nominal_interval
        * gap_threshold_intervals
    )

    nominal_intervals = [
        interval
        for interval in intervals
        if abs(interval - nominal_interval)
        <= tolerance
    ]

    early_intervals = [
        interval
        for interval in intervals
        if interval < nominal_interval - tolerance
    ]

    late_intervals = [
        interval
        for interval in intervals
        if interval > nominal_interval + tolerance
    ]

    gaps = [
        interval
        for interval in intervals
        if interval > gap_threshold
    ]

    mean_interval = statistics.mean(intervals)

    median_interval = statistics.median(intervals)

    interval_stddev = statistics.pstdev(intervals)

    nominal_jitter = None
    nominal_bias = None
    nominal_rmse = None

    if nominal_intervals:

        nominal_jitter = statistics.pstdev(
            nominal_intervals
        )

        errors = [
            interval - nominal_interval
            for interval in nominal_intervals
        ]

        nominal_bias = statistics.mean(errors)

        nominal_rmse = math.sqrt(
            math.fsum(e * e for e in errors)
            / len(errors)
        )

    return {
        "sample_count": len(ordered),
        "interval_count": len(intervals),
        "duration_seconds": ordered[-1] - ordered[0],
        "nominal_interval_seconds": nominal_interval,
        "minimum_interval_seconds": min(intervals),
        "maximum_interval_seconds": max(intervals),
        "mean_interval_seconds": mean_interval,
        "median_interval_seconds": median_interval,
        "interval_stddev_seconds": interval_stddev,
        "nominal_jitter_seconds": nominal_jitter,
        "nominal_bias_seconds": nominal_bias,
        "nominal_rmse_seconds": nominal_rmse,
        "nominal_interval_count": len(nominal_intervals),
        "early_interval_count": len(early_intervals),
        "late_interval_count": len(late_intervals),
        "gap_count": len(gaps),
        "nominal_interval_fraction": (
            len(nominal_intervals) / len(intervals)
        ),
        "nominal_sampling_frequency_hz": (
            1.0 / nominal_interval
        ),
        "nominal_nyquist_frequency_hz": (
            1.0 / (2.0 * nominal_interval)
        ),
    }

def resample_time_series(
    readings: list[tuple[float, float]],
    interval_seconds: float = 300.0,
    max_bins: int = 100000,
) -> dict:
    """
    Aggregate irregular telemetry into
    uniformly spaced time bins.

    Empty bins retain None values.
    Original measurements remain unchanged.
    """

    if (
        not math.isfinite(interval_seconds)
        or interval_seconds <= 0
    ):
        raise ValueError("Invalid resampling interval")

    if not isinstance(max_bins, int) or max_bins < 1:
        raise ValueError("Invalid maximum bin count")

    if not readings:
        raise ValueError("Readings cannot be empty")

    if not all(
        math.isfinite(t) and math.isfinite(v)
        for t, v in readings
    ):
        raise ValueError("Readings must be finite")

    selected = sorted(readings)

    timestamps = [t for t, _ in selected]

    if len(set(timestamps)) != len(timestamps):
        raise ValueError("Duplicate timestamps")

    first_bin = math.floor(
        timestamps[0] / interval_seconds
    )

    last_bin = math.floor(
        timestamps[-1] / interval_seconds
    )

    bin_count = last_bin - first_bin + 1

    if bin_count > max_bins:
        raise ValueError("Resampling bin limit exceeded")

    grouped = {}

    for timestamp, value in selected:

        index = math.floor(
            timestamp / interval_seconds
        )

        grouped.setdefault(index, []).append(value)

    bins = []

    for index in range(first_bin, last_bin + 1):

        values = grouped.get(index, [])

        start = index * interval_seconds
        center = start + interval_seconds / 2.0

        mean_value = None
        minimum = None
        maximum = None

        if values:

            mean_value = (
                math.fsum(values) / len(values)
            )

            minimum = min(values)
            maximum = max(values)

        bins.append({
            "timestamp": center,
            "bin_start_timestamp": start,
            "sample_count": len(values),
            "value": mean_value,
            "minimum": minimum,
            "maximum": maximum,
        })

    occupied_bins = len(grouped)
    missing_bins = bin_count - occupied_bins

    return {
        "interval_seconds": interval_seconds,
        "input_sample_count": len(selected),
        "bin_count": bin_count,
        "occupied_bin_count": occupied_bins,
        "missing_bin_count": missing_bins,
        "coverage_fraction": (
            occupied_bins / bin_count
        ),
        "bins": bins,
    }

def analyze_data_continuity(
    resampled: dict,
) -> dict:
    """
    Identify contiguous valid signal segments
    and missing data gaps in resampled telemetry.

    Missing measurements are represented by None.
    """

    interval = resampled["interval_seconds"]
    bins = resampled["bins"]

    if not math.isfinite(interval) or interval <= 0:
        raise ValueError("Invalid sampling interval")

    if not bins:
        raise ValueError("Resampled bins cannot be empty")

    for item in bins:

        timestamp = item["timestamp"]
        value = item["value"]

        if not math.isfinite(timestamp):
            raise ValueError("Invalid timestamp")

        if value is not None and not math.isfinite(value):
            raise ValueError("Invalid measurement")

    for previous, current in zip(bins, bins[1:]):

        difference = (
            current["timestamp"]
            - previous["timestamp"]
        )

        if not math.isclose(
            difference,
            interval,
            rel_tol=1e-9,
            abs_tol=1e-6,
        ):
            raise ValueError("Nonuniform timestamp grid")

    segments = []
    gaps = []

    start_index = 0
    current_valid = bins[0]["value"] is not None

    for index in range(1, len(bins) + 1):

        at_end = index == len(bins)

        if not at_end:
            next_valid = bins[index]["value"] is not None
        else:
            next_valid = None

        if at_end or next_valid != current_valid:

            end_index = index - 1
            count = index - start_index

            block = {
                "start_index": start_index,
                "end_index": end_index,
                "start_timestamp": bins[start_index]["timestamp"],
                "end_timestamp": bins[end_index]["timestamp"],
                "bin_count": count,
                "duration_seconds": count * interval,
                "timestamp_span_seconds": (
                    (count - 1) * interval
                ),
            }

            if current_valid:
                segments.append(block)
            else:
                gaps.append(block)

            start_index = index
            current_valid = next_valid

    valid_count = sum(
        segment["bin_count"]
        for segment in segments
    )

    missing_count = sum(
        gap["bin_count"]
        for gap in gaps
    )

    longest_segment = max(
        segments,
        key=lambda segment: segment["bin_count"],
        default=None,
    )

    longest_gap = max(
        gaps,
        key=lambda gap: gap["bin_count"],
        default=None,
    )

    return {
        "interval_seconds": interval,
        "total_bin_count": len(bins),
        "valid_bin_count": valid_count,
        "missing_bin_count": missing_count,
        "coverage_fraction": valid_count / len(bins),
        "segment_count": len(segments),
        "gap_count": len(gaps),
        "longest_segment": longest_segment,
        "longest_gap": longest_gap,
        "segments": segments,
        "gaps": gaps,
    }

def extract_contiguous_signals(
    resampled: dict,
    minimum_samples: int = 2,
) -> list[list[tuple[float, float]]]:
    """
    Extract uninterrupted valid time series
    from resampled telemetry.
    """

    if (
        not isinstance(minimum_samples, int)
        or minimum_samples < 1
    ):
        raise ValueError("Invalid minimum sample count")

    continuity = analyze_data_continuity(
        resampled
    )

    bins = resampled["bins"]
    signals = []

    for segment in continuity["segments"]:

        if segment["bin_count"] < minimum_samples:
            continue

        start = segment["start_index"]
        end = segment["end_index"] + 1

        signal = [
            (item["timestamp"], item["value"])
            for item in bins[start:end]
        ]

        signals.append(signal)

    return signals

def estimate_measurement_noise(
    values: list[float],
) -> dict:
    """
    Estimate short-term measurement noise
    using first-difference statistics.

    Assumes uniformly sampled measurements
    with relatively slow underlying signal
    variation and independent measurement noise.
    """

    if len(values) < 3:
        raise ValueError(
            "At least three measurements required"
        )

    if not all(math.isfinite(v) for v in values):
        raise ValueError("Measurements must be finite")

    differences = [
        current - previous
        for previous, current in zip(
            values, values[1:]
        )
    ]

    mean_difference = statistics.mean(
        differences
    )

    median_difference = statistics.median(
        differences
    )

    difference_stddev = statistics.pstdev(
        differences
    )

    absolute_deviations = [
        abs(d - median_difference)
        for d in differences
    ]

    mad = statistics.median(
        absolute_deviations
    )

    conventional_noise = (
        difference_stddev / math.sqrt(2.0)
    )

    robust_noise = (
        1.4826 * mad / math.sqrt(2.0)
    )

    noise_ratio = None

    if robust_noise > 0.0:

        noise_ratio = (
            conventional_noise / robust_noise
        )

    return {
        "sample_count": len(values),
        "difference_count": len(differences),
        "signal_mean": statistics.mean(values),
        "signal_stddev": statistics.pstdev(values),
        "mean_difference": mean_difference,
        "median_difference": median_difference,
        "difference_stddev": difference_stddev,
        "difference_mad": mad,
        "conventional_noise_stddev": conventional_noise,
        "robust_noise_stddev": robust_noise,
        "conventional_to_robust_ratio": noise_ratio,
        "experimental": True,
    }

def moving_average(
    values: list[float],
    window_size: int,
    centered: bool = False,
) -> list[float | None]:
    """
    Apply a simple moving average filter.

    Preserve signal length and represent
    incomplete windows using None.
    """

    if (
        not isinstance(window_size, int)
        or window_size < 1
    ):
        raise ValueError("Invalid window size")

    if not values:
        raise ValueError("Signal cannot be empty")

    if window_size > len(values):
        raise ValueError("Window exceeds signal length")

    if not all(math.isfinite(v) for v in values):
        raise ValueError("Measurements must be finite")

    if centered and window_size % 2 == 0:
        raise ValueError(
            "Centered window must be odd"
        )

    result = [None] * len(values)

    for start in range(
        len(values) - window_size + 1
    ):

        end = start + window_size

        average = (
            math.fsum(values[start:end])
            / window_size
        )

        if centered:
            index = start + window_size // 2
        else:
            index = end - 1

        result[index] = average

    return result


def detrend_linear(
    readings: list[tuple[float, float]],
) -> dict:
    """
    Remove a least-squares linear trend.

    Timestamps are Unix seconds.
    Trend slope is expressed in units per hour.
    """

    if len(readings) < 2:
        raise ValueError(
            "At least two measurements required"
        )

    if not all(
        math.isfinite(t) and math.isfinite(v)
        for t, v in readings
    ):
        raise ValueError("Readings must be finite")

    selected = sorted(readings)

    timestamps = [t for t, _ in selected]
    values = [v for _, v in selected]

    if len(set(timestamps)) != len(timestamps):
        raise ValueError("Duplicate timestamps")

    reference = timestamps[0]

    hours = [
        (t - reference) / 3600.0
        for t in timestamps
    ]

    mean_time = statistics.mean(hours)
    mean_value = statistics.mean(values)

    numerator = math.fsum(
        (t - mean_time) * (v - mean_value)
        for t, v in zip(hours, values)
    )

    denominator = math.fsum(
        (t - mean_time) ** 2
        for t in hours
    )

    slope = numerator / denominator

    intercept = mean_value - slope * mean_time

    trend = [
        intercept + slope * t
        for t in hours
    ]

    residuals = [
        value - estimate
        for value, estimate in zip(values, trend)
    ]

    return {
        "sample_count": len(selected),
        "reference_timestamp": reference,
        "slope_per_hour": slope,
        "intercept": intercept,
        "original_stddev": statistics.pstdev(values),
        "residual_stddev": statistics.pstdev(residuals),
        "trend": list(zip(timestamps, trend)),
        "residuals": list(zip(timestamps, residuals)),
    }


def detrend_moving_average(
    values: list[float],
    window_size: int,
) -> dict:
    """
    Remove a centered moving average trend.

    Preserve incomplete edge windows as None.
    """

    trend = moving_average(
        values,
        window_size,
        centered=True,
    )

    residuals = [
        None if average is None
        else value - average
        for value, average in zip(values, trend)
    ]

    valid_count = sum(
        value is not None
        for value in residuals
    )

    return {
        "sample_count": len(values),
        "window_size": window_size,
        "valid_sample_count": valid_count,
        "trend": trend,
        "residuals": residuals,
    }

def autocorrelation(
    values: list[float],
    max_lag: int,
    interval_seconds: float = 300.0,
) -> dict:
    """
    Calculate normalized autocorrelation
    for a uniformly sampled contiguous signal.

    Uses fixed-energy normalization.
    """

    if len(values) < 3:
        raise ValueError(
            "At least three measurements required"
        )

    if not all(math.isfinite(v) for v in values):
        raise ValueError("Measurements must be finite")

    if (
        not isinstance(max_lag, int)
        or max_lag < 1
        or max_lag >= len(values)
    ):
        raise ValueError("Invalid maximum lag")

    if (
        not math.isfinite(interval_seconds)
        or interval_seconds <= 0
    ):
        raise ValueError("Invalid sampling interval")

    count = len(values)

    mean = statistics.mean(values)

    centered = [
        value - mean
        for value in values
    ]

    energy = math.fsum(
        value * value
        for value in centered
    )

    correlations = []

    for lag in range(max_lag + 1):

        coefficient = None

        if energy > 0.0:

            numerator = math.fsum(
                centered[i] * centered[i + lag]
                for i in range(count - lag)
            )

            coefficient = numerator / energy

        correlations.append({
            "lag_samples": lag,
            "lag_seconds": lag * interval_seconds,
            "lag_minutes": (
                lag * interval_seconds / 60.0
            ),
            "overlap_count": count - lag,
            "correlation": coefficient,
        })

    return {
        "status": (
            "ok" if energy > 0.0
            else "constant_signal"
        ),
        "sample_count": count,
        "interval_seconds": interval_seconds,
        "max_lag": max_lag,
        "signal_mean": mean,
        "signal_stddev": statistics.pstdev(values),
        "correlations": correlations,
        "experimental": True,
    }

def find_autocorrelation_peaks(
    result: dict,
    minimum_correlation: float = 0.3,
    minimum_lag: int = 2,
) -> list[dict]:
    """
    Identify positive local maxima in
    an autocorrelation function.

    Returns candidate periods ordered
    by increasing time lag.
    """

    if (
        not math.isfinite(minimum_correlation)
        or not 0 <= minimum_correlation <= 1
    ):
        raise ValueError(
            "Invalid correlation threshold"
        )

    if (
        not isinstance(minimum_lag, int)
        or minimum_lag < 1
    ):
        raise ValueError("Invalid minimum lag")

    if result["status"] != "ok":
        return []

    correlations = result["correlations"]

    peaks = []

    for i in range(1, len(correlations) - 1):

        previous = correlations[i - 1]
        current = correlations[i]
        following = correlations[i + 1]

        coefficient = current["correlation"]

        if current["lag_samples"] < minimum_lag:
            continue

        if coefficient < minimum_correlation:
            continue

        if (
            coefficient > previous["correlation"]
            and coefficient > following["correlation"]
        ):

            peaks.append({
                "lag_samples": current["lag_samples"],
                "period_seconds": current["lag_seconds"],
                "period_minutes": current["lag_minutes"],
                "correlation": coefficient,
                "overlap_count": current["overlap_count"],
                "experimental": True,
            })

    return peaks

def discrete_fourier_spectrum(
    values: list[float],
    interval_seconds: float = 300.0,
    remove_mean: bool = True,
    max_samples: int = 4096,
) -> dict:
    """
    Calculate a one-sided discrete Fourier spectrum.

    Assumes uniformly sampled contiguous measurements.
    Uses rectangular windowing and direct DFT evaluation.

    Amplitude is expressed in original signal units.
    Power is expressed in squared signal units.
    """

    if len(values) < 3:
        raise ValueError(
            "At least three measurements required"
        )

    if (
        not isinstance(max_samples, int)
        or max_samples < 3
    ):
        raise ValueError("Invalid sample limit")

    if len(values) > max_samples:
        raise ValueError("DFT sample limit exceeded")

    if not all(math.isfinite(v) for v in values):
        raise ValueError("Measurements must be finite")

    if (
        not math.isfinite(interval_seconds)
        or interval_seconds <= 0
    ):
        raise ValueError("Invalid sampling interval")

    count = len(values)
    mean = statistics.mean(values)

    signal = [
        value - mean if remove_mean else value
        for value in values
    ]

    sampling_frequency = 1.0 / interval_seconds

    frequency_resolution = (
        sampling_frequency / count
    )

    spectrum = []

    for k in range(count // 2 + 1):

        angle = 2.0 * math.pi * k / count

        real = math.fsum(
            value * math.cos(angle * n)
            for n, value in enumerate(signal)
        )

        imaginary = -math.fsum(
            value * math.sin(angle * n)
            for n, value in enumerate(signal)
        )

        magnitude = math.hypot(real, imaginary)

        is_dc = k == 0

        is_nyquist = (
            count % 2 == 0
            and k == count // 2
        )

        scale = (
            1.0 if is_dc or is_nyquist
            else 2.0
        )

        amplitude = (
            scale * magnitude / count
        )

        power = (
            scale * (magnitude / count) ** 2
        )

        frequency = k * frequency_resolution

        period_seconds = (
            1.0 / frequency
            if frequency > 0
            else None
        )

        spectrum.append({
            "frequency_bin": k,
            "frequency_hz": frequency,
            "frequency_mhz": frequency * 1000.0,
            "period_seconds": period_seconds,
            "period_minutes": (
                period_seconds / 60.0
                if period_seconds is not None
                else None
            ),
            "real": real,
            "imaginary": imaginary,
            "magnitude": magnitude,
            "amplitude": amplitude,
            "power": power,
        })

    total_power = math.fsum(
        item["power"]
        for item in spectrum
    )

    signal_mean_square = (
        math.fsum(v * v for v in signal)
        / count
    )

    return {
        "sample_count": count,
        "interval_seconds": interval_seconds,
        "sampling_frequency_hz": sampling_frequency,
        "nyquist_frequency_hz": (
            sampling_frequency / 2.0
        ),
        "frequency_resolution_hz": frequency_resolution,
        "observation_duration_seconds": (
            count * interval_seconds
        ),
        "signal_mean": mean,
        "mean_removed": remove_mean,
        "signal_mean_square": signal_mean_square,
        "total_spectral_power": total_power,
        "spectrum": spectrum,
        "experimental": True,
    }

def find_spectral_peaks(
    result: dict,
    minimum_period_minutes: float = 15.0,
    maximum_period_minutes: float = 120.0,
    minimum_power_fraction: float = 0.10,
    max_peaks: int = 5,
) -> list[dict]:
    """
    Identify dominant local maxima in a
    one-sided Fourier power spectrum.
    """

    parameters = (
        minimum_period_minutes,
        maximum_period_minutes,
        minimum_power_fraction,
    )

    if not all(math.isfinite(v) for v in parameters):
        raise ValueError("Parameters must be finite")

    if not (
        0 < minimum_period_minutes
        < maximum_period_minutes
    ):
        raise ValueError("Invalid period range")

    if not 0 < minimum_power_fraction <= 1:
        raise ValueError("Invalid power threshold")

    if not isinstance(max_peaks, int) or max_peaks < 1:
        raise ValueError("Invalid peak count")

    spectrum = result["spectrum"]

    total_power = math.fsum(
        item["power"]
        for item in spectrum[1:]
    )

    if total_power <= 0:
        return []

    peaks = []

    for i in range(1, len(spectrum) - 1):

        previous = spectrum[i - 1]
        current = spectrum[i]
        following = spectrum[i + 1]

        period = current["period_minutes"]

        if not (
            minimum_period_minutes
            <= period
            <= maximum_period_minutes
        ):
            continue

        power = current["power"]

        if not (
            power > previous["power"]
            and power > following["power"]
        ):
            continue

        power_fraction = power / total_power

        if power_fraction < minimum_power_fraction:
            continue

        peaks.append({
            "frequency_bin": current["frequency_bin"],
            "frequency_hz": current["frequency_hz"],
            "frequency_mhz": current["frequency_mhz"],
            "period_minutes": period,
            "period_seconds": current["period_seconds"],
            "amplitude": current["amplitude"],
            "power": power,
            "power_fraction": power_fraction,
            "experimental": True,
        })

    peaks.sort(
        key=lambda peak: peak["power"],
        reverse=True,
    )

    return peaks[:max_peaks]

def detect_dominant_oscillations(
    readings: list[tuple[float, float]],
    interval_seconds: float = 300.0,
    minimum_period_minutes: float = 15.0,
    maximum_period_minutes: float = 120.0,
    minimum_power_fraction: float = 0.10,
    minimum_correlation: float = 0.3,
    minimum_cycles: float = 3.0,
) -> dict:
    """
    Detect candidate periodic oscillations using
    linear detrending, Fourier analysis and
    autocorrelation corroboration.
    """

    parameters = (
        interval_seconds,
        minimum_period_minutes,
        maximum_period_minutes,
        minimum_power_fraction,
        minimum_correlation,
        minimum_cycles,
    )

    if not all(math.isfinite(v) for v in parameters):
        raise ValueError("Parameters must be finite")

    if interval_seconds <= 0:
        raise ValueError("Invalid sampling interval")

    if not (
        0 < minimum_period_minutes
        < maximum_period_minutes
    ):
        raise ValueError("Invalid period range")

    if not 0 < minimum_power_fraction <= 1:
        raise ValueError("Invalid power threshold")

    if not 0 <= minimum_correlation <= 1:
        raise ValueError("Invalid correlation threshold")

    if minimum_cycles < 2:
        raise ValueError("Insufficient minimum cycles")

    if minimum_period_minutes * 60 <= 2 * interval_seconds:
        raise ValueError("Minimum period must exceed Nyquist period")

    if not all(
        math.isfinite(t) and math.isfinite(v)
        for t, v in readings
    ):
        raise ValueError("Readings must be finite")

    selected = sorted(readings)

    count = len(selected)

    duration = count * interval_seconds

    result = {
        "status": "insufficient_data",
        "sample_count": count,
        "interval_seconds": interval_seconds,
        "observation_duration_seconds": duration,
        "trend_slope_per_hour": None,
        "residual_stddev": None,
        "candidate_count": 0,
        "corroborated_count": 0,
        "dominant_oscillation": None,
        "candidates": [],
        "experimental": True,
    }

    if count < 48:
        return result

    for previous, current in zip(
        selected, selected[1:]
    ):

        difference = current[0] - previous[0]

        if not math.isclose(
            difference,
            interval_seconds,
            rel_tol=1e-9,
            abs_tol=1e-6,
        ):
            raise ValueError("Nonuniform timestamp grid")

    detrended = detrend_linear(selected)

    values = [
        value
        for _, value in detrended["residuals"]
    ]

    result["trend_slope_per_hour"] = (
        detrended["slope_per_hour"]
    )

    result["residual_stddev"] = (
        detrended["residual_stddev"]
    )

    if result["residual_stddev"] <= 1e-9:
        result["status"] = "constant_or_linear_signal"
        return result

    spectrum = discrete_fourier_spectrum(
        values,
        interval_seconds=interval_seconds,
    )

    peaks = find_spectral_peaks(
        spectrum,
        minimum_period_minutes=minimum_period_minutes,
        maximum_period_minutes=maximum_period_minutes,
        minimum_power_fraction=minimum_power_fraction,
    )

    max_lag = min(
        count - 1,
        math.ceil(
            maximum_period_minutes
            * 60 / interval_seconds
        ) + 1,
    )

    acf = autocorrelation(
        values,
        max_lag=max_lag,
        interval_seconds=interval_seconds,
    )

    acf_peaks = find_autocorrelation_peaks(
        acf,
        minimum_correlation=minimum_correlation,
    )

    candidates = []

    for peak in peaks:

        period = peak["period_seconds"]

        observed_cycles = duration / period

        if observed_cycles < minimum_cycles:
            continue

        matching_peaks = [
            item
            for item in acf_peaks
            if abs(
                item["period_seconds"] - period
            ) <= interval_seconds
        ]

        match = max(
            matching_peaks,
            key=lambda item: item["correlation"],
            default=None,
        )

        candidate = dict(peak)

        candidate["observed_cycles"] = observed_cycles

        candidate["peak_to_peak_amplitude"] = (
            2 * peak["amplitude"]
        )

        candidate["autocorrelation_corroborated"] = (
            match is not None
        )

        candidate["autocorrelation_coefficient"] = (
            match["correlation"]
            if match is not None
            else None
        )

        candidate["autocorrelation_period_minutes"] = (
            match["period_minutes"]
            if match is not None
            else None
        )

        candidates.append(candidate)

    corroborated = [
        item
        for item in candidates
        if item["autocorrelation_corroborated"]
    ]

    result["candidates"] = candidates
    result["candidate_count"] = len(candidates)
    result["corroborated_count"] = len(corroborated)

    if corroborated:

        result["status"] = "oscillation_detected"

        result["dominant_oscillation"] = max(
            corroborated,
            key=lambda item: item["power"],
        )

    elif candidates:

        result["status"] = "uncorroborated_candidates"

    else:

        result["status"] = "no_dominant_oscillation"

    return result

def pearson_correlation(
    x: list[float],
    y: list[float],
) -> float | None:
    """
    Calculate the Pearson correlation coefficient.

    Returns None when either signal has
    zero variance.
    """

    if len(x) != len(y):
        raise ValueError("Signal length mismatch")

    if len(x) < 3:
        raise ValueError(
            "At least three paired measurements required"
        )

    if not all(
        math.isfinite(v)
        for v in x + y
    ):
        raise ValueError("Measurements must be finite")

    mean_x = statistics.mean(x)
    mean_y = statistics.mean(y)

    centered_x = [
        value - mean_x
        for value in x
    ]

    centered_y = [
        value - mean_y
        for value in y
    ]

    covariance = math.fsum(
        a * b
        for a, b in zip(
            centered_x, centered_y
        )
    )

    energy_x = math.fsum(
        value * value
        for value in centered_x
    )

    energy_y = math.fsum(
        value * value
        for value in centered_y
    )

    if energy_x == 0 or energy_y == 0:
        return None

    coefficient = covariance / (
        math.sqrt(energy_x)
        * math.sqrt(energy_y)
    )

    return max(
        -1.0,
        min(1.0, coefficient),
    )

def cross_correlation(
    x: list[float],
    y: list[float],
    max_lag: int,
    interval_seconds: float = 300.0,
) -> dict:
    """
    Calculate lagged Pearson cross-correlation.

    Positive lag indicates that signal y
    follows signal x.

    Signals must be uniformly sampled,
    synchronized and contiguous.
    """

    if len(x) != len(y):
        raise ValueError("Signal length mismatch")

    if len(x) < 3:
        raise ValueError("Insufficient measurements")

    if not all(
        math.isfinite(v)
        for v in x + y
    ):
        raise ValueError("Measurements must be finite")

    if (
        not isinstance(max_lag, int)
        or max_lag < 0
        or max_lag > len(x) - 3
    ):
        raise ValueError("Invalid maximum lag")

    if (
        not math.isfinite(interval_seconds)
        or interval_seconds <= 0
    ):
        raise ValueError("Invalid sampling interval")

    count = len(x)

    correlations = []

    for lag in range(-max_lag, max_lag + 1):

        if lag > 0:

            paired_x = x[:-lag]
            paired_y = y[lag:]

        elif lag < 0:

            paired_x = x[-lag:]
            paired_y = y[:lag]

        else:

            paired_x = x
            paired_y = y

        coefficient = pearson_correlation(
            paired_x,
            paired_y,
        )

        correlations.append({
            "lag_samples": lag,
            "lag_seconds": lag * interval_seconds,
            "lag_minutes": (
                lag * interval_seconds / 60.0
            ),
            "overlap_count": len(paired_x),
            "correlation": coefficient,
        })

    valid = [
        item
        for item in correlations
        if item["correlation"] is not None
    ]

    strongest = max(
        valid,
        key=lambda item: (
            abs(item["correlation"]),
            -abs(item["lag_samples"]),
        ),
        default=None,
    )

    return {
        "status": (
            "ok" if valid
            else "undefined_correlation"
        ),
        "sample_count": count,
        "interval_seconds": interval_seconds,
        "max_lag": max_lag,
        "zero_lag_correlation": (
            correlations[max_lag]["correlation"]
        ),
        "strongest_correlation": strongest,
        "correlations": correlations,
        "experimental": True,
    }

def correlation_matrix(
    signals: dict[str, list[float]],
) -> dict:
    """
    Calculate pairwise Pearson correlations
    between synchronized signals.
    """

    if not signals:
        raise ValueError("Signals cannot be empty")

    names = list(signals)

    lengths = {
        len(values)
        for values in signals.values()
    }

    if len(lengths) != 1:
        raise ValueError("Signal length mismatch")

    count = next(iter(lengths))

    if count < 3:
        raise ValueError("Insufficient measurements")

    matrix = {}

    for name_x in names:

        matrix[name_x] = {}

        for name_y in names:

            matrix[name_x][name_y] = (
                pearson_correlation(
                    signals[name_x],
                    signals[name_y],
                )
            )

    return {
        "sample_count": count,
        "variable_count": len(names),
        "variables": names,
        "matrix": matrix,
        "experimental": True,
    }

def assess_signal_quality(
    readings: list[tuple[float, float]],
    interval_seconds: float = 300.0,
    minimum_analysis_samples: int = 48,
    maximum_analysis_samples: int = 4096,
) -> dict:
    """
    Perform integrated signal quality assessment.

    Preserve missing data and analyze only the
    longest contiguous signal segment.
    """

    if (
        not math.isfinite(interval_seconds)
        or interval_seconds <= 0
    ):
        raise ValueError("Invalid sampling interval")

    if (
        not isinstance(minimum_analysis_samples, int)
        or minimum_analysis_samples < 48
    ):
        raise ValueError("Invalid minimum sample count")

    if (
        not isinstance(maximum_analysis_samples, int)
        or maximum_analysis_samples
        < minimum_analysis_samples
        or maximum_analysis_samples > 4096
    ):
        raise ValueError("Invalid maximum sample count")

    result = {
        "status": "insufficient_data",
        "quality": "unavailable",
        "input_sample_count": len(readings),
        "interval_seconds": interval_seconds,
        "sampling": None,
        "continuity": None,
        "analysis_sample_count": 0,
        "analysis_start_timestamp": None,
        "analysis_end_timestamp": None,
        "analysis_truncated": False,
        "noise": None,
        "trend": None,
        "oscillations": None,
        "experimental": True,
    }

    if not readings:
        return result

    if not all(
        math.isfinite(t) and math.isfinite(v)
        for t, v in readings
    ):
        raise ValueError("Readings must be finite")

    timestamps = [
        timestamp
        for timestamp, _ in readings
    ]

    if len(timestamps) >= 2:

        result["sampling"] = (
            analyze_sampling_intervals(
                timestamps,
                nominal_interval=interval_seconds,
            )
        )

    resampled = resample_time_series(
        readings,
        interval_seconds=interval_seconds,
    )

    continuity = analyze_data_continuity(
        resampled
    )

    result["continuity"] = continuity

    coverage = continuity["coverage_fraction"]

    longest = continuity["longest_segment"]

    contiguous_fraction = (
        longest["bin_count"]
        / continuity["total_bin_count"]
        if longest is not None
        else 0.0
    )

    result["coverage_fraction"] = coverage

    result["contiguous_fraction"] = (
        contiguous_fraction
    )

    if (
        coverage >= 0.95
        and contiguous_fraction >= 0.90
    ):
        result["quality"] = "excellent"

    elif (
        coverage >= 0.85
        and contiguous_fraction >= 0.75
    ):
        result["quality"] = "good"

    elif (
        coverage >= 0.70
        and contiguous_fraction >= 0.50
    ):
        result["quality"] = "fair"

    else:
        result["quality"] = "poor"

    signals = extract_contiguous_signals(
        resampled,
        minimum_samples=minimum_analysis_samples,
    )

    if not signals:
        return result

    signal = max(
        signals,
        key=lambda item: (
            len(item),
            item[-1][0],
        ),
    )

    if len(signal) > maximum_analysis_samples:

        signal = signal[-maximum_analysis_samples:]

        result["analysis_truncated"] = True

    values = [
        value
        for _, value in signal
    ]

    result["analysis_sample_count"] = len(signal)

    result["analysis_start_timestamp"] = (
        signal[0][0]
    )

    result["analysis_end_timestamp"] = (
        signal[-1][0]
    )

    result["noise"] = estimate_measurement_noise(
        values
    )

    detrended = detrend_linear(signal)

    result["trend"] = {
        "slope_per_hour": (
            detrended["slope_per_hour"]
        ),
        "original_stddev": (
            detrended["original_stddev"]
        ),
        "residual_stddev": (
            detrended["residual_stddev"]
        ),
    }

    minimum_period = max(
        15.0,
        3.0 * interval_seconds / 60.0,
    )

    maximum_period = max(
        120.0,
        2.0 * minimum_period,
    )

    result["oscillations"] = (
        detect_dominant_oscillations(
            signal,
            interval_seconds=interval_seconds,
            minimum_period_minutes=minimum_period,
            maximum_period_minutes=maximum_period,
        )
    )

    result["status"] = "ok"

    return result

def assess_environmental_telemetry(
    readings: list[
        tuple[float, float, float, float]
    ],
    interval_seconds: float = 300.0,
    minimum_analysis_samples: int = 48,
    maximum_analysis_samples: int = 4096,
) -> dict:
    """
    Perform integrated environmental signal analysis.

    Input readings contain timestamp, temperature F,
    relative humidity percent and station pressure hPa.
    """

    from vaporgrow.weather_intelligence import dew_point

    result = {
        "status": "insufficient_data",
        "input_sample_count": len(readings),
        "interval_seconds": interval_seconds,
        "signals": {},
        "correlation_sample_count": 0,
        "correlation_start_timestamp": None,
        "correlation_end_timestamp": None,
        "raw_correlation": None,
        "detrended_correlation": None,
        "temperature_humidity_cross_correlation": None,
        "experimental": True,
    }

    if (
        not math.isfinite(interval_seconds)
        or interval_seconds <= 0
    ):
        raise ValueError("Invalid sampling interval")

    if (
        not isinstance(minimum_analysis_samples, int)
        or minimum_analysis_samples < 48
    ):
        raise ValueError("Invalid minimum sample count")

    if (
        not isinstance(maximum_analysis_samples, int)
        or maximum_analysis_samples
        < minimum_analysis_samples
        or maximum_analysis_samples > 4096
    ):
        raise ValueError("Invalid maximum sample count")

    if not readings:
        return result

    signals = {
        "temperature_f": [],
        "humidity_pct": [],
        "pressure_hpa": [],
        "dew_point_f": [],
    }

    for timestamp, temperature, humidity, pressure in readings:

        if not all(
            math.isfinite(v)
            for v in (
                timestamp,
                temperature,
                humidity,
                pressure,
            )
        ):
            raise ValueError("Readings must be finite")

        if not -40 <= temperature <= 185:
            raise ValueError("Invalid temperature")

        if not 0 < humidity <= 100:
            raise ValueError("Invalid relative humidity")

        if not 300 <= pressure <= 1100:
            raise ValueError("Invalid atmospheric pressure")

        temperature_c = (
            (temperature - 32.0) * 5.0 / 9.0
        )

        dew_point_c = dew_point(
            temperature_c,
            humidity,
        )

        dew_point_f = (
            dew_point_c * 9.0 / 5.0 + 32.0
        )

        signals["temperature_f"].append(
            (timestamp, temperature)
        )

        signals["humidity_pct"].append(
            (timestamp, humidity)
        )

        signals["pressure_hpa"].append(
            (timestamp, pressure)
        )

        signals["dew_point_f"].append(
            (timestamp, dew_point_f)
        )

    for name, signal in signals.items():

        result["signals"][name] = (
            assess_signal_quality(
                signal,
                interval_seconds=interval_seconds,
                minimum_analysis_samples=(
                    minimum_analysis_samples
                ),
                maximum_analysis_samples=(
                    maximum_analysis_samples
                ),
            )
        )

    synchronized = {}

    reference_timestamps = None

    for name, signal in signals.items():

        resampled = resample_time_series(
            signal,
            interval_seconds=interval_seconds,
        )

        segments = extract_contiguous_signals(
            resampled,
            minimum_samples=minimum_analysis_samples,
        )

        if not segments:
            return result

        selected = max(
            segments,
            key=lambda item: (
                len(item),
                item[-1][0],
            ),
        )

        selected = selected[-maximum_analysis_samples:]

        timestamps = [
            timestamp
            for timestamp, _ in selected
        ]

        if reference_timestamps is None:

            reference_timestamps = timestamps

        elif timestamps != reference_timestamps:

            result["status"] = "unsynchronized_signals"

            return result

        synchronized[name] = selected

    raw_values = {
        name: [
            value
            for _, value in signal
        ]
        for name, signal in synchronized.items()
    }

    detrended_values = {}

    for name, signal in synchronized.items():

        detrended = detrend_linear(signal)

        detrended_values[name] = [
            value
            for _, value in detrended["residuals"]
        ]

    result["correlation_sample_count"] = (
        len(reference_timestamps)
    )

    result["correlation_start_timestamp"] = (
        reference_timestamps[0]
    )

    result["correlation_end_timestamp"] = (
        reference_timestamps[-1]
    )

    result["raw_correlation"] = correlation_matrix(
        raw_values
    )

    result["detrended_correlation"] = (
        correlation_matrix(
            detrended_values
        )
    )

    max_lag = min(
        math.ceil(3600 / interval_seconds),
        len(reference_timestamps) // 4,
        len(reference_timestamps) - 3,
    )

    result["temperature_humidity_cross_correlation"] = (
        cross_correlation(
            detrended_values["temperature_f"],
            detrended_values["humidity_pct"],
            max_lag=max_lag,
            interval_seconds=interval_seconds,
        )
    )

    result["status"] = "ok"

    return result
