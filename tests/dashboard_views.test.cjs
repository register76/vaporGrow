const test = require("node:test");
const assert = require("node:assert/strict");
const selectView = require("../static/views.js");
const pages = ["garden", "calendar", "journal", "album", "overview", "history", "camera", "power",
    "atmosphere", "risks", "analytics", "health", "devices"];

test("all menu views support direct links and old bookmarks", () => {
    for (const key of pages) {
        assert.equal(selectView("#/" + key, pages), key);
        assert.equal(selectView("#" + key + "-heading", pages), key);
    }
});

test("missing views always fall back to an available page", () => {
    for (const hash of ["", "#/missing", "#/camera"]) {
        assert.equal(selectView(hash, ["garden", "overview"]), "garden");
        assert.equal(selectView(hash, ["overview"]), "overview");
    }
});

test("Log event starts hidden beside Refresh and appears only in the journal markup", () => {
    const html = require("node:fs").readFileSync(require.resolve("../static/index.html"), "utf8");
    assert.equal(html.match(/id="log-event"/g)?.length, 1);
    const journal = html.split('<section id="journal"')[1].split("</section>")[0];
    const actions = journal.split('<div class="journal-actions">')[1].split("</div>")[0];
    assert.match(actions, /<button id="log-event"[^>]* hidden/);
    assert.match(actions, /<button id="journal-refresh"/);
});

test("device inventory keeps stations separate and preserves zero readings", () => {
    const {summary, rows} = selectView.deviceInventory("stations", [
        {sensor_id: "vg-001", online: true, reporting_interval_seconds: 300, temperature_f: 0},
        {sensor_id: "vg-002", online: false}
    ]);
    assert.equal(summary, "1 of 2 online");
    assert.equal(rows[0].fields.Temperature, "0.0 °F");
    assert.equal(rows[0].fields["Report interval"], "5 min");
    assert.equal(rows[1].name, "VG-002");
    assert.equal(rows[1].status, "Offline");
    assert.equal(rows[1].fields["Last reading"], "Unavailable");
});

test("camera mode is distinct from connectivity and missing discovery clears results", () => {
    const inventory = selectView.deviceInventory;
    const camera = inventory("cameras", [{id: "VL-001", mode: "simulation"}]).rows[0];
    assert.equal(camera.status, "Simulation");
    assert.equal(camera.fields["Last capture"], "Waiting for first capture");
    for (const group of ["stations", "cameras"]) {
        assert.match(inventory(group, []).summary, /No .* found/);
        assert.match(inventory(group, null).summary, /unavailable/);
        assert.deepEqual(inventory(group, null).rows, []);
    }
});

test("camera freshness uses three expected intervals independently of lifecycle", () => {
    const {captureStatus} = require("../static/devices.js");
    assert.equal(captureStatus(null, 300), "Waiting for first capture");
    assert.equal(captureStatus(1000, 300, 900999), "Current");
    assert.equal(captureStatus(1000, 300, 901000), "Stale");
    assert.equal(captureStatus(1000, 600, 901000), "Current");
});
