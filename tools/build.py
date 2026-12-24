"""Build the site's data file and its no-JavaScript fallback.

Run from anywhere:  python3 tools/build.py
Add --drafts to include write-ups and reflections marked `draft: true` (for a local preview only).

Reads:   content/profile.json, content/projects.json, writeups/*.md, reflections/*.md
Writes:  assets/data.js and the static section of index.html (between the static markers)

Files whose names start with "_" are templates and are never published.
Standard library only.
"""

from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
START, END = "<!-- static:start -->", "<!-- static:end -->"


# ---------------------------------------------------------------- markdown --

def esc(text: str) -> str:
    return html.escape(text, quote=True)


def safe_url(url: str) -> str | None:
    url = url.strip()
    if re.match(r"^(https?://|/|\./|#|[A-Za-z0-9_-]+(/|\.|$))", url) and not re.match(r"^\s*javascript:", url, re.I):
        return url
    return None


def inline(text: str) -> str:
    """Inline markdown: `code`, **bold**, *italic*, [text](url). Everything else is escaped."""
    out, pos = [], 0
    pattern = re.compile(r"`([^`]+)`|\*\*(.+?)\*\*|\*(.+?)\*|\[([^\]]+)\]\(([^)\s]+)\)")
    for m in pattern.finditer(text):
        out.append(esc(text[pos:m.start()]))
        code, bold, ital, label, url = m.groups()
        if code is not None:
            out.append(f'<code class="t-str">{esc(code)}</code>')
        elif bold is not None:
            out.append(f"<strong>{inline(bold)}</strong>")
        elif ital is not None:
            out.append(f"<em>{inline(ital)}</em>")
        else:
            href = safe_url(url)
            if href:
                ext = ' target="_blank" rel="noopener"' if href.startswith("http") else ""
                out.append(f'<a href="{esc(href)}"{ext}>{inline(label)}</a>')
            else:
                out.append(esc(m.group(0)))
        pos = m.end()
    out.append(esc(text[pos:]))
    return "".join(out)


def markdown(src: str) -> str:
    """A small, safe markdown subset: headings, paragraphs, lists, fenced code, quotes, rules."""
    lines = src.replace("\r\n", "\n").split("\n")
    out: list[str] = []
    para: list[str] = []
    i = 0

    def flush() -> None:
        if para:
            out.append(f"<p>{inline(' '.join(s.strip() for s in para))}</p>")
            para.clear()

    while i < len(lines):
        line = lines[i]
        fence = re.match(r"^```\s*([\w+-]*)\s*$", line)
        if fence:
            flush()
            lang = fence.group(1)
            body = []
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                body.append(lines[i])
                i += 1
            cls = f' data-lang="{esc(lang)}"' if lang else ""
            out.append(f'<pre class="md-code"{cls}><code>{esc(chr(10).join(body))}</code></pre>')
            i += 1
            continue
        head = re.match(r"^(#{1,4})\s+(.*)$", line)
        if head:
            flush()
            level = len(head.group(1))
            out.append(f'<h{level + 2} class="md-h"><span class="t-com">{"#" * level}</span> {inline(head.group(2))}</h{level + 2}>')
            i += 1
            continue
        if re.match(r"^\s*([-*]|\d+\.)\s+", line):
            flush()
            ordered = bool(re.match(r"^\s*\d+\.", line))
            items = []
            while i < len(lines) and re.match(r"^\s*([-*]|\d+\.)\s+", lines[i]):
                items.append(re.sub(r"^\s*([-*]|\d+\.)\s+", "", lines[i]))
                i += 1
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>" + "".join(f"<li>{inline(it)}</li>" for it in items) + f"</{tag}>")
            continue
        if line.startswith(">"):
            flush()
            quote = []
            while i < len(lines) and lines[i].startswith(">"):
                quote.append(lines[i].lstrip("> ").rstrip())
                i += 1
            out.append(f"<blockquote>{inline(' '.join(quote))}</blockquote>")
            continue
        if re.match(r"^\s*(---|\*\*\*)\s*$", line):
            flush()
            out.append("<hr>")
            i += 1
            continue
        if not line.strip():
            flush()
        else:
            para.append(line)
        i += 1
    flush()
    return "\n".join(out)


def front_matter(text: str) -> tuple[dict, str]:
    meta: dict = {}
    if text.startswith("---"):
        parts = text.split("\n---", 1)
        if len(parts) == 2:
            for raw in parts[0].splitlines()[1:]:
                if ":" in raw:
                    key, value = raw.split(":", 1)
                    meta[key.strip().lower()] = value.strip()
            text = parts[1].lstrip("-").lstrip("\n")
    return meta, text


def load_posts(folder: str, include_drafts: bool) -> list[dict]:
    posts = []
    for path in sorted((ROOT / folder).glob("*.md")):
        if path.name.startswith("_"):
            continue
        meta, body = front_matter(path.read_text(encoding="utf-8"))
        draft = meta.get("draft", "").lower() in {"true", "yes", "1"}
        if draft and not include_drafts:
            continue
        slug = re.sub(r"[^a-z0-9-]+", "-", path.stem.lower()).strip("-")
        meta.pop("draft", None)
        posts.append({"slug": slug, "draft": draft, **meta, "html": markdown(body)})
    posts.sort(key=lambda p: p.get("date", ""), reverse=True)
    return posts


# ------------------------------------------------------------------ static --
# The whole page is written here as plain HTML, so it reads without JavaScript
# and search engines see everything. assets/site.js only adds the filters,
# the detail windows and the small Python prompt.

CATS = [("front", "front door"), ("network", "network"), ("machines", "machines & accounts"), ("data", "data & suppliers"), ("people", "email & devices"), ("response", "response & hub"), ("around", "around the hub")]
ASKS = {"front": 'Who is trying to get in, and what is leaving?', "network": 'What is moving between machines?', "machines": 'Has a machine or an account been taken over?', "data": 'What could leak, and can it be recovered?', "people": 'Is a person or their device being targeted?', "response": 'What happens next, and does detection work?', "around": 'Awareness, teaching and research work beside Defence-Hub.'}
BIG = {"defence-hub"}


def tb(path: str, extra: str = "") -> str:
    return (f'<div class="tb" aria-hidden="true"><i></i><i></i><i></i>'
            f'<span>{esc(path)}</span>{extra}</div>')


def chips(items: list[str], label: str) -> str:
    if not items:
        return ""
    return f'<ul class="chips" aria-label="{esc(label)}">' + "".join(f"<li>{esc(i)}</li>" for i in items) + "</ul>"


def project_card(pr: dict) -> str:
    pid = pr["id"]
    big = pid in BIG
    stats = pr.get("stats") or []
    kpis = "".join(
        f'<div class="kpi"><b>{esc(st["value"])}</b><span>{esc(st["label"])}</span></div>'
        for st in stats[: 2 if big else 1])
    tags = (pr.get("attack") or [])[:3] or [x.strip() for x in pr["stack"].split("·")][:3]
    links = []
    if pr.get("page"):
        links.append(f'<a class="btn pri sm" href="{esc(pr["page"])}">Project page</a>')
    if pr.get("code"):
        links.append(f'<a class="btn sec sm" href="{esc(pr["code"])}">Code</a>')
    if not links:
        links.append('<span class="private">private repository</span>')
    cat_name = dict(CATS)[pr["cat"]]
    n_att = len(pr.get("attack") or [])
    badge = f'<em class="cat c-{pr["cat"]}">{esc(cat_name)}</em>'
    att = (f'<p class="att"><b>{n_att}</b> ATT&amp;CK technique{"s" if n_att != 1 else ""} mapped</p>'
           if n_att else "")
    return (
        f'<article class="pcard term{" big" if big else ""}" data-cat="{pr["cat"]}" id="p-{pid}">'
        f'{tb("~/" + pid, badge)}<div class="body">'
        f'<h3><a href="#project-{pid}" data-open="{pid}">{esc(pr["name"])}</a></h3>'
        f'<p class="tl">{esc(pr["tagline"])}.</p>'
        f'{f"<div class=kpis>{kpis}</div>" if kpis else ""}'
        f'{chips(tags, "Techniques and tools")}{att}'
        f'<div class="links">{"".join(links)}<a class="more" href="#project-{pid}" data-open="{pid}">details</a></div>'
        f'</div></article>')


def static_html(site: dict) -> str:
    p = site["profile"]
    projects = site["projects"]
    sec = [x for x in projects if x["group"] == "security"]
    techniques = {t for x in projects for t in x.get("attack", [])}
    tactics = site["attack"]["tactics"]
    with_limits = sum(1 for x in sec if x.get("limits"))
    boot = [
        ("ok", "[ OK ]", f"loaded {len(sec)} security projects"),
        ("ok", "[ OK ]", f"mapped {len(techniques)} ATT&CK techniques across {len(tactics)} tactics"),
        ("ok", "[ OK ]", f"{with_limits} of {len(sec)} projects list their honest limits"),
    ]
    first, last = p["name"].rsplit(" ", 1) if p["name"].endswith(p["goes_by"]) else (p["name"], p["goes_by"])
    h = []

    # ---- hero bento
    h.append('<section class="bento hero" id="top" aria-label="Introduction">')
    h.append(
        f'<div class="term t-intro">{tb("~/security — bash")}<div class="body">'
        '<p class="prompt" aria-hidden="true"><b>$</b> ./defence-hub --about<span class="cursor"></span></p>'
        f'<p class="first">{esc(first)} {esc(last)}</p><h1>Defence-Hub</h1>'
        f'<p class="role">{esc(p["role"])} · {esc(p["based_in"])}</p>'
        '<p class="tagline">My own set of cyber defences that work alone and together.</p>'
        '<p class="summary">31 defensive tools, a drill range and a hub. Each tool watches one layer, and the hub joins their alerts into ranked incidents. Each one comes with its limits written down. It is a student project built with help from an AI assistant, and it is not impenetrable.</p>'
        f'{chips(p["focus"], "Focus")}'
        '<div class="actions"><a class="btn pri" href="#flow">See how it works</a>'
        '<a class="btn sec" href="reports/defence-hub-report.pdf">Read the report</a>'
        '<a class="btn sec" href="https://github.com/devadd2105-max/Defence-Hub">Code</a></div>'
        '</div></div>')
    h.append(
        f'<div class="term t-py">{tb("~/security — python3")}<div class="body">'
        '<div id="pyout" class="pyout" role="log" aria-live="polite">'
        '<p class="dim">Python 3.12 · this site, as a prompt</p>'
        '<div class="boot" aria-label="Start-up log">'
        + "".join(f'<p style="--i:{i}"><span class="bt {c}">{t}</span> {esc(x)}</p>' for i, (c, t, x) in enumerate(boot))
        + '</div>'
        '<p class="hint">Type <code>help()</code>, <code>projects()</code> or <code>2**64</code>.</p></div>'
        '<form id="pyform" class="pyline" autocomplete="off"><label for="pyin">&gt;&gt;&gt;</label>'
        '<input id="pyin" name="cmd" spellcheck="false" autocapitalize="off" autocorrect="off" enterkeyhint="go" '
        'aria-label="Python prompt" placeholder="help()" disabled></form>'
        '</div></div>')
    ctf = next((a for a in p["achievements"] if "CTF" in a["title"]), None)
    stats = [
        ("33", "parts of Defence-Hub", "31 tools, a drill range, a hub"),
        (str(len(techniques)), "ATT&CK techniques mapped", "across the projects"),
    ]
    if ctf:
        stats.append(("2nd Runner-Up", "Sentinel Cyber Sports Day CTF", "team, 2026"))
    stats.append(("100%", "Sentinel Programme coursework", "Python 1 and 2, networks"))
    h.append('<ul class="stats" aria-label="At a glance">' + "".join(
        f'<li class="stat"><div class="v">{esc(v)}</div><div class="l">{esc(l)}</div><div class="n">{esc(n)}</div></li>'
        for v, l, n in stats) + "</ul>")
    h.append("</section>")

    # ---- how the set fits together
    names = {x["id"]: x["name"] for x in projects}
    h.append('<section id="flow" aria-labelledby="h-flow">'
             '<h2 id="h-flow">defence-hub --map <span class="c"># how one attack meets the whole set</span></h2>'
             f'<div class="term">{tb("~/defence-hub/map")}<div class="body"><div class="flow">')
    for key, label in CATS[:-1]:
        h.append(f'<div class="layer"><h3>{esc(label)}</h3><p>{esc(ASKS[key])}</p><ul>' + "".join(
            f'<li><a href="#project-{x["id"]}" data-open="{x["id"]}">{esc(x["name"])}</a></li>'
            for x in projects if x["cat"] == key and x["id"] != "defence-hub") + "</ul></div>")
    h.append('</div><div class="core"><p><b>one shared alert format</b> · the tools report what they see</p>'
             '<p class="hubline"><a href="#project-defence-hub" data-open="defence-hub">Defence-Hub</a></p>'
             '<p>joins related alerts into incidents, ranks them and places them on an ATT&amp;CK timeline</p></div></div></div></section>')

    # ---- the full report
    h.append('<section class="bento" id="report" aria-labelledby="h-report">'
             f'<div class="term t-report">{tb("~/reports/defence-hub.pdf")}<div class="body">'
             '<img src="reports/defence-hub-cover.png" alt="Cover of the Defence-Hub report" width="455" height="643" loading="lazy">'
             '<div><h2 id="h-report">report <span class="c"># the full write-up</span></h2>'
             '<p>How the 33 parts of Defence-Hub work, one by one and together, with test results, their limits and how they relate to Singapore data incidents. Built with help from an AI assistant.</p>'
             '<div class="actions"><a class="btn pri" href="reports/defence-hub-report.pdf">Read the report (PDF)</a></div></div></div></div></section>')

    # ---- projects
    counts = {c: sum(1 for x in projects if x["cat"] == c) for c, _ in CATS}
    h.append('<section id="projects" aria-labelledby="h-projects">'
             f'<h2 id="h-projects">projects <span class="c"># the hub\'s tools by layer, then the work around it</span></h2>'
             '<div class="filters" role="group" aria-label="Filter projects">'
             f'<button type="button" data-cat="all" aria-pressed="true">all <b>{len(projects)}</b></button>'
             + "".join(f'<button type="button" data-cat="{c}" aria-pressed="false">{esc(n)} <b>{counts[c]}</b></button>' for c, n in CATS)
             + '</div><div class="pgrid">')
    order = sorted(projects, key=lambda x: [c for c, _ in CATS].index(x["cat"]))
    h.extend(project_card(x) for x in order)
    h.append("</div></section>")

    # ---- ATT&CK coverage map
    by_tech: dict[str, list[str]] = {}
    for x in projects:
        for t in x.get("attack", []):
            by_tech.setdefault(t, []).append(x["name"])
    h.append('<section id="attack" aria-labelledby="h-attack">'
             f'<h2 id="h-attack">attack --coverage <span class="c"># {len(techniques)} techniques my tools detect, by tactic</span></h2>'
             f'<div class="term t-map">{tb("~/security/attack-map", '<em class="legend"><i class="l1"></i>1 tool <i class="l2"></i>2 <i class="l3"></i>3</em>')}'
             '<div class="body"><div class="matrix">')
    for tac in tactics:
        h.append(f'<div class="tac"><h3>{esc(tac["tactic"])} <b>{len(tac["techniques"])}</b></h3><ul>')
        for tid, name in tac["techniques"]:
            tools = by_tech.get(tid, [])
            url = "https://attack.mitre.org/techniques/" + tid.replace(".", "/") + "/"
            h.append(f'<li class="tt n{min(len(tools), 3)}"><a href="{esc(url)}" title="{esc(name)}: {esc(", ".join(tools))}">'
                     f'<code>{esc(tid)}</code><span>{esc(name)}</span><small>{esc(", ".join(tools))}</small></a></li>')
        h.append("</ul></div>")
    h.append('</div><p class="dim mapnote"># each technique is shown under one tactic; some belong to several. '
             'Tiles link to MITRE ATT&amp;CK.</p></div></div></section>')

    # ---- write-ups and reflections (the write-ups box appears once one is published)
    if site["writeups"]:
        h.append('<section class="bento two" id="writeups" aria-label="CTF write-ups and reflections">')
        h.append(f'<div class="term t-wu">{tb("~/writeups — bash")}<div class="body">'
                 '<h2>write-ups <span class="c"># CTF solves, in my own words</span></h2>'
                 '<p class="prompt"><b>$</b> ls writeups/</p><ul class="posts">' + "".join(
            f'<li><a href="#read-{w["slug"]}" data-read="{w["slug"]}">{esc(w.get("title", w["slug"]))}</a>'
            f'<span>{esc(" · ".join(x for x in (w.get("event"), w.get("category"), w.get("difficulty")) if x))}</span></li>'
            for w in site["writeups"]) + "</ul></div></div>")
    else:
        h.append('<section class="bento" aria-label="Reflections">')
    h.append(f'<div class="term t-rf" id="reflections">{tb("~/reflections — bash")}<div class="body">'
             '<h2>reflections <span class="c"># what I learned</span></h2>')
    h.append('<ul class="posts">' + "".join(
        f'<li><a href="#reflection-{r["slug"]}" data-reflect="{r["slug"]}">{esc(r.get("title", r["slug"]))}</a>'
        f'<span>{esc(r.get("about", r.get("date", "")))}</span><em>{esc(r.get("summary", ""))}</em></li>'
        for r in site["reflections"]) + "</ul>" if site["reflections"] else '<p class="empty">total 0</p>')
    h.append("</div></div></section>")

    # ---- achievements
    h.append('<section id="achievements" aria-labelledby="h-ach">'
             '<h2 id="h-ach">git log --achievements <span class="c"># competitions, programmes, leadership</span></h2>'
             f'<div class="term t-log">{tb("~/achievements — git log")}<div class="body"><ol class="tl-log">')
    for a in p["achievements"]:
        top = " top" if "Runner-Up" in a["title"] else ""
        h.append(f'<li class="k-{esc(a["kind"])}{top}"><div class="meta"><span class="when">{esc(a["when"])}</span>'
                 f'<span class="kind">{esc(a["kind"])}</span></div>'
                 f'<div class="msg"><b>{esc(a["title"])}</b><p>{esc(a["detail"])}</p></div></li>')
    h.append("</ol></div></div></section>")

    # ---- certifications
    h.append('<section class="bento two" id="certs" aria-label="Certifications">')
    h.append(f'<div class="term">{tb("~/certs/earned")}<div class="body"><h2>certs <span class="c"># earned</span></h2><ul class="checks">'
             + "".join(f'<li><span class="box on" aria-hidden="true">[x]</span><span><strong>{esc(c["title"])}</strong><br><small>{esc(c["by"])}, {esc(c["when"])}</small></span></li>'
                       for c in p["certs"]["earned"]) + "</ul></div></div>")
    h.append(f'<div class="term">{tb("~/certs/planned")}<div class="body"><h2>next <span class="c"># planned, not yet earned</span></h2><ul class="checks">'
             + "".join(f'<li><span class="box" aria-hidden="true">[ ]</span><span>{esc(c)}</span></li>' for c in p["certs"]["planned"])
             + "</ul></div></div></section>")

    # ---- about
    sk = p["skills"]
    h.append('<section class="bento three" id="about" aria-label="About">')
    h.append(f'<div class="term">{tb("~/about.txt")}<div class="body"><h2>about</h2>'
             f'<p><strong>Balamurugan {esc(p["goes_by"])}</strong>, {esc(p["role"])}, {esc(p["based_in"])}.</p>'
             f'<p>{esc(p["goal"])}</p>'
             + "".join(f"<p class=\"dim\">{esc(x)}</p>" for x in p["programmes"]) + "</div></div>")
    h.append(f'<div class="term">{tb("~/skills")}<div class="body"><h2>skills</h2>'
             + "".join(f'<h3>{esc(k)}</h3>{chips(v, k)}' for k, v in sk.items()) + "</div></div>")
    h.append(f'<div class="term">{tb("~/contact")}<div class="body"><h2>contact</h2><ul class="log">'
             + "".join(f'<li><span class="tag info">LINK</span><a href="{esc(l["url"])}">{esc(l["label"])}</a></li>' for l in p["links"])
             + "</ul></div></div></section>")
    return "\n".join(h)


def main() -> None:
    include_drafts = "--drafts" in sys.argv
    site = {
        "profile": json.loads((ROOT / "content/profile.json").read_text(encoding="utf-8")),
        "projects": json.loads((ROOT / "content/projects.json").read_text(encoding="utf-8")),
        "writeups": load_posts("writeups", include_drafts),
        "reflections": load_posts("reflections", include_drafts),
        "attack": json.loads((ROOT / "content/attack.json").read_text(encoding="utf-8")),
    }
    named = {t[0] for tac in site["attack"]["tactics"] for t in tac["techniques"]}
    missing = {t for x in site["projects"] for t in x.get("attack", [])} - named
    if missing:
        sys.exit(f"content/attack.json has no name for: {', '.join(sorted(missing))}")
    site["profile"]["achievements"].sort(key=lambda a: a["date"], reverse=True)

    data = json.dumps(site, ensure_ascii=False, indent=1).replace("</", "<\\/")
    (ROOT / "assets/data.js").write_text(
        "// Generated by tools/build.py. Edit content/, writeups/ or reflections/ and rebuild.\n"
        f"window.SITE = {data};\n",
        encoding="utf-8",
    )

    index = ROOT / "index.html"
    page = index.read_text(encoding="utf-8")
    link = '<a href="#writeups">write-ups</a>'
    page = page.replace(link, "")
    if site["writeups"]:
        page = page.replace('<a href="#achievements">', link + '<a href="#achievements">')
    if START in page and END in page:
        before, rest = page.split(START, 1)
        _, after = rest.split(END, 1)
        page = f"{before}{START}\n{static_html(site)}\n{END}{after}"
        index.write_text(page, encoding="utf-8")

    print(f"built: {len(site['projects'])} projects, {len(site['writeups'])} write-ups, "
          f"{len(site['reflections'])} reflections" + (" (drafts included)" if include_drafts else ""))


if __name__ == "__main__":
    main()
