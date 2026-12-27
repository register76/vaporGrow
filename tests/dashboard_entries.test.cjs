const test = require("node:test");
const assert = require("node:assert/strict");
const {preview, detailLines} = require("../static/journal.js");

test("compact notes preserve the full original record", () => {
    const notes = "  Existing bed.\n\n  Planned preparation:\n- Compost";
    const item = {notes, details: {method: "Cutback"}};
    assert.equal(preview(item), "Existing bed. Planned preparation: - Compost");
    assert.equal(item.notes, notes);
    assert.deepEqual(detailLines(item.details), ["Method · Cutback"]);
});

test("entries without notes preview details with units or an entry ID", () => {
    assert.equal(preview({details: {amount: 2, unit: "gal"}}), "Amount · 2 gal");
    assert.equal(preview({notes: " ", details: {height: 8, height_unit: "in"}}), "Height · 8 in");
    assert.equal(preview({id: 17, details: {}}), "View entry #17");
});

test("expanded prose reflows while paragraphs and lists remain distinct", () => {
    const {displayNotes} = require("../static/journal.js");
    const notes = "Collected soil from 10 locations\r\nthroughout the bed.\n\nPlans:\n- Add\ncompost\n- Water\n\n1. Test\n2. Record";
    assert.equal(displayNotes(notes),
        "Collected soil from 10 locations throughout the bed.\n\nPlans:\n- Add compost\n- Water\n\n1. Test\n2. Record");
});
