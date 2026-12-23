const test = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const fs = require("node:fs");

test("solar isolates failures and retries using Eastern time", async () => {
    const nodes = {};
    const get = id => nodes[id] ??= {};
    let next, ok = false;
    const data = {phase: "Daylight", timezone: "America/New_York", elevation_deg: 30,
        sunrise_ms: Date.parse("2026-12-22T12:17Z"), sunset_ms: Date.parse("2026-12-22T22:40Z"),
        change_seconds: 5, daylight_seconds: 37380, as_of_ms: 0, next_sunrise_ms: 3600000};
    vm.runInNewContext(fs.readFileSync(__dirname + "/../static/solar.js", "utf8"), {
        document: {getElementById: get}, AbortController,
        clearTimeout() {}, setTimeout(fn, ms) { if (ms === 60000) next = fn; },
        fetch: async () => ({ok, json: async () => data})
    });
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(get("solar-values").hidden, true);
    ok = true;
    await next();
    assert.equal(get("solar-values").hidden, false);
    assert.match(get("solar-rise").textContent, /7:17/);
    assert.equal(get("solar-duration").textContent, "10h 23m");
    assert.match(get("solar-status").textContent, /1h 0m/);
});
