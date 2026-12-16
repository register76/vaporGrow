const assert = require("node:assert/strict");
const test = require("node:test");
const vm = require("node:vm");
const { readFileSync } = require("node:fs");
const source = readFileSync(require.resolve("../static/power.js"), "utf8");

function setup() {
    const elements = {};
    const requests = [];
    const context = vm.createContext({
        document: { getElementById: id => elements[id] ??= {
            value: "24", addEventListener() {}, replaceChildren() {}
        } },
        HISTORY_TIMEOUT: 5000,
        requestJson(url) {
            const request = { url, cancel() {} };
            request.result = new Promise(resolve => request.finish = resolve);
            requests.push(request);
            return request;
        }
    });
    vm.runInContext(source, context);
    return { ...context, elements, requests };
}

const sample = {
    sensor_id: "vg-001", phase: "wifi_connected", reading_id: 9926,
    voltage_v: 4.16, current_ma: 41.25, power_mw: 171.6,
    direction: "discharging", received_at: "2026-12-14T23:25:23.643Z", age_ms: 110
};

test("separates phases and reconstructs delayed sleep time", () => {
    const { powerSummary } = setup();
    const result = powerSummary([sample, { ...sample, phase: "sleep_entry",
        age_ms: 292157, current_ma: 1.25, direction: "near_zero" }], "vg-001", 300);
    assert.equal(result.single, 0);
    assert.equal(result.phases[0].stats[1][1], 41.25);
    assert.equal(result.phases[1].stats[1][1], 1.25);
    assert.equal(result.phases[1].samples[0].time, Date.parse(sample.received_at) - 292157);
});

test("orders signed samples and detects gaps and single-phase reports", () => {
    const { powerSummary } = setup();
    const result = powerSummary([sample, { ...sample, reading_id: 9922,
        received_at: "2026-12-14T23:05:23Z", current_ma: -25, direction: "charging",
        power_mw: -104 }], "vg-001", 300);
    assert.equal(result.single, 2);
    assert.equal(result.phases[0].gaps, 1);
    assert.deepEqual([...result.phases[0].stats[1]], [-25, 8.125, 41.25]);
    assert.equal(result.phases[1].stats[0], null);
});

test("drops duplicates, foreign sensors and malformed rows without fabricating zeros", () => {
    const { powerSummary } = setup();
    const result = powerSummary([sample, sample, null, { ...sample, current_ma: null },
        { ...sample, sensor_id: "other" }, { ...sample, age_ms: -1 }], "vg-001", 300);
    assert.equal(result.count, 1);
    assert.equal(result.ignored, 5);
});

test("late results cannot replace the new sensor or range", async () => {
    const { powerPanel, requests, elements } = setup();
    const first = powerPanel.refresh("garden & west", 300);
    assert.match(requests[0].url, /garden%20%26%20west/);
    elements["power-hours"].value = "6";
    const next = powerPanel.refresh("other", 300);
    assert.match(requests[1].url, /hours=6/);
    requests[1].finish({ outcome: "success", data: [] });
    await next;
    requests[0].finish({ outcome: "timeout" });
    await first;
    assert.match(elements["power-status"].textContent, /other.*No usable/);
    assert.equal(elements["power-body"].hidden, true);
});
