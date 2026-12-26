const test = require("node:test");
const assert = require("node:assert/strict");
const journal = require("../static/journal.js");
const zone = "America/New_York";

test("Garden local date rolls over at Eastern midnight, independent of browser zone", () => {
    assert.equal(journal.local(new Date("2027-01-02T04:59Z"), zone), "2027-01-01T23:59");
    assert.equal(journal.local(new Date("2027-01-02T05:00Z"), zone), "2027-01-02T00:00");
    assert.equal(journal.timestamp("2027-04-10", "", zone), null);
    assert.equal(journal.timestamp("2027-04-10", "09:10", zone), "2027-04-10T13:10:00.000Z");
    assert.equal(journal.timestamp("2027-01-10", "09:10", zone), "2027-01-10T14:10:00.000Z");
});

test("Nonexistent and ambiguous Eastern times require clarification", () => {
    assert.throws(() => journal.timestamp("2027-03-14", "02:30", zone));
    assert.throws(() => journal.timestamp("2027-11-07", "01:30", zone));
});

test("Validate optional details, positive values and paired units", () => {
    journal.validate({}, "Bed prepared");
    journal.validate({amount: 1.5, unit: "L"}, "");
    for (const details of [{}, {amount: 1}, {unit: "L"}, {height: 1},
        {count: 0}, {count: 1.5}, {height: -1, height_unit: "cm"}]) {
        assert.throws(() => journal.validate(details, ""));
    }
});

test("Form covers all activity types and uses weight and volume appropriately", () => {
    assert.equal(Object.keys(journal.activities).length, 12);
    assert.deepEqual(journal.activities.pruning.slice(1), ["material", "count", "reason"]);
    assert.ok(journal.activities.fungicide.includes("target_disease"));
    assert.ok(journal.activities.neem_oil.includes("dilution"));
    assert.ok(!journal.units("neem_oil").includes("lb"));
    assert.ok(!journal.units("harvest").includes("L"));
    assert.equal(journal.units("fertilizer").length, 8);
});
