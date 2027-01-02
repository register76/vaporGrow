const test = require("node:test");
const assert = require("node:assert/strict");
const {monthCells, shiftMonth, gardenDay, groupItems, overdue} = require("../static/calendar.js");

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
