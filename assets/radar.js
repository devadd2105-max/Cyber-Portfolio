/* The Defence-Hub network map: a made-up company network with all the tools placed where they
   would work. Four ways to use it: attack replay, the Singapore incident list, ATT&CK stages and
   a tool search. Every number comes from window.SITE (written by tools/build.py). */
(() => {
  "use strict";
  const SITE = window.SITE;
  const mount = document.querySelector("#flow .what"), layers = [...document.querySelectorAll(".flow .layer")];
  if (!SITE || !mount || !layers.length) return;
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const projects = new Map(SITE.projects.map((p) => [p.id, p]));
  const HUB = "defence-hub";

    const runs = {
      "USB attack": [["gap-guard", "An unapproved USB device is flagged against the allowlist", ["USB stick", "Isolated PC"]], ["gap-guard", "The files on it are scanned and suspicious ones reported", ["USB stick"]], ["gap-guard", "Logs on the machine are checked for signs of tampering", ["Isolated PC"]], ["gap-guard", "Containment can be applied, and undone", ["USB stick", "Isolated PC"]]],
      "web attack": [["front-gate", "Hostile requests are checked and known attacks refused", ["Attacker address", "Web server"]], ["file-sentry", "One gets through: the dropped file is noticed", ["Web server"]], ["proc-sentry", "A suspicious program starting is reported", ["Web server"]], ["reflex", "A temporary, reversible block can be applied", ["Attacker address"]], ["data-guard", "Too many records leaving? Replies are held back", ["Attacker address"]]],
      "password attack": [["login-shield", "Guessing is spotted and the address blocked", ["Attacker address", "Staff account"]], ["access-audit", "Spraying and stolen sign-ins show up in the logs", ["Attacker address", "Staff account"]], ["reflex", "The alert becomes a temporary block", ["Attacker address"]]],
      "phishing": [["mail-trace", "The saved email is read and its warning signs explained", ["Staff account"]], ["scam-check", "A follow-up message is checked for scam signs", ["Staff account"]], ["access-audit", "A sign-in with the stolen password can be flagged", ["Staff account"]]],
      "intruder inside": [["host-watch", "Signs of attack appear in Windows event logs", ["Staff laptop"]], ["hop-watch", "Movement from one computer to another is traced", ["Staff laptop", "File server"]], ["domain-sift", "Look-ups of machine-made domains are spotted", ["Staff laptop"]], ["packet-trail", "The traffic capture is replayed in time order", ["Staff laptop", "File server"]]],
      "data leak": [["secret-sweep", "Keys left in code are found", ["Code repository"]], ["data-sweep", "NRIC and card numbers in files are found and masked", ["File server"]], ["leak-watch", "Breached or reused passwords are flagged", ["Staff account"]], ["data-guard", "Bulk records leaving the website are held back", ["File server"]]],
    };

  // ------------------------------------------------------------ the network
  const icon = (id) => `<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="${(window.ICONS || {})[id] || "M7 7h10v10H7z"}"/></svg>`;
  // one zone for each layer, in the order they appear on the page
  const ZONES = [
    { key: "front", host: "Public website" },
    { key: "net", host: "Router and firewall" },
    { key: "mach", host: "Servers and laptops" },
    { key: "data", host: "Database and cloud" },
    { key: "mail", host: "Staff email and phones" },
    { key: "desk", host: "Security desk" },
  ];
  // Gap-Guard sits apart from every cable: its machine is kept off the network
  const ISOLATED = "gap-guard";
  // cables of the pretend company; "report" cables carry alerts to the hub.
  // Wide screens lay the zones out in two rows, narrow ones stack them.
  const WIDE = matchMedia("(min-width: 900px)");
  const WIDE_LINKS = [["web", "front"], ["web", "mail"], ["mail", "front"], ["front", "net"], ["net", "mach"], ["mach", "data"], ["front", "data"], ["data", "desk", "report"], ["mail", "desk", "report"]];
  const TALL_LINKS = [["web", "front"], ["web", "mail"], ["front", "net"], ["mail", "net"], ["net", "mach"], ["net", "data"], ["mach", "data"], ["mach", "desk", "report"], ["data", "desk", "report"]];
  const links = () => (WIDE.matches ? WIDE_LINKS : TALL_LINKS);
  const layerOf = new Map(), zoneOf = new Map([[HUB, "desk"]]), ids = [];
  const zonesHtml = layers.map((layer, i) => {
    const name = $("h3", layer).textContent, z = ZONES[i];
    const tools = $$("a", layer).filter((t) => t.getAttribute("href") !== `#project-${ISOLATED}`).map((t) => {
      const id = t.getAttribute("href").slice("#project-".length);
      ids.push(id); layerOf.set(id, name); zoneOf.set(id, z.key);
      return `<button type="button" class="tool" data-id="${id}" title="${esc(projects.get(id)?.tagline)}">${icon(id)}<span>${esc(t.textContent)}</span></button>`;
    }).join("");
    const hub = z.key === "desk" ? `<button type="button" class="hubcore" data-id="${HUB}">${icon(HUB)}<span><b>Defence-Hub</b><small>joins the alerts into incidents</small></span></button>` : "";
    return `<section class="zone z-${z.key}" data-zone="${z.key}"><button type="button" class="zhead" data-sector="${i}"><b>${esc(z.host)}</b><small>${esc(name)}</small></button>${hub}<div class="tools">${tools}</div></section>`;
  }).join("");
  const isoLink = $(`.flow a[href="#project-${ISOLATED}"]`);
  let isoHtml = "";
  if (isoLink) {
    ids.push(ISOLATED); layerOf.set(ISOLATED, "Isolated networks"); zoneOf.set(ISOLATED, "iso");
    isoHtml = `<section class="zone z-iso" data-zone="iso"><div class="zhead"><b>Isolated network</b><small>no cable: files arrive on USB</small></div><div class="tools"><button type="button" class="tool" data-id="${ISOLATED}" title="${esc(projects.get(ISOLATED)?.tagline)}">${icon(ISOLATED)}<span>${esc(isoLink.textContent)}</span></button></div></section>`;
  }

  const MODES = [["replay", "Attack replay"], ["cases", "Singapore incidents"], ["stages", "Attacker stages"], ["find", "Find a tool"]];
  const box = document.createElement("div");
  box.className = "radar";
  box.innerHTML = `<div class="modes" role="group" aria-label="What the radar shows">${MODES.map(([k, n]) => `<button type="button" data-mode="${k}">${n}</button>`).join("")}</div>
    <div class="controls"></div>
    <div class="scope"><p class="readout" aria-live="polite"></p><div class="map"><svg class="wires" aria-hidden="true"></svg><div class="zone web" data-zone="web"><b>Internet</b><small>where the attacker starts</small></div>${zonesHtml}${isoHtml}</div></div>
    <div class="console" aria-live="polite"></div>`;
  mount.after(box);
  const controls = $(".controls", box), out = $(".console", box), map = $(".map", box), wires = $(".wires", box), readout = $(".readout", box);

  // ------------------------------------------------------------ helpers
  const blip = (id) => $(`[data-id="${id}"]`, box);
  const zone = (key) => $(`[data-zone="${key}"]`, map);
  const nameOf = (id) => projects.get(id)?.name || id;
  const pick = (id) => `<button type="button" class="pick" data-pick="${id}">${esc(nameOf(id))}</button>`;
  const chip = (attr, value, label, count, on) => `<button type="button" data-${attr}="${esc(value)}" aria-pressed="${!!on}">${esc(label)}${count === undefined ? "" : ` <b>${count}</b>`}</button>`;

  // ------------------------------------------------------------- cables
  // Each cable runs through the gap between two zones, with right-angle turns.
  function cable(a, b) {
    const r = (key) => { const e = zone(key); return { l: e.offsetLeft, t: e.offsetTop, w: e.offsetWidth, h: e.offsetHeight }; };
    const A = r(a), B = r(b);
    if (Math.abs(A.t - B.t) < 5) { const y = A.t + Math.min(A.h, B.h) / 2; return A.l < B.l ? [[A.l + A.w, y], [B.l, y]] : [[A.l, y], [B.l + B.w, y]]; }
    const down = A.t < B.t, up = down ? A : B, low = down ? B : A;
    // the narrower zone decides where the cable drops
    const narrow = up.w <= low.w ? up : low, wide = narrow === up ? low : up;
    const x = Math.max(wide.l + 16, Math.min(wide.l + wide.w - 16, narrow.l + narrow.w / 2));
    const x1 = up === narrow ? narrow.l + narrow.w / 2 : x, x2 = low === narrow ? narrow.l + narrow.w / 2 : x;
    const mid = (up.t + up.h + low.t) / 2;
    const pts = [[x1, up.t + up.h], [x1, mid], [x2, mid], [x2, low.t]];
    return down ? pts : pts.reverse();
  }
  // shortest way from one zone to another along the cables
  function route(from, to) {
    const seen = new Map([[from, null]]), queue = [from];
    while (queue.length) {
      const here = queue.shift();
      for (const [a, b] of links()) {
        const next = a === here ? b : b === here ? a : null;
        if (next && !seen.has(next)) { seen.set(next, here); queue.push(next); }
      }
    }
    const hops = [];
    for (let k = to; k !== from && seen.get(k); k = seen.get(k)) hops.unshift([seen.get(k), k]);
    return hops;
  }
  const d = (pts) => pts.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)}`).join("");
  let trail = []; // [{ cls, from, to, fresh }]
  function draw_wires() {
    if (!map.offsetWidth) return;
    wires.setAttribute("viewBox", `0 0 ${map.offsetWidth} ${map.offsetHeight}`);
    let svg = links().map(([a, b, kind]) => `<path class="cable ${kind || ""}" d="${d(cable(a, b))}"/>`).join("");
    for (const t of trail) {
      const path = route(t.from, t.to).map(([a, b], i) => d(cable(a, b)).replace(/^M/, i ? "L" : "M")).join("");
      if (!path) continue;
      const moving = t.fresh && !reduced;
      svg += `<path class="${t.cls}${moving ? " fresh" : ""}" pathLength="1" d="${path}"/>`;
      if (moving) svg += `<circle class="packet ${t.cls}" r="6"><animateMotion dur="0.8s" begin="indefinite" fill="freeze" path="${path}"/></circle>`;
    }
    wires.innerHTML = svg;
    $$("animateMotion", wires).forEach((a) => a.beginElement?.());
  }
  new ResizeObserver(() => { trail.forEach((t) => (t.fresh = false)); draw_wires(); }).observe(map);

  function clear() {
    trail = [];
    out.hidden = false;
    out.classList.remove("replay");
    $$(".lit,.hit-zone,.on", box).forEach((e) => e.classList.remove("lit", "hit-zone", "on"));
    box.classList.remove("focus");
    readout.textContent = "";
    draw_wires();
  }
  function light(list) {
    const shown = list.filter((id) => zoneOf.has(id));
    for (const id of shown) { blip(id).classList.add("lit"); zone(zoneOf.get(id)).classList.add("on"); }
    box.classList.toggle("focus", shown.length > 0);
    const n = $$(".tool.lit", box).length;
    readout.textContent = n ? `${n} of ${ids.length} tools lit` : "";
  }

  // ------------------------------------------------------ attack replay
  let run = "web attack", step = 0, timer = 0, drawn = "";
  const steps = () => [...runs[run], [HUB, run === "USB attack" ? "The alerts are carried across by hand, then the hub joins and ranks them" : "The hub joins alerts that share something and ranks them", []]];
  function stop() { clearInterval(timer); timer = 0; }
  // the alerts so far, tied to the machine, account or address each one is about
  function web(done) {
    const alerts = done.filter(([id]) => id !== HUB);
    if (!alerts.length) return "";
    const things = [...new Set(alerts.flatMap((a) => a[2]))], h = Math.max(alerts.length, things.length) * 34;
    const ya = (i) => (i + 0.5) * h / alerts.length, yt = (i) => (i + 0.5) * h / things.length;
    const count = (t) => alerts.filter((a) => a[2].includes(t)).length;
    const lines = alerts.map((a, i) => a[2].map((t) => `<path class="${count(t) > 1 ? "shared" : ""}" d="M118 ${ya(i)}C160 ${ya(i)} 160 ${yt(things.indexOf(t))} 196 ${yt(things.indexOf(t))}"/>`).join("")).join("");
    const node = (x, y, text, cls) => `<g class="${cls}"><rect x="${x}" y="${y - 13}" width="116" height="26" rx="13"/><text x="${x + 58}" y="${y + 4}">${esc(text)}</text></g>`;
    return `<h4>How the alerts connect</h4><svg class="web" viewBox="0 0 314 ${h}" role="img" aria-label="Alerts linked to the things they are about">${lines}`
      + alerts.map((a, i) => node(1, ya(i), nameOf(a[0]), "alert")).join("")
      + things.map((t, i) => node(197, yt(i), t, count(t) > 1 ? "thing shared" : "thing")).join("") + "</svg>";
  }
  // only alerts that share something (directly or through another alert) are joined
  function headline(alerts) {
    let groups = [];
    for (const [, , things] of alerts) {
      const touching = groups.filter((g) => things.some((t) => g.things.has(t)));
      groups = groups.filter((g) => !touching.includes(g));
      groups.push({ n: 1 + touching.reduce((sum, g) => sum + g.n, 0), things: new Set([...things, ...touching.flatMap((g) => [...g.things])]) });
    }
    const best = Math.max(...groups.map((g) => g.n));
    return best === alerts.length ? `One incident, ${best} alerts` : `${best} of ${alerts.length} alerts joined. The rest share nothing yet, so they stay separate.`;
  }
  function drawReplay() {
    const fresh = `${run}:${step}` !== drawn && !reduced;
    drawn = `${run}:${step}`;
    const done = steps().slice(0, step);
    // the attack follows the cables; a block from the security desk turns the way in green
    let at = "web";
    const path = [];
    done.forEach(([id], n) => {
      const z = zoneOf.get(id), last = n === done.length - 1;
      if (id === HUB) return;
      if (z === "desk") path.push({ cls: "block", from: "web", to: "front", fresh: fresh && last });
      else if (z !== at) { path.push({ cls: "attack", from: at, to: z, fresh: fresh && last }); at = z; }
    });
    clear();
    controls.innerHTML = `<div class="chips">${Object.keys(runs).map((k) => chip("run", k, k[0].toUpperCase() + k.slice(1), undefined, k === run)).join("")}</div>
      <div class="player">${chip("do", "back", "Back")}${chip("do", "play", timer ? "Pause" : "Play", undefined, true)}${chip("do", "next", "Next")}<span>Step ${step} of ${steps().length}</span></div>`;
    light(done.map(([id]) => id));
    if (done.length) {
      const [id, text] = done[done.length - 1];
      zone(zoneOf.get(id)).classList.add("hit-zone");
      readout.textContent = `${nameOf(id)}: ${text}`;
    }
    trail = path;
    draw_wires();
    out.hidden = !done.length;
    out.classList.add("replay");
    if (!done.length) readout.textContent = "Press Play to send an attack through this made-up company.";
    const joined = step === steps().length;
    out.innerHTML = `<p class="dim">A made-up company, to show the idea. Any layer can miss.</p>` + (done.length
      ? (joined ? `<p class="incident">${headline(done.slice(0, -1))}</p>` : "") + web(done)
        + `<ol>${done.map(([id, text], n) => `<li${n === done.length - 1 ? ' class="now"' : ""}>${pick(id)} ${esc(text)}</li>`).join("")}</ol>`
 : "");
  }
  function play() {
    if (step >= steps().length) step = 0;
    drawn = "";
    if (reduced) { step = steps().length; drawReplay(); return; }
    const tick = () => { step += 1; if (step >= steps().length) stop(); drawReplay(); };
    timer = setInterval(tick, 1600);
    tick();
  }

  // ------------------------------------------------- Singapore incidents
  let cause = "Ransomware", which = -1;
  const causeOf = (name) => SITE.causes.find((c) => c.name === name);
  const casesFor = (name) => SITE.cases.map((c, i) => [c, i]).filter(([c]) => c.k === name);
  const LEVEL = ["A tool targets this method", "Tools detect or reduce part of it", "Method not public"];
  function drawCases() {
    clear();
    const c = causeOf(cause), list = casesFor(cause), one = which >= 0 ? SITE.cases[which] : null;
    controls.innerHTML = `<div class="chips">${SITE.causes.map((x) => chip("cause", x.name, x.name, casesFor(x.name).length, x.name === cause)).join("")}</div>
      <label class="case">Pick an incident <select><option value="-1">All ${list.length} of this kind</option>${list.map(([x, i]) => `<option value="${i}"${i === which ? " selected" : ""}>${esc(x.d)} · ${esc(x.o)}</option>`).join("")}</select></label>`;
    light(c.tools);
    out.innerHTML = (one ? `<p class="name">${esc(one.o)}</p><p class="dim">${esc(one.d)} · ${esc(one.s)} · ${esc(one.st)}</p><p>${esc(one.w)}. <a href="${esc(one.u)}" target="_blank" rel="noopener">Source</a></p>`
      : `<p class="name">${esc(cause)}</p><p class="dim">${list.length} of ${SITE.cases.length} incidents in my list</p>`)
      + `<p class="level l${c.level}">${LEVEL[c.level]}</p>`
      + (c.tools.length ? `<p>${c.tools.map(pick).join(" ")}</p><h4>What they can do</h4>` : "")
      + `<p>${esc(c.can)}</p><h4>What they cannot</h4><p>${esc(c.cannot)}</p>`
      + (c.tools.length ? `<p class="dim">A tool that relates does not mean it would have stopped the incident.</p>` : "");
    out.scrollTop = 0;
  }

  // ----------------------------------------------------- attacker stages
  const tactics = SITE.attack.tactics;
  let stage = Math.max(0, tactics.findIndex((t) => t.tactic === "Initial Access"));
  function drawStages() {
    clear();
    const t = tactics[stage];
    const rows = t.techniques.map(([id, name]) => [id, name, SITE.projects.filter((p) => (p.attack || []).includes(id)).map((p) => p.id)]);
    const ids = [...new Set(rows.flatMap((r) => r[2]))].filter((id) => zoneOf.has(id));
    controls.innerHTML = `<div class="chips">${tactics.map((x, i) => chip("stage", i, x.tactic, undefined, i === stage)).join("")}</div>`;
    light(ids);
    out.innerHTML = `<p class="name">${esc(t.tactic)}</p><p class="dim">${rows.length} mapped techniques · ${ids.length} tools. This is what my tools map to, not all of ATT&amp;CK.</p>`
      + `<ul>${rows.map(([id, name, tools]) => `<li><code>${esc(id)}</code> ${esc(name)}<br>${tools.filter((x) => zoneOf.has(x)).map(pick).join(" ")}</li>`).join("")}</ul>`;
    out.scrollTop = 0;
  }

  // --------------------------------------------------------- find a tool
  let query = "";
  const IDEAS = ["password", "email", "ransomware", "log", "file", "cloud"];
  function results() {
    clear();
    const q = query.toLowerCase().trim();
    const hits = q ? [...zoneOf.keys()].filter((id) => { const p = projects.get(id); return [p.name, p.tagline, p.what, p.stack, ...(p.attack || [])].join(" ").toLowerCase().includes(q); }) : [];
    light(hits);
    out.innerHTML = !q ? "<p>Type a problem, a word or an ATT&amp;CK number, such as <code>T1110</code>.</p>"
      : hits.length ? `<ul>${hits.map((id) => `<li>${pick(id)} ${esc(projects.get(id).tagline)}</li>`).join("")}</ul>` : `<p>No tool mentions “${esc(query)}”.</p>`;
    out.scrollTop = 0;
  }
  function drawFind() {
    controls.innerHTML = `<input type="search" aria-label="Find a tool" placeholder="Search the tools" value="${esc(query)}"><div class="chips">${IDEAS.map((w) => chip("idea", w, w)).join("")}</div>`;
    results();
  }

  // ------------------------------------------------------ one tool, or one layer
  function tool(id) {
    stop();
    const p = projects.get(id);
    const related = SITE.causes.filter((c) => c.tools.includes(id));
    clear();
    light([id]);
    out.innerHTML = `<button type="button" class="back" data-do="return">← Back</button><p class="name">${icon(id).replace('class="ic"', 'class="mark"')}${esc(p.name)}</p>
      <p class="dim">${esc(layerOf.get(id) || "The hub")}</p><p>${esc(p.tagline)}.</p>
      ${p.limits ? `<h4>Limit</h4><p>${esc(p.limits)}</p>` : ""}
      ${related.length ? `<h4>Incident causes it relates to</h4><p>${related.map((c) => `<button type="button" class="pick" data-goto="${esc(c.name)}">${esc(c.name)} ${casesFor(c.name).length}</button>`).join(" ")}</p>` : ""}
      ${(p.attack || []).length ? `<h4>ATT&amp;CK</h4><p class="dim">${p.attack.map(esc).join(" · ")}</p>` : ""}
      <p><a href="#project-${id}">Full details</a>${p.code ? ` · <a href="${esc(p.code)}">Code</a>` : ""}</p>`;
    out.scrollTop = 0;
  }
  function layer(i) {
    stop();
    const ids = $$("a", layers[i]).map((a) => a.getAttribute("href").slice("#project-".length));
    clear();
    light(ids);
    out.innerHTML = `<button type="button" class="back" data-do="return">← Back</button><p class="name">${esc($("h3", layers[i]).textContent)}</p><p class="dim">${esc($("p", layers[i]).textContent)}</p>
      <ul>${ids.map((id) => `<li>${pick(id)} ${esc(projects.get(id).tagline)}</li>`).join("")}</ul>`;
    out.scrollTop = 0;
  }

  // ------------------------------------------------------------- events
  let mode = "replay";
  const draw = () => ({ replay: drawReplay, cases: drawCases, stages: drawStages, find: drawFind })[mode]();
  function setMode(m) {
    stop();
    mode = m;
    box.dataset.mode = m;
    $$("[data-mode]", box).forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.mode === m)));
    draw();
  }
  const show = () => out.scrollIntoView({ block: "nearest", behavior: reduced ? "auto" : "smooth" });
  box.addEventListener("click", (e) => {
    const t = e.target.closest("[data-mode],[data-run],[data-do],[data-cause],[data-stage],[data-idea],[data-pick],[data-goto],[data-sector],[data-id]");
    if (!t || t === box) return;
    const d = t.dataset;
    if (d.id) { e.preventDefault(); tool(d.id); show(); }
    else if (d.mode) setMode(d.mode);
    else if (d.run) { stop(); run = d.run; step = 0; play(); }
    else if (d.do === "play") { if (timer) { stop(); drawReplay(); } else play(); }
    else if (d.do === "next" || d.do === "back") { stop(); step = Math.min(steps().length, Math.max(0, step + (d.do === "next" ? 1 : -1))); drawReplay(); }
    else if (d.do === "return") draw();
    else if (d.cause) { cause = d.cause; which = -1; drawCases(); }
    else if (d.stage !== undefined) { stage = +d.stage; drawStages(); }
    else if (d.idea) { query = d.idea; drawFind(); }
    else if (d.pick) { tool(d.pick); show(); }
    else if (d.goto) { cause = d.goto; which = -1; setMode("cases"); }
    else if (d.sector !== undefined) { layer(+d.sector); show(); }
  });
  box.addEventListener("keydown", (e) => {
    const s = e.target.closest("[data-sector]");
    if (s && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); layer(+s.dataset.sector); }
  });
  controls.addEventListener("change", (e) => { if (e.target.matches("select")) { which = +e.target.value; drawCases(); } });
  controls.addEventListener("input", (e) => { if (e.target.matches("input")) { query = e.target.value; results(); } });
  addEventListener("hashchange", () => { if (location.hash !== "#flow" && !location.hash.startsWith("#project-")) stop(); });
  setMode("replay");
})();
