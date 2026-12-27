const test = require("node:test");
const assert = require("node:assert/strict");
const selectView = require("../static/views.js");
const pages = ["garden", "journal", "overview", "history", "camera", "power",
    "atmosphere", "risks", "analytics", "health"];

test("all ten menu views support direct links and old bookmarks", () => {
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
