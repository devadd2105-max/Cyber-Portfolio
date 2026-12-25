/* The Defence-Hub radar: six layers of tools around the hub, with four ways to use it.
   Attack replay, the Singapore incident list, ATT&CK stages and a tool search.
   Every number comes from window.SITE (written by tools/build.py). */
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
      "web attack": [["front-gate", "Hostile requests are checked and known attacks refused"], ["file-sentry", "One gets through: the dropped file is noticed"], ["proc-sentry", "A suspicious program starting is reported"], ["reflex", "A temporary, reversible block can be applied"], ["data-guard", "Too many records leaving? Replies are held back"]],
      "password attack": [["login-shield", "Guessing is spotted and the address blocked"], ["access-audit", "Spraying and stolen sign-ins show up in the logs"], ["reflex", "The alert becomes a temporary block"]],
      "phishing": [["mail-trace", "The saved email is read and its warning signs explained"], ["scam-check", "A follow-up message is checked for scam signs"], ["access-audit", "A sign-in with the stolen password can be flagged"]],
      "intruder inside": [["host-watch", "Signs of attack appear in Windows event logs"], ["hop-watch", "Movement from one computer to another is traced"], ["domain-sift", "Look-ups of machine-made domains are spotted"], ["packet-trail", "The traffic capture is replayed in time order"]],
      "data leak": [["secret-sweep", "Keys left in code are found"], ["data-sweep", "NRIC and card numbers in files are found and masked"], ["leak-watch", "Breached or reused passwords are flagged"], ["data-guard", "Bulk records leaving the website are held back"]],
    };

  // ------------------------------------------------------------ drawing
  const icon = (id) => `<path class="ic" transform="translate(-12.6 -12.6) scale(1.05)" d="${(window.ICONS || {})[id] || "M7 7h10v10H7z"}"/>`;
  const at = (deg, r) => { const a = (deg - 90) * Math.PI / 180; return [+(Math.cos(a) * r).toFixed(1), +(Math.sin(a) * r).toFixed(1)]; };
  const narrow = matchMedia("(max-width: 600px)").matches;
  const spot = new Map([[HUB, [0, 0]]]), layerOf = new Map();
  let svg = [80, 130, 180, 230].map((r) => `<circle class="ring" r="${r}"/>`).join("");
  svg += [0, 60, 120, 180, 240, 300].map((d) => `<line class="spoke" x2="${at(d, 230)[0]}" y2="${at(d, 230)[1]}"/>`).join("");
  svg += `<g class="sweep">${[0, 1, 2, 3, 4, 5, 6, 7].map((i) => `<path fill="#3ee6a8" opacity="${(0.13 - i * 0.015).toFixed(3)}" d="M0 0L${at(-i * 6 - 6, 230)}A230 230 0 0 1 ${at(-i * 6, 230)}Z"/>`).join("")}</g>`;
  svg += '<g class="traces"></g>';
  layers.forEach((layer, i) => {
    const name = $("h3", layer).textContent;
    const [x, y] = at(i * 60 + 30, 256);
    // on a phone, break "Data & suppliers" after the "&" so the circle can be drawn larger
    const words = narrow && name.includes("& ") ? [name.slice(0, name.indexOf("& ") + 1), name.slice(name.indexOf("& ") + 2)] : [name];
    svg += `<g class="sec" role="button" tabindex="0" data-sector="${i}" aria-label="Show the ${esc(name)} layer"><text y="${y - (words.length - 1) * 13}" text-anchor="${i < 3 ? "start" : "end"}">${words.map((w, k) => `<tspan x="${x}" dy="${k ? 27 : 0}">${esc(w)}</tspan>`).join("")}</text></g>`;
    const tools = $$("a", layer);
    tools.forEach((t, n) => {
      const id = t.getAttribute("href").slice("#project-".length);
      const [px, py] = at(i * 60 + 7 + (n + 0.5) * 46 / tools.length, [206, 116, 161][n % 3]);
      spot.set(id, [px, py]);
      layerOf.set(id, name);
      svg += `<a class="blip" href="#project-${id}" data-id="${id}" aria-label="${esc(t.textContent)}"><g transform="translate(${px} ${py})"><circle class="hit" r="23"/><circle class="badge" r="19"/>${icon(id)}<text class="lbl" y="${py < 0 ? -26 : 34}" text-anchor="middle">${esc(t.textContent)}</text></g></a>`;
    });
  });
  const hex = [0, 60, 120, 180, 240, 300].map((d) => at(d, 66).join(",")).join(" L");
  svg += `<a class="hub" href="#project-${HUB}" data-id="${HUB}" aria-label="Defence-Hub"><path d="M${hex}Z"/><text text-anchor="middle" y="6">Defence-Hub</text></a>`;

  const MODES = [["replay", "Attack replay"], ["cases", "Singapore incidents"], ["stages", "Attacker stages"], ["find", "Find a tool"]];
  const box = document.createElement("div");
  box.className = "radar";
  box.innerHTML = `<div class="modes" role="group" aria-label="What the radar shows">${MODES.map(([k, n]) => `<button type="button" data-mode="${k}">${n}</button>`).join("")}</div>
    <div class="controls"></div>
    <div class="scope"><svg viewBox="${narrow ? "-368 -285 736 570" : "-390 -285 780 570"}" role="group" aria-label="Defence-Hub tools arranged in six layers">${svg}</svg><p class="readout" aria-live="polite"></p></div>
    <div class="console" aria-live="polite"></div>`;
  mount.after(box);
  const controls = $(".controls", box), out = $(".console", box), traces = $(".traces", box), readout = $(".readout", box);

  // ------------------------------------------------------------ helpers
  const node = (tag, attrs) => { const n = document.createElementNS("http://www.w3.org/2000/svg", tag); for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v); return n; };
  const blip = (id) => $(`[data-id="${id}"]`, box);
  const line = (cls, [x1, y1], [x2, y2]) => traces.append(node("line", { class: cls, x1, y1, x2, y2, pathLength: 1 }));
  const nameOf = (id) => projects.get(id)?.name || id;
  const pick = (id) => `<button type="button" class="pick" data-pick="${id}">${esc(nameOf(id))}</button>`;
  const chip = (attr, value, label, count, on) => `<button type="button" data-${attr}="${esc(value)}" aria-pressed="${!!on}">${esc(label)}${count === undefined ? "" : ` <b>${count}</b>`}</button>`;
  function clear() { traces.replaceChildren(); $$(".lit", box).forEach((e) => e.classList.remove("lit")); box.classList.remove("focus", "labels"); readout.textContent = ""; }
  function light(ids, join = true) {
    const shown = ids.filter((id) => spot.has(id));
    for (const id of shown) { blip(id).classList.add("lit"); if (join && id !== HUB) line("alert", spot.get(id), [0, 0]); }
    box.classList.toggle("focus", shown.length > 0);
    const n = $$(".blip.lit", box).length;
    box.classList.toggle("labels", n <= 9);
    spread();
    readout.textContent = n ? `${n} of ${spot.size - 1} tools lit` : "";
  }

  // Keep the names of lit tools from landing on top of each other.
  function spread() {
    // lit badges count as taken space too
    const placed = $$(".blip.lit", box).map((b) => { const [x, y] = spot.get(b.dataset.id); return { x, y, w: 38, badge: true }; });
    const lit = $$(".blip.lit", box).map((b) => ({ text: $(".lbl", b), id: b.dataset.id }))
      .sort((p, q) => spot.get(p.id)[1] - spot.get(q.id)[1]);
    for (const { text, id } of lit) {
      const [x, y] = spot.get(id), w = text.textContent.length * 7.6, home = y < 0 ? -26 : 34;
      let dy = home;
      for (const tryDy of [home, -home + 8, home - 15, home + 15, home - 30, home + 30]) {
        dy = tryDy;
        if (!placed.some((p) => Math.abs(p.x - x) < (p.w + w) / 2 && Math.abs(p.y - (y + dy - 4)) < (p.badge ? 25 : 14))) break;
      }
      text.setAttribute("y", dy);
      placed.push({ x, y: y + dy - 4, w });
    }
  }

  // ------------------------------------------------------ attack replay
  let run = "web attack", step = 0, timer = 0;
  const steps = () => [...runs[run], [HUB, "The hub joins the alerts into one ranked incident"]];
  function stop() { clearInterval(timer); timer = 0; }
  function drawReplay() {
    clear();
    controls.innerHTML = `<div class="chips">${Object.keys(runs).map((k) => chip("run", k, k[0].toUpperCase() + k.slice(1), undefined, k === run)).join("")}</div>
      <div class="player">${chip("do", "back", "Back")}${chip("do", "play", timer ? "Pause" : "Play", undefined, true)}${chip("do", "next", "Next")}<span>Step ${step} of ${steps().length}</span></div>`;
    let from = null;
    const done = steps().slice(0, step);
    done.forEach(([id]) => {
      if (id === HUB) return;
      const p = spot.get(id);
      if (!from) { const len = Math.hypot(...p) || 1; from = [p[0] / len * 262, p[1] / len * 262]; }
      line("attack", from, p);
      from = p;
    });
    light(done.map(([id]) => id));
    out.innerHTML = `<p class="dim">Illustration only. Any layer can miss.</p>` + (done.length
      ? `<ol>${done.map(([id, text], n) => `<li${n === done.length - 1 ? ' class="now"' : ""}>${pick(id)} ${esc(text)}</li>`).join("")}</ol>`
      : "<p>Press Play, or Next to go one step at a time.</p>");
    out.scrollTop = out.scrollHeight;
  }
  function play() {
    if (step >= steps().length) step = 0;
    if (reduced) { step = steps().length; drawReplay(); return; }
    const tick = () => { step += 1; if (step >= steps().length) stop(); drawReplay(); };
    timer = setInterval(tick, 1200);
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
    const ids = [...new Set(rows.flatMap((r) => r[2]))].filter((id) => spot.has(id));
    controls.innerHTML = `<div class="chips">${tactics.map((x, i) => chip("stage", i, x.tactic, undefined, i === stage)).join("")}</div>`;
    light(ids);
    out.innerHTML = `<p class="name">${esc(t.tactic)}</p><p class="dim">${rows.length} mapped techniques · ${ids.length} tools. This is what my tools map to, not all of ATT&amp;CK.</p>`
      + `<ul>${rows.map(([id, name, tools]) => `<li><code>${esc(id)}</code> ${esc(name)}<br>${tools.filter((x) => spot.has(x)).map(pick).join(" ")}</li>`).join("")}</ul>`;
    out.scrollTop = 0;
  }

  // --------------------------------------------------------- find a tool
  let query = "";
  const IDEAS = ["password", "email", "ransomware", "log", "file", "cloud"];
  function results() {
    clear();
    const q = query.toLowerCase().trim();
    const hits = q ? [...spot.keys()].filter((id) => { const p = projects.get(id); return [p.name, p.tagline, p.what, p.stack, ...(p.attack || [])].join(" ").toLowerCase().includes(q); }) : [];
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
    out.innerHTML = `<button type="button" class="back" data-do="return">← Back</button><p class="name">${(window.ICONS || {})[id] ? `<svg class="mark" viewBox="0 0 24 24" aria-hidden="true"><path d="${window.ICONS[id]}"/></svg>` : ""}${esc(p.name)}</p>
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
  box.addEventListener("click", (e) => {
    const t = e.target.closest("[data-mode],[data-run],[data-do],[data-cause],[data-stage],[data-idea],[data-pick],[data-goto],[data-sector],a[data-id]");
    if (!t || t === box) return;
    const d = t.dataset;
    if (d.id) { e.preventDefault(); tool(d.id); }
    else if (d.mode) setMode(d.mode);
    else if (d.run) { stop(); run = d.run; step = 0; play(); }
    else if (d.do === "play") { if (timer) { stop(); drawReplay(); } else play(); }
    else if (d.do === "next" || d.do === "back") { stop(); step = Math.min(steps().length, Math.max(0, step + (d.do === "next" ? 1 : -1))); drawReplay(); }
    else if (d.do === "return") draw();
    else if (d.cause) { cause = d.cause; which = -1; drawCases(); }
    else if (d.stage !== undefined) { stage = +d.stage; drawStages(); }
    else if (d.idea) { query = d.idea; drawFind(); }
    else if (d.pick) tool(d.pick);
    else if (d.goto) { cause = d.goto; which = -1; setMode("cases"); }
    else if (d.sector !== undefined) layer(+d.sector);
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
