const test = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const {readFileSync} = require("node:fs");

test("device editor gates actions, submits version and retains edits on conflict", async () => {
    const nodes = new Map();
    const el = id => {
        if (!nodes.has(id)) nodes.set(id, {
            elements: [], reset() {}, addEventListener() {}, setAttribute() {},
            showModal() { this.open = true; }, close() { this.open = false; }
        });
        return nodes.get(id);
    };
    const item = {device_id: "vg-002", version: 2, kind: "stations",
        lifecycle: "commissioning", interval: 300, name: "Rev A"};
    const form = el("device-form");
    form.elements = [{name: "name"}, {name: "interval"}, {name: "lifecycle"}];
    let poll, request, admin = false, conflict = true;
    const app = {
        document: {getElementById: el, createElement: el},
        AbortSignal, setInterval(fn) { poll = fn; },
        FormData: class {
            *[Symbol.iterator]() { for (const f of form.elements) yield [f.name, f.value]; }
        },
        fetch: async (url, options) => {
            assert.equal(url, "/api/garden/devices");
            if (!options.method) return {ok: true, json: async () => ({admin, items: [item]})};
            request = options;
            return {ok: !conflict, status: conflict ? 409 : 200,
                json: async () => ({...JSON.parse(options.body), version: 3})};
        }
    };
    vm.runInNewContext(readFileSync(require.resolve("../static/devices.js"), "utf8"), app);
    await new Promise(resolve => setImmediate(resolve));
    const registry = app.deviceRegistry;
    const card = {append(node) { this.button = node; }};
    const render = () => registry.decorate("stations", {sensor_id: item.device_id},
        {name: "VG-002", fields: {}}, card);
    render();
    assert.equal(card.button, undefined);
    admin = true;
    await poll();
    render();
    card.button.onclick();
    assert.equal(form.elements[0].value, "Rev A");
    form.elements[0].value = "Garden";
    await form.onsubmit({preventDefault() {}});
    assert.equal(JSON.parse(request.body).version, 2);
    assert.equal(request.headers["X-VaporGrow-Journal"], "1");
    assert.equal(el("device-dialog").open, true);
    assert.match(el("device-error").textContent, /Another edit/);
    conflict = false;
    await form.onsubmit({preventDefault() {}});
    assert.equal(el("device-dialog").open, false);
    assert.equal(registry.profile("stations", "vg-002").name, "Garden");
});
