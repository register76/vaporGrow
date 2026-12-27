const {test} = require("node:test");
const assert = require("node:assert/strict");
const {problem, upload} = require("../static/photos.js");

test("photo picker limits", () => {
    for (const type of ["image/heic", "image/heif", "", "application/octet-stream"])
        assert.equal(problem({type, name: "IMG_8163.HEIC", size: 3600000}), "");
    assert.ok(problem({type: "video/quicktime", name: "x.mov", size: 200}));
    assert.ok(problem({type: "image/jpeg", size: 13 * 1024 ** 2}));
    assert.equal(problem({type: "image/png", size: 200}), "");
});

test("a failed second upload preserves the saved entry number and retry guidance", async t => {
    let sent = 0;
    t.mock.method(global, "fetch", async (path, options) => {
        assert.equal(path, "/api/garden/entries/17/photos");
        assert.equal(options.headers["X-VaporGrow-Journal"], "1");
        return ++sent === 1 ? {ok: true, json: async () => ({id: "test"})} : {ok: false, status: 507};
    });
    const files = Array(2).fill({type: "image/jpeg", size: 400});
    assert.match(await upload(17, files, {}), /1 of 2 confirmed.*space.*#17/);
});
