const test = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const {readFileSync} = require("node:fs");
const {join} = require("node:path");

class Element {
    constructor(tag) {
        this.tag = tag;
        this.children = [];
        this.dataset = {};
    }
    append(child) { this.children.push(child); }
    replaceChildren(...items) { this.children = items; }
    setAttribute(name, value) { this[name] = value; }
    querySelector(tag) { return this.children.find(item => item.tag === tag); }
    showModal() { this.open = true; }
}

test("camera panel handles disabled, waiting, current, expanded, stale and failed refresh", async () => {
    const elements = {};
    const get = id => elements[id] ??= new Element(id);
    const grid = get("camera-grid");
    const view = get("camera-view");
    view.append(new Element("img"));
    let next, data = [];
    const now = 1800000000000;
    class Clock extends Date { static now() { return now; } }
    const context = {
        Date: Clock, AbortController, Image: Element,
        document: {getElementById: get, createElement: tag => new Element(tag)},
        fetch: async () => ({ok: data !== null, json: async () => data}),
        clearTimeout() {},
        setTimeout(fn, ms) { if (ms === 60000) next = fn; }
    };
    vm.runInNewContext(readFileSync(join(__dirname, "../static/cameras.js"), "utf8"), context);
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(get("camera-section").hidden, true);
    data = [{id: "VL-001", captured_ms: null, mode: null}];
    await next();
    const card = grid.children[0];
    assert.match(card.querySelector("p").textContent, /Waiting/);
    data[0] = {id: "VL-001", captured_ms: now, mode: "simulation"};
    await next();
    assert.match(card.querySelector("h3").textContent, /Simulation/);
    assert.match(card.querySelector("p").textContent, /Current/);
    const button = card.querySelector("button");
    button.children[0].onload();
    button.onclick();
    assert.equal(view.open, true);
    assert.equal(view.querySelector("img").src, "/api/cameras/VL-001/latest.jpg?captured_ms=" + now);
    data[0].captured_ms -= 1800000;
    await next();
    assert.match(card.querySelector("p").textContent, /Stale/);
    data = null;
    await next();
    assert.equal(grid.children.length, 0);
    assert.match(get("camera-message").textContent, /unavailable/);
});
