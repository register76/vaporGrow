const test = require("node:test");
const assert = require("node:assert/strict");
const {monthCells, shiftMonth, gardenDay, groupItems, overdue, journalIconPath, journalIcon} = require("../static/calendar.js");

test("Sunday-first month grids preserve leap years and seven columns", () => {
    const january = monthCells("2027-01");
    assert.equal(january.length, 42);
    assert.equal(january[5], "2027-01-01");
    assert.equal(january[35], "2027-01-31");
    assert.equal(january.filter(Boolean).length, 31);
    assert.equal(monthCells("2028-02").filter(Boolean).length, 29);
    assert.equal(monthCells("2027-02").filter(Boolean).length, 28);
    assert.equal(monthCells("2026-02").length, 28);
    for (const month of ["2027-01", "2027-02", "2027-03", "2027-04", "2028-02"])
        assert.equal(monthCells(month).length % 7, 0);
});

test("month navigation rolls years without browser timezone shifts", () => {
    assert.equal(shiftMonth("2027-01", -1), "2026-12");
    assert.equal(shiftMonth("2027-12", 1), "2028-01");
    assert.equal(gardenDay(new Date("2027-01-02T02:00:00Z"), "America/New_York"), "2027-01-01");
    assert.equal(gardenDay(new Date("2027-07-02T04:00:00Z"), "America/New_York"), "2027-07-02");
});

test("plans and journal records group on their own dates without conflating identity", () => {
    const data = {month: "2027-01", tasks: [{id: "one", due_date: "2027-01-02"}, {id: "two", due_date:"2027-02-01"}],
        entries: [{id: 1, local_date: "2027-01-02"}, {id: 2, local_date: "2027-01-04"}]};
    const result = groupItems(data);
    assert.deepEqual(result.get("2027-01-02").map(x => x.type), ["task", "journal"]);
    assert.equal(result.get("2027-01-04")[0].item.id, 2);
    assert.equal(result.has("2027-02-01"), false);
});

test("only planned tasks before today's garden date are overdue", () => {
    for (const status of ["completed", "cancelled"])
        assert.equal(overdue({status, due_date:"2027-01-01"}, "2027-01-02"), false);
    assert.equal(overdue({status:"planned", due_date:"2027-01-01"}, "2027-01-02"), true);
    assert.equal(overdue({status:"planned", due_date:"2027-01-02"}, "2027-01-02"), false);
    assert.equal(overdue({status:"planned", due_date:"2027-01-03"}, "2027-01-02"), false);
});

test("every supported backend journal activity maps to its own outline glyph", () => {
    const fs = require("node:fs");
    const source = fs.readFileSync(require.resolve("../backend/garden_journal.py"), "utf8");
    const declaration = source.match(/Activity = Literal\[([\s\S]*?)\]/)[1];
    const activities = [...declaration.matchAll(/"([a-z_]+)"/g)].map(match => match[1]);
    assert.equal(activities.length, 12);
    const paths = activities.map(journalIconPath);
    assert.equal(new Set(paths).size, activities.length);
    for (const path of paths) assert.match(path, /^M[0-9]/);
});

test("unknown or untrusted journal activity values fall back to the note glyph", () => {
    const note = journalIconPath("note");
    for (const activity of [null, undefined, "", "future_activity", "__proto__", "constructor", "<svg onload=alert(1)>", 42, {}]) {
        assert.equal(journalIconPath(activity), note);
    }
});

test("calendar icons use static SVG paths and are decorative for assistive technology", () => {
    const doc = {
        createElementNS(ns, tag) {
            assert.equal(ns, "http://www.w3.org/2000/svg");
            return {tag, attributes: {}, children: [],
                setAttribute(key, value) { this.attributes[key] = value; },
                append(child) { this.children.push(child); }
            };
        }
    };
    const icon = journalIcon("sowing", doc);
    assert.equal(icon.tag, "svg");
    assert.equal(icon.attributes["aria-hidden"], "true");
    assert.equal(icon.attributes.focusable, "false");
    assert.equal(icon.attributes.viewBox, "0 0 24 24");
    assert.equal(icon.children.length, 1);
    assert.equal(icon.children[0].tag, "path");
    assert.equal(icon.children[0].attributes.d, journalIconPath("sowing"));
    assert.equal(journalIcon("unexpected", doc).children[0].attributes.d, journalIconPath("note"));
});
