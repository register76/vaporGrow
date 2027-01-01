const DISCOVERY_TIMEOUT = 10000;
const HISTORY_TIMEOUT = 15000;
const WEATHER_TIMEOUT = 20000;

function requestJson(url, timeout, validate) {
    const controller = new AbortController();
    let stop;
    const interrupted = new Promise(resolve => {
        stop = outcome => {
            resolve({ outcome });
            controller.abort();
        };
    });
    const timer = setTimeout(() => stop("timeout"), timeout);
    const retrieval = (async () => {
        let response;
        try {
            response = await fetch(url, { signal: controller.signal });
        } catch {
            return { outcome: "network" };
        }
        if (!response.ok) return { outcome: "http" };
        try {
            return { outcome: "success", data: validate(await response.json()) };
        } catch {
            return { outcome: "invalid" };
        }
    })();

    return {
        result: Promise.race([interrupted, retrieval]).finally(() => clearTimeout(timer)),
        cancel() { stop("canceled"); }
    };
}

function validateArray(value, validateItem) {
    if (!Array.isArray(value) || !value.every(validateItem)) {
        throw new Error("Invalid response");
    }
    return value;
}

const weatherSections = [
    "current_conditions", "thermodynamics", "pressure_intelligence",
    "forecast", "environmental_risks", "atmospheric_dynamics",
    "saturation_prediction", "atmospheric_tides", "signal_intelligence",
    "data_quality"
];

const weatherStatuses = new Set([
    "not_evaluated", "ok", "partial", "insufficient_data",
    "invalid_data", "stale_data", "unavailable", "disabled", "error"
]);

function createWeatherState(sensorId) {
    return {
        sensorId,
        requestStatus: "idle",
        report: null,
        retrievedAt: null,
        error: null,
        request: null
    };
}

// A new object identifies each selection, including a return to the same sensor.
// A report held during loading or error is the last successful retrieval.
let weatherState = createWeatherState("");

function isWeatherObject(value) {
    return value !== null && typeof value === "object" &&
        !Array.isArray(value);
}

function validateWeatherReport(report, sensorId) {
    const metadata = report?.metadata;
    if (metadata?.schema_version !== "1.0.0") {
        throw new Error("Unsupported weather report schema");
    }

    if (metadata.sensor_id !== sensorId ||
        !Number.isFinite(metadata.analysis_timestamp) ||
        !weatherStatuses.has(metadata.status)) {
        throw new Error("Invalid weather report");
    }

    for (const name of weatherSections) {
        const section = report[name];
        if (!isWeatherObject(section) ||
            !weatherStatuses.has(section.status) ||
            (section.data !== null && !isWeatherObject(section.data)) ||
            !Array.isArray(section.warnings) ||
            !section.warnings.every(warning => typeof warning === "string") ||
            typeof section.experimental !== "boolean") {
            throw new Error("Invalid weather report section: " + name);
        }
    }

    return report;
}

async function refreshWeather() {
    const state = weatherState;
    const { sensorId } = state;
    if (!sensorId || state.request || state.paused) return;

    state.requestStatus = "loading";
    const request = requestJson(
        `/api/weather?sensor_id=${encodeURIComponent(sensorId)}`,
        WEATHER_TIMEOUT, report => validateWeatherReport(report, sensorId)
    );
    state.request = request;
    renderWeather();

    const result = await request.result;
    if (state !== weatherState || state.request !== request) return;
    state.request = null;

    if (result.outcome === "success") {
        state.report = result.data;
        state.retrievedAt = new Date().toISOString();
        state.requestStatus = "success";
        state.error = null;
    } else {
        state.requestStatus = "error";
        state.error = result.outcome;
    }
    renderWeather();
}

function selectWeatherSensor(sensorId) {
    const lifecycle = discoveredSensor?.lifecycle || "operational";
    const paused = lifecycle === "operational" ? "" : lifecycle;
    if (weatherState.sensorId !== sensorId || weatherState.paused !== paused) {
        weatherState.request?.cancel();
        weatherState = {...createWeatherState(sensorId), paused};
        renderWeatherPanel(() => {
            document.getElementById("health-warning-details").open = false;
        });
        refreshWeather();
    }
    if (!sensorId || paused) {
        renderWeather();
    }
}

function setStatus(id, label, tone = "neutral") {
    const element = document.getElementById(id);
    if (element.textContent !== label) {
        element.textContent = label;
    }
    element.dataset.tone = tone;
}

function setAvailableText(id, text) {
    const element = document.getElementById(id);
    element.textContent = text ?? "Unavailable";
    element.toggleAttribute("data-unavailable", text == null);
}

const overviewTimeFormat = new Intl.DateTimeFormat(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
    second: "2-digit",
    timeZoneName: "shortOffset"
});

function formatOverviewTime(milliseconds) {
    const date = new Date(milliseconds);
    return Number.isFinite(date.getTime()) ? overviewTimeFormat.format(date) : null;
}

const weatherPresentation = {
    ok: ["Available", "good"],
    partial: ["Partial", "warning"],
    stale_data: ["Stale data", "warning"],
    insufficient_data: ["Insufficient data", "warning"],
    invalid_data: ["Invalid data", "error"],
    unavailable: ["Unavailable"],
    disabled: ["Disabled"],
    not_evaluated: ["Not evaluated"],
    error: ["Analysis failed", "error"]
};

function renderWeatherOverview() {
    const { report, requestStatus, error } = weatherState;
    const metadata = report?.metadata;
    setAvailableText("analysis-time", formatOverviewTime(
        metadata?.analysis_timestamp * 1000
    ));

    if (weatherState.paused) {
        setStatus("weather-status", "Analysis paused · " + weatherState.paused);
    } else if (metadata) {
        const [label, tone] = weatherPresentation[metadata.status];
        const detail = error ? " · retained after failed refresh"
            : requestStatus === "loading" ? " · refreshing" : "";
        setStatus("weather-status", label + detail, error ? "warning" : tone);
    } else if (requestStatus === "error") {
        setStatus("weather-status", "Retrieval failed", "error");
    } else {
        setStatus("weather-status", requestStatus === "loading" ? "Loading…" : "Unavailable");
    }
}

const thermodynamicMeasurements = [
    ["dew-point", "dew_point_f", 1],
    ["dew-point-spread", "dew_point_spread_f", 1],
    ["vapor-pressure-deficit", "vapor_pressure_deficit_kpa", 2],
    ["actual-vapor-pressure", "actual_vapor_pressure_hpa", 1],
    ["saturation-vapor-pressure", "saturation_vapor_pressure_hpa", 1]
];

function renderWeather() {
    for (const render of [
        renderWeatherOverview, renderThermodynamics, renderPressureIntelligence, renderForecast,
        renderRiskStatus, renderFogRisk, renderCondensationRisk, renderNearSaturation,
        renderAtmosphericDisturbances, renderSaturationPrediction, renderAtmosphericTides,
        renderSignalOverview, renderEnvironmentalSignals, renderEnvironmentalCorrelation,
        renderHealthOverview, renderTelemetryHealth, renderCapabilityHealth,
        renderHealthDiagnostics, renderHealthSoftware
    ]) {
        renderWeatherPanel(render);
    }
}

function renderWeatherPanel(render) {
    try {
        render();
    } catch (error) {
        console.error(error);
    }
}

function usableWeatherData(section) {
    return ["ok", "partial", "stale_data"].includes(section?.status)
        ? section.data : null;
}

function renderAnalysisStatus(id, section, detail = "") {
    const { requestStatus, error } = weatherState;
    const [label, tone] = section ? weatherPresentation[section.status]
        : requestStatus === "loading" ? ["Loading…"]
        : requestStatus === "error" ? ["Unavailable · retrieval failed", "error"]
        : ["Unavailable"];
    const retrieval = section && error ? " · retained report after failed refresh"
        : section && requestStatus === "loading" ? " · refreshing" : "";
    setStatus(id, label + detail + retrieval, section && error ? "warning" : tone);
}

function formatObservationTime(timestamp) {
    return Number.isFinite(timestamp) ? formatOverviewTime(timestamp * 1000) : null;
}

function renderThermodynamics() {
    const section = weatherState.report?.thermodynamics;
    const data = usableWeatherData(section);
    let hasMeasurements = false;

    for (const [id, field, precision] of thermodynamicMeasurements) {
        const value = data?.[field];
        const text = formatNumber(value, precision);
        hasMeasurements ||= text !== null;
        setAvailableText(id, text);
    }

    setAvailableText("thermodynamics-observation",
        formatObservationTime(section?.data?.observation_timestamp));

    const usable = ["ok", "partial", "stale_data"].includes(section?.status);
    const detail = usable && !hasMeasurements ? " · no measurements available" : "";
    renderAnalysisStatus("thermodynamics-status", section, detail);
}

const pressureWindows = ["1h", "3h", "6h", "12h", "24h"];

const pressureTendencies = new Map([
    ["rapidly_rising", ["Rapidly rising", "↑↑", true]],
    ["rising", ["Rising", "↑"]],
    ["steady", ["Steady", "→"]],
    ["falling", ["Falling", "↓"]],
    ["rapidly_falling", ["Rapidly falling", "↓↓", true]]
]);

function renderPressureTendency(id, tendency, showArrow = false) {
    const presentation = pressureTendencies.get(tendency);
    const [label, arrow, rapid] = presentation ?? [];
    setAvailableText(id, showArrow && arrow ? `${arrow} ${label}` : label);
    document.getElementById(id).toggleAttribute("data-rapid", rapid === true);
}

function formatPressureBasis(basis) {
    return basis === "station_pressure" ? "Station pressure" : null;
}

function formatNumber(value, precision, suffix = "") {
    if (!Number.isFinite(value)) return null;
    const rounded = value.toFixed(precision);
    return (Number(rounded) === 0 ? (0).toFixed(precision) : rounded) + suffix;
}

function formatPressureRate(value, suffix = "") {
    return formatSignedRate(value, 2, suffix);
}

function formatSignedRate(value, precision, suffix = "") {
    const rate = formatNumber(value, precision);
    if (rate === null) return null;
    return (Number(rate) > 0 ? "+" : "") + rate + suffix;
}

const pressureWindowStatuses = new Map([
    ["insufficient_data", "Insufficient history"],
    ["insufficient_coverage", "Insufficient coverage"],
    ["stale_data", "Stale data"],
    ["invalid_data", "Invalid data"],
    ["future_timestamp", "Future timestamp"],
    ["duplicate_timestamp", "Duplicate timestamp"],
    ["data_gap", "Data gap"]
]);

function renderPressureIntelligence() {
    const section = weatherState.report?.pressure_intelligence;
    const data = usableWeatherData(section);

    setAvailableText("sea-level-pressure", formatNumber(data?.sea_level_pressure_hpa, 1));
    setAvailableText("pressure-elevation", Number.isFinite(data?.elevation_m)
        ? `${data.elevation_m} m` : null);
    setAvailableText("pressure-trend-basis", formatPressureBasis(data?.trend_pressure_basis));
    setAvailableText("pressure-observation", formatObservationTime(data?.observation_timestamp));

    for (const key of pressureWindows) {
        const window = data?.windows?.[key];
        const trend = window?.status === "ok" && window.data_valid === true ? window : null;
        const status = trend ? "" : pressureWindowStatuses.get(window?.status) ?? "";
        setAvailableText(`pressure-${key}-rate`, formatPressureRate(trend?.slope_hpa_hr));
        renderPressureTendency(`pressure-${key}-tendency`, trend?.tendency, true);
        document.getElementById(`pressure-${key}-status`).textContent = status;
        if (key === "3h") {
            setAvailableText("pressure-rate", formatPressureRate(trend?.slope_hpa_hr, " hPa/hr"));
            renderPressureTendency("pressure-tendency", trend?.tendency, true);
            document.getElementById("pressure-3h-summary-status").textContent = trend ? "" : status;
        }
    }

    renderAnalysisStatus("pressure-analysis-status", section);
}

function reportText(value) {
    return typeof value === "string" && value.trim() ? value : null;
}

function renderForecast() {
    const section = weatherState.report?.forecast;
    const data = usableWeatherData(section);
    setAvailableText("forecast-description", reportText(data?.forecast));
    setAvailableText("forecast-model", reportText(data?.model));
    setAvailableText("forecast-code", reportText(data?.forecast_code));
    setAvailableText("forecast-pressure", formatNumber(data?.sea_level_pressure_hpa, 1, " hPa"));
    setAvailableText("forecast-slope", formatPressureRate(data?.pressure_slope_hpa_hr, " hPa/hr"));
    renderPressureTendency("forecast-tendency", data?.forecast_tendency);
    renderPressureTendency("forecast-pressure-tendency", data?.pressure_tendency);
    const hours = data?.pressure_window_hours;
    setAvailableText("forecast-window", Number.isFinite(hours)
        ? `${hours} ${hours === 1 ? "hour" : "hours"}` : null);
    setAvailableText("forecast-sample-count", formatCount(data?.pressure_sample_count));
    setAvailableText("forecast-trend-basis", formatPressureBasis(data?.trend_pressure_basis));
    setAvailableText("forecast-observation", formatObservationTime(data?.observation_timestamp));
    setAvailableText("forecast-generated", formatObservationTime(data?.forecast_timestamp));
    const tide = data?.tide_compensation_applied;
    setAvailableText("forecast-tide", typeof tide === "boolean"
        ? (tide ? "Applied" : "Not applied") : null);

    renderAnalysisStatus("forecast-status", section);
}

const riskPresentation = new Map([
    ["low", ["Low", "good"]],
    ["moderate", ["Moderate", "warning"]],
    ["elevated", ["Elevated", "elevated"]],
    ["high", ["High", "error"]],
    ["near_saturation", ["Near saturation", "error"]]
]);

const fogClassifications = new Set(["low", "elevated", "high", "near_saturation"]);
const condensationClassifications = new Set(["low", "moderate", "elevated", "high"]);

function renderRiskClassification(id, risk, classifications) {
    const [label, tone] = classifications.has(risk)
        ? riskPresentation.get(risk) : ["Unavailable"];
    setStatus(id, label, tone);
}

function renderFogRisk() {
    const fog = usableWeatherData(weatherState.report?.environmental_risks)?.fog;
    renderRiskClassification("fog-risk", fog?.risk, fogClassifications);
    setAvailableText("fog-dew-point", formatNumber(fog?.dew_point_f, 1, " °F"));
    setAvailableText("fog-spread", formatNumber(fog?.spread_f, 1, " °F"));
}

function renderCondensationRisk() {
    const condensation = usableWeatherData(weatherState.report?.environmental_risks)?.condensation;
    renderRiskClassification("condensation-risk", condensation?.risk, condensationClassifications);
    setAvailableText("condensation-humidity",
        formatNumber(condensation?.relative_humidity, 1, "%"));
    const spread = condensation?.dew_point_spread_c;
    setAvailableText("condensation-spread",
        Number.isFinite(spread) ? formatNumber(spread * 1.8, 1, " °F") : null);
}

function renderNearSaturation() {
    const data = usableWeatherData(weatherState.report?.environmental_risks);
    const alert = data?.condensation?.near_saturation_alert;
    const [label, tone] = alert === true ? ["Near-saturation alert", "error"]
        : alert === false ? ["No near-saturation alert", "good"] : ["Unavailable"];
    setStatus("near-saturation", label, tone);
    const basis = data?.assessment_basis === "current_observation"
        ? "Assessment based on the source observation" : "Assessment basis unavailable";
    document.getElementById("risk-basis").textContent = basis;
}

function renderRiskStatus() {
    const section = weatherState.report?.environmental_risks;
    const data = usableWeatherData(section);
    let detail = "";
    if (section?.status === "stale_data") {
        detail = data ? " · past assessment" : " · no assessment available";
    } else if (section?.status === "ok" && !data) {
        detail = " · no assessment available";
    }
    renderAnalysisStatus("risk-status", section, detail);
    setAvailableText("risk-observation",
        formatObservationTime(data?.observation_timestamp));
}

const disturbanceClassifications = new Map([
    ["no_rapid_change", ["No rapid atmospheric change detected", "good"]],
    ["rapid_pressure_decline", ["Rapid atmospheric pressure decline", "warning"]],
    ["rapid_environmental_change", ["Rapid environmental change detected", "warning"]],
    ["possible_outflow_or_front", ["Possible outflow or frontal passage", "warning"]]
]);

const disturbanceIndicators = new Set([
    "rapid_pressure_fall", "rapid_pressure_rise", "rapid_cooling", "rapid_humidity_rise"
]);

function formatAnalysisWindow(hours) {
    if (!Number.isFinite(hours) || hours <= 0) {
        return null;
    }
    if (hours < 1) {
        const minutes = Number((hours * 60).toPrecision(6));
        return `${minutes} ${minutes === 1 ? "minute" : "minutes"}`;
    }
    return `${hours} ${hours === 1 ? "hour" : "hours"}`;
}

function renderAtmosphericDisturbances() {
    const section = weatherState.report?.atmospheric_dynamics;
    // An unsuccessful analysis can still provide window and observation metadata.
    const data = section?.data;
    const valid = usableWeatherData(section)?.data_valid === true;
    const analysis = valid && isWeatherObject(data.analysis) ? data.analysis : null;
    const stale = section?.status === "stale_data";
    const [classification, tone] = disturbanceClassifications.get(
        valid ? data.classification : null
    ) ?? [];

    setStatus("disturbance-classification",
        classification ? (stale ? `Past analysis · ${classification}` : classification)
            : "Unavailable",
        stale ? "neutral" : tone);
    setAvailableText("disturbance-pressure-rate", formatPressureRate(analysis?.pressure_slope_hpa_hr));
    setAvailableText("disturbance-temperature-rate", formatSignedRate(analysis?.temperature_slope_f_hr, 1));
    setAvailableText("disturbance-humidity-rate", formatSignedRate(analysis?.humidity_slope_pct_hr, 1));
    setAvailableText("disturbance-window", formatAnalysisWindow(data?.window_hours));
    setAvailableText("disturbance-samples", formatCount(data?.sample_count));

    // A partial result does not establish that the indicator list is complete.
    const indicators = valid && Array.isArray(data.indicators) &&
        data.indicators.every(indicator => disturbanceIndicators.has(indicator))
        ? data.indicators : null;
    for (const indicator of disturbanceIndicators) {
        const id = `disturbance-${indicator}`;
        if (indicators?.includes(indicator)) {
            setStatus(id, stale ? "Previously detected" : "Detected", stale ? "neutral" : "warning");
        } else if (indicators && section.status !== "partial") {
            setStatus(id, stale ? "Previously not detected" : "Not detected");
        } else {
            setStatus(id, "Unavailable");
        }
    }

    const basis = data?.pressure_basis;
    setAvailableText("disturbance-basis", basis === "sea_level_pressure"
        ? "Calculated sea-level pressure" : formatPressureBasis(basis));
    const tide = data?.tide_compensation_applied;
    setAvailableText("disturbance-tide", typeof tide === "boolean"
        ? (tide ? "Applied" : "Not applied") : null);
    setAvailableText("disturbance-observation", formatObservationTime(data?.observation_timestamp));

    let detail = "";
    if (stale) {
        detail = valid ? " · past analysis" : " · no valid analysis available";
    } else if (section?.status === "ok" && !valid) {
        renderAnalysisStatus("disturbance-status", { status: "unavailable" });
        return;
    }
    renderAnalysisStatus("disturbance-status", section, detail);
}

const saturationTendencies = new Map([
    ["approaching_saturation", ["Approaching saturation", "warning"]],
    ["moving_away_from_saturation", ["Moving away from saturation", "good"]],
    ["stable", ["Stable dew point spread", "neutral"]]
]);

const saturationOutcomes = new Map([
    ["estimated", "Saturation projected within the prediction horizon"],
    ["already_saturated", "Saturation reached at the source observation"],
    ["beyond_prediction_horizon", "No estimate within the prediction horizon"],
    ["not_approaching", "No saturation estimate under the observed trend"]
]);

function formatSaturationDuration(hours) {
    if (!Number.isFinite(hours) || hours < 0) {
        return null;
    }
    const minutes = Math.round(hours * 60);
    if (!Number.isSafeInteger(minutes)) {
        return null;
    }
    if (minutes === 0 && hours > 0) {
        return "Less than 1 minute";
    }
    if (minutes < 60) {
        return `${minutes} ${minutes === 1 ? "minute" : "minutes"}`;
    }
    const wholeHours = Math.floor(minutes / 60);
    const remaining = minutes % 60;
    return remaining ? `${wholeHours} hr ${remaining} min` : `${wholeHours} hr`;
}

function fahrenheitDifference(fahrenheit, celsius) {
    return fahrenheit ?? (Number.isFinite(celsius) ? celsius * 1.8 : null);
}

function renderSaturationPrediction() {
    const section = weatherState.report?.saturation_prediction;
    const data = section?.data;
    const quality = data?.data_quality;
    const valid = usableWeatherData(section)?.data_quality?.data_valid === true;
    const saturation = valid && isWeatherObject(data.saturation) ? data.saturation : null;
    const stale = section?.status === "stale_data";

    const [tendency, tone] = saturationTendencies.get(saturation?.tendency) ?? ["Unavailable"];
    setStatus("saturation-tendency", tendency, stale ? "neutral" : tone);

    const outcome = saturationOutcomes.get(saturation?.prediction_status);
    setAvailableText("saturation-outcome",
        outcome ? (stale ? `Past analysis · ${outcome}` : outcome) : "Prediction unavailable");
    const hasEstimate = data?.prediction_reference === "latest_observation" &&
        ["estimated", "already_saturated"].includes(saturation?.prediction_status);
    setAvailableText("saturation-duration",
        hasEstimate ? formatSaturationDuration(saturation.hours_to_saturation) : null);
    setAvailableText("saturation-estimate",
        hasEstimate ? formatObservationTime(data.estimated_saturation_timestamp) : null);

    const spread = fahrenheitDifference(saturation?.spread_f, saturation?.spread_c);
    const rate = fahrenheitDifference(saturation?.spread_slope_f_hr, saturation?.spread_slope_c_hr);
    setAvailableText("saturation-spread", Number.isFinite(spread) && spread >= 0 ? formatNumber(spread, 1) : null);
    setAvailableText("saturation-rate", formatSignedRate(rate, 1));

    setAvailableText("saturation-window", formatAnalysisWindow(data?.window_hours));
    const samples = formatCount(data?.sample_count);
    const minimum = formatCount(data?.minimum_samples);
    setAvailableText("saturation-samples", minimum && data.minimum_samples > 0
        ? `${samples ?? "Unavailable"} (minimum ${minimum})`
        : samples);
    const coverage = quality?.coverage_fraction;
    setAvailableText("saturation-coverage",
        Number.isFinite(coverage) && coverage >= 0 && coverage <= 1
            ? `${Math.round(coverage * 100)}%` : null);
    setAvailableText("saturation-observation", formatObservationTime(data?.observation_timestamp));

    let detail = "";
    if (stale) {
        detail = saturation ? " · past analysis" : " · no valid analysis available";
    } else if (section?.status === "insufficient_data" && data?.source_status === "insufficient_coverage") {
        detail = " · insufficient historical coverage";
    } else if (section?.status === "ok" && !saturation) {
        detail = " · prediction unavailable";
    }
    renderAnalysisStatus("saturation-status", section, detail);
}

const tideModelStatuses = new Map([
    ["not_supplied", "Not supplied"],
    ["invalid", "Invalid model"],
    ["structurally_valid", "Structurally valid"]
]);

function formatTideQuantity(value, digits, unit) {
    return Number.isFinite(value) && value >= 0 ? `${value.toFixed(digits)} ${unit}` : null;
}

function tideFlag(value, trueLabel, falseLabel) {
    if (typeof value !== "boolean") {
        return null;
    }
    return value ? trueLabel : falseLabel;
}

function renderTideTraining(training) {
    const met = training?.span_requirement_met;
    setStatus("tide-readiness", tideFlag(met, "Minimum historical span reached",
        "Accumulating historical telemetry") ?? "Historical span status unavailable",
        met === false ? "warning" : "neutral");

    const progress = training?.span_progress_pct;
    const valid = Number.isFinite(progress) && progress >= 0 && progress <= 100;
    const indicator = document.getElementById("tide-progress");
    indicator.hidden = !valid;
    if (valid) {
        indicator.value = progress;
    } else {
        indicator.toggleAttribute("value", false);
    }
    setAvailableText("tide-progress-text", valid
        ? (progress > 0 && progress < 0.1 ? "<0.1%"
            : progress > 99.9 && progress < 100 ? ">99.9%" : `${progress.toFixed(1)}%`)
        : null);

    setAvailableText("tide-span", formatTideQuantity(training?.historical_span_hours, 1, "hours"));
    setAvailableText("tide-minimum", formatTideQuantity(training?.minimum_training_hours, 1, "hours"));
    setAvailableText("tide-remaining", formatTideQuantity(training?.remaining_span_hours, 1, "hours"));
    setAvailableText("tide-samples", formatCount(training?.sample_count));
    setAvailableText("tide-training-validation",
        tideFlag(training?.training_data_validated, "Validated", "Not performed"));
}

function renderTideHarmonic(name, harmonic) {
    const period = harmonic?.period_hours;
    setAvailableText(`tide-${name}-period`, Number.isFinite(period) && period > 0
        ? formatTideQuantity(period, 0, "hours") : null);
    setAvailableText(`tide-${name}-amplitude`, formatTideQuantity(harmonic?.amplitude_hpa, 2, "hPa"));
    const angle = harmonic?.phase_degrees;
    setAvailableText(`tide-${name}-phase`, Number.isFinite(angle) && angle >= 0 && angle <= 360
        ? `${angle.toFixed(1)}°` : null);
}

function renderAtmosphericTides() {
    const report = weatherState.report;
    const section = report?.atmospheric_tides;
    const data = section?.data;
    // The engine can report usable historical support even when current observations are stale.
    const reportStale = report?.metadata.status === "stale_data";
    const stale = section?.status === "stale_data" || reportStale;
    const detail = stale
        ? (section.status === "stale_data" ? " · historical snapshot" : " · stale observations")
        : "";
    renderAnalysisStatus("tide-status", section, detail);
    renderTideTraining(data?.training);

    setAvailableText("tide-model-available", tideFlag(data?.model_available, "Available", "Unavailable") ?? "Unknown");
    setAvailableText("tide-model-status", tideModelStatuses.get(data?.model_status));
    const characteristics = !stale && ["ok", "partial"].includes(section?.status) &&
        data?.model_available === true && data.model_status === "structurally_valid"
        ? data.model_characteristics : null;
    renderTideHarmonic("diurnal", characteristics?.diurnal);
    renderTideHarmonic("semidiurnal", characteristics?.semidiurnal);
    setAvailableText("tide-reference", formatObservationTime(characteristics?.reference_timestamp));

    setAvailableText("tide-compensation-enabled", tideFlag(data?.compensation_enabled, "Enabled", "Disabled"));
    setAvailableText("tide-compensation-applied", tideFlag(data?.compensation_applied, "Applied (diagnostic only)", "Not applied"));
    setAvailableText("tide-operational", tideFlag(data?.operational_forecast_compensation, "Enabled", "Disabled"));
    setAvailableText("tide-observation", formatObservationTime(data?.observation_timestamp));
    setAvailableText("tide-analysis", formatObservationTime(data?.analysis_timestamp));
}

const environmentalSignals = [
    ["temperature", "temperature_f", "°F"],
    ["humidity", "humidity_pct", "pp"],
    ["pressure", "pressure_hpa", "hPa"],
    ["dew-point", "dew_point_f", "°F"]
];

const signalQualities = new Map([
    ["excellent", ["Excellent quality", "good"]],
    ["good", ["Good quality", "good"]],
    ["fair", ["Fair quality", "warning"]],
    ["poor", ["Poor quality", "error"]]
]);

const oscillationStatuses = new Map([
    ["oscillation_detected", "Qualifying dominant oscillation detected"],
    ["no_dominant_oscillation", "No qualifying oscillation detected"],
    ["constant_or_linear_signal", "No qualifying oscillation detected · constant or linear signal"],
    ["uncorroborated_candidates", "No qualifying oscillation detected · candidates lacked corroboration"],
    ["insufficient_data", "Insufficient data for oscillation detection"]
]);

function formatCount(count) {
    return Number.isSafeInteger(count) && count >= 0 ? count.toLocaleString() : null;
}

function formatSignalCoverage(fraction) {
    if (!Number.isFinite(fraction) || fraction < 0 || fraction > 1) {
        return null;
    }
    const percentage = fraction * 100;
    if (percentage > 0 && percentage < 0.1) return "<0.1%";
    if (percentage > 99.9 && percentage < 100) return ">99.9%";
    return `${percentage.toFixed(1)}%`;
}

function formatSignalInterval(seconds) {
    if (!Number.isFinite(seconds) || seconds <= 0) return null;
    if (seconds >= 60) return formatAnalysisWindow(seconds / 3600);
    return `${seconds} ${seconds === 1 ? "second" : "seconds"}`;
}

function renderSignalCard(prefix, unit, signal) {
    const valid = signal?.status === "ok";
    const insufficient = signal?.status === "insufficient_data";
    const support = valid || insufficient ? signal : null;
    const [quality, tone] = signalQualities.get(support?.quality) ?? ["Quality unavailable", "neutral"];
    setStatus(`${prefix}-quality`, quality, tone);
    const trendPrecision = unit === "hPa" ? 2 : 1;
    setAvailableText(`${prefix}-trend`, valid
        ? formatSignedRate(signal.trend_slope_per_hour, trendPrecision, ` ${unit}/hr`) : null);
    const variability = valid ? signal.robust_variability_stddev : null;
    setAvailableText(`${prefix}-variability`, Number.isFinite(variability) && variability >= 0
        ? formatNumber(variability, 2, ` ${unit}`) : null);
    setAvailableText(`${prefix}-coverage`, formatSignalCoverage(support?.coverage_fraction));
    setAvailableText(`${prefix}-gaps`, formatCount(support?.gap_count));
    setAvailableText(`${prefix}-samples`, formatCount(support?.analysis_sample_count));
    setAvailableText(`${prefix}-start`, formatObservationTime(valid ? signal.analysis_start_timestamp : null));
    setAvailableText(`${prefix}-end`, formatObservationTime(valid ? signal.analysis_end_timestamp : null));

    const status = valid ? signal.oscillation_status : insufficient ? "insufficient_data" : null;
    const label = oscillationStatuses.get(status) ?? (status == null
        ? "Oscillation analysis unavailable" : "Invalid or unsupported oscillation result");
    setAvailableText(`${prefix}-oscillation`, label);
    const detected = status === "oscillation_detected";
    const dominant = detected ? signal.dominant_oscillation : null;
    const period = dominant?.period_minutes;
    const frequency = dominant?.frequency_mhz;
    setAvailableText(`${prefix}-period`, Number.isFinite(period) && period > 0
        ? formatNumber(period, 2, " min") : null);
    setAvailableText(`${prefix}-frequency`, Number.isFinite(frequency) && frequency > 0
        ? formatNumber(frequency, 2, " mHz") : null);
    document.getElementById(`${prefix}-oscillation-details`).hidden = !detected;
}

function correlationTone(coefficient) {
    const magnitude = Math.abs(coefficient);
    if (magnitude < 0.05) return "neutral";
    const band = magnitude < 0.35 ? 1 : magnitude < 0.7 ? 2 : 3;
    return `${coefficient < 0 ? "negative" : "positive"}-${band}`;
}

function renderSignalCorrelation(analysis) {
    const correlation = analysis?.status === "ok" ? analysis.raw_correlation : null;
    setAvailableText("signal-correlation-samples", formatCount(correlation?.sample_count));
    const matrix = correlation?.matrix;
    for (const [row, rowKey] of environmentalSignals) {
        for (const [column, columnKey] of environmentalSignals) {
            const id = `signal-correlation-${row}-${column}`;
            const coefficient = matrix?.[rowKey]?.[columnKey];
            const value = Number.isFinite(coefficient) && Math.abs(coefficient) <= 1 ? coefficient : null;
            setAvailableText(id, formatNumber(value, 2));
            document.getElementById(id).dataset.correlation = value === null
                ? "unavailable" : correlationTone(value);
        }
    }
}

function renderSignalOverview() {
    const report = weatherState.report;
    const section = report?.signal_intelligence;
    const data = section?.data;
    const stale = section?.status === "stale_data" || data?.current_data_available === false ||
        report?.metadata.status === "stale_data";
    const detail = stale ? (section.status === "stale_data"
        ? " · historical snapshot" : " · stale observations") : "";
    renderAnalysisStatus("signal-status", section, detail);
    setAvailableText("signal-window", formatAnalysisWindow(data?.window_hours));
    setAvailableText("signal-interval", formatSignalInterval(data?.reporting_interval_seconds));
    setAvailableText("signal-samples", formatCount(data?.input_sample_count));
    setAvailableText("signal-coverage", formatSignalCoverage(data?.requested_window_coverage_fraction));
    setAvailableText("signal-observation", formatObservationTime(data?.observation_timestamp));
    setAvailableText("signal-analysis", formatObservationTime(data?.analysis_timestamp));
}

function renderEnvironmentalSignals() {
    const section = weatherState.report?.signal_intelligence;
    const data = section?.data;
    // An unsynchronized aggregate can still contain valid individual signals.
    const usable = usableWeatherData(section) || section?.status === "insufficient_data" ||
        (section?.status === "unavailable" && data?.source_status === "unsynchronized_signals");
    const summaries = usable ? data?.signal_summary : null;
    for (const [name, key, unit] of environmentalSignals) {
        renderWeatherPanel(() => renderSignalCard(`signal-${name}`, unit, summaries?.[key]));
    }
}

function renderEnvironmentalCorrelation() {
    const section = weatherState.report?.signal_intelligence;
    renderSignalCorrelation(usableWeatherData(section)?.analysis);
}

const healthSectionLabels = new Map([
    ["current_conditions", "Current Conditions"],
    ["thermodynamics", "Atmospheric Thermodynamics"],
    ["pressure_intelligence", "Pressure Intelligence"],
    ["forecast", "Weather Forecast"],
    ["environmental_risks", "Environmental Risks"],
    ["atmospheric_dynamics", "Atmospheric Disturbances"],
    ["saturation_prediction", "Saturation Prediction"],
    ["atmospheric_tides", "Atmospheric Tide Modeling"],
    ["signal_intelligence", "Signal Intelligence"],
    ["data_quality", "Data Quality"]
]);

let discoveredSensor = null;
let sensorDiscoveryLoading = true;

function healthStatus(status) {
    if (status === "partial") return ["Partially available", "warning"];
    if (status === "error") return ["Analysis error", "error"];
    return weatherStatuses.has(status) ? weatherPresentation[status] : ["Unavailable"];
}

function telemetryValidity(section) {
    const quality = section?.data;
    const status = quality?.telemetry_status ??
        (section?.status === "invalid_data" ? section.status : undefined);
    if (status === "invalid_data") return ["Invalid", "error"];
    if (status === "insufficient_data") return healthStatus(status);
    if (quality?.telemetry_valid === true) return ["Valid", "good"];
    if (quality?.telemetry_valid === false) return ["Invalid", "error"];
    return ["Unavailable"];
}

function renderHealthOverview() {
    const { report, requestStatus, retrievedAt } = weatherState;
    const quality = report?.data_quality.data;
    const online = discoveredSensor?.online;
    const connectivity = monitoringPaused(discoveredSensor)
        ? [discoveredSensor.lifecycle + (online ? " · online" : " · offline")]
        : online === true ? ["Online", "good"]
        : online === false ? ["Offline", "warning"]
        : [sensorDiscoveryLoading ? "Loading…" : "Unavailable"];
    setStatus("health-sensor", ...connectivity);
    setStatus("health-validity", ...telemetryValidity(report?.data_quality));
    setStatus("health-analysis", ...healthStatus(report?.metadata.status));

    const stale = report?.metadata.status === "stale_data" ||
        quality?.telemetry_status === "stale_data";
    const retrieval = weatherState.paused ? "Analysis paused · " + weatherState.paused
        : requestStatus === "error"
        ? (retrievedAt ? "Report retained after failed refresh" : "Weather report retrieval failed")
        : requestStatus === "loading"
            ? (report ? "Refreshing weather report…" : "Loading weather report…")
            : report ? "Weather report retrieved" : "Weather report unavailable";
    setStatus("health-report-state", retrieval + (stale ? " · stale observations" : ""));

    const available = quality?.available_capability_count;
    const total = quality?.total_capability_count;
    const valid = Number.isSafeInteger(available) && Number.isSafeInteger(total) &&
        available >= 0 && total > 0 && available <= total;
    const progress = document.getElementById("health-progress");
    progress.hidden = !valid;
    if (valid) {
        progress.max = total;
        progress.value = available;
    } else {
        progress.toggleAttribute("value", false);
    }
    setAvailableText("health-progress-count", valid
        ? `${available.toLocaleString()} / ${total.toLocaleString()}` : null);
    for (const [kind, collection] of [
        ["errors", healthDiagnostics(report?.diagnostics?.errors, true)],
        ["warnings", healthDiagnostics(report?.diagnostics?.warnings, false)]
    ]) {
        setAvailableText(`health-${kind}`, collection.count);
    }
}

function formatHealthDuration(seconds) {
    if (!Number.isFinite(seconds) || seconds < 0) return null;
    return seconds < 60
        ? formatTideQuantity(seconds, Number.isInteger(seconds) ? 0 : 1, "s")
        : formatSignalInterval(seconds);
}

function formatObservationAge(seconds) {
    if (!Number.isFinite(seconds) || seconds < 60 || seconds >= 3600) {
        return formatHealthDuration(seconds);
    }
    const minutes = formatNumber(seconds / 60, 1);
    return `${minutes} ${minutes === "1.0" ? "minute" : "minutes"}`;
}

function renderTelemetryHealth() {
    const report = weatherState.report;
    const quality = report?.data_quality.data;
    const config = report?.metadata.configuration;
    const status = quality?.telemetry_status;
    const freshness = status === "stale_data" ? healthStatus(status)
        : status === "ok" && quality.current_data_available === true ? ["Current", "good"]
        : status === "insufficient_data" ? healthStatus(status)
        : ["Unavailable"];
    setStatus("health-freshness", ...freshness);
    setStatus("health-integrity", ...telemetryValidity(report?.data_quality));

    setAvailableText("health-age", formatObservationAge(quality?.latest_age_seconds));
    setAvailableText("health-interval", formatSignalInterval(discoveredSensor?.reporting_interval_seconds)
        ?? formatSignalInterval(config?.reporting_interval));
    setAvailableText("health-limit", formatHealthDuration(quality?.maximum_reading_age_seconds)
        ?? formatHealthDuration(config?.maximum_reading_age_seconds));
    setAvailableText("health-latest", formatObservationTime(quality?.latest_timestamp));
    setAvailableText("health-first", formatObservationTime(quality?.first_timestamp));
    setAvailableText("health-input", formatCount(quality?.input_sample_count)
        ?? formatCount(report?.metadata.input_sample_count));
    setAvailableText("health-validated", formatCount(quality?.validated_sample_count));
    setAvailableText("health-span", formatTideQuantity(quality?.historical_span_hours, 1, "hours"));
}

function renderCapabilityHealth() {
    const report = weatherState.report;
    const statuses = report?.data_quality.data?.capability_status;
    for (const section of weatherSections) {
        if (section === "data_quality") continue;
        const status = isWeatherObject(statuses) && Object.hasOwn(statuses, section)
            ? statuses[section] : report?.[section].status;
        setStatus(`health-capability-${section}`, ...healthStatus(status));
    }
}

function healthDiagnostics(value, errors) {
    if (!Array.isArray(value)) return { count: null, entries: [] };
    const entries = [];
    let valid = true;
    for (const entry of value) {
        if (!isWeatherObject(entry) || !reportText(entry.section)) {
            valid = false;
            continue;
        }

        let messages;
        if (errors && Array.isArray(entry.messages)) {
            messages = entry.messages.filter(message => reportText(message));
            valid &&= messages.length === entry.messages.length;
        } else if (!errors && reportText(entry.message)) {
            messages = [entry.message];
        } else {
            valid = false;
            continue;
        }

        if (errors && !weatherStatuses.has(entry.status)) valid = false;
        entries.push({ section: entry.section, status: entry.status, messages });
    }
    return { count: valid ? value.length.toLocaleString() : null, entries };
}

function renderHealthDiagnostics() {
    const diagnostics = weatherState.report?.diagnostics;
    for (const kind of ["error", "warning"]) {
        const errors = kind === "error";
        const { count, entries } = healthDiagnostics(diagnostics?.[`${kind}s`], errors);
        const title = errors ? "Errors" : "Warnings";
        setStatus(`health-${kind}-heading`, `${title} (${count ?? "unavailable"})`,
            errors && entries.length ? "error" : "neutral");
        const summary = document.getElementById(`health-${kind}-summary`);
        summary.textContent = count === null ? `Analysis ${kind} information unavailable or incomplete`
            : entries.length === 0 ? `No reported analysis ${kind}s`
            : errors ? `${count} section entries. An entry can include multiple messages.` : "";
        summary.hidden = !summary.textContent;

        const list = document.getElementById(`health-${kind}-list`);
        list.replaceChildren();
        for (const { section, status, messages } of entries) {
            const item = document.createElement("li");
            const heading = document.createElement("strong");
            const label = healthSectionLabels.get(section) ?? section;
            heading.textContent = errors && weatherStatuses.has(status)
                ? `${label} · ${healthStatus(status)[0]}` : label;
            item.appendChild(heading);
            for (const message of messages) {
                const line = document.createElement("div");
                line.textContent = message;
                item.appendChild(line);
            }
            list.appendChild(item);
        }
    }
}

function renderHealthSoftware() {
    const { report, retrievedAt } = weatherState;
    const metadata = report?.metadata;
    const tides = report?.atmospheric_tides.data;
    setAvailableText("health-app-version", reportText(document.getElementById("app-version").textContent));
    setAvailableText("health-engine-version", reportText(metadata?.engine_version));
    setAvailableText("health-schema-version", reportText(metadata?.schema_version));
    setAvailableText("health-analysis-time", formatObservationTime(metadata?.analysis_timestamp));
    setAvailableText("health-retrieval-time", formatOverviewTime(Date.parse(retrievedAt)));
    setAvailableText("health-source-time", formatObservationTime(report?.data_quality.data?.latest_timestamp)
        ?? formatObservationTime(report?.current_conditions.data?.observation_timestamp));
    setAvailableText("health-compensation",
        tideFlag(tides?.compensation_enabled, "Enabled", "Disabled")
        ?? tideFlag(metadata?.configuration?.enable_tide_compensation, "Enabled", "Disabled"));
    setAvailableText("health-diagnostic-compensation",
        tideFlag(tides?.compensation_applied, "Applied", "Not applied"));
    setAvailableText("health-forecast-compensation",
        tideFlag(tides?.operational_forecast_compensation, "Applied", "Not applied"));
}

const historicalCharts = [
    { id: "temperatureChart", label: "Temperature °F", color: "#4ade80", field: "temperature_f", chart: null },
    { id: "humidityChart", label: "Humidity %", color: "#60a5fa", field: "humidity", chart: null },
    { id: "pressureChart", label: "Pressure hPa", color: "#fbbf24", field: "pressure_hpa", chart: null }
];
let chartDependencyPending = true;


function createChart(ChartConstructor, canvas, label, color) {
    return new ChartConstructor(canvas, {
        type: "line",
        data: {
            datasets: [{
                label: label,
                data: [],
                borderColor: color,
                borderWidth: 2,
                pointRadius: 0,
                spanGaps: 90000,
                tension: 0
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            animation: false,
            scales: {
                x: {
                    type: "linear",
                    ticks: {
                        color: "#9ca3af",
                        maxTicksLimit: 6,
                        maxRotation: 0,
                        callback: value =>
                            [
                                new Date(value).toLocaleDateString([], { month: "short", day: "numeric" }),
                                new Date(value).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" })
                            ]
                    },
                    grid: {
                        color: "#304537"
                    }
                },
                y: {
                    ticks: {
                        color: "#9ca3af"
                    },
                    grid: {
                        color: "#304537"
                    }
                }
            },
            plugins: {
                legend: {
                    display: false
                },
                tooltip: {
                    callbacks: {
                        title: items =>
                            new Date(items[0].parsed.x)
                                .toLocaleString(),
                        label: item =>
                            `${item.dataset.label}: ${formatNumber(item.parsed.y, 1) ?? "Unavailable"}`
                    }
                }
            }
        }
    });
}

function showChartAvailability() {
    const status = document.getElementById("chart-status");
    const unavailable = historicalCharts.filter(({ chart }) => !chart).length;
    const message = unavailable === historicalCharts.length
        ? "Historical charts unavailable. Environmental monitoring and weather intelligence remain operational."
        : "Some historical charts are unavailable. Available charts are shown below.";
    status.hidden = unavailable === 0;
    if (unavailable && status.textContent !== message) {
        status.textContent = message;
    }
}

function disableChart(entry, error, findPartialChart) {
    const chart = entry.chart;
    entry.chart = null;
    document.getElementById(`${entry.id}-card`).hidden = true;
    console.error(`Historical chart failed: ${entry.id}`, error);
    try {
        (chart ?? findPartialChart?.())?.destroy();
    } catch (cleanupError) {
        console.error(`Historical chart cleanup failed: ${entry.id}`, cleanupError);
    }
}

function initializeHistoricalCharts(ChartConstructor) {
    globalThis.powerPanel?.chartsReady(ChartConstructor);
    if (!chartDependencyPending) return;
    chartDependencyPending = false;

    if (typeof ChartConstructor === "function" && typeof ChartConstructor.getChart === "function") {
        for (const entry of historicalCharts) {
            const canvas = document.getElementById(entry.id);
            const card = document.getElementById(`${entry.id}-card`);
            try {
                card.hidden = false;
                entry.chart = createChart(ChartConstructor, canvas, entry.label, entry.color);
                if (entry.chart.canvas !== canvas || typeof entry.chart.update !== "function") {
                    throw new Error("Historical chart could not attach to its canvas");
                }
            } catch (error) {
                // Chart.js can register an instance before its constructor throws.
                disableChart(entry, error, () => ChartConstructor.getChart(canvas));
            }
        }
    }

    renderCurrentHistory();
    showChartAvailability();
}

function loadHistoricalChartDependency(src) {
    const script = document.createElement("script");
    script.src = src;
    script.addEventListener("load", () => initializeHistoricalCharts(globalThis.Chart), { once: true });
    script.addEventListener("error", () => initializeHistoricalCharts(), { once: true });
    document.head.appendChild(script);
}

function updateChart(chart, readings, field, hours, gapThreshold) {
    chart.data.datasets[0].spanGaps = gapThreshold;
    chart.data.datasets[0].data = readings.map(r => ({
        x: Date.parse(r.timestamp),
        y: r[field]
    }));

    // Display individual measurements
    chart.data.datasets[0].pointRadius = 2;
    chart.data.datasets[0].pointHoverRadius = 4;

    chart.options.scales.x.min =
        Date.now() - hours * 3600000;

    chart.options.scales.x.max = Date.now();

    chart.update();
}

function renderSelectedSensor(sensorId) {
    const label = document.getElementById("selected-sensor");
    label.hidden = sensorId.length <= 12;
    label.textContent = sensorId.toUpperCase();
}

function updateSensorSelector(sensors) {
    const selector = document.getElementById("sensor");
    const selected = selector.value;

    selector.replaceChildren();

    sensors.forEach(sensor => {
        const option = document.createElement("option");

        option.value = sensor.sensor_id;
        option.textContent = sensor.sensor_id.toUpperCase();
        if (sensor.lifecycle && sensor.lifecycle !== "operational")
            option.textContent += " · " + sensor.lifecycle;

        selector.appendChild(option);
    });

    if (sensors.some(s => s.sensor_id === selected)) {
        selector.value = selected;
    } else if (sensors.length) {
        const preferred = sensors.find(s => !s.lifecycle || s.lifecycle === "operational")
            || sensors.find(s => s.lifecycle === "commissioning") || sensors[0];
        selector.value = preferred.sensor_id;
    }
    renderSelectedSensor(selector.value);
}

function monitoringPaused(sensor) {
    return ["standby", "retired"].includes(sensor?.lifecycle);
}

function renderObservation(latest) {
    for (const [id, value] of [
        ["temperature", latest?.temperature_f],
        ["humidity", latest?.humidity],
        ["pressure", latest?.pressure_hpa]
    ]) {
        setAvailableText(id, formatNumber(value, 1));
    }

    setAvailableText("updated", formatOverviewTime(
        typeof latest?.timestamp === "string" ? Date.parse(latest.timestamp) : NaN
    ));

    if (monitoringPaused(latest)) {
        setStatus("status", latest.lifecycle + (latest.online ? " · online" : " · offline"));
    } else if (latest?.online === true) {
        setStatus("status", "Online", "good");
    } else if (latest?.online === false) {
        setStatus("status", "Offline · latest reading may be stale", "warning");
    } else {
        setStatus("status", latest ? "Status unavailable" : "No sensor data");
    }
}

function renderHistory(readings, hours, reportingInterval = 30) {
    if (chartDependencyPending) return;

    const gapThreshold = reportingInterval <= 30 ? 90000 : reportingInterval * 1500;
    for (const entry of historicalCharts) {
        if (!entry.chart) continue;
        try {
            updateChart(entry.chart, readings, entry.field, hours, gapThreshold);
        } catch (error) {
            disableChart(entry, error);
            showChartAvailability();
        }
    }
}

let discoveryRequest = null;
let lastDiscoveredSensors = [];
let selectedSensor = "";
let sensorGeneration = 0;
let historyState;

function renderCurrentHistory() {
    if (historyState) {
        renderHistory(historyState.readings, historyState.hours,
            discoveredSensor?.reporting_interval_seconds);
    }
}

function showHistoryStatus(label, tone) {
    setStatus("history-status", label, tone);
    setAvailableText("history-retrieved-at", formatOverviewTime(historyState?.retrievedAt ?? NaN));
}

function resetHistory() {
    historyState?.request?.cancel();
    document.getElementById("history-activity").hidden = true;
    historyState = {
        sensorId: selectedSensor,
        generation: sensorGeneration,
        hours: Number(document.getElementById("hours").value),
        request: null,
        readings: [],
        retrievedAt: null
    };
    renderCurrentHistory();
    if (!selectedSensor) showHistoryStatus("Historical telemetry unavailable.", "warning");
}

async function refreshHistory() {
    const state = historyState;
    if (!state?.sensorId || state.request) return;

    // Keep the previous live-region message during a scheduled refresh.
    // The visible activity indicator can change without announcing every poll.
    if (state.retrievedAt === null) {
        showHistoryStatus("Loading historical telemetry…");
    }
    const activity = document.getElementById("history-activity");
    activity.hidden = state.retrievedAt === null;
    const request = requestJson(
        `/api/history?hours=${state.hours}&sensor_id=${encodeURIComponent(state.sensorId)}`,
        HISTORY_TIMEOUT,
        value => validateArray(value, row =>
            typeof row?.timestamp === "string" && Number.isFinite(Date.parse(row.timestamp)) &&
            ["temperature_f", "humidity", "pressure_hpa"].every(
                field => row[field] === null || Number.isFinite(row[field])
            ))
    );
    state.request = request;

    const result = await request.result;
    if (state !== historyState || state.generation !== sensorGeneration ||
        state.request !== request) return;
    state.request = null;
    activity.hidden = true;

    if (result.outcome === "success") {
        state.readings = result.data;
        state.retrievedAt = Date.now();
        renderCurrentHistory();
        showHistoryStatus(state.readings.length ? "Historical telemetry retrieved." :
            "No observations available for the selected sensor and range.");
    } else {
        const retained = state.readings.length > 0;
        if (!retained) state.retrievedAt = null;
        const message = result.outcome === "timeout" ? "Historical telemetry request timed out." :
            "Unable to retrieve historical telemetry.";
        showHistoryStatus(message + (retained ? " Showing previously retrieved historical data." :
            " Historical telemetry unavailable."), "warning");
    }
}

function updateSelection(sensorId) {
    const changed = sensorId !== selectedSensor;
    if (changed) {
        selectedSensor = sensorId;
        sensorGeneration++;
    }
    discoveredSensor = lastDiscoveredSensors.find(sensor => sensor.sensor_id === sensorId);
    renderObservation(discoveredSensor);
    renderWeatherPanel(renderHealthOverview);
    renderWeatherPanel(renderTelemetryHealth);
    if (changed || !historyState) resetHistory();
    selectWeatherSensor(sensorId);
    globalThis.powerPanel?.refresh(sensorId, discoveredSensor?.reporting_interval_seconds, monitoringPaused(discoveredSensor));
}

async function refreshDashboard() {
    if (discoveryRequest) return;
    const request = requestJson("/api/sensors", DISCOVERY_TIMEOUT,
        value => validateArray(value, sensor =>
            typeof sensor?.sensor_id === "string" && sensor.sensor_id.length > 0));
    discoveryRequest = request;
    const result = await request.result;
    if (discoveryRequest !== request) return;
    discoveryRequest = null;
    sensorDiscoveryLoading = false;

    if (result.outcome !== "success") {
        globalThis.renderDevices?.("stations", null);
        setStatus("discovery-status", result.outcome === "timeout" ?
            "Sensor discovery timed out" : "Sensor discovery unavailable", "warning");
        if (selectedSensor) globalThis.powerPanel?.refresh(selectedSensor, discoveredSensor?.reporting_interval_seconds);
        if (!selectedSensor) {
            renderWeatherPanel(renderHealthOverview);
            renderWeatherPanel(renderTelemetryHealth);
            renderObservation();
            setStatus("status", "Sensor discovery unavailable", "error");
            showHistoryStatus("Historical telemetry unavailable.", "warning");
            globalThis.powerPanel?.refresh("", 300);
            renderWeather();
        }
        return;
    }

    setStatus("discovery-status", "");
    lastDiscoveredSensors = result.data;
    globalThis.renderDevices?.("stations", lastDiscoveredSensors);
    updateSensorSelector(lastDiscoveredSensors);
    updateSelection(document.getElementById("sensor").value);
    await refreshHistory();
}

document.getElementById("sensor").addEventListener("change", event => {
    renderSelectedSensor(event.target.value);
    updateSelection(event.target.value);
    refreshHistory();
});

document.getElementById("hours").addEventListener("change", () => {
    resetHistory();
    refreshHistory();
});

refreshDashboard();
setInterval(refreshDashboard, 30000);

setInterval(refreshWeather, 60000);

loadHistoricalChartDependency(document.currentScript.dataset.chartSrc);
