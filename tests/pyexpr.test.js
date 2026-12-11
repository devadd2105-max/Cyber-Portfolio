// node --test tests/
const test = require("node:test");
const assert = require("node:assert");
const Py = require("../assets/pyexpr.js");

function show(src, env = {}) {
  const lines = [];
  const b = Py.standardBuiltins((t) => lines.push(t));
  b.projects = Py.fn("projects", () => { lines.push("[projects]"); return Py.NONE; }, { protected: true });
  const r = Py.run(src, env, b);
  if (!r.ok) return r.lines.join("\n");
  if (!r.assigned && r.value.t !== "none") lines.push(Py.repr(r.value));
  return lines.join("\n");
}

test("arithmetic matches Python", () => {
  const cases = {
    "40 + 2": "42", "2**64": "18446744073709551616", "7 / 2": "3.5", "7 // 2": "3", "-7 // 2": "-4",
    "-7 % 3": "2", "7 % -3": "-2", "2 ** -1": "0.5", "-2**2": "-4", "(1 + 2) * 3": "9", "0.1 + 0.2": "0.30000000000000004",
    "4 / 2": "2.0", "1e16": "1e+16", "0.00001": "1e-05", "1_000 + 1": "1001", "3 > 2": "True", "1 == 1.0": "True",
    "True + 1": "2", "not 0": "True", "10**20 / 1": "1e+20", "2.5 // 1": "2.0",
  };
  for (const [src, want] of Object.entries(cases)) assert.strictEqual(show(src), want, src);
});

test("strings and builtins", () => {
  assert.strictEqual(show('print("hello")'), "hello");
  assert.strictEqual(show('"ab" * 3'), "'ababab'");
  assert.strictEqual(show("\"it's\""), '"it\'s"');
  assert.strictEqual(show('len("Devadarshan")'), "11");
  assert.strictEqual(show('print("a", 1, 2.0, None)'), "a 1 2.0 None");
  assert.strictEqual(show('int("42") + float("0.5")'), "42.5");
  assert.strictEqual(show("type(1.5)"), "<class 'float'>");
});

test("errors look like Python's", () => {
  assert.strictEqual(show("qwert"),
    "Traceback (most recent call last):\n  File \"<stdin>\", line 1, in <module>\nNameError: name 'qwert' is not defined");
  assert.match(show("projets()"), /NameError: name 'projets' is not defined. Did you mean: 'projects'\?/);
  assert.match(show("1/0"), /ZeroDivisionError: division by zero$/);
  assert.match(show('"a" + 1'), /TypeError: can only concatenate str \(not "int"\) to str$/);
  assert.match(show("1 +"), /SyntaxError: invalid syntax$/);
  assert.match(show("ls -la /"), /SyntaxError: invalid syntax$/);
  assert.match(show('"open'), /SyntaxError: unterminated string literal/);
  assert.match(show("projects = 1"), /PermissionError: \[Errno 13\] Permission denied: 'projects'/);
  assert.match(show("9**999999"), /OverflowError/);
});

test("variables persist in the session", () => {
  const env = {};
  show("x = 6", env);
  assert.strictEqual(show("x * 7", env), "42");
});

test("never evaluates JavaScript", () => {
  for (const src of ["alert(1)", "constructor.constructor('return 1')()", "window", "__proto__", "eval('1')"]) {
    assert.match(show(src), /Error/, src);
  }
});
