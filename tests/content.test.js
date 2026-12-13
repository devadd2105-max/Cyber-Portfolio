const test = require("node:test");
const assert = require("node:assert");
global.window = {};
require("../assets/data.js");
const SITE = global.window.SITE;

test("every project has an id, a tagline and only https links", () => {
  const ids = new Set();
  for (const p of SITE.projects) {
    assert.ok(p.id && !ids.has(p.id), p.id);
    ids.add(p.id);
    assert.ok(p.tagline && p.what, p.id);
    for (const url of [p.page, p.code].filter(Boolean)) assert.match(url, /^https:\/\//, p.id);
  }
});

test("only security projects are listed", () => {
  for (const p of SITE.projects) assert.strictEqual(p.group, "security", p.id);
});

test("private repositories have no links", () => {
  for (const id of ["defence-hub", "web-guard"]) {
    const p = SITE.projects.find((x) => x.id === id);
    assert.strictEqual(p.code, "");
    assert.strictEqual(p.page, "");
  }
});

test("templates and drafts are not published", () => {
  for (const w of [...SITE.writeups, ...SITE.reflections]) {
    assert.ok(!w.slug.startsWith("_"), w.slug);
    assert.ok(!w.draft, w.slug);
  }
});
