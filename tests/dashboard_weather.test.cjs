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

    function element(id) {
        if (!elements.has(id)) {
            elements.set(id, {
                value: id === "hours" ? "24" : "",
                listeners: {},
                addEventListener(event, callback) { this.listeners[event] = callback; },
                replaceChildren() { this.value = ""; },
                appendChild(option) { this.value ||= option.value; }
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
                return { ok: true, json: async () => [reading] };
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
    assert.equal(app.requests[0].path,
        "/api/weather?sensor_id=garden%20%26%20west");

    const body = report(sensorA);
    app.requests[0].respond(body);
    await settle();

    const state = app.state();
    assert.equal(state.requestStatus, "success");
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
    assert.equal(app.state().report, body);
    assert.equal(app.state().retrievedAt, retrievedAt);
    assert.equal(app.element("temperature").textContent, "60.0°F");
    assert.equal(app.element("humidity").textContent, "50.0%");
    assert.equal(app.element("pressure").textContent, "1000.0");
    assert.equal(app.element("status").textContent, "● Online");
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
    assert.equal(app.element("status").textContent, "● Server unavailable");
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
    assert.equal(app.element("status").textContent, "● No data");
});
