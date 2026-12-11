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

test("I-Think stays private: no code link", () => {
  const p = SITE.projects.find((x) => x.id === "i-think");
  assert.strictEqual(p.code, "");
  assert.strictEqual(p.page, "");
});

test("templates and drafts are not published", () => {
  for (const w of [...SITE.writeups, ...SITE.reflections]) {
    assert.ok(!w.slug.startsWith("_"), w.slug);
    assert.ok(!w.draft, w.slug);
  }
});
