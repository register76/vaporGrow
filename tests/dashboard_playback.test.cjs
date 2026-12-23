const test = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const fs = require("node:fs");

test("movies refresh independently and preserve playback and date selection", async () => {
    const nodes = {};
    const get = id => nodes[id] ??= {replaceChildren(...options) { this.options = options; }};
    const select = get("movie-choice");
    const player = get("movie-player");
    let next;
    let data = ["rolling", "2026-12-19"].map(id => ({id, first: 1, last: 2, generated: 3, frames: 74}));
    vm.runInNewContext(fs.readFileSync(__dirname + "/../static/playback.js", "utf8"), {
        document: {getElementById: get}, AbortController, Option: class {},
        clearTimeout() {}, setTimeout(fn, ms) { if (ms === 300000) next = fn; },
        fetch: async () => ({ok: true, json: async () => data})
    });
    await new Promise(resolve => setImmediate(resolve));
    assert.match(player.src, /rolling.mp4\?generated=3$/);
    assert.match(get("movie-details").textContent, /74 frames/);
    data[0].generated = 4;
    player.paused = false;
    await next();
    assert.match(player.src, /generated=3$/);
    player.paused = true;
    await next();
    assert.match(player.src, /generated=4$/);
    Object.assign(data[0], {daylight: true, latest_capture: Date.now()});
    await next();
    assert.match(get("movie-details").textContent, /^Daylight only/);
    data[0].latest_capture -= 8000000;
    await next();
    assert.match(get("movie-details").textContent, /^Stale/);
    select.value = "2026-12-19";
    select.onchange();
    await next();
    assert.match(player.src, /2026-12-19.mp4/);
    assert.equal(get("movie-save").href, player.src);
    data = [];
    await next();
    assert.match(get("movie-status").textContent, /unavailable/);
});
