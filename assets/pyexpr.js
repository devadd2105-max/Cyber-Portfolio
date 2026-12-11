/*
 * A tiny, safe interpreter for one line of Python expressions.
 * It never calls JavaScript's eval: input is tokenised and parsed by hand.
 *
 * Supports: int (arbitrary size), float, str, True/False/None, + - * / // % **,
 * comparisons, brackets, `name = expr`, and builtins passed in by the caller.
 */
(function (root) {
  "use strict";

  class PyError extends Error {
    constructor(type, msg, col) { super(msg); this.type = type; this.col = col; }
  }

  const KEYWORDS = new Set(["import", "from", "def", "class", "for", "while", "if", "else", "elif", "return",
    "lambda", "with", "try", "except", "finally", "raise", "pass", "break", "continue", "global", "del", "yield", "async", "await", "assert", "nonlocal"]);

  // ------------------------------------------------------------------ tokens
  function tokenize(src) {
    const toks = [];
    let i = 0;
    while (i < src.length) {
      const c = src[i];
      if (c === " " || c === "\t") { i++; continue; }
      if (c === "#") break;
      const start = i;
      if (/[0-9]/.test(c) || (c === "." && /[0-9]/.test(src[i + 1] || ""))) {
        const m = /^(?:\d[\d_]*)?(?:\.\d[\d_]*|\.)?(?:[eE][+-]?\d+)?/.exec(src.slice(i));
        const text = m[0].replace(/_/g, "");
        i += m[0].length;
        if (/[A-Za-z_]/.test(src[i] || "")) throw new PyError("SyntaxError", "invalid decimal literal", start);
        const isFloat = /[.eE]/.test(text);
        toks.push({ k: "num", v: isFloat ? { t: "float", v: parseFloat(text) } : { t: "int", v: BigInt(text) }, col: start });
        continue;
      }
      if (c === "'" || c === '"') {
        let out = "";
        i++;
        let closed = false;
        while (i < src.length) {
          const d = src[i];
          if (d === "\\") {
            const e = src[i + 1];
            out += ({ n: "\n", t: "\t", "\\": "\\", "'": "'", '"': '"', r: "\r", "0": "\0" })[e] ?? ("\\" + (e ?? ""));
            i += 2;
            continue;
          }
          if (d === c) { closed = true; i++; break; }
          out += d; i++;
        }
        if (!closed) throw new PyError("SyntaxError", "unterminated string literal (detected at line 1)", start);
        toks.push({ k: "str", v: { t: "str", v: out }, col: start });
        continue;
      }
      if (/[A-Za-z_]/.test(c)) {
        const m = /^[A-Za-z_]\w*/.exec(src.slice(i));
        i += m[0].length;
        toks.push({ k: KEYWORDS.has(m[0]) ? "kw" : "name", v: m[0], col: start });
        continue;
      }
      const two = src.slice(i, i + 2);
      if (["**", "//", "==", "!=", "<=", ">="].includes(two)) { toks.push({ k: "op", v: two, col: start }); i += 2; continue; }
      if ("+-*/%()<>=,".includes(c)) { toks.push({ k: "op", v: c, col: start }); i++; continue; }
      throw new PyError("SyntaxError", `invalid character '${c}'`, start);
    }
    toks.push({ k: "eof", col: src.length });
    return toks;
  }

  // ----------------------------------------------------------------- values
  const NONE = { t: "none" };
  const bool = (b) => ({ t: "bool", v: !!b });
  const typeName = (x) => ({ int: "int", float: "float", str: "str", bool: "bool", none: "NoneType", fn: "builtin_function_or_method" })[x.t];
  const isNum = (x) => x.t === "int" || x.t === "float" || x.t === "bool";
  const asBig = (x) => (x.t === "bool" ? (x.v ? 1n : 0n) : x.v);
  const asFloat = (x) => (x.t === "float" ? x.v : Number(asBig(x)));

  function floatRepr(v) {
    if (Number.isNaN(v)) return "nan";
    if (!Number.isFinite(v)) return v > 0 ? "inf" : "-inf";
    const a = Math.abs(v);
    if (a !== 0 && (a >= 1e16 || a < 1e-4)) {
      return v.toExponential().replace(/e([+-])(\d)$/, "e$10$2");
    }
    const s = String(v);
    return Number.isInteger(v) ? s + ".0" : s;
  }

  function strRepr(s) {
    const q = s.includes("'") && !s.includes('"') ? '"' : "'";
    let out = "";
    for (const ch of s) {
      if (ch === "\\") out += "\\\\";
      else if (ch === "\n") out += "\\n";
      else if (ch === "\t") out += "\\t";
      else if (ch === "\r") out += "\\r";
      else if (ch === q) out += "\\" + q;
      else out += ch;
    }
    return q + out + q;
  }

  function repr(x) {
    switch (x.t) {
      case "int": return x.v.toString();
      case "float": return floatRepr(x.v);
      case "str": return strRepr(x.v);
      case "bool": return x.v ? "True" : "False";
      case "none": return "None";
      case "fn": return `<function ${x.name} at 0x7f3a${(x.name.length * 4099).toString(16).padStart(8, "0")}>`;
      default: return "?";
    }
  }
  const str = (x) => (x.t === "str" ? x.v : repr(x));

  function truthy(x) {
    if (x.t === "none") return false;
    if (x.t === "str") return x.v.length > 0;
    if (x.t === "float") return x.v !== 0;
    if (x.t === "int") return x.v !== 0n;
    if (x.t === "bool") return x.v;
    return true;
  }

  const unsupported = (op, a, b) =>
    new PyError("TypeError", `unsupported operand type(s) for ${op}: '${typeName(a)}' and '${typeName(b)}'`);

  function floorDivBig(a, b) {
    const q = a / b;
    return (a % b !== 0n && (a < 0n) !== (b < 0n)) ? q - 1n : q;
  }

  function binop(op, a, b) {
    if (["==", "!=", "<", ">", "<=", ">="].includes(op)) return compare(op, a, b);
    if (op === "+" && a.t === "str") {
      if (b.t !== "str") throw new PyError("TypeError", `can only concatenate str (not "${typeName(b)}") to str`);
      return { t: "str", v: a.v + b.v };
    }
    if (op === "*" && (a.t === "str" || b.t === "str")) {
      const s = a.t === "str" ? a : b, n = a.t === "str" ? b : a;
      if (n.t !== "int" && n.t !== "bool") throw new PyError("TypeError", `can't multiply sequence by non-int of type '${typeName(n)}'`);
      const count = Number(asBig(n));
      if (count * s.v.length > 100000) throw new PyError("MemoryError", "");
      return { t: "str", v: count > 0 ? s.v.repeat(count) : "" };
    }
    if (op === "%" && a.t === "str") throw new PyError("TypeError", "not all arguments converted during string formatting");
    if (!isNum(a) || !isNum(b)) throw unsupported(op, a, b);

    const floaty = a.t === "float" || b.t === "float";
    if (op === "/") {
      const d = asFloat(b);
      if (d === 0) throw new PyError("ZeroDivisionError", "division by zero");
      return { t: "float", v: asFloat(a) / d };
    }
    if (floaty) {
      const x = asFloat(a), y = asFloat(b);
      switch (op) {
        case "+": return { t: "float", v: x + y };
        case "-": return { t: "float", v: x - y };
        case "*": return { t: "float", v: x * y };
        case "//": if (y === 0) throw new PyError("ZeroDivisionError", "float floor division by zero"); return { t: "float", v: Math.floor(x / y) };
        case "%": { if (y === 0) throw new PyError("ZeroDivisionError", "float modulo"); const r = x % y; return { t: "float", v: r !== 0 && (r < 0) !== (y < 0) ? r + y : r }; }
        case "**": {
          if (x === 0 && y < 0) throw new PyError("ZeroDivisionError", "0.0 cannot be raised to a negative power");
          const r = Math.pow(x, y);
          if (!Number.isFinite(r) && Number.isFinite(x) && Number.isFinite(y)) throw new PyError("OverflowError", "(34, 'Numerical result out of range')");
          return { t: "float", v: r };
        }
      }
    }
    const x = asBig(a), y = asBig(b);
    switch (op) {
      case "+": return { t: "int", v: x + y };
      case "-": return { t: "int", v: x - y };
      case "*": return { t: "int", v: x * y };
      case "//": if (y === 0n) throw new PyError("ZeroDivisionError", "integer division or modulo by zero"); return { t: "int", v: floorDivBig(x, y) };
      case "%": { if (y === 0n) throw new PyError("ZeroDivisionError", "integer modulo by zero"); return { t: "int", v: x - floorDivBig(x, y) * y }; }
      case "**": {
        if (y < 0n) {
          if (x === 0n) throw new PyError("ZeroDivisionError", "0.0 cannot be raised to a negative power");
          return { t: "float", v: Math.pow(Number(x), Number(y)) };
        }
        const absx = x < 0n ? -x : x;
        if (absx > 1n && y > 20000n) throw new PyError("OverflowError", "that number is too big for this little terminal");
        return { t: "int", v: x ** y };
      }
    }
    throw unsupported(op, a, b);
  }

  function compare(op, a, b) {
    let r;
    if (isNum(a) && isNum(b)) {
      if (a.t === "float" || b.t === "float") { const x = asFloat(a), y = asFloat(b); r = { "==": x === y, "!=": x !== y, "<": x < y, ">": x > y, "<=": x <= y, ">=": x >= y }[op]; }
      else { const x = asBig(a), y = asBig(b); r = { "==": x === y, "!=": x !== y, "<": x < y, ">": x > y, "<=": x <= y, ">=": x >= y }[op]; }
    } else if (a.t === "str" && b.t === "str") {
      r = { "==": a.v === b.v, "!=": a.v !== b.v, "<": a.v < b.v, ">": a.v > b.v, "<=": a.v <= b.v, ">=": a.v >= b.v }[op];
    } else if (op === "==" || op === "!=") {
      const same = a.t === b.t && (a.t === "none" || a === b);
      r = op === "==" ? same : !same;
    } else {
      throw new PyError("TypeError", `'${op}' not supported between instances of '${typeName(a)}' and '${typeName(b)}'`);
    }
    return bool(r);
  }

  // ----------------------------------------------------------------- parser
  function parse(src) {
    const toks = tokenize(src);
    let p = 0;
    const peek = () => toks[p];
    const next = () => toks[p++];
    const isOp = (v) => peek().k === "op" && peek().v === v;
    const fail = (t) => { throw new PyError("SyntaxError", "invalid syntax", (t || peek()).col); };
    const expect = (v) => { if (!isOp(v)) fail(); return next(); };

    function atom() {
      const t = peek();
      if (t.k === "num" || t.k === "str") {
        next();
        let node = { n: "lit", v: t.v };
        while (t.k === "str" && peek().k === "str") node = { n: "lit", v: { t: "str", v: node.v.v + next().v.v } };
        return node;
      }
      if (t.k === "name") {
        next();
        if (t.v === "True" || t.v === "False") return { n: "lit", v: bool(t.v === "True") };
        if (t.v === "None") return { n: "lit", v: NONE };
        return { n: "name", id: t.v, col: t.col };
      }
      if (isOp("(")) {
        next();
        if (isOp(")")) fail();
        const e = expr();
        expect(")");
        return e;
      }
      fail();
    }
    function call() {
      let node = atom();
      while (isOp("(")) {
        next();
        const args = [];
        if (!isOp(")")) {
          args.push(expr());
          while (isOp(",")) { next(); if (isOp(")")) break; args.push(expr()); }
        }
        expect(")");
        node = { n: "call", fn: node, args };
      }
      return node;
    }
    function power() {
      const base = call();
      if (isOp("**")) { next(); return { n: "bin", op: "**", a: base, b: unary() }; }
      return base;
    }
    function unary() {
      if (isOp("-") || isOp("+")) { const op = next().v; return { n: "un", op, a: unary() }; }
      if (peek().k === "name" && peek().v === "not") { next(); return { n: "not", a: unary() }; }
      return power();
    }
    function term() {
      let a = unary();
      while (["*", "/", "//", "%"].some(isOp)) { const op = next().v; a = { n: "bin", op, a, b: unary() }; }
      return a;
    }
    function sum() {
      let a = term();
      while (isOp("+") || isOp("-")) { const op = next().v; a = { n: "bin", op, a, b: term() }; }
      return a;
    }
    function expr() {
      let a = sum();
      while (["==", "!=", "<", ">", "<=", ">="].some(isOp)) { const op = next().v; a = { n: "bin", op, a, b: sum() }; }
      return a;
    }

    if (peek().k === "eof") return null;
    if (peek().k === "kw") fail();
    let stmt;
    if (peek().k === "name" && toks[p + 1].k === "op" && toks[p + 1].v === "=") {
      const target = next().v;
      next();
      stmt = { n: "assign", id: target, e: expr() };
    } else {
      stmt = expr();
    }
    if (peek().k !== "eof") fail();
    return stmt;
  }

  // ---------------------------------------------------------------- evaluate
  function evaluate(node, env, builtins) {
    switch (node.n) {
      case "lit": return node.v;
      case "name": {
        if (Object.prototype.hasOwnProperty.call(env, node.id)) return env[node.id];
        if (Object.prototype.hasOwnProperty.call(builtins, node.id)) return builtins[node.id];
        const known = [...Object.keys(env), ...Object.keys(builtins)];
        const guess = closest(node.id, known);
        throw new PyError("NameError", `name '${node.id}' is not defined` + (guess ? `. Did you mean: '${guess}'?` : ""));
      }
      case "un": {
        const a = evaluate(node.a, env, builtins);
        if (!isNum(a)) throw new PyError("TypeError", `bad operand type for unary ${node.op}: '${typeName(a)}'`);
        if (node.op === "+") return a.t === "bool" ? { t: "int", v: asBig(a) } : a;
        return a.t === "float" ? { t: "float", v: -a.v } : { t: "int", v: -asBig(a) };
      }
      case "not": return bool(!truthy(evaluate(node.a, env, builtins)));
      case "bin": return binop(node.op, evaluate(node.a, env, builtins), evaluate(node.b, env, builtins));
      case "call": {
        const fn = evaluate(node.fn, env, builtins);
        const args = node.args.map((a) => evaluate(a, env, builtins));
        if (fn.t !== "fn") throw new PyError("TypeError", `'${typeName(fn)}' object is not callable`);
        return fn.call(args) || NONE;
      }
      case "assign": {
        if (Object.prototype.hasOwnProperty.call(builtins, node.id) && builtins[node.id].t === "fn" && builtins[node.id].protected) {
          throw new PyError("PermissionError", `[Errno 13] Permission denied: '${node.id}'`);
        }
        env[node.id] = evaluate(node.e, env, builtins);
        return NONE;
      }
    }
    throw new PyError("SystemError", "unknown node");
  }

  function closest(word, options) {
    let best = null, bestD = Infinity;
    for (const o of options) {
      const d = distance(word.toLowerCase(), o.toLowerCase());
      if (d < bestD) { bestD = d; best = o; }
    }
    return bestD <= Math.max(1, Math.floor(word.length / 3)) ? best : null;
  }
  function distance(a, b) {
    const dp = Array.from({ length: a.length + 1 }, (_, i) => [i]);
    for (let j = 1; j <= b.length; j++) dp[0][j] = j;
    for (let i = 1; i <= a.length; i++)
      for (let j = 1; j <= b.length; j++)
        dp[i][j] = Math.min(dp[i - 1][j] + 1, dp[i][j - 1] + 1, dp[i - 1][j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    return dp[a.length][b.length];
  }

  // ----------------------------------------------------------------- builtins
  function fn(name, call, extra) { return Object.assign({ t: "fn", name, call }, extra || {}); }

  function standardBuiltins(write) {
    const need = (name, args, n) => {
      if (args.length !== n) throw new PyError("TypeError", `${name}() takes exactly ${n === 1 ? "one argument" : n + " arguments"} (${args.length} given)`);
    };
    return {
      print: fn("print", (args) => { write(args.map(str).join(" ")); return NONE; }),
      len: fn("len", (args) => {
        need("len", args, 1);
        if (args[0].t !== "str") throw new PyError("TypeError", `object of type '${typeName(args[0])}' has no len()`);
        return { t: "int", v: BigInt([...args[0].v].length) };
      }),
      type: fn("type", (args) => { need("type", args, 1); write(`<class '${typeName(args[0])}'>`); return NONE; }),
      abs: fn("abs", (args) => {
        need("abs", args, 1);
        const a = args[0];
        if (!isNum(a)) throw new PyError("TypeError", `bad operand type for abs(): '${typeName(a)}'`);
        return a.t === "float" ? { t: "float", v: Math.abs(a.v) } : { t: "int", v: asBig(a) < 0n ? -asBig(a) : asBig(a) };
      }),
      str: fn("str", (args) => ({ t: "str", v: args.length ? str(args[0]) : "" })),
      int: fn("int", (args) => {
        if (!args.length) return { t: "int", v: 0n };
        const a = args[0];
        if (a.t === "float") { if (!Number.isFinite(a.v)) throw new PyError("ValueError", "cannot convert float to integer"); return { t: "int", v: BigInt(Math.trunc(a.v)) }; }
        if (a.t === "str") {
          const s = a.v.trim().replace(/_/g, "");
          if (!/^[+-]?\d+$/.test(s)) throw new PyError("ValueError", `invalid literal for int() with base 10: ${strRepr(a.v)}`);
          return { t: "int", v: BigInt(s) };
        }
        if (isNum(a)) return { t: "int", v: asBig(a) };
        throw new PyError("TypeError", `int() argument must be a string or a real number, not '${typeName(a)}'`);
      }),
      float: fn("float", (args) => {
        if (!args.length) return { t: "float", v: 0 };
        const a = args[0];
        if (a.t === "str") {
          const s = a.v.trim().toLowerCase();
          const v = s === "inf" || s === "+inf" ? Infinity : s === "-inf" ? -Infinity : s === "nan" ? NaN : (/^[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?$/.test(s) ? parseFloat(s) : null);
          if (v === null) throw new PyError("ValueError", `could not convert string to float: ${strRepr(a.v)}`);
          return { t: "float", v };
        }
        if (isNum(a)) return { t: "float", v: asFloat(a) };
        throw new PyError("TypeError", `float() argument must be a string or a real number, not '${typeName(a)}'`);
      }),
    };
  }

  /** Run one line. Returns { ok: true, value } or { ok: false, lines: [...traceback] }. */
  function run(src, env, builtins) {
    try {
      const tree = parse(src);
      if (!tree) return { ok: true, value: NONE };
      return { ok: true, value: evaluate(tree, env, builtins), assigned: tree.n === "assign" };
    } catch (e) {
      if (!(e instanceof PyError)) throw e;
      if (e.type === "SyntaxError") {
        const col = Math.max(0, Math.min(e.col ?? 0, src.length));
        const lead = src.length - src.trimStart().length;
        return { ok: false, lines: ['  File "<stdin>", line 1', "    " + src.trim(), "    " + " ".repeat(Math.max(0, col - lead)) + "^", `SyntaxError: ${e.message}`] };
      }
      return { ok: false, lines: ["Traceback (most recent call last):", '  File "<stdin>", line 1, in <module>', e.message ? `${e.type}: ${e.message}` : e.type] };
    }
  }

  const api = { run, repr, str, fn, standardBuiltins, PyError, NONE, closest };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.PyExpr = api;
})(typeof window !== "undefined" ? window : globalThis);
