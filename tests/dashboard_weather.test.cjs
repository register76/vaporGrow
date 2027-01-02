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

function loadDashboard({ dependency = "available", constructionFailure, readings = [reading], transport } = {}) {
    const elements = new Map();
    const intervals = new Map();
    const requests = [];
    const timers = new Map();
    const history = [];
    const charts = [];
    let clock = retrievedAt;
    let sensorFetches = 0;
    let availableSensors = sensors;
    let telemetryAvailable = true;
    let historyAvailable = true;
    const scripts = [];
    const schedules = [];
    const errors = [];
    const constructionAttempts = [];
    const chartSrc = "/static/vendor/chartjs/chart.umd.min.js";

    class TestChart {
        static getChart(canvas) {
            return charts.find(chart => chart.canvas === canvas && !chart.destroyed);
        }
        constructor(canvas, config) {
            constructionAttempts.push(canvas.id);
            Object.assign(this, config);
            this.canvas = canvas;
            charts.push(this);
            if (constructionFailure?.(canvas.id)) throw new Error("construction fault");
        }
        update() {}
        destroy() { this.destroyed = true; }
    }

    function element(id) {
        if (!elements.has(id)) {
            elements.set(id, {
                id,
                value: id === "hours" ? "24" : "",
                textContent: id === "app-version" ? "v0.6-dev" : "",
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
        document: {
            getElementById: element,
            currentScript: { dataset: { chartSrc } },
            head: { appendChild(script) { scripts.push(script); } },
            createElement(tag) {
                if (tag === "script") return element(tag);
                return { children: [], appendChild(child) { this.children.push(child); } };
            }
        },
        console: { error(...args) { errors.push(args); } },
        Date: class extends Date {
            constructor(...args) {
                super(...(args.length ? args : [clock]));
            }
            static now() { return Date.parse(clock); }
        },
        setInterval(callback, ms) { schedules.push(ms); intervals.set(ms, callback); },
        AbortController,
        setTimeout(callback, ms) {
            const timer = Symbol();
            timers.set(timer, { callback, ms });
            return timer;
        },
        clearTimeout(timer) { timers.delete(timer); },
        async fetch(path, { signal }) {
            const override = transport?.(path, signal);
            if (override !== undefined) return override;
            if (path === "/api/sensors") {
                sensorFetches++;
                return { ok: telemetryAvailable, json: async () => availableSensors };
            }
            if (path.startsWith("/api/history?")) {
                history.push(path);
                return { ok: historyAvailable, json: async () => readings };
            }
            assert.match(path, /^\/api\/weather\?sensor_id=/);
            return new Promise(resolve => {
                requests.push({
                    path, signal,
                    respond(body) { resolve({ ok: true, json: async () => body }); },
                    fail() { resolve({ ok: false, status: 503 }); }
                });
            });
        }
    });

    function finishDependency(result) {
        if (result === "available") context.Chart = TestChart;
        if (result === "invalid") context.Chart = function IncompleteChart() {
            assert.fail("Incomplete constructor should never be used");
        };
        scripts[0].listeners[result === "failed" ? "error" : "load"]();
    }

    vm.runInContext(dashboard, context);
    if (dependency !== "delayed") finishDependency(dependency);
    return {
        element, intervals, requests, history, charts, scripts, schedules, errors,
        constructionAttempts, finishDependency, timers,
        expire(ms) {
            const timer = [...timers.values()].find(timer => timer.ms === ms);
            assert.ok(timer, `Expected active ${ms} ms deadline`);
            timer.callback();
        },
        get sensorFetches() { return sensorFetches; },
        setClock(value) { clock = value; },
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
    assert.equal(app.state().error, "http");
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
    assert.equal(app.element("status").textContent, "Online");
    assert.equal(app.element("discovery-status").textContent, "Sensor discovery unavailable");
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
        body => { body.metadata.schema_version = "2.0.0"; },
        body => { body.metadata.sensor_id = sensorB; },
        body => { delete body.forecast; },
        body => { body.thermodynamics.data = 0; },
        body => { body.data_quality.status = "unknown"; }
    ];
    for (const mutate of invalid) {
        const app = loadDashboard();
        await settle();
        const body = report(sensorA);
        mutate(body);
        app.requests[0].respond(body);
        await settle();
        assert.equal(app.state().requestStatus, "error");
        assert.equal(app.state().error, "invalid");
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

test("rapid A-B-A switching aborts superseded requests and discards their results", async () => {
    const app = loadDashboard();
    await settle();
    app.change("sensor", sensorB);
    app.change("sensor", sensorA);
    await app.intervals.get(60000)();
    assert.equal(app.requests.length, 3);
    assert.equal(app.requests[0].signal.aborted, true);
    assert.equal(app.requests[1].signal.aborted, true);
    assert.equal(app.requests[2].signal.aborted, false);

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
    assert.equal(app.element("temperature").textContent, "60.0");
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
    assert.equal(app.charts[0].data.datasets[0].data.length, 1);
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
        assert.equal(app.element("disturbance-samples").textContent, "7");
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
    assert.equal(app.element("disturbance-samples").textContent, "0");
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
        assert.equal(app.element("disturbance-samples").textContent, "7");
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

function saturationReport(sensorId, status = "ok", data = {}, saturation = {}) {
    const body = disturbanceReport(sensorId);
    body.saturation_prediction = {
        ...section(status, {
            analysis_timestamp: analysis,
            observation_timestamp: observation - 300,
            observation_age_seconds: 360,
            window_hours: 0.625,
            minimum_samples: 10,
            sample_count: 12,
            source_status: "ok",
            data_quality: { data_valid: true, coverage_fraction: 0.9167 },
            prediction_reference: "latest_observation",
            estimated_saturation_timestamp: observation + 4200,
            saturation: {
                tendency: "approaching_saturation",
                prediction_status: "estimated",
                spread_f: 5.14,
                spread_slope_f_hr: -1.54,
                hours_to_saturation: 1.25,
                ...saturation
            },
            ...data
        }),
        experimental: true
    };
    return body;
}

const localSaturationTime = timestamp => new Intl.DateTimeFormat(undefined, {
    year: "numeric", month: "short", day: "numeric", hour: "numeric",
    minute: "2-digit", second: "2-digit", timeZoneName: "shortOffset"
}).format(timestamp * 1000);

async function deliverSaturation(app, body) {
    if (app.state().requestStatus !== "loading") app.intervals.get(60000)();
    app.requests.at(-1).respond(body);
    await settle();
}

test("saturation layout follows disturbances and precedes analytics with units and scientific context", () => {
    const html = readFileSync(join(__dirname, "../static/index.html"), "utf8");
    assert.match(html, /id="disturbance-heading"[\s\S]*?<\/section>\s*<section aria-labelledby="saturation-heading">/);
    assert.match(html, /id="saturation-heading"[\s\S]*?<\/section>\s*<\/section>\s*<section class="advanced-analytics" aria-labelledby="analytics-heading">/);
    assert.match(html, /saturation-spread" data-unavailable>Unavailable<\/span> <span class="measurement-unit">°F</);
    assert.match(html, /saturation-rate" data-unavailable>Unavailable<\/span> <span class="measurement-unit">°F\/hr</);
    assert.match(html, /6 hours \(model default\)/);
    assert.match(html, /Estimates are anchored to the source observation/);
    assert.match(html, /experimental linear projection extrapolates historical dew point spread.*temperature and humidity.*does not guarantee fog/);
});

test("saturation tendency, tone and outcome reflect independent backend fields", async () => {
    const app = loadDashboard();
    await settle();
    const cases = [
        ["approaching_saturation", "Approaching saturation", "warning", "estimated",
            "Saturation projected within the prediction horizon"],
        ["approaching_saturation", "Approaching saturation", "warning", "beyond_prediction_horizon",
            "No estimate within the prediction horizon"],
        ["moving_away_from_saturation", "Moving away from saturation", "good", "not_approaching",
            "No saturation estimate under the observed trend"],
        ["stable", "Stable dew point spread", "neutral", "already_saturated",
            "Saturation reached at the source observation"],
        ["approaching_saturation", "Approaching saturation", "warning", null, "Prediction unavailable"],
        [{}, "Unavailable", "neutral", "not_approaching", "No saturation estimate under the observed trend"],
        ["<img src=x>", "Unavailable", "neutral", "constructor", "Prediction unavailable"]
    ];
    for (const [tendency, label, tone, prediction_status, outcome] of cases) {
        const already = prediction_status === "already_saturated";
        const timestamp = already ? observation - 300 : observation + 4200;
        await deliverSaturation(app, saturationReport(sensorA, "ok", {
            estimated_saturation_timestamp: timestamp
        }, { tendency, prediction_status, hours_to_saturation: already ? 0 : 1.25 }));
        const get = field => app.element("saturation-" + field);
        const estimate = already || prediction_status === "estimated";
        assert.equal(get("tendency").textContent, label);
        assert.equal(get("tendency").dataset.tone, tone);
        assert.equal(get("outcome").textContent, outcome);
        assert.equal(get("duration").textContent, already ? "0 minutes" : estimate ? "1 hr 15 min" : "Unavailable");
        assert.equal(get("estimate").textContent, estimate ? localSaturationTime(timestamp) : "Unavailable");
        assert.equal(get("status").textContent, "Available");
        assert.equal(app.element("weather-status").textContent, "Partial");
    }
});

test("saturation duration rounds to whole minutes and rejects invalid estimates without reconstructing timestamps", async () => {
    const app = loadDashboard();
    await settle();
    const cases = [
        [0.3, "18 minutes"], [0.001, "Less than 1 minute"], [0.009, "1 minute"], [3.4, "3 hr 24 min"], [0.999, "1 hr"],
        [-1, "Unavailable"], [null, "Unavailable"], [undefined, "Unavailable"],
        ["0", "Unavailable"], [NaN, "Unavailable"], [Infinity, "Unavailable"]
    ];
    for (const [hours_to_saturation, expected] of cases) {
        await deliverSaturation(app, saturationReport(sensorA, "partial", {
            estimated_saturation_timestamp: null
        }, { hours_to_saturation }));
        assert.equal(app.element("saturation-duration").textContent, expected);
        assert.equal(app.element("saturation-estimate").textContent, "Unavailable");
    }
    await deliverSaturation(app, saturationReport(sensorA, "partial", { prediction_reference: "analysis" }));
    assert.equal(app.element("saturation-duration").textContent, "Unavailable");
    assert.equal(app.element("saturation-estimate").textContent, "Unavailable");
});

test("saturation support and measurements preserve valid values and convert Celsius differences", async () => {
    const app = loadDashboard();
    await settle();
    await deliverSaturation(app, saturationReport(sensorA));
    const read = field => app.element("saturation-" + field).textContent;
    assert.equal(read("spread"), "5.1");
    assert.equal(read("rate"), "-1.5");
    assert.equal(read("window"), "37.5 minutes");
    assert.equal(read("samples"), "12 (minimum 10)");
    assert.equal(read("coverage"), "92%");

    await deliverSaturation(app, saturationReport(sensorA, "partial", {
        sample_count: 0, minimum_samples: null,
        data_quality: { data_valid: true, coverage_fraction: 0 }
    }, { spread_f: undefined, spread_c: 0.01, spread_slope_f_hr: null, spread_slope_c_hr: 1 }));
    assert.equal(read("spread"), "0.0");
    assert.equal(read("outcome"), "Saturation projected within the prediction horizon");
    assert.equal(read("rate"), "+1.8");
    assert.equal(read("samples"), "0");
    assert.equal(read("coverage"), "0%");

    await deliverSaturation(app, saturationReport(sensorA, "partial", {}, {
        spread_f: null, spread_c: 2, spread_slope_f_hr: 0, spread_slope_c_hr: 2
    }));
    assert.equal(read("spread"), "3.6");
    assert.equal(read("rate"), "0.0");

    for (const coverage_fraction of [-0.1, 1.01, "0", null, undefined, Infinity]) {
        await deliverSaturation(app, saturationReport(sensorA, "partial", {
            window_hours: NaN, sample_count: -1, minimum_samples: "10",
            data_quality: { data_valid: true, coverage_fraction },
            observation_timestamp: "0", estimated_saturation_timestamp: Infinity
        }, { spread_f: -1, spread_slope_f_hr: Infinity }));
        for (const field of ["window", "samples", "coverage", "observation", "estimate", "spread", "rate"]) {
            assert.equal(read(field), "Unavailable", field);
        }
        assert.equal(read("duration"), "1 hr 15 min");
    }
});

test("saturation handles all analysis statuses and withholds historically invalid results", async () => {
    const app = loadDashboard();
    await settle();
    const read = field => app.element("saturation-" + field).textContent;
    assert.equal(read("status"), "Loading…");
    app.requests[0].fail();
    await settle();
    assert.equal(read("status"), "Unavailable · retrieval failed");
    const statuses = {
        not_evaluated: "Not evaluated", ok: "Available", partial: "Partial",
        insufficient_data: "Insufficient data", invalid_data: "Invalid data",
        stale_data: "Stale data · no valid analysis available", unavailable: "Unavailable",
        disabled: "Disabled", error: "Analysis failed"
    };
    for (const [status, label] of Object.entries(statuses)) {
        const body = saturationReport(sensorA, status);
        if (status === "stale_data") body.saturation_prediction.data = null;
        await deliverSaturation(app, body);
        assert.equal(read("status"), label);
        const visible = ["ok", "partial"].includes(status);
        assert.equal(read("tendency"), visible ? "Approaching saturation" : "Unavailable");
    }
    for (const data_valid of [false, null, undefined, "true"]) {
        await deliverSaturation(app, saturationReport(sensorA, "ok", {
            data_quality: { data_valid, coverage_fraction: 0.25 }
        }));
        assert.equal(read("status"), "Available · prediction unavailable");
        assert.equal(read("tendency"), "Unavailable");
        assert.equal(read("outcome"), "Prediction unavailable");
        assert.equal(read("rate"), "Unavailable");
        assert.equal(read("coverage"), "25%");
        assert.equal(read("samples"), "12 (minimum 10)");
    }
    await deliverSaturation(app, saturationReport(sensorA, "insufficient_data", {
        source_status: "insufficient_coverage"
    }));
    assert.equal(read("status"), "Insufficient data · insufficient historical coverage");
    assert.equal(read("duration"), "Unavailable");
});

test("cached and failed saturation refreshes preserve source and estimate timestamps even after the projection time", async () => {
    const app = loadDashboard();
    await settle();
    const read = field => app.element("saturation-" + field).textContent;
    for (const status of ["ok", "stale_data"]) {
        const body = saturationReport(sensorA, status);
        for (let retrieval = 0; retrieval < 2; retrieval++) {
            await deliverSaturation(app, body);
            assert.equal(read("estimate"), localSaturationTime(observation + 4200));
            assert.equal(read("observation"), localSaturationTime(observation - 300));
            assert.equal(read("duration"), "1 hr 15 min");
            assert.equal(read("outcome"), (status === "stale_data" ? "Past analysis · " : "") +
                "Saturation projected within the prediction horizon");
        }
        app.intervals.get(60000)();
        app.requests.at(-1).fail();
        await settle();
        assert.equal(read("status"), (status === "stale_data" ? "Stale data · past analysis" : "Available") +
            " · retained report after failed refresh");
        assert.equal(read("observation"), localSaturationTime(observation - 300));
        assert.equal(read("estimate"), localSaturationTime(observation + 4200));
    }
    assert.deepEqual([...app.intervals.keys()], [30000, 60000]);
    assert.equal(app.requests.length, 6);
});

test("saturation clears immediately on sensor switch and ignores the previous sensor's late response", async () => {
    const app = loadDashboard();
    await settle();
    await deliverSaturation(app, saturationReport(sensorA));
    app.intervals.get(60000)();
    app.change("sensor", sensorB);
    assert.equal(app.element("saturation-status").textContent, "Loading…");
    for (const field of ["tendency", "duration", "estimate", "spread", "rate", "observation", "coverage"]) {
        assert.equal(app.element("saturation-" + field).textContent, "Unavailable");
    }
    await deliverSaturation(app, saturationReport(sensorB, "ok", {}, {
        tendency: "stable", prediction_status: "not_approaching"
    }));
    app.requests[1].respond(saturationReport(sensorA));
    await settle();
    assert.equal(app.requests.length, 3);
    assert.equal(app.element("saturation-tendency").textContent, "Stable dew point spread");
    assert.equal(app.element("saturation-estimate").textContent, "Unavailable");
});

test("saturation rendering failures leave neighboring sections, telemetry and historical charts functional", async () => {
    const app = loadDashboard();
    await settle();
    Object.defineProperty(app.element("saturation-tendency"), "textContent", {
        set() { throw new Error("saturation rendering failed"); }
    });
    await deliverSaturation(app, saturationReport(sensorA));
    assert.equal(app.element("disturbance-classification").textContent, "No rapid atmospheric change detected");
    assert.equal(app.element("fog-risk").textContent, "High");
    assert.equal(app.element("temperature").textContent, "60.0");
    app.change("hours", "6");
    await settle();
    assert.match(app.history.at(-1), /hours=6/);
    assert.equal(app.charts.length, 3);
    assert.ok(app.charts.every(chart => chart.data.datasets[0].data.length === 1));
});

function tideReport(sensorId, status = "ok", overrides = {}) {
    const body = report(sensorId);
    body.atmospheric_tides = {
        ...section(status, {
            analysis_timestamp: analysis,
            observation_timestamp: observation - 300,
            training: {
                sample_count: 6350, historical_span_hours: 100.8, minimum_training_hours: 168,
                remaining_span_hours: 67.2, span_requirement_met: false, span_progress_pct: 60,
                training_data_validated: false
            },
            model_available: true,
            model_status: "structurally_valid",
            model_characteristics: {
                reference_timestamp: observation - 3600,
                diurnal: {period_hours: 24, amplitude_hpa: 1.25, phase_degrees: 0},
                semidiurnal: {period_hours: 12, amplitude_hpa: 0, phase_degrees: null}
            },
            compensation_enabled: true,
            compensation_applied: true,
            operational_forecast_compensation: false,
            ...overrides
        }),
        experimental: true
    };
    return body;
}

function tideText(app, id) {
    return app.element(`tide-${id}`).textContent;
}

test("Advanced Analytics follows intact Environmental Risks and supplies accessible tide markup", () => {
    const html = readFileSync(join(__dirname, "../static/index.html"), "utf8");
    assert.match(html, /id="risks-heading"[\s\S]+id="saturation-heading"[\s\S]+<\/section>\s*<\/section>\s*<section class="advanced-analytics"[\s\S]+id="tide-heading"[\s\S]+id="health-heading"/);
    assert.match(html, /<progress id="tide-progress" max="100" aria-labelledby="tide-progress-label" hidden>/);
    assert.match(html, /Diurnal \(S1\)<\/h5>\s*<p[^>]+>Nominal period · 24 hours/);
    assert.match(html, /Semidiurnal \(S2\)<\/h5>\s*<p[^>]+>Nominal period · 12 hours/);
    assert.match(html, /Experimental atmospheric harmonic characterization/);
    assert.match(html, /continuous coverage, suitable training data, model accuracy, independent scientific validation, or readiness for operational compensation/);
});

test("Tide span and training support render independently of usability", async () => {
    const app = loadDashboard();
    await settle();
    const incomplete = tideReport(sensorA, "insufficient_data", {
        model_available: false, model_status: "not_supplied",
        compensation_enabled: false, compensation_applied: false
    });
    app.requests[0].respond(incomplete);
    await settle();
    const indicator = app.element("tide-progress");
    assert.equal(indicator.hidden, false);
    assert.equal(indicator.value, 60);
    assert.equal(tideText(app, "progress-text"), "60.0%");
    assert.equal(tideText(app, "span"), "100.8 hours");
    assert.equal(tideText(app, "minimum"), "168.0 hours");
    assert.equal(tideText(app, "remaining"), "67.2 hours");
    assert.equal(tideText(app, "samples"), (6350).toLocaleString());
    assert.equal(tideText(app, "readiness"), "Accumulating historical telemetry");

    app.intervals.get(60000)();
    const complete = structuredClone(incomplete);
    complete.atmospheric_tides.status = "unavailable";
    Object.assign(complete.atmospheric_tides.data.training, {
        historical_span_hours: 192, minimum_training_hours: 192, remaining_span_hours: 0,
        span_requirement_met: true, span_progress_pct: 100
    });
    app.requests[1].respond(complete);
    await settle();
    assert.equal(indicator.value, 100);
    assert.equal(tideText(app, "progress-text"), "100.0%");
    assert.equal(tideText(app, "readiness"), "Minimum historical span reached");
    assert.equal(tideText(app, "minimum"), "192.0 hours");
    assert.equal(tideText(app, "remaining"), "0.0 hours");
    assert.equal(tideText(app, "training-validation"), "Not performed");
    assert.equal(tideText(app, "model-available"), "Unavailable");
    assert.equal(tideText(app, "model-status"), "Not supplied");
    assert.equal(tideText(app, "diurnal-amplitude"), "Unavailable");
    assert.equal(tideText(app, "compensation-enabled"), "Disabled");
    assert.equal(tideText(app, "compensation-applied"), "Not applied");
});

test("Tide numeric boundaries preserve zero and reject missing or malformed fields", async () => {
    const app = loadDashboard();
    await settle();
    const indicator = app.element("tide-progress");
    const refresh = app.intervals.get(60000);
    const invalid = [undefined, null, "0", Infinity, NaN, -1, true, {}];
    const cases = [0, ...invalid, 101];
    for (const [index, progress] of cases.entries()) {
        if (index) refresh();
        const support = cases[index] === 101 ? -1 : progress;
        app.requests[index].respond(tideReport(sensorA, "partial", {training: {
            sample_count: support, historical_span_hours: support, minimum_training_hours: support,
            remaining_span_hours: support, span_progress_pct: progress,
            training_data_validated: typeof support === "number" && support === 0 ? true : support
        }}));
        await settle();
        const genuineZero = index === 0;
        assert.equal(indicator.hidden, !genuineZero);
        if (genuineZero) assert.equal(indicator.value, 0);
        assert.equal(tideText(app, "progress-text"), genuineZero ? "0.0%" : "Unavailable");
        assert.equal(tideText(app, "samples"), genuineZero ? "0" : "Unavailable");
        assert.equal(tideText(app, "span"), genuineZero ? "0.0 hours" : "Unavailable");
        assert.equal(tideText(app, "remaining"), genuineZero ? "0.0 hours" : "Unavailable");
        assert.equal(tideText(app, "readiness"), "Historical span status unavailable");
    }
    refresh();
    app.requests[cases.length].respond(tideReport(sensorA, "ok", {training: {
        span_progress_pct: 99.99, span_requirement_met: false, training_data_validated: true,
        sample_count: 2.5
    }}));
    await settle();
    assert.equal(indicator.value, 99.99);
    assert.equal(tideText(app, "progress-text"), ">99.9%");
    assert.equal(tideText(app, "readiness"), "Accumulating historical telemetry");
    assert.equal(tideText(app, "training-validation"), "Validated");
    assert.equal(tideText(app, "samples"), "Unavailable");
});

test("Tide model reports epoch-relative angles and diagnostic compensation inside an overall partial report", async () => {
    const app = loadDashboard();
    await settle();
    const body = tideReport(sensorA, "partial");
    app.requests[0].respond(body);
    await settle();
    assert.equal(tideText(app, "status"), "Partial");
    assert.equal(tideText(app, "model-available"), "Available");
    assert.equal(tideText(app, "model-status"), "Structurally valid");
    assert.equal(tideText(app, "diurnal-period"), "24 hours");
    assert.equal(tideText(app, "semidiurnal-period"), "12 hours");
    assert.equal(tideText(app, "diurnal-amplitude"), "1.25 hPa");
    assert.equal(tideText(app, "diurnal-phase"), "0.0°");
    assert.equal(tideText(app, "semidiurnal-amplitude"), "0.00 hPa");
    assert.equal(tideText(app, "semidiurnal-phase"), "Unavailable");
    assert.equal(tideText(app, "compensation-enabled"), "Enabled");
    assert.equal(tideText(app, "compensation-applied"), "Applied (diagnostic only)");
    assert.equal(tideText(app, "operational"), "Disabled");

    const local = ts => new Intl.DateTimeFormat(undefined, {
        year: "numeric", month: "short", day: "numeric",
        hour: "numeric", minute: "2-digit", second: "2-digit", timeZoneName: "shortOffset"
    }).format(new Date(ts * 1000));
    assert.equal(tideText(app, "reference"), local(observation - 3600));
    assert.equal(tideText(app, "observation"), local(observation - 300));
    assert.equal(tideText(app, "analysis"), local(analysis));
});

test("Tide harmonics require a usable model and reject malformed values", async () => {
    const app = loadDashboard();
    await settle();
    const injected = "<img src=x onerror=alert(1)>";
    const cases = [
        ["ok", { model_characteristics: { diurnal: { amplitude_hpa: -1, phase_degrees: Infinity },
            semidiurnal: { amplitude_hpa: "0", phase_degrees: -1 } } }],
        ["ok", { model_available: false }],
        ["ok", { model_status: "invalid" }],
        ["invalid_data", {}],
        ["ok", { model_status: injected, model_available: "true", compensation_enabled: "true",
            compensation_applied: null, operational_forecast_compensation: 0 }]
    ];
    for (const [index, [status, fields]] of cases.entries()) {
        if (index) app.intervals.get(60000)();
        app.requests[index].respond(tideReport(sensorA, status, fields));
        await settle();
        for (const key of ["diurnal-amplitude", "diurnal-phase", "semidiurnal-amplitude", "semidiurnal-phase"]) {
            assert.equal(tideText(app, key), "Unavailable");
        }
        if (fields.model_status === "invalid") assert.equal(tideText(app, "model-status"), "Invalid model");
    }
    assert.equal(tideText(app, "model-status"), "Unavailable");
    assert.equal(app.element("tide-model-status").innerHTML, undefined);
    assert.equal(tideText(app, "model-available"), "Unknown");
    for (const key of ["compensation-enabled", "compensation-applied", "operational"]) {
        assert.equal(tideText(app, key), "Unavailable");
    }
});

test("Tide section labels all analytical statuses and handles initial failure, cache and stale retention", async () => {
    const app = loadDashboard();
    await settle();
    assert.equal(tideText(app, "status"), "Loading…");
    app.requests[0].fail();
    await settle();
    assert.equal(tideText(app, "status"), "Unavailable · retrieval failed");
    const statuses = [
        ["not_evaluated", "Not evaluated"], ["ok", "Available"], ["partial", "Partial"],
        ["insufficient_data", "Insufficient data"], ["invalid_data", "Invalid data"],
        ["unavailable", "Unavailable"], ["disabled", "Disabled"], ["error", "Analysis failed"],
        ["stale_data", "Stale data · historical snapshot"]
    ];
    const refresh = app.intervals.get(60000);
    for (const [index, [status, label]] of statuses.entries()) {
        refresh();
        app.requests[index + 1].respond(tideReport(sensorA, status));
        await settle();
        assert.equal(tideText(app, "status"), label);
    }
    const timestamps = ["observation", "analysis"].map(field => tideText(app, field));
    assert.equal(tideText(app, "diurnal-phase"), "Unavailable");
    const staleReport = tideReport(sensorA);
    staleReport.metadata.status = "stale_data";
    refresh();
    app.requests.at(-1).respond(staleReport);
    await settle();
    assert.equal(tideText(app, "status"), "Available · stale observations");
    assert.equal(tideText(app, "diurnal-phase"), "Unavailable");
    refresh();
    app.requests.at(-1).respond(structuredClone(staleReport));
    await settle();
    refresh();
    app.requests.at(-1).fail();
    await settle();
    assert.equal(tideText(app, "status"), "Available · stale observations · retained report after failed refresh");
    assert.equal(tideText(app, "progress-text"), "60.0%");
    assert.deepEqual(["observation", "analysis"].map(field => tideText(app, field)), timestamps);
});

test("Tide panel clears immediately on sensor selection and ignores late results", async () => {
    const app = loadDashboard();
    await settle();
    const older = tideReport(sensorA);
    app.requests[0].respond(older);
    await settle();
    assert.equal(tideText(app, "diurnal-amplitude"), "1.25 hPa");

    app.intervals.get(60000)();
    app.change("sensor", sensorB);
    assert.equal(tideText(app, "status"), "Loading…");
    assert.equal(tideText(app, "diurnal-amplitude"), "Unavailable");
    assert.equal(tideText(app, "progress-text"), "Unavailable");
    assert.equal(tideText(app, "observation"), "Unavailable");

    app.requests[2].respond(tideReport(sensorB, "insufficient_data", {
        training: {span_progress_pct: 0}, model_available: false, model_status: "not_supplied"
    }));
    await settle();
    app.requests[1].respond(older);
    await settle();
    assert.equal(tideText(app, "progress-text"), "0.0%");
    assert.equal(tideText(app, "diurnal-amplitude"), "Unavailable");
    assert.equal(app.requests.length, 3);
});

test("Tide rendering failures leave adjacent analyses and telemetry functional", async () => {
    const app = loadDashboard();
    await settle();
    Object.defineProperty(app.element("tide-readiness"), "textContent", {
        set() { throw new Error("Simulated tide render failure"); }
    });
    const body = tideReport(sensorA);
    body.environmental_risks = section("ok");
    body.atmospheric_dynamics = section("partial");
    body.saturation_prediction = section("insufficient_data");
    app.requests[0].respond(body);
    await settle();
    assert.equal(app.element("risk-status").textContent, "Available · no assessment available");
    assert.match(app.element("disturbance-status").textContent, /^Partial/);
    assert.match(app.element("saturation-status").textContent, /^Insufficient data/);
    assert.equal(app.element("temperature").textContent, "60.0");
    app.change("hours", "6");
    await settle();
    assert.match(app.history.at(-1), /hours=6/);
    assert.equal(app.charts.length, 3);
    assert.ok(app.charts.every(chart => chart.data.datasets[0].data.length === 1));
});

function signalReport(sensorId, status = "ok") {
    const body = report(sensorId);
    const common = {
        status: "ok", quality: "excellent",
        analysis_sample_count: 270, analysis_start_timestamp: observation - 80700,
        analysis_end_timestamp: observation, coverage_fraction: 1, gap_count: 0,
        robust_variability_stddev: 0, trend_slope_per_hour: 0,
        oscillation_status: "no_dominant_oscillation", dominant_oscillation: null
    };
    body.signal_intelligence = section(status, {
        analysis_timestamp: analysis, observation_timestamp: observation,
        current_data_available: status !== "stale_data",
        window_hours: 24, reporting_interval_seconds: 300,
        input_sample_count: 288, requested_window_coverage_fraction: 0.997,
        source_status: "ok",
        signal_summary: {
            temperature_f: { ...common, trend_slope_per_hour: -0.12, robust_variability_stddev: 0.08,
                oscillation_status: "oscillation_detected",
                dominant_oscillation: { period_minutes: 40, frequency_mhz: 0.4167 } },
            humidity_pct: { ...common, quality: "good", trend_slope_per_hour: 0.31,
                coverage_fraction: 0.88, gap_count: 2, robust_variability_stddev: 0.24 },
            pressure_hpa: { ...common, quality: "fair", trend_slope_per_hour: 0.09,
                robust_variability_stddev: 0.02, oscillation_status: "constant_or_linear_signal" },
            dew_point_f: { ...common, quality: "poor", trend_slope_per_hour: 0.03,
                robust_variability_stddev: 0.06, oscillation_status: "uncorroborated_candidates" }
        },
        analysis: {
            status: "ok",
            raw_correlation: {
                sample_count: 240,
                matrix: {
                    temperature_f: { temperature_f: 1, humidity_pct: -1, pressure_hpa: 0.12, dew_point_f: 0.43 },
                    humidity_pct: { temperature_f: -1, humidity_pct: 1, pressure_hpa: 0, dew_point_f: 0.67 },
                    pressure_hpa: { temperature_f: 0.12, humidity_pct: 0, pressure_hpa: 1, dew_point_f: 0.05 },
                    dew_point_f: { temperature_f: 0.43, humidity_pct: 0.67, pressure_hpa: 0.05, dew_point_f: 1 }
                }
            },
            detrended_correlation: { matrix: { temperature_f: { humidity_pct: 0.99 } } }
        }
    });
    return body;
}

async function publishSignalReport(app, body) {
    if (app.requests.length) app.intervals.get(60000)();
    await settle();
    app.requests.at(-1).respond(body);
    await settle();
}

function signalText(app, id) {
    return app.element(`signal-${id}`).textContent;
}

test("Signal Intelligence is between tide modeling and health with semantic correlation headers", () => {
    const html = readFileSync(join(__dirname, "../static/index.html"), "utf8");
    assert.match(html, /id="analytics-heading"[\s\S]*id="tide-heading"[\s\S]*id="signal-heading"[\s\S]*<\/section>\s*<\/section>\s*<section class="system-health" aria-labelledby="health-heading">/);
    assert.match(html, /Experimental environmental signal characterization/);
    const matrix = html.match(/<table class="signal-matrix"[\s\S]*?<\/table>/)[0];
    const names = ["Temperature", "Relative Humidity", "Atmospheric Pressure", "Dew Point"];
    assert.deepEqual([...matrix.matchAll(/scope="col" aria-label="([^"]+)"/g)].map(match => match[1]), names);
    assert.deepEqual([...matrix.matchAll(/scope="row">([^<]+)</g)].map(match => match[1]), names);
    assert.match(html, /Raw Pearson coefficients on synchronized, resampled samples/);
    assert.match(html, /Correlation does not establish causation/);
    assert.match(html, /No qualifying oscillation detected does not establish absence of periodicity/);
    assert.match(html, /Derived dew point is mathematically linked/);
});

test("Signal overview and four cards read backend fields within an overall partial report", async () => {
    const app = loadDashboard();
    await publishSignalReport(app, signalReport(sensorA));
    assert.equal(signalText(app, "status"), "Available");
    assert.equal(signalText(app, "window"), "24 hours");
    assert.equal(signalText(app, "interval"), "5 minutes");
    assert.equal(signalText(app, "samples"), "288");
    assert.equal(signalText(app, "coverage"), "99.7%");
    const date = new Intl.DateTimeFormat(undefined, {
        year: "numeric", month: "short", day: "numeric", hour: "numeric",
        minute: "2-digit", second: "2-digit", timeZoneName: "shortOffset"
    });
    assert.equal(signalText(app, "observation"), date.format(observation * 1000));
    assert.equal(signalText(app, "analysis"), date.format(analysis * 1000));
    assert.equal(signalText(app, "temperature-start"), date.format((observation - 80700) * 1000));
    assert.equal(signalText(app, "temperature-end"), date.format(observation * 1000));
    for (const [id, quality, tone, trend, variability] of [
        ["temperature", "Excellent", "good", "-0.1 °F/hr", "0.08 °F"],
        ["humidity", "Good", "good", "+0.3 pp/hr", "0.24 pp"],
        ["pressure", "Fair", "warning", "+0.09 hPa/hr", "0.02 hPa"],
        ["dew-point", "Poor", "error", "0.0 °F/hr", "0.06 °F"]
    ]) {
        assert.equal(signalText(app, `${id}-quality`), `${quality} quality`);
        assert.equal(app.element(`signal-${id}-quality`).dataset.tone, tone);
        assert.equal(signalText(app, `${id}-trend`), trend);
        assert.equal(signalText(app, `${id}-variability`), variability);
        assert.equal(signalText(app, `${id}-samples`), "270");
    }
    assert.equal(signalText(app, "temperature-coverage"), "100.0%");
    assert.equal(signalText(app, "humidity-coverage"), "88.0%");
    assert.equal(signalText(app, "humidity-gaps"), "2");
});

test("Signal metadata and individual validity preserve zeros and reject malformed values", async () => {
    const app = loadDashboard();
    const body = signalReport(sensorA, "partial");
    const data = body.signal_intelligence.data;
    Object.assign(data, {
        window_hours: 0.5, reporting_interval_seconds: 30,
        input_sample_count: 0, requested_window_coverage_fraction: 0
    });
    Object.assign(data.signal_summary.temperature_f, {
        quality: "<img src=x onerror=alert(1)>", trend_slope_per_hour: -0.001,
        coverage_fraction: 0, gap_count: 0, robust_variability_stddev: 0
    });
    Object.assign(data.signal_summary.humidity_pct, {
        status: "insufficient_data", analysis_sample_count: 0,
        trend_slope_per_hour: 99, robust_variability_stddev: 99
    });
    Object.assign(data.signal_summary.pressure_hpa, {
        quality: {}, trend_slope_per_hour: "0", robust_variability_stddev: -1,
        coverage_fraction: 1.1, analysis_sample_count: 2.5, gap_count: -1,
        analysis_start_timestamp: "1", analysis_end_timestamp: Infinity
    });
    delete data.signal_summary.dew_point_f;
    await publishSignalReport(app, body);
    assert.equal(signalText(app, "status"), "Partial");
    assert.equal(signalText(app, "window"), "30 minutes");
    assert.equal(signalText(app, "interval"), "30 seconds");
    assert.equal(signalText(app, "samples"), "0");
    assert.equal(signalText(app, "coverage"), "0.0%");
    assert.equal(signalText(app, "temperature-trend"), "0.0 °F/hr");
    assert.equal(signalText(app, "temperature-variability"), "0.00 °F");
    assert.equal(signalText(app, "temperature-coverage"), "0.0%");
    assert.equal(signalText(app, "temperature-gaps"), "0");
    assert.equal(signalText(app, "temperature-quality"), "Quality unavailable");
    assert.equal(signalText(app, "humidity-samples"), "0");
    assert.equal(signalText(app, "humidity-quality"), "Good quality");
    assert.equal(signalText(app, "humidity-oscillation"), "Insufficient data for oscillation detection");
    assert.equal(signalText(app, "dew-point-oscillation"), "Oscillation analysis unavailable");
    for (const field of ["humidity-trend", "humidity-variability", "pressure-trend",
        "pressure-variability", "pressure-coverage", "pressure-gaps", "pressure-samples",
        "pressure-start", "pressure-end", "dew-point-trend"]) {
        assert.equal(signalText(app, field), "Unavailable", field);
    }
    assert.equal(signalText(app, "pressure-quality"), "Quality unavailable");

    for (const bad of [null, undefined, "0", false, -1, Infinity, NaN]) {
        Object.assign(data, {
            window_hours: bad, reporting_interval_seconds: bad,
            input_sample_count: bad, requested_window_coverage_fraction: bad, observation_timestamp: "0"
        });
        await publishSignalReport(app, body);
        for (const field of ["window", "interval", "samples", "coverage", "observation"]) {
            assert.equal(signalText(app, field), "Unavailable", field);
        }
    }
});

test("Oscillation states and period and frequency validity follow the backend independently", async () => {
    const app = loadDashboard();
    const body = signalReport(sensorA);
    const temperature = body.signal_intelligence.data.signal_summary.temperature_f;
    await publishSignalReport(app, body);
    assert.equal(signalText(app, "temperature-oscillation"), "Qualifying dominant oscillation detected");
    assert.equal(signalText(app, "temperature-period"), "40.00 min");
    assert.equal(signalText(app, "temperature-frequency"), "0.42 mHz");
    assert.equal(app.element("signal-temperature-oscillation-details").hidden, false);
    assert.equal(signalText(app, "humidity-oscillation"), "No qualifying oscillation detected");
    assert.match(signalText(app, "pressure-oscillation"), /constant or linear/);
    assert.match(signalText(app, "dew-point-oscillation"), /lacked corroboration/);

    for (const [status, expected] of [
        ["no_dominant_oscillation", "No qualifying oscillation detected"],
        ["insufficient_data", "Insufficient data for oscillation detection"],
        [null, "Oscillation analysis unavailable"],
        [{}, "Invalid or unsupported oscillation result"],
        ["invalid_data", "Invalid or unsupported oscillation result"]
    ]) {
        temperature.oscillation_status = status;
        await publishSignalReport(app, body);
        assert.equal(signalText(app, "temperature-oscillation"), expected);
        assert.equal(signalText(app, "temperature-period"), "Unavailable");
        assert.equal(app.element("signal-temperature-oscillation-details").hidden, true);
    }
    temperature.oscillation_status = "oscillation_detected";
    for (const dominant of [null, {}, { period_minutes: "40", frequency_mhz: Infinity },
        { period_minutes: -1, frequency_mhz: 0 }]) {
        temperature.dominant_oscillation = dominant;
        await publishSignalReport(app, body);
        assert.equal(signalText(app, "temperature-oscillation"), "Qualifying dominant oscillation detected");
        assert.equal(signalText(app, "temperature-period"), "Unavailable");
        assert.equal(signalText(app, "temperature-frequency"), "Unavailable");
    }
});

test("Raw Pearson matrix preserves independent valid cells and renders heatmap magnitude", async () => {
    const app = loadDashboard();
    const body = signalReport(sensorA, "partial");
    const analysisData = body.signal_intelligence.data.analysis;
    const matrix = analysisData.raw_correlation.matrix;
    matrix.dew_point_f = { temperature_f: -0.002, humidity_pct: "0.5", pressure_hpa: 1.01 };
    matrix.pressure_hpa.pressure_hpa = null;
    matrix.pressure_hpa.dew_point_f = NaN;
    matrix.humidity_pct.temperature_f = Infinity;
    matrix.humidity_pct.dew_point_f = -1.01;
    await publishSignalReport(app, body);
    for (const [cell, value, tone] of [
        ["temperature-temperature", "1.00", "positive-3"],
        ["temperature-humidity", "-1.00", "negative-3"],
        ["temperature-pressure", "0.12", "positive-1"],
        ["temperature-dew-point", "0.43", "positive-2"],
        ["humidity-pressure", "0.00", "neutral"],
        ["dew-point-temperature", "0.00", "neutral"],
        ["humidity-temperature", "Unavailable", "unavailable"],
        ["humidity-dew-point", "Unavailable", "unavailable"],
        ["dew-point-dew-point", "Unavailable", "unavailable"],
        ["dew-point-humidity", "Unavailable", "unavailable"],
        ["dew-point-pressure", "Unavailable", "unavailable"],
        ["pressure-dew-point", "Unavailable", "unavailable"],
        ["pressure-pressure", "Unavailable", "unavailable"]
    ]) {
        assert.equal(signalText(app, `correlation-${cell}`), value);
        assert.equal(app.element(`signal-correlation-${cell}`).dataset.correlation, tone);
    }
    assert.equal(signalText(app, "correlation-samples"), "240");
    analysisData.status = "unsynchronized_signals";
    body.signal_intelligence.status = "unavailable";
    body.signal_intelligence.data.source_status = analysisData.status;
    await publishSignalReport(app, body);
    assert.equal(signalText(app, "correlation-samples"), "Unavailable");
    assert.equal(signalText(app, "correlation-temperature-temperature"), "Unavailable");
    assert.equal(signalText(app, "temperature-trend"), "-0.1 °F/hr");
});

test("Signal handles section statuses, cached provenance, and stale retained results", async () => {
    const app = loadDashboard();
    await settle();
    assert.equal(signalText(app, "status"), "Loading…");
    app.requests[0].fail();
    await settle();
    assert.equal(signalText(app, "status"), "Unavailable · retrieval failed");
    for (const [status, label] of [
        ["not_evaluated", "Not evaluated"], ["ok", "Available"], ["partial", "Partial"],
        ["insufficient_data", "Insufficient data"], ["invalid_data", "Invalid data"],
        ["unavailable", "Unavailable"], ["disabled", "Disabled"], ["error", "Analysis failed"],
        ["stale_data", "Stale data · historical snapshot"]
    ]) {
        const body = signalReport(sensorA, status);
        if (!["ok", "partial", "stale_data"].includes(status)) {
            delete body.signal_intelligence.data.signal_summary;
        }
        await publishSignalReport(app, body);
        assert.equal(signalText(app, "status"), label);
        assert.equal(signalText(app, "window"), "24 hours");
        assert.equal(signalText(app, "correlation-temperature-temperature"),
            ["ok", "partial", "stale_data"].includes(status) ? "1.00" : "Unavailable");
    }
    const timestamp = signalText(app, "observation");
    const analyzed = signalText(app, "analysis");
    await publishSignalReport(app, signalReport(sensorA, "stale_data"));
    app.intervals.get(60000)();
    app.requests.at(-1).fail();
    await settle();
    assert.equal(signalText(app, "status"), "Stale data · historical snapshot · retained report after failed refresh");
    assert.equal(signalText(app, "temperature-trend"), "-0.1 °F/hr");
    assert.equal(signalText(app, "correlation-temperature-humidity"), "-1.00");
    assert.equal(signalText(app, "observation"), timestamp);
    assert.equal(signalText(app, "analysis"), analyzed);
});

test("Signal clears on selection and rejects late reports for the previous sensor", async () => {
    const app = loadDashboard();
    await publishSignalReport(app, signalReport(sensorA));
    app.intervals.get(60000)();
    app.change("sensor", sensorB);
    assert.equal(signalText(app, "status"), "Loading…");
    assert.equal(signalText(app, "observation"), "Unavailable");
    assert.equal(signalText(app, "temperature-quality"), "Quality unavailable");
    assert.equal(signalText(app, "temperature-period"), "Unavailable");
    assert.equal(signalText(app, "correlation-temperature-humidity"), "Unavailable");
    app.requests[2].respond(signalReport(sensorB, "disabled"));
    await settle();
    app.requests[1].respond(signalReport(sensorA));
    await settle();
    assert.equal(signalText(app, "status"), "Disabled");
    assert.equal(signalText(app, "temperature-trend"), "Unavailable");
    assert.equal(app.requests.length, 3);
    assert.deepEqual([...app.intervals.keys()].sort(), [30000, 60000]);
});

test("Signal overview, individual cards, and matrix fail independently of neighboring panels", async () => {
    const app = loadDashboard();
    for (const id of ["signal-window", "signal-temperature-quality", "signal-correlation-temperature-temperature"]) {
        Object.defineProperty(app.element(id), "textContent", {
            set() { throw new Error("Simulated Signal Intelligence rendering failure"); }
        });
    }
    const body = signalReport(sensorA);
    body.atmospheric_tides = section("insufficient_data");
    body.saturation_prediction = section("partial");
    await publishSignalReport(app, body);
    assert.equal(signalText(app, "status"), "Available");
    assert.equal(signalText(app, "humidity-trend"), "+0.3 pp/hr");
    assert.equal(app.element("tide-status").textContent, "Insufficient data");
    assert.match(app.element("saturation-status").textContent, /^Partial/);
    assert.equal(app.element("temperature").textContent, "60.0");
    app.change("hours", "6");
    await settle();
    assert.match(app.history.at(-1), /hours=6/);
    assert.equal(app.charts.length, 3);
    assert.ok(app.charts.every(chart => chart.data.datasets[0].data.length === 1));
});

function healthReport(sensorId) {
    const body = report(sensorId);
    body.metadata.engine_version = "0.1.0";
    body.thermodynamics.data.dew_point_f = 32;
    body.metadata.configuration = { reporting_interval: 120, enable_tide_compensation: false };
    body.data_quality.data = {
        telemetry_status: "ok", telemetry_valid: true, current_data_available: true,
        input_sample_count: 60, validated_sample_count: 59,
        first_timestamp: observation - 7200, latest_timestamp: observation,
        latest_age_seconds: 60, historical_span_hours: 2, maximum_reading_age_seconds: 900,
        available_capability_count: 3, total_capability_count: 9
    };
    body.atmospheric_tides = section("insufficient_data", {
        compensation_enabled: false, compensation_applied: false,
        operational_forecast_compensation: false
    });
    return body;
}

const healthText = (app, key) => app.element(`health-${key}`).textContent;

test("health layout has semantic capability and warning controls after analytics", () => {
    const html = readFileSync(join(__dirname, "../static/index.html"), "utf8");
    const start = html.indexOf('id="health-heading"');
    const end = html.indexOf('</main>');
    assert.ok(html.indexOf('id="analytics-heading"') < start && start < end);
    const health = html.slice(start, end);
    assert.deepEqual([...health.matchAll(/id="health-capability-(\w+)"/g)].map(match => match[1]), [
        "current_conditions", "thermodynamics", "pressure_intelligence", "forecast", "environmental_risks",
        "atmospheric_dynamics", "saturation_prediction", "atmospheric_tides", "signal_intelligence"
    ]);
    assert.match(health, /<table .*aria-labelledby=/);
    assert.match(health, /<details[^>]*id="health-warning-details">\s*<summary/);
    assert.match(health, /<progress [^>]*aria-labelledby=/);
});

test("health presents discovery, valid telemetry, partial analysis and backend provenance independently", async () => {
    const app = loadDashboard();
    await settle();
    assert.equal(healthText(app, "sensor"), "Online");
    assert.match(healthText(app, "report-state"), /Loading/);
    assert.equal(healthText(app, "errors"), "Unavailable");

    app.requests[0].respond(healthReport(sensorA));
    await settle();
    for (const [key, expected] of Object.entries({
        sensor: "Online", validity: "Valid", analysis: "Partially available",
        "progress-count": "3 / 9", errors: "0", warnings: "0", freshness: "Current",
        age: "1.0 minute", interval: "5 minutes", limit: "15 minutes", input: "60",
        validated: "59", span: "2.0 hours", integrity: "Valid",
        "capability-atmospheric_tides": "Insufficient data", "app-version": "v0.6-dev",
        "engine-version": "0.1.0", "schema-version": "1.0.0", compensation: "Disabled",
        "diagnostic-compensation": "Not applied", "forecast-compensation": "Not applied",
        "error-summary": "No reported analysis errors", "warning-summary": "No reported analysis warnings"
    })) {
        assert.equal(healthText(app, key), expected, key);
    }
    assert.equal(app.element("health-progress").value, 3);
    assert.equal(app.element("health-progress").max, 9);
    assert.equal(healthText(app, "source-time"), healthText(app, "latest"));
    assert.notEqual(healthText(app, "first"), healthText(app, "latest"));
    assert.notEqual(healthText(app, "analysis-time"), healthText(app, "retrieval-time"));

    app.setSensors([{ ...sensors[0], online: false, reporting_interval_seconds: 120 }]);
    await app.intervals.get(30000)();
    assert.equal(healthText(app, "sensor"), "Offline");
    assert.equal(healthText(app, "interval"), "2 minutes");
    assert.equal(healthText(app, "freshness"), "Current");

    app.setSensors([{ ...sensors[0], online: null }]);
    await app.intervals.get(30000)();
    assert.equal(healthText(app, "sensor"), "Unavailable");
});

test("health validates progress and missing or malformed metrics while preserving genuine zeros", async () => {
    const app = loadDashboard();
    await settle();
    const body = healthReport(sensorA);
    const data = body.data_quality.data;
    let index = 0;
    for (const [available, total, expected] of [
        [0, 9, "0 / 9"], [9, 9, "9 / 9"], [0, 0, "Unavailable"],
        [1, undefined, "Unavailable"], [-1, 9, "Unavailable"], [1.2, 9, "Unavailable"],
        [10, 9, "Unavailable"], ["2", 9, "Unavailable"], [Infinity, 9, "Unavailable"]
    ]) {
        Object.assign(data, { available_capability_count: available, total_capability_count: total });
        Object.assign(data, { input_sample_count: 0, validated_sample_count: 0,
            latest_age_seconds: 0, historical_span_hours: 0 });
        app.requests[index].respond(body);
        await settle();
        assert.equal(healthText(app, "progress-count"), expected);
        assert.equal(app.element("health-progress").hidden, expected === "Unavailable");
        assert.equal(healthText(app, "input"), "0");
        assert.equal(healthText(app, "validated"), "0");
        assert.equal(healthText(app, "age"), "0 s");
        assert.equal(healthText(app, "span"), "0.0 hours");
        app.intervals.get(60000)();
        index++;
    }
    Object.assign(data, { input_sample_count: -1, validated_sample_count: 0.5,
        latest_age_seconds: Infinity, historical_span_hours: "2", telemetry_valid: null });
    app.requests[index].respond(body);
    await settle();
    for (const key of ["input", "validated", "age", "span", "integrity"]) {
        assert.equal(healthText(app, key), "Unavailable", key);
    }
});

test("capability mapping honors authoritative statuses and falls back only for absent keys", async () => {
    const app = loadDashboard();
    await settle();
    const body = healthReport(sensorA);
    const expectations = {
        current_conditions: ["ok", "Available"], thermodynamics: ["partial", "Partially available"],
        pressure_intelligence: ["stale_data", "Stale data"], forecast: ["insufficient_data", "Insufficient data"],
        environmental_risks: ["invalid_data", "Invalid data"], atmospheric_dynamics: ["unavailable", "Unavailable"],
        saturation_prediction: ["not_evaluated", "Not evaluated"], atmospheric_tides: ["disabled", "Disabled"],
        signal_intelligence: ["error", "Analysis error"]
    };
    body.data_quality.data.capability_status = Object.fromEntries(
        Object.entries(expectations).map(([key, [status]]) => [key, status])
    );
    app.requests[0].respond(body);
    await settle();
    for (const [key, [, label]] of Object.entries(expectations)) {
        assert.equal(healthText(app, `capability-${key}`), label);
    }
    body.data_quality.data.capability_status = { forecast: "__proto__", thermodynamics: null };
    app.intervals.get(60000)();
    app.requests[1].respond(body);
    await settle();
    assert.equal(healthText(app, "capability-current_conditions"), "Available");
    assert.equal(healthText(app, "capability-forecast"), "Unavailable");
    assert.equal(healthText(app, "capability-thermodynamics"), "Unavailable");
});

test("diagnostics preserve literal messages, count entries, and identify incomplete collections", async () => {
    const app = loadDashboard();
    await settle();
    const body = healthReport(sensorA);
    body.diagnostics = {
        warnings: [{ section: "atmospheric_tides", message: "<img src=x>" }],
        errors: [{ section: "__proto__", status: "invalid_data", messages: ["First", "Second"] }]
    };
    app.requests[0].respond(body);
    await settle();
    assert.equal(healthText(app, "warnings"), "1");
    assert.equal(healthText(app, "errors"), "1");
    assert.equal(healthText(app, "warning-heading"), "Warnings (1)");
    const [warning] = app.element("health-warning-list").options;
    assert.deepEqual(warning.children.map(node => node.textContent), ["Atmospheric Tide Modeling", "<img src=x>"]);
    const [error] = app.element("health-error-list").options;
    assert.deepEqual(error.children.map(node => node.textContent), ["__proto__ · Invalid data", "First", "Second"]);
    assert.match(healthText(app, "error-summary"), /multiple messages/);

    body.diagnostics = { warnings: [body.diagnostics.warnings[0], null] };
    app.intervals.get(60000)();
    app.requests[1].respond(body);
    await settle();
    assert.equal(healthText(app, "warnings"), "Unavailable");
    assert.equal(healthText(app, "errors"), "Unavailable");
    assert.match(healthText(app, "error-summary"), /unavailable/);
    assert.equal(app.element("health-warning-list").options.length, 1);
    assert.equal(healthText(app, "integrity"), "Valid");

    body.diagnostics = null;
    app.intervals.get(60000)();
    app.requests[2].respond(body);
    await settle();
    assert.equal(healthText(app, "analysis"), "Partially available");
    assert.equal(healthText(app, "warnings"), "Unavailable");
    assert.equal(app.element("health-warning-list").options.length, 0);
});

test("stale and retained health preserves timestamps and expansion until the sensor switches", async () => {
    const app = loadDashboard();
    await settle();
    app.requests[0].fail();
    await settle();
    assert.match(healthText(app, "report-state"), /retrieval failed/);
    assert.equal(healthText(app, "sensor"), "Online");

    const body = healthReport(sensorA);
    body.metadata.status = "stale_data";
    Object.assign(body.data_quality.data, {
        telemetry_status: "stale_data", current_data_available: false, latest_age_seconds: 3600
    });
    body.diagnostics.warnings = [{ section: "data_quality", message: "Stale observation" }];
    app.intervals.get(60000)();
    app.requests[1].respond(body);
    await settle();
    const analysis = healthText(app, "analysis-time");
    const source = healthText(app, "source-time");
    const oldRetrieval = healthText(app, "retrieval-time");
    const disclosure = app.element("health-warning-details");
    disclosure.open = true;
    app.setClock("2026-11-28T00:01:00Z");
    app.intervals.get(60000)();
    app.requests[2].respond(body);
    await settle();
    assert.equal(disclosure.open, true);
    assert.equal(healthText(app, "analysis-time"), analysis);
    assert.equal(healthText(app, "source-time"), source);
    assert.notEqual(healthText(app, "retrieval-time"), oldRetrieval);
    const newRetrieval = healthText(app, "retrieval-time");

    app.intervals.get(60000)();
    app.requests[3].fail();
    await settle();
    assert.match(healthText(app, "report-state"), /retained.*stale/);
    assert.equal(healthText(app, "freshness"), "Stale data");
    assert.equal(healthText(app, "age"), "1 hour");
    assert.equal(healthText(app, "integrity"), "Valid");
    assert.equal(healthText(app, "retrieval-time"), newRetrieval);
    assert.equal(healthText(app, "warnings"), "1");

    app.intervals.get(60000)();
    app.change("sensor", sensorB);
    assert.equal(disclosure.open, false);
    assert.equal(healthText(app, "source-time"), "Unavailable");
    assert.equal(app.element("health-warning-list").options.length, 0);
    app.requests[4].respond(body);
    await settle();
    assert.equal(healthText(app, "warnings"), "Unavailable");
    app.requests[5].respond(healthReport(sensorB));
    await settle();
    assert.equal(healthText(app, "warnings"), "0");
});

test("each health renderer fails independently of sibling panels and charts", async () => {
    for (const key of ["analysis", "freshness", "capability-current_conditions", "error-list", "engine-version"]) {
        const app = loadDashboard();
        await settle();
        Object.defineProperty(app.element(`health-${key}`), "textContent", {
            set() { throw new Error("Unavailable element"); }
        });
        if (key === "error-list") {
            app.element("health-error-list").replaceChildren = () => { throw new Error("Unavailable list"); };
        }
        app.requests[0].respond(healthReport(sensorA));
        await settle();
        if (key !== "analysis") assert.equal(healthText(app, "analysis"), "Partially available");
        if (key !== "freshness") assert.equal(healthText(app, "freshness"), "Current");
        if (key !== "engine-version") assert.equal(healthText(app, "engine-version"), "0.1.0");
        assert.equal(app.element("dew-point").textContent, "32.0");
        assert.equal(app.charts.length, 3);
    }
});

test("health preserves independent metadata when telemetry or compensation fields are unavailable", async () => {
    const app = loadDashboard();
    await settle();
    const body = healthReport(sensorA);
    delete body.metadata.engine_version;
    body.metadata.input_sample_count = 0;
    body.data_quality = section("insufficient_data", {
        telemetry_status: "insufficient_data", telemetry_valid: false,
        current_data_available: false, validated_sample_count: 0
    });
    body.metadata.status = "insufficient_data";
    body.atmospheric_tides = section("unavailable", { compensation_applied: true });
    app.requests[0].respond(body);
    await settle();

    assert.equal(healthText(app, "engine-version"), "Unavailable");
    assert.equal(healthText(app, "schema-version"), "1.0.0");
    assert.equal(healthText(app, "freshness"), "Insufficient data");
    assert.equal(healthText(app, "integrity"), "Insufficient data");
    assert.equal(healthText(app, "input"), "0");
    assert.equal(healthText(app, "validated"), "0");
    assert.equal(healthText(app, "capability-atmospheric_tides"), "Unavailable");
    assert.equal(healthText(app, "diagnostic-compensation"), "Applied");
    assert.equal(healthText(app, "forecast-compensation"), "Unavailable");
    assert.equal(healthText(app, "compensation"), "Disabled");

    delete body.metadata.configuration;
    body.metadata.status = "invalid_data";
    body.data_quality = section("invalid_data");
    app.intervals.get(60000)();
    app.requests[1].respond(body);
    await settle();
    assert.equal(healthText(app, "integrity"), "Invalid");
    assert.equal(healthText(app, "freshness"), "Unavailable");
    assert.equal(healthText(app, "input"), "0");
    assert.equal(healthText(app, "validated"), "Unavailable");
    assert.equal(healthText(app, "compensation"), "Unavailable");
});

test("section navigation includes four garden links and nine monitoring links in document order", () => {
    const html = readFileSync(join(__dirname, "../static/index.html"), "utf8");
    const nav = html.match(/<\/header>\s*<nav class="section-nav" aria-label="Dashboard sections">([\s\S]*?)<\/nav>\s*<main\b/);
    const links = [...nav[1].matchAll(/<a href="#([^"]+)"[^>]*><svg [^>]*aria-hidden="true"[^>]*><path [^>]+><\/svg><span>([^<]+)<\/span><\/a>/g)];
    assert.deepEqual(links.map(link => link.slice(1)), [
        ["garden-heading", "Garden"], ["calendar-heading", "Calendar"], ["journal-heading", "Journal"], ["album-heading", "Album"],
        ["overview-heading", "Overview"], ["history-heading", "History"],
        ["camera-heading", "Camera"], ["power-heading", "Power"],
        ["atmosphere-heading", "Atmosphere"], ["risks-heading", "Risks"],
        ["analytics-heading", "Analytics"], ["health-heading", "Health"], ["devices-heading", "Devices"]
    ]);
    const panel = readFileSync(join(__dirname, "../backend/garden_panel.py"), "utf8");
    const configured = html.replace("<!-- garden-panel -->", panel.slice(panel.indexOf('<section id="garden"')));
    const ids = [...configured.matchAll(/\bid="([^"]+)"/g)].map(match => match[1]);
    assert.equal(new Set(ids).size, ids.length);
    let previous = -1;
    for (const [, id] of links) {
        const target = configured.indexOf(`<h2 class="section-heading" id="${id}" tabindex="-1">`);
        assert.ok(target > previous, id);
        previous = target;
    }
});

test("native dashboard navigation has no handlers that change dashboard state", async () => {
    const app = loadDashboard();
    await settle();
    const body = healthReport(sensorA);
    app.requests[0].respond(body);
    await settle();
    const warning = app.element("health-warning-details");
    warning.open = true;
    app.change("hours", "6");
    await settle();
    for (const id of ["overview", "atmosphere", "risks", "analytics", "health", "history"]) {
        assert.deepEqual(app.element(`${id}-heading`).listeners, {});
    }
    assert.equal(app.state().report, body);
    assert.equal(app.element("sensor").value, sensorA);
    assert.equal(app.element("hours").value, "6");
    assert.equal(warning.open, true);
    assert.equal(app.requests.length, 1);
    assert.deepEqual([...app.intervals.keys()], [30000, 60000]);
});

test("numeric presentation preserves raw values, units, and genuine zero", async () => {
    const app = loadDashboard();
    await settle();
    const body = disturbanceReport(sensorA);
    body.data_quality.data.latest_age_seconds = 248.7384;
    body.data_quality.data.historical_span_hours = 12.345;
    body.atmospheric_dynamics.data.sample_count = 12345;
    body.atmospheric_dynamics.data.analysis.pressure_slope_hpa_hr = -0.001;
    body.atmospheric_dynamics.data.analysis.temperature_slope_f_hr = 0.01;
    body.atmospheric_dynamics.data.analysis.humidity_slope_pct_hr = 1.24;
    body.thermodynamics.data = {
        dew_point_f: -0.01, dew_point_spread_f: 0,
        vapor_pressure_deficit_kpa: 1.234,
        actual_vapor_pressure_hpa: "2", saturation_vapor_pressure_hpa: null
    };
    app.requests[0].respond(body);
    await settle();
    for (const [id, expected] of Object.entries({
        "health-age": "4.1 minutes", "health-span": "12.3 hours",
        "disturbance-samples": (12345).toLocaleString(),
        "disturbance-pressure-rate": "0.00", "disturbance-temperature-rate": "0.0",
        "disturbance-humidity-rate": "+1.2", "dew-point": "0.0", "dew-point-spread": "0.0",
        "vapor-pressure-deficit": "1.23", "actual-vapor-pressure": "Unavailable",
        "saturation-vapor-pressure": "Unavailable"
    })) {
        assert.equal(app.element(id).textContent, expected, id);
    }
    const chart = app.charts[0];
    const sample = { dataset: chart.data.datasets[0], parsed: { y: 59.372 } };
    assert.equal(chart.options.plugins.tooltip.callbacks.label(sample), "Temperature °F: 59.4");
    assert.equal(sample.parsed.y, 59.372);
    assert.equal(app.state().report.data_quality.data.latest_age_seconds, 248.7384);
    assert.equal(app.state().report.atmospheric_dynamics.data.analysis.pressure_slope_hpa_hr, -0.001);
});

test("dashboard declares only a local Chart.js dependency", () => {
    const html = readFileSync(join(__dirname, "../static/index.html"), "utf8");
    assert.match(html, /data-chart-src="\/static\/vendor\/chartjs\/chart\.umd\.min\.js"/);
    assert.doesNotMatch(html, /cdn\.jsdelivr\.net|https?:[^"']+chart\.js/i);
    assert.match(html, /id="chart-status" role="status"/);
});

for (const dependency of ["missing", "invalid", "failed"]) {
    test(`core startup and both polls survive a ${dependency} chart dependency`, async () => {
        const app = loadDashboard({ dependency });
        await settle();
        assert.equal(app.scripts[0].src, "/static/vendor/chartjs/chart.umd.min.js");
        assert.equal(app.charts.length, 0);
        assert.equal(app.element("chart-status").hidden, false);
        assert.match(app.element("chart-status").textContent, /Historical charts unavailable/);
        assert.equal(app.element("temperature").textContent, "60.0");
        assert.equal(app.history.length, 1);
        app.requests[0].respond(report(sensorA));
        await settle();
        const disclosure = app.element("health-warning-details");
        disclosure.open = true;
        await app.intervals.get(30000)();
        app.intervals.get(60000)();
        app.requests[1].respond(report(sensorA));
        await settle();
        assert.equal(disclosure.open, true);
        assert.equal(app.history.length, 2);
        assert.deepEqual(app.schedules, [30000, 60000]);
        app.change("sensor", sensorB);
        await settle();
        app.requests[2].respond(report(sensorB));
        await settle();
        app.change("hours", "6");
        await settle();
        assert.match(app.history.at(-1), /hours=6&sensor_id=garden-east$/);
        assert.equal(app.state().requestStatus, "success");
        assert.equal(app.element("sensor").value, sensorB);
    });
}

for (const all of [true, false]) {
    test(`constructor failure is isolated (${all ? "all charts" : "one chart"})`, async () => {
        const app = loadDashboard({ constructionFailure: id => all || id === "humidityChart" });
        await settle();
        assert.equal(app.history.length, 1);
        assert.equal(app.element("temperature").textContent, "60.0");
        assert.equal(app.charts.filter(chart => chart.destroyed).length, all ? 3 : 1);
        assert.equal(app.element("humidityChart-card").hidden, true);
        assert.match(app.element("chart-status").textContent,
            all ? /^Historical charts unavailable/ : /^Some historical charts are unavailable/);
        if (!all) assert.equal(app.charts[2].data.datasets[0].data.length, 1);
        await app.intervals.get(30000)();
        assert.equal(app.constructionAttempts.length, 3);
    });
}

test("chart update failure leaves sibling charts, measurements and polling operational", async () => {
    const app = loadDashboard();
    await settle();
    const [temperature, humidity] = app.charts;
    temperature.update = () => { throw Error("update fault"); };
    let healthyUpdates = 0;
    humidity.update = () => { healthyUpdates++; };
    app.requests[0].respond(report(sensorA));
    await settle();
    await app.intervals.get(30000)();
    await app.intervals.get(30000)();
    app.intervals.get(60000)();
    app.requests[1].respond(report(sensorA));
    await settle();
    assert.equal(temperature.destroyed, true);
    assert.equal(app.element("temperatureChart-card").hidden, true);
    assert.equal(app.element("humidityChart-card").hidden, false);
    assert.equal(healthyUpdates, 2);
    assert.equal(app.history.length, 3);
    assert.equal(app.state().requestStatus, "success");
    assert.equal(app.element("temperature").textContent, "60.0");
    assert.equal(app.errors.length, 1);
});

test("late dependency renders the most recent selection once, at raw precision", async () => {
    const precise = { ...reading, temperature_f: 59.37281, humidity: 51.23456, pressure_hpa: 1001.23456 };
    const app = loadDashboard({ dependency: "delayed", readings: [precise] });
    await settle();
    assert.equal(app.charts.length, 0);
    assert.equal(app.requests.length, 1);
    app.change("hours", "6");
    await settle();
    assert.match(app.history.at(-1), /hours=6/);
    app.finishDependency("available");
    app.finishDependency("available");
    assert.deepEqual(app.schedules, [30000, 60000]);
    assert.equal(app.charts.length, 3);
    assert.deepEqual(app.charts.map(chart => chart.data.datasets[0].data[0].y),
        [precise.temperature_f, precise.humidity, precise.pressure_hpa]);
    assert.equal(app.charts[0].options.scales.x.min, Date.parse(retrievedAt) - 6 * 3600000);
    assert.equal(app.element("chart-status").hidden, true);
    assert.equal(app.history.length, 2);
});

test("discovery body timeout releases the guard despite a late transport result", async () => {
    let finishBody;
    let signal;
    let attempts = 0;
    const app = loadDashboard({
        transport(path, requestSignal) {
            if (path === "/api/sensors" && ++attempts === 1) {
                signal = requestSignal;
                return { ok: true, json: () => new Promise(resolve => { finishBody = resolve; }) };
            }
        }
    });
    await settle();
    await app.intervals.get(30000)();
    assert.equal(attempts, 1);
    assert.deepEqual([...app.timers.values()].map(timer => timer.ms), [10000]);
    app.expire(10000);
    await settle();
    assert.equal(signal.aborted, true);
    assert.equal(app.timers.size, 0);
    assert.match(app.element("discovery-status").textContent, /timed out/);
    assert.equal(app.history.length + app.requests.length, 0);

    await app.intervals.get(30000)();
    app.requests[0].respond(report(sensorA));
    finishBody([sensors[1]]);
    await settle();
    assert.equal(app.element("sensor").value, sensorA);
    assert.equal(app.timers.size, 0);
});

test("weather body timeout retains the report and recovers during the next scheduled poll", async () => {
    let rejectBody;
    let signal;
    let weatherAttempts = 0;
    const app = loadDashboard({
        transport(path, requestSignal) {
            if (path.startsWith("/api/weather?") && ++weatherAttempts === 2) {
                signal = requestSignal;
                return { ok: true, json: () => new Promise((_, reject) => { rejectBody = reject; }) };
            }
        }
    });
    await settle();
    const first = report(sensorA);
    app.requests[0].respond(first);
    await settle();
    app.intervals.get(60000)();
    await settle();
    app.expire(20000);
    await settle();
    assert.equal(signal.aborted, true);
    assert.equal(app.state().error, "timeout");
    assert.equal(app.state().report, first);
    assert.equal(app.timers.size, 0);
    await app.intervals.get(30000)();
    app.intervals.get(60000)();
    rejectBody(new Error("late transport failure"));
    await settle();
    assert.equal(app.state().requestStatus, "loading");
    assert.equal(app.timers.size, 1);
    app.requests[1].respond(report(sensorA));
    await settle();
    assert.equal(app.state().requestStatus, "success");
    assert.equal(app.timers.size, 0);
});

test("history body timeout retains only matching data, then an empty success clears the series", async () => {
    let finishBody;
    let signal;
    let attempts = 0;
    const app = loadDashboard({
        transport(path, requestSignal) {
            if (!path.startsWith("/api/history?")) return;
            if (++attempts === 2) {
                signal = requestSignal;
                return { ok: true, json: () => new Promise(resolve => { finishBody = resolve; }) };
            }
            if (attempts === 3) return { ok: true, json: async () => [] };
        }
    });
    await settle();
    app.requests[0].respond(report(sensorA));
    await settle();
    const stamp = app.element("history-retrieved-at").textContent;
    app.setClock("2026-11-28T00:01:00.000Z");
    const stalled = app.intervals.get(30000)();
    await settle();
    assert.equal(app.element("history-activity").hidden, false);
    await app.intervals.get(30000)();
    assert.equal(attempts, 2);
    app.expire(15000);
    await stalled;
    assert.ok(signal.aborted);
    assert.equal(app.element("history-retrieved-at").textContent, stamp);
    assert.match(app.element("history-status").textContent, /timed out.*previously retrieved/);
    assert.equal(app.charts[0].data.datasets[0].data.length, 1);
    await app.intervals.get(30000)();
    finishBody([reading]);
    await settle();
    assert.match(app.element("history-status").textContent, /No observations/);
    assert.notEqual(app.element("history-retrieved-at").textContent, stamp);
    assert.equal(app.charts[0].data.datasets[0].data.length, 0);
    assert.equal(app.timers.size, 0);
});

for (const selection of [
    { control: "sensor", values: [sensorB, sensorA], range: null },
    { control: "hours", values: ["6", "24"], range: null },
    { control: "hours", values: ["168", "1"], range: "1" }
]) {
    test(`history rejects intermediate responses during rapid ${selection.control} selections to ${selection.values.at(-1)}`, async () => {
        const held = [];
        const app = loadDashboard({
            dependency: "delayed",
            transport(path, signal) {
                if (!path.startsWith("/api/history?")) return;
                return new Promise(resolve => held.push({ signal, resolve }));
            }
        });
        await settle();
        if (selection.range) app.change(selection.control, selection.range);
        for (const value of selection.values) app.change(selection.control, value);
        const current = held.pop();
        assert.ok(held.every(item => item.signal.aborted));
        assert.ok(!current.signal.aborted);
        for (const [index, { resolve }] of held.entries()) {
            resolve({ ok: true, json: async () => [{ ...reading, temperature_f: 76 + index }] });
            await settle();
            assert.match(app.element("history-status").textContent, /Loading/);
            assert.equal(app.element("history-retrieved-at").textContent, "Unavailable");
        }
        app.finishDependency("available");
        assert.equal(app.charts[0].data.datasets[0].data.length, 0);
        const raw = 61.123456789;
        current.resolve({ ok: true, json: async () => [{ ...reading, temperature_f: raw }] });
        await settle();
        assert.equal(app.charts[0].data.datasets[0].data[0].y, raw);
        assert.equal(app.requests.length, selection.control === "sensor" ? 3 : 1);
        app.requests.at(-1).respond(report(sensorA));
        await settle();
        assert.equal(app.timers.size, 0);
    });
}

for (const [outcome, response] of [
    ["http", () => ({ ok: false, status: 503 })],
    ["network", () => { throw new Error("offline"); }],
    ["decoding", () => ({ ok: true, json: async () => { throw new SyntaxError("invalid JSON"); } })],
    ["validation", () => ({ ok: true, json: async () => ({ readings: [] }) })]
]) {
    test(`history ${outcome} failure cleans up and enables scheduled recovery`, async () => {
        let attempts = 0;
        const app = loadDashboard({
            dependency: "failed",
            transport(path) {
                if (path.startsWith("/api/history?") && ++attempts === 1) return response();
            }
        });
        await settle();
        app.requests[0].respond(report(sensorA));
        await settle();
        assert.equal(app.timers.size, 0);
        assert.match(app.element("history-status").textContent, /Unable.*unavailable/);
        assert.match(app.element("chart-status").textContent, /unavailable/i);
        await app.intervals.get(30000)();
        assert.match(app.element("history-status").textContent, /retrieved\./);
        assert.match(app.element("chart-status").textContent, /unavailable/i);
        assert.equal(app.timers.size, 0);
    });
}

test("repeated history deadlines recover with no active timers or duplicate polling streams", async () => {
    const held = [];
    let stall = false;
    const app = loadDashboard({
        transport(path, signal) {
            if (stall && path.startsWith("/api/history?")) {
                return new Promise((_, reject) => held.push({ signal, reject }));
            }
        }
    });
    await settle();
    app.requests[0].respond(report(sensorA));
    await settle();
    for (let cycle = 0; cycle < 3; cycle++) {
        stall = true;
        const refresh = app.intervals.get(30000)();
        await settle();
        app.expire(15000);
        await refresh;
        assert.ok(held[cycle].signal.aborted);
        assert.equal(app.timers.size, 0);
        stall = false;
        const next = app.intervals.get(30000)();
        held[cycle].reject(new Error("late transport rejection"));
        await next;
        assert.match(app.element("history-status").textContent, /retrieved\./);
        assert.equal(app.timers.size, 0);
    }
    assert.deepEqual(app.schedules, [30000, 60000]);
});

test("failed refresh after empty success clears the retrieval time without claiming retention", async () => {
    const app = loadDashboard({ readings: [] });
    await settle();
    assert.match(app.element("history-status").textContent, /No observations/);
    assert.notEqual(app.element("history-retrieved-at").textContent, "Unavailable");
    app.failHistory();
    await app.intervals.get(30000)();
    assert.match(app.element("history-status").textContent, /Unable.*unavailable/);
    assert.equal(app.element("history-retrieved-at").textContent, "Unavailable");
    assert.equal(app.charts[0].data.datasets[0].data.length, 0);
});

test("commissioning clears retained analysis and retired sensors stay selectable", async () => {
    const app = loadDashboard();
    await settle();
    app.requests[0].respond(healthReport(sensorA));
    await settle();
    app.setSensors([{...sensors[0], lifecycle: "commissioning"},
        {...sensors[1], lifecycle: "retired", online: false}]);
    await app.intervals.get(30000)();
    assert.equal(app.state().report, null);
    assert.match(app.element("weather-status").textContent, /paused/);
    await app.intervals.get(60000)();
    assert.equal(app.requests.length, 1);
    app.change("sensor", sensorB);
    await settle();
    assert.equal(app.element("status").dataset.tone, "neutral");
    assert.equal(app.requests.length, 1);
    app.setSensors(sensors);
    await app.intervals.get(30000)();
    assert.equal(app.requests.length, 2);
});
