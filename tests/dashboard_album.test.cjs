const test = require("node:test");
const assert = require("node:assert/strict");
const {readFileSync} = require("node:fs");
const album = require("../static/album.js");
const journal = require("../static/journal.js");
const views = require("../static/views.js");
const digest = "a".repeat(64);
test("album media paths derive only from validated identities, not supplied URLs", () => {
    const item = {id: "journal:3:" + digest, source: "journal", entry_id: 3,
        thumbnail: "https://evil.example", image: "https://evil.example"};
    assert.deepEqual(album.imagePaths(item), {
        thumbnail: "/api/garden/entries/3/photos/" + digest + "/thumb",
        image: "/api/garden/entries/3/photos/" + digest + "/image", entry: "#/journal?entry=3"
    });
    assert.equal(album.imagePaths({...item, entry_id: 4}), null);
    assert.equal(album.imagePaths({...item, id: "journal:3:../../bad"}), null);
    const camera = {id: "camera:VL-001:1798830907210", source: "VL-001"};
    assert.deepEqual(album.imagePaths(camera), {
        thumbnail: "/api/garden/album/cameras/VL-001/1798830907210/thumb",
        image: "/api/garden/album/cameras/VL-001/1798830907210/image"
    });
    assert.equal(album.imagePaths({...camera, source: "VL-002"}), null);
    assert.equal(album.imagePaths({...camera, id: "camera:../x:1798830907210"}), null);
});
test("capture time provenance and filter pagination remain explicit", () => {
    assert.match(album.dateDetails({date_basis: "journal", captured: null}), /capture time unknown/);
    assert.match(album.dateDetails({date_basis: "exif", captured: "2026-12-26T13:24:00"}), /timezone unknown/);
    assert.match(album.dateDetails({date_basis: "camera", captured: "2026-12-26T12:01:00-05:00"}), /12:01 · garden local time/);
    const params = album.query({
        source: "VL-001", mode: "all", start: "2026-12-26", end: "2026-12-27", season_id: ""
    }, "before|key");
    assert.equal(params.get("limit"), "48");
    assert.equal(params.get("source"), "VL-001");
    assert.equal(params.get("before"), "before|key");
    assert.equal(params.has("season_id"), false);
});
test("album and precise journal deep links use the existing view router", () => {
    assert.equal(views("#/album", ["garden", "album"]), "album");
    assert.equal(views("#/journal?entry=3", ["garden", "journal"]), "journal");
    assert.equal(journal.linkedEntry("#/journal?entry=3"), "3");
    assert.equal(journal.linkedEntry("#/journal?entry=3&bad=true"), null);
    assert.equal(journal.linkedEntry("#/journal"), null);
    assert.equal(journal.linkedEntry("#/journal?entry=0"), null);
    const html = readFileSync(require.resolve("../static/index.html"), "utf8");
    assert.match(html, /id="album-link"/);
    assert.match(html, /id="album-view"/);
    assert.match(html, /src="\/static\/album.js"/);
});
