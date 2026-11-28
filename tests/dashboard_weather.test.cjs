const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const test = require("node:test");
const { join } = require("node:path");
const vm = require("node:vm");

const dashboard = readFileSync(
    join(__dirname, "../static/dashboard.js"),
    "utf8"
);
const sensorA = "garden & west";
const sensorB = "garden-east";
const observation = 1_700_000_000;
const analysis = observation + 60;
const analysisTime = new Date(analysis * 1000).toISOString();
const retrievedAt = "2026-11-28T00:00:00.000Z";
const reading = {
    timestamp: new Date(observation * 1000).toISOString(),
    temperature_f: 60,
    humidity: 50,
    pressure_hpa: 1000
};
const sensors = [sensorA, sensorB].map(sensor_id => ({
    ...reading, sensor_id, online: true, reporting_interval_seconds: 300
}));

function section(status, data = null) {
    return { status, data, warnings: [], experimental: false };
}

function report(sensorId) {
    return {
        metadata: {
            schema_version: "1.0.0", sensor_id: sensorId,
            analysis_timestamp: analysis, analysis_time_utc: analysisTime,
            status: "partial"
        },
        current_conditions: section("ok", {
            observation_timestamp: observation,
            observation_time_utc: reading.timestamp,
            temperature_f: 60
        }),
        thermodynamics: section("ok", { dew_point_c: 0 }),
        pressure_intelligence: section("partial", { trend: null }),
        forecast: section("insufficient_data"),
        environmental_risks: section("invalid_data"),
        atmospheric_dynamics: section("unavailable"),
        saturation_prediction: section("not_evaluated"),
        atmospheric_tides: section("disabled"),
        signal_intelligence: section("error"),
        data_quality: section("partial", {}),
        diagnostics: { warnings: [], errors: [] }
    };
}

function loadDashboard() {
    const elements = new Map();
    const intervals = new Map();
    const requests = [];
    const history = [];
    const charts = [];
    let sensorFetches = 0;
    let availableSensors = sensors;
    let telemetryAvailable = true;
    let historyAvailable = true;

    function element(id) {
        if (!elements.has(id)) {
            elements.set(id, {
                value: id === "hours" ? "24" : "",
                listeners: {},
                dataset: {},
                attributes: new Set(),
                options: [],
                toggleAttribute(name, enabled) {
                    if (enabled) this.attributes.add(name);
                    else this.attributes.delete(name);
                },
                addEventListener(event, callback) { this.listeners[event] = callback; },
                replaceChildren() { this.value = ""; this.options = []; },
                appendChild(option) { this.options.push(option); this.value ||= option.value; }
            });
        }
        return elements.get(id);
    }

    const context = vm.createContext({
        document: { getElementById: element, createElement: () => ({}) },
        console: { error() {} },
        Chart: class {
            constructor(_element, config) {
                Object.assign(this, config);
                charts.push(this);
            }
            update() {}
        },
        Date: class extends Date {
            constructor(...args) {
                super(...(args.length ? args : [retrievedAt]));
            }
            static now() { return Date.parse(retrievedAt); }
        },
        setInterval(callback, ms) { intervals.set(ms, callback); },
        async fetch(path) {
            if (path === "/api/sensors") {
                sensorFetches++;
                return { ok: telemetryAvailable, json: async () => availableSensors };
            }
            if (path.startsWith("/api/history?")) {
                history.push(path);
                return { ok: historyAvailable, json: async () => [reading] };
            }
            assert.match(path, /^\/api\/weather\?sensor_id=/);
            return new Promise(resolve => {
                requests.push({
                    path,
                    respond(body) { resolve({ ok: true, json: async () => body }); },
                    fail() { resolve({ ok: false, status: 503 }); }
                });
            });
        }
    });

    vm.runInContext(dashboard, context);
    return {
        element, intervals, requests, history, charts,
        get sensorFetches() { return sensorFetches; },
        setSensors(value) { availableSensors = value; },
        failHistory() { historyAvailable = false; },
        failTelemetry() { telemetryAvailable = false; },
        state: () => vm.runInContext("weatherState", context),
        change(id, value) {
            const target = element(id);
            target.value = value;
            target.listeners.change({ target });
        }
    };
}

const settle = () => new Promise(resolve => setImmediate(resolve));

test("startup fetches the selected sensor and preserves partial results and timestamps", async () => {
    const app = loadDashboard();
    assert.equal(app.state().requestStatus, "idle");
    await settle();
    assert.equal(app.state().requestStatus, "loading");
    assert.equal(app.element("weather-status").textContent, "Loading…");
    assert.equal(app.requests[0].path,
        "/api/weather?sensor_id=garden%20%26%20west");

    const body = report(sensorA);
    app.requests[0].respond(body);
    await settle();

    const state = app.state();
    assert.equal(state.requestStatus, "success");
    assert.equal(app.element("weather-status").textContent, "Partial");
    assert.equal(state.report, body);
    assert.equal(state.report.metadata.status, "partial");
    assert.equal(state.report.thermodynamics.data.dew_point_c, 0);
    assert.equal(state.report.pressure_intelligence.data.trend, null);
    assert.equal(state.report.pressure_intelligence.data.missing, undefined);
    assert.equal(state.report.forecast.data, null);
    assert.equal(state.report.current_conditions.data.observation_timestamp, observation);
    assert.equal(state.report.current_conditions.data.observation_time_utc, reading.timestamp);
    assert.equal(state.report.metadata.analysis_timestamp, analysis);
    assert.equal(state.report.metadata.analysis_time_utc, analysisTime);
    assert.equal(state.retrievedAt, retrievedAt);
});

test("polling cadences are independent and repeated ticks skip in-flight weather", async () => {
    const app = loadDashboard();
    await settle();
    assert.deepEqual([...app.intervals.keys()], [30000, 60000]);
    await app.intervals.get(30000)();
    assert.equal(app.sensorFetches, 2);
    assert.equal(app.requests.length, 1);
    await app.intervals.get(60000)();
    assert.equal(app.requests.length, 1);

    app.requests[0].respond(report(sensorA));
    await settle();
    app.intervals.get(60000)();
    assert.equal(app.requests.length, 2);
    assert.equal(app.sensorFetches, 2);
});

test("weather failure retains the previous retrieval and preserves telemetry and charts", async () => {
    const app = loadDashboard();
    await settle();
    const body = report(sensorA);
    app.requests[0].respond(body);
    await settle();
    const retrievedAt = app.state().retrievedAt;
    const series = app.charts.map(chart => chart.data.datasets[0].data);

    app.intervals.get(60000)();
    app.requests[1].fail();
    await settle();
    assert.equal(app.state().requestStatus, "error");
    assert.match(app.state().error, /503/);
    assert.equal(app.element("weather-status").textContent,
        "Partial · retained after failed refresh");
    assert.equal(app.state().report, body);
    assert.equal(app.state().retrievedAt, retrievedAt);
    assert.equal(app.element("temperature").textContent, "60.0");
    assert.equal(app.element("humidity").textContent, "50.0");
    assert.equal(app.element("pressure").textContent, "1000.0");
    assert.equal(app.element("status").textContent, "Online");
    app.charts.forEach((chart, index) => {
        assert.equal(chart.data.datasets[0].data, series[index]);
        assert.equal(series[index].length, 1);
        assert.equal(chart.data.datasets[0].spanGaps, 450000);
    });

    app.failTelemetry();
    await app.intervals.get(30000)();
    app.intervals.get(60000)();
    app.requests[2].respond(body);
    await settle();
    assert.equal(app.state().requestStatus, "success");
    assert.equal(app.element("status").textContent, "Sensor discovery unavailable");
});

test("accepts stale reports while preserving backend freshness and absent conditions", async () => {
    const app = loadDashboard();
    await settle();
    const body = report(sensorA);
    body.metadata.status = "stale_data";
    body.data_quality = section("stale_data", { latest_timestamp: observation });
    body.current_conditions = section("stale_data");
    app.requests[0].respond(body);
    await settle();
    assert.equal(app.state().requestStatus, "success");
    assert.equal(app.state().report.metadata.status, "stale_data");
    assert.equal(app.state().report.current_conditions.data, null);
    assert.equal(app.state().report.metadata.analysis_timestamp, analysis);
});

test("rejects unsupported, mismatched and malformed reports", async () => {
    const invalid = [
        [body => { body.metadata.schema_version = "2.0.0"; }, /Unsupported/],
        [body => { body.metadata.sensor_id = sensorB; }, /Invalid weather report/],
        [body => { delete body.forecast; }, /Invalid weather report section/],
        [body => { body.thermodynamics.data = 0; }, /Invalid weather report section/],
        [body => { body.data_quality.status = "unknown"; }, /Invalid weather report section/]
    ];
    for (const [mutate, expected] of invalid) {
        const app = loadDashboard();
        await settle();
        const body = report(sensorA);
        mutate(body);
        app.requests[0].respond(body);
        await settle();
        assert.equal(app.state().requestStatus, "error");
        assert.match(app.state().error, expected);
        assert.equal(app.state().report, null);
        assert.equal(app.state().retrievedAt, null);
    }
});

test("an older response cannot overwrite a newer sensor report", async () => {
    const app = loadDashboard();
    await settle();
    app.change("sensor", sensorB);
    assert.equal(app.state().report, null);
    assert.equal(app.requests[1].path, "/api/weather?sensor_id=garden-east");
    const body = report(sensorB);
    app.requests[1].respond(body);
    await settle();
    app.requests[0].respond(report(sensorA));
    await settle();
    assert.equal(app.state().report, body);
    assert.equal(app.element("weather-status").textContent, "Partial");
});

test("rapid A-B-A switching serializes A requests and discards the original A result", async () => {
    const app = loadDashboard();
    await settle();
    app.change("sensor", sensorB);
    app.change("sensor", sensorA);
    await app.intervals.get(60000)();
    assert.equal(app.requests.length, 2);

    app.requests[0].respond(report(sensorA));
    await settle();
    assert.equal(app.requests.length, 3);
    assert.equal(app.requests[2].path, app.requests[0].path);
    assert.equal(app.state().requestStatus, "loading");
    assert.equal(app.state().report, null);
    const body = report(sensorA);
    app.requests[2].respond(body);
    await settle();
    app.requests[1].fail();
    await settle();
    assert.equal(app.state().report, body);
    assert.equal(app.state().requestStatus, "success");
});

test("history range changes only refresh telemetry and discovery reconciles selection", async () => {
    const app = loadDashboard();
    await settle();
    app.change("hours", "6");
    await settle();
    assert.match(app.history.at(-1), /hours=6/);
    assert.equal(app.requests.length, 1);

    app.setSensors([sensors[1]]);
    await app.intervals.get(30000)();
    assert.equal(app.state().sensorId, sensorB);
    assert.equal(app.requests.length, 2);

    app.setSensors([]);
    await app.intervals.get(30000)();
    assert.equal(app.state().requestStatus, "idle");
    app.requests[1].respond(report(sensorB));
    await settle();
    await app.intervals.get(60000)();
    assert.equal(app.state().report, null);
    assert.equal(app.requests.length, 2);
    assert.equal(app.element("status").textContent, "No sensor data");
});

test("observation cards preserve zero and distinguish missing readings and discovery status", async () => {
    const app = loadDashboard();
    app.setSensors([{ ...sensors[0], temperature_f: 0, humidity: 0, pressure_hpa: 0,
        online: false, timestamp: "invalid" }]);
    await settle();
    for (const id of ["temperature", "humidity", "pressure"]) {
        assert.equal(app.element(id).textContent, "0.0");
        assert.equal(app.element(id).attributes.has("data-unavailable"), false);
    }
    assert.match(app.element("status").textContent, /^Offline/);
    assert.equal(app.element("updated").textContent, "Unavailable");

    app.requests[0].respond(report(sensorA));
    await settle();
    assert.match(app.element("status").textContent, /^Offline/);

    app.setSensors([{ sensor_id: sensorA, online: true,
        humidity: null, pressure_hpa: "1000" }]);
    await app.intervals.get(30000)();
    for (const id of ["temperature", "humidity", "pressure", "updated"]) {
        assert.equal(app.element(id).textContent, "Unavailable");
        assert.equal(app.element(id).attributes.has("data-unavailable"), true);
    }
    assert.equal(app.element("status").textContent, "Online");
});

test("weather availability uses report status independently of request success", async () => {
    for (const [status, label] of [
        ["ok", "Available"], ["partial", "Partial"], ["stale_data", "Stale data"],
        ["insufficient_data", "Insufficient data"], ["invalid_data", "Invalid data"],
        ["unavailable", "Unavailable"], ["disabled", "Disabled"],
        ["not_evaluated", "Not evaluated"], ["error", "Analysis failed"]
    ]) {
        const app = loadDashboard();
        await settle();
        const body = report(sensorA);
        body.metadata.status = status;
        app.requests[0].respond(body);
        await settle();
        assert.equal(app.element("weather-status").textContent, label);
    }
});

test("initial failure and stale retained reports have distinct status text", async () => {
    const app = loadDashboard();
    await settle();
    app.requests[0].fail();
    await settle();
    assert.equal(app.element("weather-status").textContent, "Retrieval failed");
    assert.equal(app.element("analysis-time").textContent, "Unavailable");

    app.intervals.get(60000)();
    const body = report(sensorA);
    body.metadata.status = "stale_data";
    app.requests[1].respond(body);
    await settle();
    assert.equal(app.element("weather-status").textContent, "Stale data");
    const analysisDisplay = app.element("analysis-time").textContent;

    app.intervals.get(60000)();
    app.requests[2].fail();
    await settle();
    assert.equal(app.element("weather-status").textContent,
        "Stale data · retained after failed refresh");
    assert.equal(app.element("analysis-time").textContent, analysisDisplay);

    app.change("sensor", sensorB);
    assert.equal(app.element("weather-status").textContent, "Loading…");
    assert.equal(app.element("analysis-time").textContent, "Unavailable");
    assert.equal(app.element("temperature").textContent, "Unavailable");
    assert.equal(app.charts[0].data.datasets[0].data.length, 0);
});

test("overview displays separate local observation and cached analysis times", async () => {
    const app = loadDashboard();
    await settle();
    const body = report(sensorA);
    app.requests[0].respond(body);
    await settle();
    const format = new Intl.DateTimeFormat(undefined, {
        year: "numeric", month: "short", day: "numeric", hour: "numeric",
        minute: "2-digit", second: "2-digit", timeZoneName: "shortOffset"
    });
    assert.equal(app.element("updated").textContent, format.format(observation * 1000));
    assert.equal(app.element("analysis-time").textContent, format.format(analysis * 1000));

    app.intervals.get(60000)();
    app.requests[1].respond(body);
    await settle();
    assert.equal(app.element("analysis-time").textContent, format.format(analysis * 1000));

    app.intervals.get(60000)();
    const invalidDate = report(sensorA);
    invalidDate.metadata.analysis_timestamp = Number.MAX_VALUE;
    app.requests[2].respond(invalidDate);
    await settle();
    assert.equal(app.element("analysis-time").textContent, "Unavailable");
});

test("a history failure preserves valid discovery measurements and weather polling", async () => {
    const app = loadDashboard();
    await settle();
    app.failHistory();
    await app.intervals.get(30000)();
    assert.equal(app.element("temperature").textContent, "60.0");
    assert.equal(app.element("status").textContent, "Online");
    assert.equal(app.charts[0].data.datasets[0].data.length, 0);
    app.requests[0].respond(report(sensorA));
    await settle();
    assert.equal(app.element("weather-status").textContent, "Partial");
    app.intervals.get(60000)();
    assert.equal(app.requests.length, 2);
});

test("discovered sensor labels are inserted as text and encoded in request URLs", async () => {
    const app = loadDashboard();
    const sensor_id = "<img src=x onerror=alert(1)>";
    app.setSensors([{ ...sensors[0], sensor_id }]);
    await settle();
    const option = app.element("sensor").options[0];
    assert.equal(option.textContent, sensor_id.toUpperCase());
    assert.equal(option.innerHTML, undefined);
    assert.equal(app.requests[0].path, "/api/weather?sensor_id=" + encodeURIComponent(sensor_id));
});

const thermodynamicValues = {
    observation_timestamp: observation - 60,
    dew_point_f: -8.24,
    dew_point_spread_f: 0,
    vapor_pressure_deficit_kpa: 0,
    actual_vapor_pressure_hpa: 16.26,
    saturation_vapor_pressure_hpa: 24.84
};
const thermodynamicIds = [
    "dew-point", "dew-point-spread", "vapor-pressure-deficit",
    "actual-vapor-pressure", "saturation-vapor-pressure"
];

test("thermodynamics displays backend values and cached source observation in a partial report", async () => {
    const app = loadDashboard();
    await settle();
    assert.equal(app.element("thermodynamics-status").textContent, "Loading…");
    const body = report(sensorA);
    body.thermodynamics = section("ok", thermodynamicValues);
    app.requests[0].respond(body);
    await settle();
    assert.equal(app.element("thermodynamics-status").textContent, "Available");
    assert.deepEqual(thermodynamicIds.map(id => app.element(id).textContent),
        ["-8.2", "0.0", "0.00", "16.3", "24.8"]);

    const timestamp = app.element("thermodynamics-observation");
    assert.equal(timestamp.textContent, new Intl.DateTimeFormat(undefined, {
        year: "numeric", month: "short", day: "numeric", hour: "numeric",
        minute: "2-digit", second: "2-digit", timeZoneName: "shortOffset"
    }).format(thermodynamicValues.observation_timestamp * 1000));
    const sourceTime = timestamp.textContent;
    assert.notEqual(sourceTime, app.element("updated").textContent);
    assert.notEqual(sourceTime, app.element("analysis-time").textContent);

    await app.intervals.get(30000)();
    assert.equal(app.requests.length, 1);
    app.intervals.get(60000)();
    assert.match(app.element("thermodynamics-status").textContent, /refreshing/);
    app.requests[1].respond(body);
    await settle();
    assert.equal(timestamp.textContent, sourceTime);
});

test("partial thermodynamics preserves zero while suppressing missing and malformed fields", async () => {
    const app = loadDashboard();
    await settle();
    const body = report(sensorA);
    body.thermodynamics = section("partial", {
        dew_point_f: 0,
        dew_point_spread_f: null,
        vapor_pressure_deficit_kpa: "0.85",
        actual_vapor_pressure_hpa: Infinity,
        observation_timestamp: null
    });
    app.requests[0].respond(body);
    await settle();
    assert.equal(app.element("thermodynamics-status").textContent, "Partial");
    assert.equal(app.element("dew-point").textContent, "0.0");
    assert.equal(app.element("dew-point").attributes.has("data-unavailable"), false);
    for (const id of [...thermodynamicIds.slice(1), "thermodynamics-observation"]) {
        assert.equal(app.element(id).textContent, "Unavailable");
        assert.equal(app.element(id).attributes.has("data-unavailable"), true);
    }
});

test("unusable thermodynamics statuses suppress every measurement", async () => {
    for (const [status, label] of [
        ["insufficient_data", "Insufficient data"], ["invalid_data", "Invalid data"],
        ["unavailable", "Unavailable"], ["disabled", "Disabled"],
        ["not_evaluated", "Not evaluated"], ["error", "Analysis failed"]
    ]) {
        const app = loadDashboard();
        await settle();
        const body = report(sensorA);
        body.metadata.status = "ok";
        body.thermodynamics = section(status, thermodynamicValues);
        app.requests[0].respond(body);
        await settle();
        assert.equal(app.element("thermodynamics-status").textContent, label);
        for (const id of thermodynamicIds) {
            assert.equal(app.element(id).textContent, "Unavailable");
        }
    }
});

test("thermodynamics distinguishes initial failure, retained results and stale retained reports", async () => {
    const app = loadDashboard();
    await settle();
    app.requests[0].fail();
    await settle();
    assert.match(app.element("thermodynamics-status").textContent, /Unavailable.*retrieval failed/);
    assert.equal(app.element("temperature").textContent, "60.0");

    for (const [status, data, label, value] of [
        ["ok", thermodynamicValues, "Available", "-8.2"],
        ["stale_data", thermodynamicValues, "Stale data", "-8.2"],
        ["stale_data", null, "Stale data · no measurements available", "Unavailable"]
    ]) {
        app.intervals.get(60000)();
        const body = report(sensorA);
        body.thermodynamics = section(status, data);
        app.requests.at(-1).respond(body);
        await settle();
        assert.equal(app.element("thermodynamics-status").textContent, label);
        app.intervals.get(60000)();
        app.requests.at(-1).fail();
        await settle();
        assert.equal(app.element("thermodynamics-status").textContent,
            label + " · retained report after failed refresh");
        assert.equal(app.element("dew-point").textContent, value);
    }
});

test("sensor switch clears thermodynamics and rejects an older sensor response", async () => {
    const app = loadDashboard();
    await settle();
    const bodyA = report(sensorA);
    bodyA.thermodynamics = section("ok", thermodynamicValues);
    app.requests[0].respond(bodyA);
    await settle();
    assert.equal(app.element("dew-point").textContent, "-8.2");
    app.intervals.get(60000)();
    app.change("sensor", sensorB);
    assert.equal(app.element("thermodynamics-status").textContent, "Loading…");
    assert.equal(app.element("dew-point").textContent, "Unavailable");
    assert.equal(app.element("thermodynamics-observation").textContent, "Unavailable");
    const bodyB = report(sensorB);
    bodyB.thermodynamics = section("ok", { dew_point_f: 51.2 });
    app.requests[2].respond(bodyB);
    await settle();
    app.requests[1].respond(bodyA);
    await settle();
    assert.equal(app.element("dew-point").textContent, "51.2");
    assert.equal(app.requests.length, 3);
});

test("pressure and forecast render backend values and distinguish their tendencies", async () => {
    const app = loadDashboard();
    await settle();
    const body = report(sensorA);
    body.pressure_intelligence = section("partial", {
        sea_level_pressure_hpa: 1019.2,
        elevation_m: 0,
        observation_timestamp: observation,
        trend_pressure_basis: "station_pressure",
        windows: {
            "1h": { status: "ok", data_valid: true, slope_hpa_hr: 0, tendency: "steady" },
            "3h": { status: "ok", data_valid: true, slope_hpa_hr: -0.12, tendency: "steady" },
            "6h": { status: "insufficient_data", data_valid: false, slope_hpa_hr: -0.31, tendency: "falling" },
            "12h": { status: "ok", data_valid: true, slope_hpa_hr: -0.42, tendency: "falling" },
            "24h": { status: "ok", data_valid: true, slope_hpa_hr: 0.3, tendency: "rising" }
        }
    });
    body.forecast = {
        ...section("ok", {
            model: "Zambretti", forecast_code: "B", forecast: "Generally fair weather",
            forecast_tendency: "falling", pressure_tendency: "steady",
            sea_level_pressure_hpa: 1019.2, pressure_slope_hpa_hr: -0.12,
            pressure_window_hours: 3, pressure_sample_count: 37,
            trend_pressure_basis: "station_pressure", observation_timestamp: observation,
            forecast_timestamp: analysis, tide_compensation_applied: false
        }),
        experimental: true
    };
    app.requests[0].respond(body);
    await settle();

    for (const [id, expected] of Object.entries({
        "sea-level-pressure": "1019.2",
        "pressure-elevation": "0 m",
        "pressure-tendency": "→ Steady",
        "pressure-rate": "-0.12 hPa/hr",
        "pressure-1h-rate": "0.00",
        "pressure-6h-rate": "Unavailable",
        "pressure-6h-tendency": "Unavailable",
        "pressure-6h-status": "Insufficient history",
        "pressure-12h-tendency": "↓ Falling",
        "pressure-24h-rate": "+0.30",
        "pressure-analysis-status": "Partial",
        "forecast-status": "Available",
        "forecast-description": "Generally fair weather",
        "forecast-model": "Zambretti",
        "forecast-code": "B",
        "forecast-pressure": "1019.2 hPa",
        "forecast-slope": "-0.12 hPa/hr",
        "forecast-tendency": "Falling",
        "forecast-pressure-tendency": "Steady",
        "forecast-window": "3 hours",
        "forecast-sample-count": "37",
        "forecast-trend-basis": "Station pressure",
        "forecast-tide": "Not applied"
    })) {
        assert.equal(app.element(id).textContent, expected, id);
    }
    assert.equal(app.element("forecast-observation").textContent,
        app.element("pressure-observation").textContent);
    assert.notEqual(app.element("forecast-generated").textContent,
        app.element("forecast-observation").textContent);
});

test("pressure and forecast label stale and retained data, then clear on sensor switch", async () => {
    const app = loadDashboard();
    await settle();
    const body = report(sensorA);
    body.pressure_intelligence = section("stale_data", {
        observation_timestamp: observation,
        windows: { "3h": { data_valid: false } }
    });
    body.forecast = { ...section("stale_data"), experimental: true };
    app.requests[0].respond(body);
    await settle();

    assert.equal(app.element("sea-level-pressure").textContent, "Unavailable");
    assert.equal(app.element("forecast-tide").textContent, "Unavailable");
    assert.equal(app.element("forecast-status").textContent, "Stale data");
    const source = app.element("pressure-observation").textContent;
    assert.notEqual(source, "Unavailable");

    const refresh = app.intervals.get(60000)();
    app.requests[1].fail();
    await refresh;
    await settle();
    for (const id of ["pressure-analysis-status", "forecast-status"]) {
        assert.match(app.element(id).textContent, /^Stale data · retained report/);
    }
    assert.equal(app.element("pressure-observation").textContent, source);

    app.change("sensor", sensorB);
    assert.equal(app.element("pressure-observation").textContent, "Unavailable");
    assert.equal(app.element("forecast-status").textContent, "Loading…");
    app.requests[2].respond(report(sensorB));
    await settle();
    assert.equal(app.element("forecast-status").textContent, "Insufficient data");
    assert.equal(app.element("forecast-generated").textContent, "Unavailable");
});

test("pressure rows preserve backend classifications and report individual validity", async () => {
    const app = loadDashboard();
    await settle();
    const body = report(sensorA);
    const windows = {
        "1h": { status: "ok", data_valid: true, slope_hpa_hr: 0.73, tendency: "rapidly_rising" },
        "3h": { status: "ok", data_valid: true, slope_hpa_hr: -0.52, tendency: "rapidly_falling" },
        "6h": { status: "stale_data", data_valid: true, slope_hpa_hr: -0.31, tendency: "falling" },
        "12h": { status: "invalid_data", data_valid: false, slope_hpa_hr: -0.3 },
        "24h": { status: "ok", data_valid: true, slope_hpa_hr: "0.25", tendency: "unknown" }
    };
    body.pressure_intelligence = section("partial", {
        sea_level_pressure_hpa: Infinity, elevation_m: null, windows
    });
    app.requests[0].respond(body);
    await settle();

    assert.equal(app.element("pressure-analysis-status").textContent, "Partial");
    assert.equal(app.element("forecast-status").textContent, "Insufficient data");
    assert.equal(app.element("sea-level-pressure").textContent, "Unavailable");
    assert.equal(app.element("pressure-elevation").textContent, "Unavailable");
    assert.equal(app.element("pressure-tendency").textContent, "↓↓ Rapidly falling");
    assert.ok(app.element("pressure-tendency").attributes.has("data-rapid"));
    assert.equal(app.element("pressure-1h-tendency").textContent, "↑↑ Rapidly rising");
    assert.ok(app.element("pressure-1h-tendency").attributes.has("data-rapid"));
    assert.equal(app.element("pressure-6h-rate").textContent, "Unavailable");
    assert.equal(app.element("pressure-6h-status").textContent, "Stale data");
    assert.equal(app.element("pressure-12h-status").textContent, "Invalid data");
    assert.equal(app.element("pressure-24h-rate").textContent, "Unavailable");
    assert.equal(app.element("pressure-24h-tendency").textContent, "Unavailable");
});

test("forecast renders literal backend text and keeps cached timestamps across retrievals", async () => {
    const app = loadDashboard();
    await settle();
    assert.equal(app.element("forecast-status").textContent, "Loading…");
    app.requests[0].fail();
    await settle();
    assert.equal(app.element("forecast-status").textContent, "Unavailable · retrieval failed");

    const body = report(sensorA);
    const forecast = "<strong>Local outlook</strong>";
    body.forecast = section("ok", {
        forecast, forecast_timestamp: analysis, observation_timestamp: observation
    });
    const refresh = app.intervals.get(60000);
    refresh();
    app.requests[1].respond(body);
    await settle();
    assert.equal(app.element("forecast-description").textContent, forecast);
    assert.equal(app.element("forecast-description").innerHTML, undefined);
    assert.equal(app.element("forecast-tide").textContent, "Unavailable");
    const generated = app.element("forecast-generated").textContent;
    assert.notEqual(generated, "Unavailable");

    refresh();
    app.requests[2].respond(structuredClone(body));
    await settle();
    assert.equal(app.element("forecast-generated").textContent, generated);
    assert.equal(app.requests.length, 3);
});

test("pressure and forecast rendering errors do not block other panels", async t => {
    for (const [broken, surviving, expected] of [
        ["sea-level-pressure", "forecast-description", "Fair weather"],
        ["forecast-description", "sea-level-pressure", "1019.2"]
    ]) {
        await t.test(broken, async () => {
            const app = loadDashboard();
            await settle();
            Object.defineProperty(app.element(broken), "textContent", {
                set() { throw new Error("Simulated rendering failure"); }
            });
            const body = report(sensorA);
            body.pressure_intelligence = section("ok", { sea_level_pressure_hpa: 1019.2 });
            body.forecast = section("ok", { forecast: "Fair weather" });
            body.thermodynamics = section("ok", { dew_point_f: 50 });
            app.requests[0].respond(body);
            await settle();
            assert.equal(app.element(surviving).textContent, expected);
            assert.equal(app.element("dew-point").textContent, "50.0");
            assert.equal(app.element("weather-status").textContent, "Partial");
        });
    }
});

test("out-of-order weather responses never publish previous pressure or forecast values", async () => {
    const app = loadDashboard();
    await settle();
    app.change("sensor", sensorB);
    const newer = report(sensorB);
    newer.pressure_intelligence = section("ok", { sea_level_pressure_hpa: 1012 });
    newer.forecast = section("ok", { forecast: "New sensor outlook" });
    app.requests[1].respond(newer);
    await settle();

    const older = report(sensorA);
    older.pressure_intelligence = section("ok", { sea_level_pressure_hpa: 1020 });
    older.forecast = section("ok", { forecast: "Previous sensor outlook" });
    app.requests[0].respond(older);
    await settle();
    assert.equal(app.element("sea-level-pressure").textContent, "1012.0");
    assert.equal(app.element("forecast-description").textContent, "New sensor outlook");
});

function riskReport(sensorId, status = "ok", overrides = {}) {
    const body = report(sensorId);
    body.environmental_risks = {
        ...section(status, {
            observation_timestamp: observation - 600,
            assessment_basis: "current_observation",
            fog: { risk: "high", dew_point_f: -4.5, spread_f: 1.2 },
            condensation: { risk: "elevated", relative_humidity: 92.6,
                dew_point_spread_c: 1.25, near_saturation_alert: false },
            ...overrides
        }),
        experimental: true
    };
    return body;
}

test("risk cards label every backend classification with its severity", async () => {
    const cases = [
        ["low", "Low", "good", "low", "Low", "good"],
        ["elevated", "Elevated", "elevated", "moderate", "Moderate", "warning"],
        ["high", "High", "error", "elevated", "Elevated", "elevated"],
        ["near_saturation", "Near saturation", "error", "high", "High", "error"]
    ];
    const app = loadDashboard();
    await settle();
    for (const [index, [fog, fogLabel, fogTone, condensation, label, tone]] of cases.entries()) {
        if (index) app.intervals.get(60000)();
        app.requests[index].respond(riskReport(sensorA, "ok", {
            fog: { risk: fog },
            condensation: { risk: condensation }
        }));
        await settle();
        assert.equal(app.element("fog-risk").textContent, fogLabel);
        assert.equal(app.element("fog-risk").dataset.tone, fogTone);
        assert.equal(app.element("condensation-risk").textContent, label);
        assert.equal(app.element("condensation-risk").dataset.tone, tone);
        assert.equal(app.element("near-saturation").textContent, "Unavailable");
    }
});

test("risk measurements and cached observation provenance come from the assessment", async () => {
    const app = loadDashboard();
    await settle();
    const body = riskReport(sensorA);
    app.requests[0].respond(body);
    await settle();
    const expectedTime = new Intl.DateTimeFormat(undefined, {
        year: "numeric", month: "short", day: "numeric", hour: "numeric",
        minute: "2-digit", second: "2-digit", timeZoneName: "shortOffset"
    }).format((observation - 600) * 1000);
    assert.equal(app.element("weather-status").textContent, "Partial");
    assert.equal(app.element("risk-status").textContent, "Available");
    assert.equal(app.element("risk-observation").textContent, expectedTime);
    assert.equal(app.element("fog-dew-point").textContent, "-4.5 °F");
    assert.equal(app.element("fog-spread").textContent, "1.2 °F");
    assert.equal(app.element("condensation-humidity").textContent, "92.6%");
    assert.equal(app.element("condensation-spread").textContent, "2.3 °F");
    assert.equal(app.element("near-saturation").textContent, "No near-saturation alert");
    assert.match(app.element("risk-basis").textContent, /source observation/);
    app.intervals.get(60000)();
    app.requests[1].respond(body);
    await settle();
    assert.equal(app.element("risk-observation").textContent, expectedTime);
});

test("partial risk results preserve zeros and handle malformed fields independently", async () => {
    const app = loadDashboard();
    await settle();
    app.requests[0].respond(riskReport(sensorA, "partial", {
        assessment_basis: "<img src=x>",
        fog: { risk: "<img src=x>", dew_point_f: 0, spread_f: Infinity },
        condensation: { risk: "high", relative_humidity: 0,
            dew_point_spread_c: 0, near_saturation_alert: true }
    }));
    await settle();
    assert.equal(app.element("risk-status").textContent, "Partial");
    assert.equal(app.element("fog-risk").textContent, "Unavailable");
    assert.equal(app.element("fog-risk").dataset.tone, "neutral");
    assert.equal(app.element("risk-basis").textContent, "Assessment basis unavailable");
    assert.equal(app.element("fog-dew-point").textContent, "0.0 °F");
    assert.equal(app.element("fog-spread").textContent, "Unavailable");
    assert.equal(app.element("condensation-risk").textContent, "High");
    assert.equal(app.element("condensation-humidity").textContent, "0.0%");
    assert.equal(app.element("condensation-spread").textContent, "0.0 °F");
    assert.equal(app.element("near-saturation").textContent, "Near-saturation alert");

    app.intervals.get(60000)();
    app.requests[1].respond(riskReport(sensorA, "partial", {
        fog: { risk: "moderate", dew_point_f: null, spread_f: 0 },
        condensation: { risk: "near_saturation", relative_humidity: "0",
            dew_point_spread_c: NaN, near_saturation_alert: "false" }
    }));
    await settle();
    for (const id of ["fog-risk", "fog-dew-point", "condensation-risk",
        "condensation-humidity", "condensation-spread", "near-saturation"]) {
        assert.equal(app.element(id).textContent, "Unavailable", id);
    }
    assert.equal(app.element("fog-spread").textContent, "0.0 °F");
});

test("environmental analysis displays all section statuses and distinguishes initial failure", async () => {
    const app = loadDashboard();
    await settle();
    assert.equal(app.element("risk-status").textContent, "Loading…");
    app.requests[0].fail();
    await settle();
    assert.equal(app.element("risk-status").textContent, "Unavailable · retrieval failed");
    const cases = {
        not_evaluated: "Not evaluated", ok: "Available", partial: "Partial",
        insufficient_data: "Insufficient data", invalid_data: "Invalid data",
        stale_data: "Stale data · past assessment", unavailable: "Unavailable",
        disabled: "Disabled", error: "Analysis failed"
    };
    for (const [index, [status, label]] of Object.entries(cases).entries()) {
        app.intervals.get(60000)();
        app.requests[index + 1].respond(riskReport(sensorA, status));
        await settle();
        assert.equal(app.element("risk-status").textContent, label, status);
        const usable = ["ok", "partial", "stale_data"].includes(status);
        assert.equal(app.element("fog-risk").textContent, usable ? "High" : "Unavailable", status);
    }
});

test("risk refresh failure preserves values and stale status together", async () => {
    const app = loadDashboard();
    await settle();
    for (const [index, [status, label]] of [
        ["ok", "Available"], ["stale_data", "Stale data · past assessment"]
    ].entries()) {
        if (index) app.intervals.get(60000)();
        app.requests[index * 2].respond(riskReport(sensorA, status));
        await settle();
        const sourceTime = app.element("risk-observation").textContent;
        app.intervals.get(60000)();
        app.requests[index * 2 + 1].fail();
        await settle();
        assert.equal(app.element("risk-status").textContent,
            label + " · retained report after failed refresh");
        assert.equal(app.element("risk-observation").textContent, sourceTime);
        assert.equal(app.element("fog-risk").textContent, "High");
    }
});

test("sensor switching clears risks immediately and discards previous-sensor responses", async () => {
    const app = loadDashboard();
    await settle();
    app.requests[0].respond(riskReport(sensorA));
    await settle();
    app.intervals.get(60000)();
    app.change("sensor", sensorB);
    assert.equal(app.element("fog-risk").textContent, "Unavailable");
    assert.equal(app.element("condensation-risk").textContent, "Unavailable");
    assert.equal(app.element("risk-observation").textContent, "Unavailable");
    assert.equal(app.element("risk-status").textContent, "Loading…");
    app.requests[2].respond(riskReport(sensorB, "partial", { fog: { risk: "low" } }));
    await settle();
    app.requests[1].respond(riskReport(sensorA));
    await settle();
    assert.equal(app.element("fog-risk").textContent, "Low");
    assert.equal(app.element("risk-status").textContent, "Partial");
});

test("risk rendering failures are isolated from neighboring cards and telemetry", async () => {
    const app = loadDashboard();
    await settle();
    Object.defineProperty(app.element("fog-risk"), "textContent", {
        set() { throw new Error("fog rendering failed"); }
    });
    const body = riskReport(sensorA, "partial", { fog: null });
    body.thermodynamics = section("ok", { dew_point_f: 38 });
    body.pressure_intelligence = section("ok", { sea_level_pressure_hpa: 1010 });
    body.forecast = section("ok", { forecast: "Fair" });
    app.requests[0].respond(body);
    await settle();
    assert.equal(app.element("risk-status").textContent, "Partial");
    assert.equal(app.element("condensation-risk").textContent, "Elevated");
    assert.equal(app.element("near-saturation").textContent, "No near-saturation alert");
    assert.equal(app.element("dew-point").textContent, "38.0");
    assert.equal(app.element("sea-level-pressure").textContent, "1010.0");
    assert.equal(app.element("forecast-description").textContent, "Fair");
    assert.equal(app.element("temperature").textContent, "60.0");
    assert.equal(app.charts.length, 3);
});

const disturbanceKeys = [
    "rapid_pressure_fall", "rapid_pressure_rise", "rapid_cooling", "rapid_humidity_rise"
];

function disturbanceReport(sensorId, status = "ok", overrides = {}) {
    const body = riskReport(sensorId);
    body.atmospheric_dynamics = {
        ...section(status, {
            analysis_timestamp: analysis,
            observation_timestamp: observation - 300,
            observation_age_seconds: 360,
            window_hours: 0.5,
            sample_count: 7,
            source_status: "ok",
            data_valid: true,
            pressure_basis: "station_pressure",
            classification: "no_rapid_change",
            indicators: [],
            analysis: {
                pressure_slope_hpa_hr: -0.42,
                temperature_slope_f_hr: 0,
                humidity_slope_pct_hr: 1.24
            },
            tide_compensation_applied: false,
            ...overrides
        }),
        experimental: true
    };
    return body;
}

test("disturbance classifications and indicators come from the section, independently of the rates", async () => {
    const cases = [
        ["no_rapid_change", "No rapid atmospheric change detected", "good", []],
        ["rapid_pressure_decline", "Rapid atmospheric pressure decline", "warning", [disturbanceKeys[0]]],
        ["rapid_environmental_change", "Rapid environmental change detected", "warning", [disturbanceKeys[2]]],
        ["possible_outflow_or_front", "Possible outflow or frontal passage", "warning", disturbanceKeys.slice(1)]
    ];
    const app = loadDashboard();
    await settle();
    for (const [index, [classification, label, tone, indicators]] of cases.entries()) {
        if (index) app.intervals.get(60000)();
        app.requests[index].respond(disturbanceReport(sensorA, "ok", { classification, indicators }));
        await settle();
        assert.equal(app.element("weather-status").textContent, "Partial");
        assert.equal(app.element("disturbance-status").textContent, "Available");
        assert.equal(app.element("disturbance-classification").textContent, label);
        assert.equal(app.element("disturbance-classification").dataset.tone, tone);
        assert.equal(app.element("disturbance-pressure-rate").textContent, "-0.42");
        assert.equal(app.element("disturbance-temperature-rate").textContent, "0.0");
        assert.equal(app.element("disturbance-humidity-rate").textContent, "+1.2");
        assert.equal(app.element("disturbance-window").textContent, "30 minutes");
        assert.equal(app.element("disturbance-samples").textContent, 7);
        assert.equal(app.element("disturbance-basis").textContent, "Station pressure");
        assert.equal(app.element("disturbance-tide").textContent, "Not applied");
        for (const key of disturbanceKeys) {
            const detected = indicators.includes(key);
            assert.equal(app.element("disturbance-" + key).textContent, detected ? "Detected" : "Not detected");
            assert.equal(app.element("disturbance-" + key).dataset.tone, detected ? "warning" : "neutral");
        }
    }
});

test("partial disturbance results preserve valid fields and reject malformed values", async () => {
    const app = loadDashboard();
    await settle();
    app.requests[0].respond(disturbanceReport(sensorA, "partial", {
        classification: "<img src=x>",
        analysis: {
            pressure_slope_hpa_hr: 0, temperature_slope_f_hr: Infinity, humidity_slope_pct_hr: "0"
        },
        indicators: ["rapid_cooling"],
        window_hours: 0.625,
        sample_count: 0,
        pressure_basis: "sea_level_pressure",
        tide_compensation_applied: true
    }));
    await settle();
    assert.equal(app.element("disturbance-status").textContent, "Partial");
    assert.equal(app.element("disturbance-classification").dataset.tone, "neutral");
    assert.equal(app.element("disturbance-classification").textContent, "Unavailable");
    assert.equal(app.element("disturbance-pressure-rate").textContent, "0.00");
    assert.equal(app.element("disturbance-temperature-rate").textContent, "Unavailable");
    assert.equal(app.element("disturbance-humidity-rate").textContent, "Unavailable");
    assert.equal(app.element("disturbance-window").textContent, "37.5 minutes");
    assert.equal(app.element("disturbance-samples").textContent, 0);
    assert.equal(app.element("disturbance-basis").textContent, "Calculated sea-level pressure");
    assert.equal(app.element("disturbance-tide").textContent, "Applied");
    assert.equal(app.element("disturbance-rapid_cooling").textContent, "Detected");
    assert.equal(app.element("disturbance-rapid_pressure_rise").textContent, "Unavailable");

    app.intervals.get(60000)();
    app.requests[1].respond(disturbanceReport(sensorA, "ok", {
        classification: null,
        analysis: { temperature_slope_f_hr: -7.25, humidity_slope_pct_hr: 0 },
        indicators: ["rapid_cooling", { name: "rapid_pressure_rise" }],
        window_hours: NaN, sample_count: -1, pressure_basis: [], tide_compensation_applied: "false",
        observation_timestamp: null
    }));
    await settle();
    assert.equal(app.element("disturbance-temperature-rate").textContent, "-7.3");
    assert.equal(app.element("disturbance-humidity-rate").textContent, "0.0");
    for (const field of ["classification", "pressure-rate", "window", "samples", "basis", "tide",
        "observation", ...disturbanceKeys]) {
        assert.equal(app.element("disturbance-" + field).textContent, "Unavailable", field);
    }
});

test("disturbance status covers the section lifecycle and gates invalid assessments", async () => {
    const app = loadDashboard();
    await settle();
    assert.equal(app.element("disturbance-status").textContent, "Loading…");
    app.requests[0].fail();
    await settle();
    assert.equal(app.element("disturbance-status").textContent, "Unavailable · retrieval failed");

    const cases = {
        not_evaluated: "Not evaluated", ok: "Available", partial: "Partial",
        insufficient_data: "Insufficient data", invalid_data: "Invalid data",
        stale_data: "Stale data · no valid analysis available", unavailable: "Unavailable",
        disabled: "Disabled", error: "Analysis failed"
    };
    for (const [index, [status, label]] of Object.entries(cases).entries()) {
        const valid = ["ok", "partial"].includes(status);
        app.intervals.get(60000)();
        const body = disturbanceReport(sensorA, status, { data_valid: valid });
        if (status === "stale_data") body.atmospheric_dynamics.data = null;
        app.requests[index + 1].respond(body);
        await settle();
        assert.equal(app.element("disturbance-status").textContent, label, status);
        assert.equal(app.element("disturbance-pressure-rate").textContent, valid ? "-0.42" : "Unavailable", status);
        assert.equal(app.element("disturbance-rapid_pressure_fall").textContent,
            status === "ok" ? "Not detected" : "Unavailable", status);
    }

    for (const [index, data_valid] of [false, null, undefined, "true"].entries()) {
        app.intervals.get(60000)();
        app.requests[10 + index].respond(disturbanceReport(sensorA, "ok", { data_valid }));
        await settle();
        assert.equal(app.element("disturbance-status").textContent, "Unavailable");
        assert.equal(app.element("disturbance-classification").textContent, "Unavailable");
        assert.equal(app.element("disturbance-samples").textContent, 7);
    }
});

test("disturbance provenance survives cached and failed refreshes while stale results read as past", async () => {
    const app = loadDashboard();
    await settle();
    const body = disturbanceReport(sensorA, "stale_data", {
        classification: "rapid_pressure_decline",
        indicators: ["rapid_pressure_fall"]
    });
    const expectedTime = new Intl.DateTimeFormat(undefined, {
        year: "numeric", month: "short", day: "numeric", hour: "numeric",
        minute: "2-digit", second: "2-digit", timeZoneName: "shortOffset"
    }).format((observation - 300) * 1000);
    app.requests[0].respond(body);
    await settle();
    assert.equal(app.element("disturbance-observation").textContent, expectedTime);
    assert.equal(app.element("disturbance-classification").textContent, "Past analysis · Rapid atmospheric pressure decline");
    assert.equal(app.element("disturbance-classification").dataset.tone, "neutral");
    assert.equal(app.element("disturbance-rapid_pressure_fall").textContent, "Previously detected");

    app.intervals.get(60000)();
    app.requests[1].respond(body);
    await settle();
    assert.equal(app.element("disturbance-observation").textContent, expectedTime);
    app.intervals.get(60000)();
    app.requests[2].fail();
    await settle();
    assert.equal(app.element("disturbance-status").textContent,
        "Stale data · past analysis · retained report after failed refresh");
    assert.equal(app.element("disturbance-observation").textContent, expectedTime);
    assert.equal(app.element("disturbance-pressure-rate").textContent, "-0.42");
});

test("a failed disturbance refresh retains the last available assessment", async () => {
    const app = loadDashboard();
    await settle();
    app.requests[0].respond(disturbanceReport(sensorA));
    await settle();
    const sourceTime = app.element("disturbance-observation").textContent;
    app.intervals.get(60000)();
    assert.equal(app.element("disturbance-status").textContent, "Available · refreshing");
    app.requests[1].fail();
    await settle();
    assert.equal(app.element("disturbance-status").textContent,
        "Available · retained report after failed refresh");
    assert.equal(app.element("disturbance-classification").textContent,
        "No rapid atmospheric change detected");
    assert.equal(app.element("disturbance-observation").textContent, sourceTime);
});

test("disturbance values clear on selection and ignore late responses for a previous sensor", async () => {
    const app = loadDashboard();
    await settle();
    app.requests[0].respond(disturbanceReport(sensorA));
    await settle();
    app.intervals.get(60000)();
    app.change("sensor", sensorB);
    assert.equal(app.element("disturbance-status").textContent, "Loading…");
    for (const field of ["classification", "pressure-rate", "observation", ...disturbanceKeys]) {
        assert.equal(app.element("disturbance-" + field).textContent, "Unavailable", field);
    }
    app.requests[2].respond(disturbanceReport(sensorB, "ok", {
        classification: "rapid_pressure_decline", indicators: ["rapid_pressure_fall"]
    }));
    await settle();
    app.requests[1].respond(disturbanceReport(sensorA));
    await settle();
    assert.equal(app.requests.length, 3);
    assert.equal(app.element("disturbance-classification").textContent, "Rapid atmospheric pressure decline");
    assert.equal(app.element("disturbance-rapid_pressure_fall").textContent, "Detected");
});

test("a disturbance rendering exception leaves neighboring sections and charts functional", async () => {
    const app = loadDashboard();
    await settle();
    Object.defineProperty(app.element("disturbance-classification"), "textContent", {
        set() { throw new Error("disturbance rendering failed"); }
    });
    const body = disturbanceReport(sensorA);
    body.thermodynamics = section("ok", { dew_point_f: 38 });
    body.pressure_intelligence = section("ok", { sea_level_pressure_hpa: 1010 });
    body.forecast = section("ok", { forecast: "Fair" });
    app.requests[0].respond(body);
    await settle();
    assert.equal(app.element("fog-risk").textContent, "High");
    assert.equal(app.element("dew-point").textContent, "38.0");
    assert.equal(app.element("sea-level-pressure").textContent, "1010.0");
    assert.equal(app.element("forecast-description").textContent, "Fair");
    assert.equal(app.element("temperature").textContent, "60.0");
    app.change("hours", "6");
    await settle();
    assert.match(app.history.at(-1), /hours=6/);
    assert.equal(app.charts.length, 3);
});
