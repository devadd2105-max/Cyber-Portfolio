/* Red dot-matrix ticker of the latest incidents, drawn dot by dot on a canvas. */
(() => {
  "use strict";
  const box = document.querySelector("#ticker");
  if (!box || !window.SITE || !window.SITE.cases) return;
  // 5x7 font: five columns per character, lowest bit is the top dot
  const F = {};
  (" 0000000000|!00005F0000|&3649552250|'0005030000|(001C224100|)0041221C00|+08083E0808|,0050300000|-0808080808|.0060600000|/2010080402|" +
   "03E5149453E|100427F4000|24261514946|32141454B31|41814127F10|52745454539|63C4A494930|70171090503|83649494936|9064949291E|:0036360000|" +
   "A7E1111117E|B7F49494936|C3E41414122|D7F4141221C|E7F49494941|F7F09090901|G3E4149497A|H7F0808087F|I00417F4100|J2040413F01|K7F08142241|" +
   "L7F40404040|M7F020C027F|N7F0408107F|O3E4141413E|P7F09090906|Q3E4151215E|R7F09192946|S4649494931|T01017F0101|U3F4040403F|V1F2040201F|" +
   "W3F4038403F|X6314081463|Y0708700807|Z6151494543|^2030383020")
    .split("|").forEach((g) => { F[g[0]] = [0, 2, 4, 6, 8].map((i) => parseInt(g.slice(1).substr(i, 2), 16)); });

  const RED = "#ff2a2a", AMBER = "#ffb000", SEV = { Critical: RED, High: "#ff7a1a", Medium: AMBER, Low: "#35e06a" };
  const MON = "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split(" ");
  const when = (c) => {
    if (c.t) { // already Singapore time: 2026-12-24T14:05:00+08:00
      return `${+c.t.slice(8, 10)} ${MON[c.t.slice(5, 7) - 1]} ${c.t.slice(11, 16)} SGT`;
    }
    const [y, m, d] = c.d.split("-");
    return `${d ? +d + " " : ""}${MON[m - 1]} ${y}`;
  };
  const latest = [...window.SITE.cases].sort((a, b) => b.d.localeCompare(a.d) || (b.t || "").localeCompare(a.t || "")).slice(0, 8);

  const cols = []; // one entry per dot column: [row, colour]
  const starts = [];
  const width = (s) => s.length * 6;
  function write(s, x, top, colour) {
    for (const ch of s) {
      (F[ch] || F[" "]).forEach((bits, i) => {
        for (let r = 0; r < 7; r++) if (bits >> r & 1) (cols[x + i] ||= []).push([top + r, colour]);
      });
      x += 6;
    }
  }
  let x = 0;
  for (const c of latest) {
    const name = c.o.replace(/\s*\(.*?\)/g, "").toUpperCase(), time = when(c), sev = "^ " + c.s.toUpperCase();
    starts.push(x);
    write(name, x, 2, RED);
    write(time, x, 12, AMBER);
    write(sev, x + Math.max(width(name), width(time)) + 8, 7, SEV[c.s] || AMBER);
    x += Math.max(width(name), width(time)) + 8 + width(sev) + 22;
  }
  const total = x, ROWS = 21;
  const list = document.createElement("ul"); // the same facts for screen readers
  list.className = "sr";
  for (const c of latest) list.appendChild(document.createElement("li")).textContent = `${c.o}, ${when(c)}, ${c.s} severity`;
  box.after(list);

  const canvas = box.appendChild(document.createElement("canvas"));
  const g = canvas.getContext("2d");
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  let pitch = 5, seen = 0, offset = 0, paused = false, visible = false, last = 0, item = 0;
  const back = document.createElement("canvas"); // unlit dots, drawn once per size

  function dot(ctx, col, row, colour) {
    ctx.fillStyle = colour;
    ctx.beginPath();
    ctx.arc((col + 0.5) * pitch, (row + 0.5) * pitch, pitch * 0.42, 0, 7);
    ctx.fill();
  }
  function draw() {
    if (!seen) return;
    g.clearRect(0, 0, seen * pitch, ROWS * pitch);
    g.drawImage(back, 0, 0, seen * pitch, ROWS * pitch);
    for (let i = 0; i < seen; i++) {
      for (const [row, colour] of cols[(offset + i) % total] || []) dot(g, i, row, colour);
    }
  }
  function size() {
    const w = box.clientWidth - 16; // minus the frame padding
    if (w <= 0) return;
    pitch = w < 420 ? 3 : 5;
    seen = Math.floor(w / pitch);
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    for (const c of [canvas, back]) { c.width = seen * pitch * dpr; c.height = ROWS * pitch * dpr; c.getContext("2d").setTransform(dpr, 0, 0, dpr, 0, 0); }
    canvas.style.width = seen * pitch + "px";
    canvas.style.height = ROWS * pitch + "px";
    const b = back.getContext("2d");
    for (let c = 0; c < seen; c++) for (let r = 0; r < ROWS; r++) dot(b, c, r, "#2a0d0d");
    draw();
  }
  function tick(now) {
    if (!visible || paused || still) return;
    if (now - last > 50) { last = now; offset = (offset + 1) % total; draw(); } // one column at a time, like a real sign
    requestAnimationFrame(tick);
  }
  const run = () => requestAnimationFrame(tick);
  new ResizeObserver(size).observe(box);
  new IntersectionObserver(([e]) => { const was = visible; visible = e.isIntersecting; if (visible && !was) run(); }).observe(box);
  box.addEventListener("click", () => {
    if (still) { item = (item + 1) % latest.length; offset = starts[item]; draw(); return; }
    paused = !paused;
    if (!paused) run();
  });
})();
