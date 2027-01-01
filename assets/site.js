/* Balamurugan Devadarshan · security portfolio.
   The page is plain HTML (written by tools/build.py). This adds the project
   filters, the detail windows (#project-name, #read-slug, #reflection-slug)
   and the small Python prompt. No eval: Python runs through assets/pyexpr.js. */
(() => {
  "use strict";
  const SITE = window.SITE;
  const Py = window.PyExpr;
  if (!SITE) return;
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const projects = new Map(SITE.projects.map((p) => [p.id, p]));
  const writeups = new Map(SITE.writeups.map((w) => [w.slug, w]));
  const reflections = new Map(SITE.reflections.map((r) => [r.slug, r]));
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ------------------------------------------------------------ filters
  const filterBtns = $$(".filters button");
  function filter(cat) {
    for (const b of filterBtns) b.setAttribute("aria-pressed", String(b.dataset.cat === cat));
    for (const c of $$("#projects .pcard")) c.hidden = cat !== "all" && c.dataset.cat !== cat;
  }
  for (const b of filterBtns) b.addEventListener("click", () => filter(b.dataset.cat));

  // ------------------------------------------------- incident table filters
  const table = $("#inc-table");
  if (table) {
    const rows = $$("tbody tr", table), fields = $$("[data-f]"), kinds = $$("#incidents [data-kind]:not(tr)");
    let kind = "";
    const apply = () => {
      const want = Object.fromEntries(fields.map((f) => [f.dataset.f, f.value.toLowerCase().trim()]));
      let shown = 0;
      for (const r of rows) {
        const ok = (!kind || r.dataset.kind === kind)
          && ["year", "sev", "status"].every((k) => !want[k] || r.dataset[k].toLowerCase() === want[k])
          && (!want.q || r.textContent.toLowerCase().includes(want.q));
        r.hidden = !ok;
        shown += ok;
      }
      $("#inc-count").textContent = `${shown} shown`;
    };
    fields.forEach((f) => f.addEventListener("input", apply));
    kinds.forEach((b) => b.addEventListener("click", () => {
      kind = kind === b.dataset.kind ? "" : b.dataset.kind;
      kinds.forEach((x) => x.setAttribute("aria-pressed", String(x.dataset.kind === kind)));
      apply();
      $(".tools-row").scrollIntoView({ block: "start", behavior: reduced ? "auto" : "smooth" });
    }));
  }

  // ------------------------------------------- incident analysis: one view at a time
  const views = $$(".an-view");
  if (views.length) {
    const bar = $(".an-tabs");
    let shown = 0;
    const next = document.createElement("button");
    next.type = "button";
    next.className = "an-next";
    const choose = (i) => {
      shown = i;
      next.textContent = i + 1 < views.length ? "Next: " + views[i + 1].dataset.name + " →" : "Back to " + views[0].dataset.name;
      views.forEach((v, n) => { v.hidden = n !== i; });
      [...bar.children].forEach((b, n) => b.setAttribute("aria-pressed", String(n === i)));
    };
    views.forEach((v, n) => {
      const b = document.createElement("button");
      b.type = "button";
      const count = v.querySelectorAll(".an-card").length;
      [["n", String(n + 1)], ["t", v.dataset.name], ["d", v.dataset.about], ["c", count + (count > 1 ? " charts" : " chart")]].forEach(([cls, text]) => {
        const s = document.createElement("span");
        s.className = cls;
        s.textContent = text;
        b.append(s);
      });
      b.addEventListener("click", () => choose(n));
      bar.append(b);
    });
    next.addEventListener("click", () => {
      choose((shown + 1) % views.length);
      bar.scrollIntoView({ block: "start" });
    });
    views[views.length - 1].after(next);
    choose(0);
  }

  // ------------------------------------------- Sentinel: one part at a time
  const sentinel = $("#sentinel");
  if (sentinel) {
    const names = ["Cyber Sports Day"];
    const panels = [document.createElement("div")];
    for (const el of [...sentinel.children].slice($(".lede", sentinel) ? 2 : 1)) {
      if (el.matches("h2.give")) {
        const t = el.textContent;
        names.push(t.startsWith("Facilitating") ? "Facilitating" : t.includes("Workshop") ? "Workshop"
          : t.includes("BrainHack") ? "BrainHack" : t.includes("contributed") ? "Contributions" : t);
        panels.push(document.createElement("div"));
      }
      panels[panels.length - 1].append(el);
    }
    const bar = document.createElement("div");
    bar.className = "filters";
    bar.setAttribute("role", "group");
    bar.setAttribute("aria-label", "Choose a part of the Sentinel Programme");
    const pick = (i) => {
      panels.forEach((p, n) => { p.hidden = n !== i; });
      [...bar.children].forEach((b, n) => b.setAttribute("aria-pressed", String(n === i)));
    };
    names.forEach((name, n) => {
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = name;
      b.addEventListener("click", () => pick(n));
      bar.append(b);
    });
    sentinel.append(bar, ...panels);
    pick(0);
  }

  // ------------------------------------------- ATT&CK: one tactic at a time
  const tactics = $$(".matrix .tac");
  if (tactics.length) {
    const bar = document.createElement("div");
    bar.className = "filters tacbar";
    bar.setAttribute("role", "group");
    bar.setAttribute("aria-label", "Choose a tactic");
    const names = tactics.map((t) => $("h3", t).firstChild.textContent.trim());
    const pick = (i) => {
      tactics.forEach((t, n) => { t.hidden = i >= 0 && n !== i; });
      [...bar.children].forEach((b, n) => b.setAttribute("aria-pressed", String(n === i + 1)));
      $(".matrix").classList.toggle("one", i >= 0);
    };
    [`all`, ...names].forEach((name, n) => {
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = name === "all" ? "All" : name;
      b.addEventListener("click", () => pick(n - 1));
      bar.append(b);
    });
    $("#attack h2").after(bar);
    pick(Math.max(0, names.indexOf("Initial Access")));
  }

  // ------------------------------------------------------- detail window
  const sheet = $("#sheet");
  const body = $("#sheet-body");
  const path = $("#sheet-path");
  let returnTo = "#projects";
  const chips = (items, label) => items.length ? `<ul class="chips" aria-label="${esc(label)}">${items.map((i) => `<li>${esc(i)}</li>`).join("")}</ul>` : "";

  function projectHTML(p) {
    const stack = p.stack.split("·").map((s) => s.trim()).filter(Boolean);
    const actions = [];
    if (p.code) actions.push(`<a class="btn pri" href="${esc(p.code)}">View the code</a>`);
    if (p.page) actions.push(`<a class="btn sec" href="${esc(p.page)}">Project page</a>`);
    const stats = p.stats || [];
    const statHTML = stats.length ? `<ul class="stats" aria-label="Key results">${stats.map((s) =>
      `<li class="stat"><div class="v">${esc(s.value)}</div><div class="l">${esc(s.label)}</div>${s.note ? `<div class="n">${esc(s.note)}</div>` : ""}</li>`).join("")}</ul>` : "";
    const sameAsStats = stats.length && (p.results || []).every((r) => stats.some((s) => r.startsWith(`${s.value} ${s.label}`)));
    const results = (p.results || []).length && !sameAsStats
      ? `<h4>results</h4><ul class="log">${p.results.map((r) => `<li><span class="tag ok">RESULT</span><span>${esc(r)}</span></li>`).join("")}</ul>` : "";
    const limits = p.limits ? `<h4>honest limits</h4><ul class="log"><li><span class="tag warn">LIMIT</span><span>${esc(p.limits)}</span></li></ul>` : "";
    return `<p class="prompt" aria-hidden="true"><b>$</b> ./${esc(p.id)} --about<span class="cursor"></span></p>
      <h2 class="name" id="sheet-title">${esc(p.name)}</h2>
      <p class="tagline">${esc(p.tagline)}.</p>
      <p class="summary">${esc(p.what)}</p>
      ${chips([...(p.attack || []), ...stack], "ATT&CK techniques and tools")}
      ${actions.length ? `<div class="actions">${actions.join("")}</div>` : `<p class="dim" style="margin-top:18px">Private repository: the code is not public.</p>`}
      ${statHTML}${p.proof ? `<h4>test run, ${esc(p.proof.date)}</h4><p class="dim">Selected lines from the real output. The code stays private.</p><pre class="cs-code"><code>${esc(p.proof.output)}</code></pre>` : ""}${results}${limits}`;
  }

  function postHTML(kind, p) {
    const meta = [p.event, p.category, p.difficulty, p.points && `${p.points} points`, p.about, p.date].filter(Boolean);
    return `<p class="prompt" aria-hidden="true"><b>$</b> cat ${kind}/${esc(p.slug)}.md<span class="cursor"></span></p>
      <h2 class="name" id="sheet-title">${esc(p.title || p.slug)}</h2>
      <p class="summary">${esc(meta.join(" · "))}</p>
      <div class="prose">${p.html}</div>`;
  }

  function open(kind, key) {
    let html, title;
    if (kind === "project" && projects.has(key)) { html = projectHTML(projects.get(key)); title = `~/${key} — bash`; returnTo = "#projects"; }
    else if (kind === "read" && writeups.has(key)) { html = postHTML("writeups", writeups.get(key)); title = `~/writeups/${key}.md`; returnTo = "#writeups"; }
    else if (kind === "reflection" && reflections.has(key)) { html = postHTML("reflections", reflections.get(key)); title = `~/reflections/${key}.md`; returnTo = "#reflections"; }
    else return false;
    body.innerHTML = html;
    path.textContent = title;
    if (!sheet.open) sheet.showModal();
    body.scrollTop = 0;
    return true;
  }

  function route() {
    const m = /^#(project|read|reflection)-([a-z0-9-]+)$/.exec(location.hash);
    if (m && open(m[1], m[2])) return;
    if (sheet.open) sheet.close();
  }
  sheet.addEventListener("close", () => {
    if (/^#(project|read|reflection)-/.test(location.hash)) history.replaceState(null, "", returnTo);
  });
  sheet.addEventListener("click", (e) => {
    if (e.target === sheet || e.target.closest("[data-close]")) sheet.close();
  });
  addEventListener("hashchange", route);

  // ------------------------------------------------------ email reveal
  for (const b of $$(".reveal[data-mail]")) {
    b.addEventListener("click", () => {
      const address = [...b.dataset.mail].reverse().join("");
      const a = document.createElement("a");
      a.href = "mailto:" + address;
      a.textContent = address;
      b.replaceWith(a);
      a.focus();
    });
  }

  // ------------------------------------------------------- phone menu
  const cmd = $(".cmd"), menu = $(".menubtn");
  const setMenu = (open) => {
    cmd.classList.toggle("open", open);
    menu.setAttribute("aria-expanded", String(open));
    menu.textContent = open ? "Close" : "Menu";
  };
  cmd.classList.add("has-menu");
  menu.addEventListener("click", () => setMenu(!cmd.classList.contains("open")));
  $("#sections").addEventListener("click", (e) => { if (e.target.closest("a")) setMenu(false); });
  addEventListener("keydown", (e) => { if (e.key === "Escape") setMenu(false); });

  // ------------------------------------------------------------- views
  // The top bar shows one part of the page at a time. Without JavaScript
  // every part stays on the page, one after another.
  const links = $$(".nav a"), sub = $(".nav.sub");
  const navLinks = new Map(links.map((a) => [a.getAttribute("href").slice(1), a]));
  const hub = new Set((sub ? $$("a", sub) : []).map((a) => a.getAttribute("href").slice(1)));
  const parts = $$("main > section").map((el) =>
    [el.id && navLinks.has(el.id) ? el.id : [...navLinks.keys()].find((k) => el.querySelector("#" + k)), el]);
  function show(id) {
    if (!navLinks.has(id)) return false;
    for (const [view, el] of parts) el.hidden = view !== id;
    if (sub) sub.hidden = !hub.has(id);
    for (const a of links) {
      const on = a.getAttribute("href") === "#" + id || (a.dataset.group === "hub" && hub.has(id));
      if (!on) { a.removeAttribute("aria-current"); continue; }
      a.setAttribute("aria-current", "page");
      const nav = a.parentElement;
      nav.scrollLeft = a.offsetLeft - nav.offsetLeft - (nav.clientWidth - a.clientWidth) / 2;
    }
    scrollTo_(0);
    return true;
  }
  function scrollTo_(y) { window.scrollTo({ top: y, behavior: "instant" }); }
  function viewFromHash() {
    const h = location.hash.slice(1);
    if (navLinks.has(h)) show(h);
    else if (!/^(project|read|reflection)-/.test(h)) show("top");
  }
  addEventListener("hashchange", viewFromHash);
  document.addEventListener("click", (e) => {
    const a = e.target.closest('a[href^="#"]');
    const href = a && a.getAttribute("href"); // radar links are SVG and have no .hash
    if (href && navLinks.has(href.slice(1)) && href === location.hash) show(href.slice(1));
  });
  show(navLinks.has(location.hash.slice(1)) ? location.hash.slice(1)
    : /^#project-/.test(location.hash) ? "projects"
    : /^#reflection-/.test(location.hash) ? "reflections" : "top");
  if (filterBtns.length) filter("front");

  // ------------------------------------------------------ python prompt
  const outEl = $("#pyout");
  const form = $("#pyform");
  const input = $("#pyin");
  if (!Py || !outEl || !form) { route(); return; }
  input.disabled = false;

  function line(html, cls) {
    const p = document.createElement("p");
    if (cls) p.className = cls;
    p.innerHTML = html;
    outEl.append(p);
    return p;
  }
  const lnk = (label, action) => `<button type="button" class="lnk" data-act="${esc(action)}">${esc(label)}</button>`;
  const say = (text, cls) => line(esc(text), cls);

  const COMMANDS = {
    help: { about: "this list", run() {
      say("Commands:");
      for (const [n, c] of Object.entries(COMMANDS)) line(`  ${lnk(n + (c.arg ? `("${c.example}")` : "()"), n + (c.arg ? `("${c.example}")` : "()"))}  <span class="dim">${esc(c.about)}</span>`);
      say("It is real Python arithmetic too: try 2**64 or len(\"Devadarshan\").", "dim");
    } },
    whoami: { about: "who I am", run() {
      const p = SITE.profile;
      line(`<b class="ok">${esc(p.name)}</b>`);
      say(`${p.role} · ${p.based_in}`);
      say(p.goal, "dim");
    } },
    projects: { about: "every project", run() {
      const groups = [["security", SITE.projects.filter((p) => p.group === "security")]];
      for (const [name, list] of groups) {
        say(`# ${name} (${list.length})`, "dim");
        line(list.map((p) => lnk(p.id, `project("${p.id}")`)).join("  "));
      }
      line(`<span class="dim"># click a name, or </span>${lnk("go(\"projects\")", 'go("projects")')}`);
    } },
    attack: { about: "ATT&CK techniques by tactic", run() {
      for (const tac of (SITE.attack && SITE.attack.tactics) || []) {
        line(`<span class="ok">${esc(tac.tactic)}</span> <span class="dim">(${tac.techniques.length})</span>`);
        line(`  ${tac.techniques.map(([id, name]) => `<span title="${esc(name)}">${esc(id)}</span>`).join(" · ")}`);
      }
      line(lnk('go("attack")', 'go("attack")'));
    } },
    project: { about: "one project in detail", arg: "name", example: "packet-trail", run(name) {
      const key = name.toLowerCase().trim();
      if (open("project", key)) { history.pushState(null, "", `#project-${key}`); say(`opened ${projects.get(key).name}`, "ok"); return; }
      const guess = Py.closest(key, [...projects.keys()]);
      throw new Py.PyError("KeyError", `'${name}'` + (guess ? `. Did you mean '${guess}'?` : ""));
    } },
    search: { about: "search projects and achievements", arg: "text", example: "ssh", run(q) {
      const t = q.toLowerCase().trim();
      if (!t) { say("search(\"text\") looks through every project and achievement.", "dim"); return; }
      const hits = SITE.projects.filter((p) => [p.name, p.tagline, p.what, p.stack, ...(p.attack || [])].join(" ").toLowerCase().includes(t));
      const ach = SITE.profile.achievements.filter((a) => `${a.title} ${a.detail}`.toLowerCase().includes(t));
      say(`# ${hits.length + ach.length} result${hits.length + ach.length === 1 ? "" : "s"} for "${q}"`, "dim");
      if (hits.length) line(hits.map((p) => lnk(p.id, `project("${p.id}")`)).join("  "));
      for (const a of ach) say(`★ ${a.title} (${a.when})`);
    } },
    certs: { about: "certifications", run() {
      for (const c of SITE.profile.certs.earned) say(`✓ ${c.title} · ${c.when}`);
      say(`○ ${SITE.profile.certs.planned.length} more planned`, "dim");
      line(lnk('go("certs")', 'go("certs")'));
    } },
    achievements: { about: "competitions and leadership", run() {
      for (const a of SITE.profile.achievements) say(`★ ${a.title} · ${a.when}`);
    } },
    writeups: { about: "CTF write-ups", run() {
      if (!SITE.writeups.length) say("total 0  # none published yet", "dim");
      for (const w of SITE.writeups) line(lnk(w.slug, `read("${w.slug}")`) + ` <span class="dim">${esc(w.title || "")}</span>`);
    } },
    read: { about: "open a write-up", arg: "slug", example: "slug", run(slug) {
      const key = slug.toLowerCase().trim();
      if (open("read", key)) { history.pushState(null, "", `#read-${key}`); return; }
      throw new Py.PyError("FileNotFoundError", `[Errno 2] No such write-up: '${slug}'`);
    } },
    reflections: { about: "what I learned", run() {
      for (const r of SITE.reflections) line(lnk(r.slug, `reflection("${r.slug}")`) + ` <span class="dim">${esc(r.title || "")}</span>`);
    } },
    reflection: { about: "open a reflection", arg: "slug", example: SITE.reflections[0]?.slug || "slug", run(slug) {
      const key = slug.toLowerCase().trim();
      if (open("reflection", key)) { history.pushState(null, "", `#reflection-${key}`); return; }
      throw new Py.PyError("FileNotFoundError", `[Errno 2] No such reflection: '${slug}'`);
    } },
    go: { about: "jump to a section", arg: "section", example: "achievements", run(id) {
      const key = id.toLowerCase().trim();
      if (!navLinks.has(key)) throw new Py.PyError("ValueError", `no section '${id}'. Try one of: ${[...navLinks.keys()].join(", ")}`);
      history.pushState(null, "", `#${key}`);
      show(key);
    } },
    clear: { about: "clear this window", run() { outEl.replaceChildren(); } },
  };

  const builtins = Py.standardBuiltins((text) => say(text));
  for (const [name, c] of Object.entries(COMMANDS)) {
    builtins[name] = Py.fn(name, (args) => {
      if (c.arg) {
        if (args.length !== 1) throw new Py.PyError("TypeError", `${name}() takes 1 argument (${args.length} given)`);
        if (args[0].t !== "str") throw new Py.PyError("TypeError", `${name}() argument must be str`);
        c.run(args[0].v);
      } else {
        if (args.length) throw new Py.PyError("TypeError", `${name}() takes 0 arguments (${args.length} given)`);
        c.run();
      }
      return Py.NONE;
    }, { protected: true });
  }
  builtins.about = builtins.whoami;
  const env = new Map();
  const SHELL = new Set(["ls", "cd", "pwd", "cat", "sudo", "rm", "git", "nmap", "ping", "ssh", "echo", "whoami", "clear", "exit"]);

  function execute(src) {
    const s = src.trim();
    if (!s) return;
    const bare = /^[A-Za-z_]\w*$/.test(s) ? s : null;
    if (bare === "about") { COMMANDS.whoami.run(); return; }
    if (bare && COMMANDS[bare] && !COMMANDS[bare].arg) { COMMANDS[bare].run(); return; }
    if (bare === "exit" || bare === "quit") { say("Use exit() or Ctrl-D (i.e. EOF) to exit", "dim"); return; }
    if (/^(import|from)\s/.test(s)) { say(`ModuleNotFoundError: No module named '${s.split(/\s+/)[1].split(".")[0]}'`, "err"); return; }
    const res = Py.run(s, env, builtins);
    if (!res.ok) {
      for (const l of res.lines) say(l, l.startsWith(" ") || l.startsWith("Traceback") ? "dim" : "err");
      if (SHELL.has(s.split(/\s+/)[0])) line(`<span class="dim"># this is a Python prompt, not a shell. Try </span>${lnk("help()", "help()")}`);
      return;
    }
    if (!res.assigned && res.value.t !== "none") say(Py.repr(res.value), "ok");
  }

  const hist = [];
  let hi = 0;
  function submit(src) {
    line(`<b>&gt;&gt;&gt;</b> ${esc(src)}`, "in");
    if (src.trim() && hist[hist.length - 1] !== src) hist.push(src);
    hi = hist.length;
    try { execute(src); } catch (e) { say(`InternalError: ${e.message}`, "err"); }
    outEl.scrollTop = outEl.scrollHeight;
  }
  form.addEventListener("submit", (e) => { e.preventDefault(); const v = input.value; input.value = ""; submit(v); });
  input.addEventListener("keydown", (e) => {
    if (e.key === "ArrowUp" && hi > 0) { e.preventDefault(); input.value = hist[--hi]; }
    else if (e.key === "ArrowDown") { e.preventDefault(); hi = Math.min(hist.length, hi + 1); input.value = hist[hi] ?? ""; }
    else if (e.key === "l" && e.ctrlKey) { e.preventDefault(); outEl.replaceChildren(); }
  });
  outEl.addEventListener("click", (e) => {
    const b = e.target.closest("[data-act]");
    if (b) submit(b.dataset.act);
  });

  route();
})();
