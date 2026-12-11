/* The terminal: a Python-style prompt whose functions show the portfolio. */
(function () {
  "use strict";

  const SITE = window.SITE;
  const Py = window.PyExpr;
  const $ = (id) => document.getElementById(id);
  const log = $("log"), screen = $("screen"), input = $("cmd"), form = $("promptline"), ghost = $("ghost");
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const sleep = (ms) => new Promise((r) => setTimeout(r, reduceMotion ? 0 : ms));

  const env = {};
  const history = [];
  let hIndex = 0;
  let busy = false;
  let exited = false;
  let lastHash = "";

  // ---------------------------------------------------------------- output
  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined && text !== null) e.textContent = text;
    return e;
  }
  const span = (cls, text) => el("span", cls, text);
  function lnk(label, cmd, cls) {
    const b = el("button", "lnk" + (cls ? " " + cls : ""), label);
    b.type = "button";
    b.dataset.cmd = cmd;
    return b;
  }
  function ext(label, url) {
    const a = el("a", "ext", label);
    a.href = url;
    a.target = "_blank";
    a.rel = "noopener";
    return a;
  }
  function add(parent, ...kids) {
    for (const k of kids.flat()) if (k !== null && k !== undefined && k !== false) parent.append(typeof k === "string" ? document.createTextNode(k) : k);
    return parent;
  }
  function out(...kids) { return add(log.appendChild(el("div", "ln")), ...kids); }
  function outCls(cls, ...kids) { const d = out(...kids); d.className += " " + cls; return d; }
  const blank = () => out("");
  const comment = (text) => outCls("t-com", "# " + text);
  function joinWith(items, sep) {
    const res = [];
    items.forEach((it, i) => { if (i) res.push(sep); res.push(it); });
    return res;
  }

  // Python-dict style key/value block
  function dict(pairs) {
    out("{");
    pairs.forEach(([k, v], i) => {
      const comma = i < pairs.length - 1 ? "," : "";
      if (Array.isArray(v)) {
        const line = out("  ", span("t-str", `'${k}'`), ": [");
        v.forEach((item, j) => add(line, j ? ", " : "", span("t-str", Py.repr({ t: "str", v: item }))));
        add(line, "]" + comma);
      } else {
        out("  ", span("t-str", `'${k}'`), ": ", typeof v === "string" ? span("t-str", Py.repr({ t: "str", v })) : v, comma);
      }
    });
    out("}");
  }

  function row(key, ...val) {
    const d = el("div", "row");
    add(d, add(el("div", "k"), key), add(el("div"), ...val));
    log.appendChild(d);
    return d;
  }
  function bullet(...kids) {
    const d = el("div", "bul indent");
    add(d, span("", "•"), add(el("div"), ...kids));
    log.appendChild(d);
    return d;
  }
  function traceback(lines) { for (const l of lines) outCls("err", l); }
  function hintLine(...kids) { return outCls("dim", "# ", ...kids); }

  const next = (...cmds) => hintLine("next: ", ...joinWith(cmds.map((c) => lnk(c, c)), "  "));

  // --------------------------------------------------------------- content
  const P = SITE.profile;
  const projects = SITE.projects;
  const byGroup = (g) => projects.filter((p) => p.group === g);
  const norm = (s) => String(s).toLowerCase().replace(/[^a-z0-9]+/g, "");
  const quote = (s) => `"${s}"`;

  function attackUrl(id) {
    const [base, sub] = id.split(".");
    return `https://attack.mitre.org/techniques/${base}/` + (sub ? `${sub}/` : "");
  }

  function nameBanner() {
    const parts = P.name.split(" ");
    const surname = parts.pop();
    const d = out(span("", parts.join(" ") + " "), span("hi", surname));
    d.classList.add("name-big");
    if (P.goes_by && P.goes_by !== surname) out(span("dim", `goes by ${P.goes_by}`));
  }

  // ---------------------------------------------------------------- commands
  const COMMANDS = {};
  function command(name, help, run, opts = {}) { COMMANDS[name] = Object.assign({ name, help, run }, opts); }

  command("help", "this list", () => {
    out("Welcome to ", span("hi", "Devadarshan"), "'s security portfolio. This is a working Python prompt:");
    out("call a function to open a section, or just click anything underlined.");
    blank();
    const list = [
      ["about()", "who I am"],
      ["projects()", "security and tech projects"],
      ['project("wire-watch")', "one project in detail"],
      ["writeups()", "CTF write-ups"],
      ["achievements()", "competitions, programmes, leadership"],
      ["certs()", "certifications, earned and planned"],
      ["reflections()", "what I learned"],
      ["skills()", "what I work with"],
      ['search("ssh")', "search everything"],
      ["contact()", "where to find me"],
      ["clear()", "clear the screen"],
    ];
    for (const [cmd, what] of list) row(lnk(cmd, cmd, "t-fn"), span("dim", what));
    blank();
    out(span("dim", "It runs real Python arithmetic too: try "), lnk("2**64", "2**64"), span("dim", " or "), lnk('len("Devadarshan")', 'len("Devadarshan")'), span("dim", "."));
    out(span("dim", "Keys: ↑ ↓ history · Tab completes · Ctrl+L clears · Ctrl+C cancels"));
  });

  command("about", "who I am", () => {
    nameBanner();
    out(span("dim", `${P.role} · ${P.based_in}`));
    blank();
    out(P.summary);
    blank();
    dict([
      ["goes_by", P.goes_by],
      ["focus", P.focus],
      ["programmes", P.programmes],
      ["goal", P.goal],
    ]);
    blank();
    next("projects()", "achievements()", "writeups()", "help()");
  });

  command("projects", "all projects", () => {
    const groups = [["security", "security"], ["tech", "other tech"]];
    for (const [g, label] of groups) {
      const list = byGroup(g);
      if (!list.length) continue;
      comment(`${label} (${list.length})`);
      for (const p of list) row(lnk(p.id, `project(${quote(p.id)})`), span("", p.tagline), " ", span("faint", "· " + p.stack));
      blank();
    }
    hintLine(`project("name") for details, or click a name`);
  });

  command("project", "one project", (name) => {
    const p = projects.find((x) => norm(x.id) === norm(name) || norm(x.name) === norm(name));
    if (!p) {
      traceback(["Traceback (most recent call last):", '  File "<stdin>", line 1, in <module>', `KeyError: ${Py.repr({ t: "str", v: String(name) })}`]);
      const guess = Py.closest(String(name), projects.map((x) => x.id));
      hintLine(guess ? "did you mean " : "see ", lnk(guess ? `project(${quote(guess)})` : "projects()", guess ? `project(${quote(guess)})` : "projects()"), "?");
      return;
    }
    out(span("hi", p.name), span("dim", "  ·  " + p.stack));
    out(span("t-str", p.tagline));
    blank();
    out(p.what);
    if (p.results && p.results.length) {
      blank();
      comment("what it showed");
      p.results.forEach((r) => bullet(r));
    }
    if (p.limits) {
      blank();
      comment("honest limits");
      out(span("dim", p.limits));
    }
    if (p.attack && p.attack.length) {
      blank();
      const line = out(span("t-key", "ATT&CK  "));
      p.attack.forEach((t) => add(line, ext(t, attackUrl(t)), "  "));
    }
    blank();
    const links = [];
    if (p.page) links.push(ext("project page ↗", p.page));
    if (p.code) links.push(ext("code ↗", p.code));
    if (links.length) out(span("t-key", "open    "), ...joinWith(links, "   "));
    next("projects()");
  }, { arg: "name", ids: () => projects.map((p) => p.id) });

  command("achievements", "achievements", () => {
    comment(`achievements (${P.achievements.length}), newest first`);
    for (const a of P.achievements) {
      row(span("dim", a.when), span("hi", a.title));
      const d = row("", span("dim", a.detail));
      d.querySelector(".k").setAttribute("aria-hidden", "true");
    }
    blank();
    next("certs()", "projects()");
  });

  command("certs", "certifications", () => {
    comment("earned");
    for (const c of P.certs.earned) out(span("ok", "✓ "), span("hi", c.title), span("dim", `  ${c.by} · ${c.when}`));
    blank();
    comment("planned (listed here only until I hold the certificate)");
    for (const c of P.certs.planned) out(span("faint", "○ "), c, span("dim", "  planned"));
    blank();
    next("achievements()");
  });

  function postList(kind, list, open) {
    if (!list.length) return false;
    for (const w of list) {
      const meta = [w.date, w.category, w.difficulty, w.event, w.about].filter(Boolean).join(" · ");
      row(lnk(w.slug, `${open}(${quote(w.slug)})`), span("hi", w.title || w.slug), w.draft ? span("err", "  [draft]") : null);
      if (meta || w.summary) row("", span("dim", [meta, w.summary].filter(Boolean).join("  —  ")));
    }
    return true;
  }

  command("writeups", "CTF write-ups", () => {
    comment(`CTF write-ups (${SITE.writeups.length} published)`);
    if (!postList("writeups", SITE.writeups, "read")) {
      out("No write-ups published yet.");
      out(span("dim", "Each one will cover the challenge, my first look, what I tried, the solve and what I learned."));
      out(span("dim", "categories: crypto · forensics · web · reversing"));
    }
    blank();
    hintLine("CTF practice kit I built: ", lnk('project("flag-lab")', 'project("flag-lab")'));
  });

  function showPost(list, slug, listCmd, what) {
    const w = list.find((x) => norm(x.slug) === norm(slug));
    if (!w) {
      traceback(["Traceback (most recent call last):", '  File "<stdin>", line 1, in <module>', `FileNotFoundError: [Errno 2] No such ${what}: ${Py.repr({ t: "str", v: String(slug) })}`]);
      hintLine("see ", lnk(listCmd, listCmd));
      return;
    }
    out(span("hi", w.title || w.slug), w.draft ? span("err", "  [draft]") : null);
    const meta = [w.event, w.about, w.category, w.difficulty, w.points ? w.points + " points" : "", w.date].filter(Boolean).join(" · ");
    if (meta) out(span("dim", meta));
    const md = el("div", "md");
    md.innerHTML = w.html; // built and escaped by tools/build.py from files in this repository
    log.appendChild(md);
    next(listCmd);
  }

  command("read", "read a write-up", (slug) => showPost(SITE.writeups, slug, "writeups()", "write-up"),
    { arg: "slug", ids: () => SITE.writeups.map((w) => w.slug) });

  command("reflections", "reflections", () => {
    comment(`reflections (${SITE.reflections.length})`);
    if (!postList("reflections", SITE.reflections, "reflection")) out("No reflections published yet.");
    blank();
    hintLine("each project page also ends with its honest limits");
  });

  command("reflection", "read a reflection", (slug) => showPost(SITE.reflections, slug, "reflections()", "reflection"),
    { arg: "slug", ids: () => SITE.reflections.map((w) => w.slug) });

  command("skills", "skills", () => {
    dict(Object.entries(P.skills));
    blank();
    next("projects()");
  });

  command("contact", "contact", () => {
    for (const l of P.links) row(span("t-key", l.label.toLowerCase().replace(/\s+/g, "_")), ext(l.url.replace(/^https?:\/\//, "").replace(/\/$/, "") + " ↗", l.url));
    blank();
    out(span("dim", "To message me, use the contact form on my main portfolio."));
  });

  command("search", "search everything", (q) => {
    const term = String(q || "").trim().toLowerCase();
    if (!term) { hintLine('give it some text, for example ', lnk('search("ssh")', 'search("ssh")')); return; }
    const hits = [];
    const text = (x) => JSON.stringify(x).toLowerCase();
    for (const p of projects) if (text(p).includes(term)) hits.push(["project", p.name, `project(${quote(p.id)})`]);
    for (const a of P.achievements) if (text(a).includes(term)) hits.push(["achievement", a.title, "achievements()"]);
    for (const w of SITE.writeups) if (text(w).includes(term)) hits.push(["write-up", w.title || w.slug, `read(${quote(w.slug)})`]);
    for (const r of SITE.reflections) if (text(r).includes(term)) hits.push(["reflection", r.title || r.slug, `reflection(${quote(r.slug)})`]);
    comment(`${hits.length} result${hits.length === 1 ? "" : "s"} for ${quote(q)}`);
    for (const [kind, title, cmd] of hits) row(span("dim", kind), lnk(title, cmd));
  }, { arg: "text" });

  command("clear", "clear the screen", () => { log.textContent = ""; });

  command("exit", "exit", () => {
    out(span("dim", "Thanks for reading."));
    out(span("faint", "[process exited with code 0]  "), lnk("restart", "__restart__"));
    exited = true;
    form.classList.add("busy");
  });
  COMMANDS.quit = COMMANDS.exit;
  COMMANDS.whoami = COMMANDS.about;
  COMMANDS.writeup = COMMANDS.read;

  const TEXTS = {
    credits: () => out("Built by Balamurugan Devadarshan with plain HTML, CSS and JavaScript. Python lines are parsed by a small hand-written interpreter: no eval(), no network calls."),
    copyright: () => out("Copyright (c) 2026 Balamurugan Devadarshan.\nAll Rights Reserved."),
    license: () => add(out("Content by Balamurugan Devadarshan. Code: see "), ext("the repository ↗", "https://github.com/devadd2105-max/Cyber-Portfolio")),
  };

  // Section names used in the address bar, so a page can be linked to.
  const sections = ["about", "projects", "writeups", "achievements", "certs", "reflections", "skills", "contact", "help"];
  function hashFor(cmd) {
    const m = /^(\w+)\(\s*(?:"([^"]*)"|'([^']*)')?\s*\)$/.exec(cmd.trim());
    if (!m) return null;
    const name = m[1] === "whoami" ? "about" : m[1] === "writeup" ? "read" : m[1];
    const arg = m[2] ?? m[3];
    if (sections.includes(name) && arg === undefined) return name;
    if (["project", "read", "reflection"].includes(name) && arg && /^[a-z0-9-]+$/i.test(arg)) return `${name}-${arg.toLowerCase()}`;
    return null;
  }
  function cmdForHash(hash) {
    const h = decodeURIComponent(hash.replace(/^#\/?/, "")).toLowerCase();
    if (!h) return null;
    if (sections.includes(h)) return `${h}()`;
    const m = /^(project|read|reflection)-([a-z0-9-]+)$/.exec(h);
    return m ? `${m[1]}(${quote(m[2])})` : null;
  }

  function markActive(cmd) {
    const base = (cmd.match(/^(\w+)/) || [])[1];
    const map = { project: "projects", read: "writeups", writeup: "writeups", reflection: "reflections", whoami: "about" };
    const section = map[base] || base;
    document.querySelectorAll(".act").forEach((b) => b.classList.toggle("on", (b.dataset.cmd || "").startsWith(section + "(")));
  }

  // ---------------------------------------------------------------- python
  const builtins = Py.standardBuiltins((text) => out(text));
  for (const [name, c] of Object.entries(COMMANDS)) {
    builtins[name] = Py.fn(name, (args) => {
      if (c.arg) {
        if (args.length !== 1) throw new Py.PyError("TypeError", args.length ? `${name}() takes 1 positional argument but ${args.length} were given` : `${name}() missing 1 required positional argument: '${c.arg}'`);
        if (args[0].t !== "str") throw new Py.PyError("TypeError", `${name}() argument must be str, not '${({ int: "int", float: "float", bool: "bool", none: "NoneType", fn: "function" })[args[0].t]}'`);
        c.run(args[0].v);
      } else {
        if (args.length) throw new Py.PyError("TypeError", `${name}() takes 0 positional arguments but ${args.length} ${args.length === 1 ? "was" : "were"} given`);
        c.run();
      }
      return Py.NONE;
    }, { protected: true });
  }
  for (const [name, f] of Object.entries(TEXTS)) builtins[name] = Py.fn(name, () => { f(); return Py.NONE; }, { protected: true });

  const SHELLISH = new Set(["ls", "cd", "pwd", "cat", "sudo", "rm", "man", "git", "nmap", "ping", "ssh", "dir", "cls", "echo", "vim", "nano", "su", "chmod"]);

  function execute(src) {
    const s = src.trim();
    if (!s) return;
    if (s === "__restart__") return restart();
    const bare = /^[A-Za-z_]\w*$/.test(s) ? s : null;
    if (bare === "exit" || bare === "quit") { out("Use exit() or Ctrl-D (i.e. EOF) to exit"); return; }
    if (bare && TEXTS[bare]) { TEXTS[bare](); return; }
    if (bare && COMMANDS[bare] && !COMMANDS[bare].arg) { COMMANDS[bare].run(); return; }
    if (bare === "cls") { COMMANDS.clear.run(); return; }
    const imp = /^(?:import|from)\s+([\w.]+)/.exec(s);
    if (imp) {
      if (imp[1] === "this") {
        out("Simple is better than clever. Tested is better than trusted.");
        out("Honest limits are better than perfect scores.");
        out(span("dim", "(not quite the real Zen of Python)"));
        return;
      }
      traceback(["Traceback (most recent call last):", '  File "<stdin>", line 1, in <module>', `ModuleNotFoundError: No module named '${imp[1].split(".")[0]}'`]);
      return;
    }
    const res = Py.run(src, env, builtins);
    if (!res.ok) {
      traceback(res.lines);
      const first = s.split(/\s+/)[0];
      if (SHELLISH.has(first)) hintLine("this is a Python prompt, not a shell. Try ", lnk("help()", "help()"));
      return;
    }
    if (!res.assigned && res.value.t !== "none") out(Py.repr(res.value));
  }

  // --------------------------------------------------------------- prompt
  function echo(src) {
    return out(span("p", ">>> "), span("echo", src));
  }

  function settleScroll(anchor) {
    const outputHeight = screen.scrollHeight - anchor.offsetTop;
    if (outputHeight > screen.clientHeight - 40) screen.scrollTop = Math.max(0, anchor.offsetTop - 8);
    else screen.scrollTop = screen.scrollHeight;
  }

  function submit(src, { record = true, fromHash = false } = {}) {
    if (exited && src.trim() !== "__restart__") return;
    const anchor = echo(src === "__restart__" ? "restart()" : src);
    if (record && src.trim() && src.trim() !== "__restart__" && history[history.length - 1] !== src) history.push(src);
    hIndex = history.length;
    try {
      execute(src);
    } catch (err) {
      traceback(["Traceback (most recent call last):", '  File "<stdin>", line 1, in <module>', "RuntimeError: something went wrong in this little terminal"]);
      console.error(err);
    }
    markActive(src.trim());
    const h = hashFor(src);
    if (h && !fromHash) {
      lastHash = "#" + h;
      if (location.hash !== lastHash) history_push(lastHash);
    }
    input.value = "";
    updateGhost();
    requestAnimationFrame(() => settleScroll(anchor));
  }
  function history_push(hash) {
    try { window.history.pushState(null, "", hash); } catch (_) { location.hash = hash; }
  }

  async function typeAndRun(cmd, opts) {
    if (busy) return;
    if (exited && cmd !== "__restart__") return;
    busy = true;
    if (cmd !== "__restart__" && !reduceMotion) {
      input.value = "";
      for (const ch of cmd) { input.value += ch; await sleep(cmd.length > 20 ? 8 : 16); }
      await sleep(60);
    }
    busy = false;
    submit(cmd, opts);
  }

  function completions(value) {
    const argMatch = /(\w+)\(\s*(["'])([^"']*)$/.exec(value);
    if (argMatch && COMMANDS[argMatch[1]] && COMMANDS[argMatch[1]].ids) {
      const ids = COMMANDS[argMatch[1]].ids().filter((id) => id.startsWith(argMatch[3]));
      return { stem: argMatch[3], options: ids.map((id) => id + argMatch[2] + ")") };
    }
    const m = /([A-Za-z_]\w*)$/.exec(value);
    if (!m) return { stem: "", options: [] };
    const names = [...Object.keys(COMMANDS), ...Object.keys(TEXTS), "print", "len", "type", "abs", "str", "int", "float"];
    const options = [...new Set(names)].filter((n) => n.startsWith(m[1]) && n !== m[1]).map((n) => n + "(" + (COMMANDS[n] && !COMMANDS[n].arg ? ")" : ""));
    return { stem: m[1], options };
  }
  function commonPrefix(list) {
    if (!list.length) return "";
    let p = list[0];
    for (const s of list) while (!s.startsWith(p)) p = p.slice(0, -1);
    return p;
  }
  function updateGhost() {
    ghost.textContent = "";
    const v = input.value;
    if (!v || input.selectionStart !== v.length) return;
    const { stem, options } = completions(v);
    if (options.length !== 1 || !stem) return;
    const rest = options[0].slice(stem.length);
    const hidden = span("", v);
    hidden.style.visibility = "hidden";
    ghost.append(hidden, rest);
  }
  function complete() {
    const v = input.value;
    const { stem, options } = completions(v);
    if (!options.length) return;
    const pre = commonPrefix(options);
    if (pre.length > stem.length) {
      input.value = v + pre.slice(stem.length);
    } else if (options.length > 1) {
      echo(v);
      out(options.join("   "));
      settleScroll(log.lastChild);
    }
    updateGhost();
  }

  function restart() {
    log.textContent = "";
    exited = false;
    form.classList.remove("busy");
    for (const k of Object.keys(env)) delete env[k];
    boot({ quick: true });
  }

  // --------------------------------------------------------------- events
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    if (busy) return;
    if (exited) { restart(); return; }
    submit(input.value);
  });

  input.addEventListener("keydown", (e) => {
    if (e.key === "ArrowUp") {
      if (hIndex > 0) { hIndex--; input.value = history[hIndex]; }
      e.preventDefault();
    } else if (e.key === "ArrowDown") {
      if (hIndex < history.length - 1) { hIndex++; input.value = history[hIndex]; }
      else { hIndex = history.length; input.value = ""; }
      e.preventDefault();
    } else if (e.key === "Tab") {
      if (input.value) { e.preventDefault(); complete(); }
    } else if (e.key === "ArrowRight" && ghost.textContent && input.selectionStart === input.value.length) {
      e.preventDefault();
      input.value = ghost.textContent;
    } else if (e.ctrlKey && (e.key === "l" || e.key === "L")) {
      e.preventDefault();
      COMMANDS.clear.run();
    } else if (e.ctrlKey && (e.key === "c" || e.key === "C") && input.selectionStart === input.selectionEnd) {
      e.preventDefault();
      echo(input.value);
      outCls("err", "KeyboardInterrupt");
      input.value = "";
      settleScroll(log.lastChild);
    } else if (e.ctrlKey && (e.key === "d" || e.key === "D") && !input.value) {
      e.preventDefault();
      submit("exit()");
    } else if (e.key === "Escape") {
      input.value = "";
    }
    requestAnimationFrame(updateGhost);
  });
  input.addEventListener("input", updateGhost);

  document.addEventListener("click", (e) => {
    const t = e.target.closest("[data-cmd], [data-fill], [data-action]");
    if (!t) return;
    if (t.dataset.cmd) { e.preventDefault(); typeAndRun(t.dataset.cmd); }
    else if (t.dataset.fill) {
      if (exited) restart();
      input.value = t.dataset.fill;
      input.focus();
      const pos = t.dataset.fill.indexOf('"') + 1 || input.value.length;
      input.setSelectionRange(pos, pos);
    } else if (t.dataset.action === "new") restart();
  });

  screen.addEventListener("click", (e) => {
    if (e.target !== screen && e.target !== log && !e.target.classList.contains("ln")) return;
    if (window.getSelection && !window.getSelection().isCollapsed) return;
    input.focus({ preventScroll: true });
  });

  window.addEventListener("popstate", () => {
    if (location.hash === lastHash) return;
    lastHash = location.hash;
    const cmd = cmdForHash(location.hash);
    if (cmd) typeAndRun(cmd, { fromHash: true });
  });

  // ----------------------------------------------------------------- boot
  async function boot({ quick = false } = {}) {
    busy = true;
    form.classList.add("busy");
    const now = new Date();
    const stamp = now.toLocaleString("en-US", { month: "short", day: "2-digit", year: "numeric" }).replace(",", "") + ", " +
      now.toTimeString().slice(0, 8);
    const lines = [
      () => out(span("arrow", "➜  "), span("cyan", "~ "), "python3 devadarshan.py"),
      () => out(`Python 3.12.8 (main, ${stamp}) [Balamurugan Devadarshan · security portfolio] on github-pages`),
      () => out('Type "help()", "about()", "projects()" or "writeups()" for more information.'),
    ];
    for (const l of lines) { l(); await sleep(quick ? 0 : 140); }
    form.classList.remove("busy");
    busy = false;
    const fromHash = cmdForHash(location.hash);
    lastHash = location.hash;
    await sleep(quick ? 0 : 250);
    typeAndRun(fromHash || "about()", { fromHash: true });
    if (window.matchMedia("(pointer: fine)").matches) input.focus({ preventScroll: true });
  }

  boot();
})();
