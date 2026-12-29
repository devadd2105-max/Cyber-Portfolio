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
from collections import Counter
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analysis import analysis_html
import watch
from cases import cases_html  # noqa: E402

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

CATS = [("front", "Front door"), ("network", "Network"), ("machines", "Machines & accounts"), ("data", "Data & suppliers"), ("people", "Email & devices"), ("response", "Response & hub"), ("around", "Around the hub")]
ASKS = {"front": "Who gets in", "network": "What moves", "machines": "What is taken over", "data": "What leaks", "people": "Who is targeted", "response": "What happens next"}
ICONS = {
    "front": '<path d="M5 21V4h14v17M3 21h18M14 12h1"/>',
    "network": '<circle cx="12" cy="5" r="2.5"/><circle cx="5" cy="19" r="2.5"/><circle cx="19" cy="19" r="2.5"/><path d="M11 7 6 17M13 7l5 10M8 19h8"/>',
    "machines": '<rect x="3" y="4" width="18" height="12"/><path d="M8 20h8M12 16v4"/>',
    "data": '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
    "people": '<rect x="3" y="5" width="18" height="14"/><path d="m3 6 9 7 9-7"/>',
    "response": '<path d="M13 2 4 14h7l-1 8 9-12h-7z"/>',
    "around": '<circle cx="12" cy="12" r="9"/><path d="M12 3v18M3 12h18"/>',
}


def icon(cat: str) -> str:
    return f'<svg class="ico" viewBox="0 0 24 24" aria-hidden="true">{ICONS[cat]}</svg>'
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
        links.append(f'<span class="private">{"private code, tests shown" if pr.get("proof") else "private repository"}</span>')
    cat_name = dict(CATS)[pr["cat"]]
    n_att = len(pr.get("attack") or [])
    badge = f'<em class="cat c-{pr["cat"]}">{esc(cat_name)}</em>'
    att = (f'<p class="att"><b>{n_att}</b> ATT&amp;CK technique{"s" if n_att != 1 else ""} mapped</p>'
           if n_att else "")
    return (
        f'<article class="pcard term{" big" if big else ""}" data-cat="{pr["cat"]}" id="p-{pid}">'
        f'{tb("~/" + pid, badge)}<div class="body">'
        f'{icon(pr["cat"])}<h3><a href="#project-{pid}" data-open="{pid}">{esc(pr["name"])}</a></h3>'
        f'<p class="tl">{esc(pr["tagline"])}.</p>'
        f'{f"<div class=kpis>{kpis}</div>" if kpis else ""}'
        f'{chips(tags, "Techniques and tools")}{att}'
        f'<div class="links">{"".join(links)}<a class="more" href="#project-{pid}" data-open="{pid}">details</a></div>'
        f'</div></article>')


def incidents_html(inc: list) -> str:
    n = len(inc)
    years = sorted(Counter(x["date"][:4] for x in inc).items())
    confirmed = sum(1 for x in inc if x["status"] == "Confirmed")
    kinds = Counter(x["kind"] for x in inc).most_common()
    sev = Counter(x["severity"] for x in inc)
    years = sorted(Counter(x["date"][:4] for x in inc).items())
    sectors = Counter(x["sector"] for x in inc).most_common(8)
    options = lambda label, key, values: (f'<select data-f="{key}" aria-label="{label}"><option value="">{label}</option>'
                                          + "".join(f"<option>{esc(v)}</option>" for v in values) + "</select>")
    rows = "".join(
        f'<tr data-year="{x["date"][:4]}" data-sev="{x["severity"]}" data-kind="{esc(x["kind"])}" data-status="{x["status"]}">'
        f'<td>{esc(x["date"])}</td><td><a href="{esc(x["source"])}" rel="noopener" target="_blank">{esc(x["org"])}</a>'
        f'<small>{esc(x["what"])}</small></td><td>{esc(x["kind"])}</td>'
        f'<td><span class="sv {x["severity"].lower()}">{x["severity"]}</span></td><td>{x["status"]}</td></tr>'
        for x in inc)
    return (
        '<section id="incidents" aria-labelledby="h-inc"><h2 id="h-inc">Singapore cyber incidents</h2>'
        f'<p class="lede">My own list of {n} incidents from 2022 to 2026, collected from public sources, and what I read from it. '
        f'{confirmed} are confirmed; the rest are only reported or claimed. It is not complete, and recent years were collected more fully, '
        'so a taller bar does not prove incidents rose.</p>'
        + watcher_html() +
        '<div class="tools-row">'
        '<input type="search" data-f="q" placeholder="Search organisation or detail" aria-label="Search incidents">'
        + options("All years", "year", [y for y, _ in reversed(years)])
        + options("All severities", "sev", ["Critical", "High", "Medium", "Low"])
        + options("All statuses", "status", ["Confirmed", "Reported", "Claimed"])
        + f'<output id="inc-count">{n} shown</output>'
        '<a class="btn sec sm" href="reports/singapore-cyber-incidents.xlsx" download>Download spreadsheet</a></div>'
        '<div class="tablebox" tabindex="0"><table id="inc-table"><thead><tr><th>Date</th><th>Organisation</th><th>Cause</th><th>Severity</th><th>Status</th></tr></thead>'
        f"<tbody>{rows}</tbody></table></div>"
        '<p class="small">Check the linked source before relying on a row. Spotted a mistake? Tell me through GitHub and I will correct it.</p>'
        + analysis_html(inc) + '</section>')


def watcher_html() -> str:
    """The automatic finder, described in the Research section. The snippet is read from the code itself."""
    steps = (("Read", "Checks Singapore news feeds, Google News and ransomware.live."),
             ("Filter", "Keeps cyber incidents; drops denials, warnings and overseas headlines it recognises."),
             ("Score", "Rates scale, data sensitivity and disruption to set the severity."),
             ("Publish", "Updates the spreadsheet and this page on its own."))
    return ('<div class="what"><p class="lead"><b>I created an incident watcher that finds new cyber attacks automatically.</b> '
            'It keeps this list current without anyone typing in a row.</p><ol class="steps">'
            + "".join(f"<li><b>{a}</b><span>{b}</span></li>" for a, b in steps)
            + '</ol><p class="aside">It runs on GitHub’s free timer, so checks can be a few hours apart. It can miss or misread a story, '
            'so its rows are marked as not checked.</p>'
            '<div class="coderow"><div><details class="codebox"><summary>&lt;/&gt; See the watcher’s code (Python)</summary>'
            f'<pre class="cs-code"><code>{esc((ROOT / "tools/watch.py").read_text(encoding="utf-8"))}</code></pre></details>'
            '<p><a class="btn sec sm" href="https://github.com/devadd2105-max/Cyber-Portfolio/blob/main/tools/watch.py" rel="noopener" target="_blank">Read the full code</a></p></div>'
            '<figure class="board"><button type="button" id="ticker" aria-label="Latest incidents ticker: tap to pause"></button>'
            '</figure></div><p class="aside boardnote">Latest incidents. A clock time is the earliest news report the watcher found, Singapore time. Tap the sign to pause.</p></div>')


def sentinel_html(has_ctf: bool) -> str:
    fig = lambda name, alt, cap: (f'<figure><img src="assets/photos/{name}.webp" alt="{esc(alt)}" width="1400" height="1050" loading="lazy">'
                                  f"<figcaption>{esc(cap)}</figcaption></figure>")
    did = [
        ("Emcee, Cyber Sports Day (JC)", "15 Aug 2026", "Hosted the day at Raffles Institution as a Sentinel youth volunteer, with a co-emcee.", ""),
        ("2nd Runner-Up, CTF Challenge", "2026", "Team result at the Sentinel Cyber Sports Day capture-the-flag.", ""),
        ("Coursework, 100% complete", "Sentinel", "Python Programming 1, Python Programming 2 and Introduction to Computer Networks.", ""),
    ]
    give = [
        ("Led a Python and cybersecurity session", "As Overall Lead of Discovery Fortnight, I planned and ran 90 minutes where students built a password checker.", ""),
        ("Built a CTF practice kit", "Flag Lab, written for the Infocomm Club after Cyber Sports Day.", "#work"),
        ("Made password risk visible", "Crack the Password, a demo built for my session.", "#work"),
        ("Explained breaches to the public", "Follow Mei's Path, a story of how Singapore data breaches touch one person.", "#work"),
        ("Compiled the incident list", "Singapore incidents from 2022 to 2026, with sources anyone can check.", "#incidents"),
        ("Built my defence tools", "Defence-Hub, with what each tool cannot do written beside what it can.", "#flow"),
    ]
    cards = "".join(f'<li><h3>{esc(t)}</h3><span>{esc(w)}</span><p>{esc(d)}</p></li>' for t, w, d, _ in did)
    gives = "".join(f'<li><h3>{f"<a href={chr(34)}{u}{chr(34)}>{esc(t)}</a>" if u else esc(t)}</h3><p>{esc(d)}</p></li>' for t, d, u in give)
    return (
        '<section id="sentinel" aria-labelledby="h-sent"><h2 id="h-sent">Sentinel Programme</h2>'
        '<p class="lede">Where I build my programming and networking foundation, as a learner and a youth volunteer.</p>'
        '<div class="feature"><img src="assets/photos/sentinel-dis-feature.webp" alt="Helping three lower secondary participants at their laptops at a Sentinel event; their faces are blurred" width="983" height="862" loading="lazy">'
        '<div><span class="flag">Featured by the DIS</span><h3>In the first photo of the DIS\u2019s Instagram post</h3>'
        '<p>On 27 Nov 2026 I was a volunteer facilitator at both Sentinel lower secondary events at the School of Science and Technology: the Year 1 Cyber Sports Day in the morning and the Year 2 Sentinel Challenge in the afternoon.</p>'
        '<p>The Digital and Intelligence Service posted about it on 30 Nov, and I am in the first photo.</p>'
        '<a class="btn pri" href="https://www.instagram.com/thesingaporedis/p/DgWe0xema4w/" rel="noopener" target="_blank">See the post on Instagram</a>'
        '<small>Participants\u2019 faces are blurred here.</small></div></div>'
        f'<ul class="did">{cards}</ul><div class="shots">'
        + fig("emcee-stage-1", "Emceeing at the microphone with a co-emcee", "Emceeing with my co-emcee")
        + fig("emcee-stage-2", "Two emcees on stage at the Cyber Sports Day", "On stage")
        + fig("emcee-stage-3", "Emceeing in front of the event schedule on the big screen", "Walking through the programme")
        + fig("ctf-team", "Three teammates at the capture-the-flag with laptops open", "At the CTF with teammates")
        + '</div><h2 class="give">Facilitating the lower secondary events</h2><div class="shots four"><figure><img src="assets/photos/facilitators-1.webp" alt="Group of Sentinel youth volunteers cheering in front of the Sentinel backdrop" width="1400" height="763" loading="lazy"><figcaption>With the other facilitators</figcaption></figure><figure><img src="assets/photos/facilitators-2.webp" alt="Sentinel youth volunteers seated and standing on the stage with fists raised" width="1400" height="959" loading="lazy"><figcaption>The facilitator team</figcaption></figure><figure><img src="assets/photos/facilitate-desk.webp" alt="My desk in the hall with participants at work; their faces are blurred" width="1400" height="647" loading="lazy"><figcaption>My station in the hall</figcaption></figure><figure><img src="assets/photos/facilitate-hall.webp" alt="A Sentinel 2026 pass held up over a hall full of participants at laptops" width="1600" height="739" loading="lazy"><figcaption>The hall from where I stood</figcaption></figure></div><h2 class="give">Year 5 Workshop 2: Network Forensics</h2><p class="workshop">At the December holiday workshop, my team came first in the Kahoot quiz.</p><div class="shots one"><figure><img src="assets/photos/kahoot-first.webp" alt="My team holding the 1st Place envelope after the Kahoot quiz" width="1100" height="825" loading="lazy"><figcaption>My team, first place in the Kahoot quiz</figcaption></figure></div>'
        '<h2 class="give">Sentinel@BrainHack, 11 Jun 2026</h2><div class="shots two">'
        + fig("brainhack-team", "Four students with laptops at Sentinel@BrainHack", "At our table")
        + fig("brainhack-group", "Group photo of everyone at Sentinel@BrainHack", "Everyone at Sentinel@BrainHack")
        + '</div><h2 class="give">What I have contributed to cybersecurity</h2>'
        f'<ul class="did gives">{gives}</ul><div class="shots one">'
        + fig("df-present-1", "Presenting the password checker build at the front of a computer lab", "Leading the Discovery Fortnight session, 24 Nov 2026")
        + "</div></section>")


def contact_item(link: dict) -> str:
    """An address is stored backwards and only put together when the visitor asks, to keep it from spam bots."""
    if link.get("mail"):
        user, domain = link["mail"][::-1].split("@")
        spelled = f'{user} [at] {domain.replace(".", " [dot] ")}'
        return (f'<li><span class="tag info">MAIL</span><button type="button" class="reveal" data-mail="{esc(link["mail"])}">Reveal email</button>'
                f'<noscript>{esc(spelled)}</noscript></li>')
    return f'<li><span class="tag info">LINK</span><a href="{esc(link["url"])}">{esc(link["label"])}</a></li>'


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

    # ---- overview: who I am and the kinds of cybersecurity work
    ctf = next((a for a in p["achievements"] if "CTF" in a["title"]), None)
    others = [x for x in projects if x["cat"] == "around"]
    inc = site["incidents"]
    h.append('<section class="home" id="top" aria-label="Introduction">')
    h.append(
        '<div class="id"><p class="about-site">This is my cybersecurity portfolio, designed to show my expertise, passion and interest in cybersecurity.</p>'
        f'<h1><span>{esc(first)}</span> <em>{esc(last)}</em></h1>'
        f'<p class="role">{esc(p["role"])}</p>'
        '<div class="actions"><a class="btn pri" href="#cases">Read the case studies</a><a class="btn sec" href="#flow">See what I built</a><a class="btn sec" href="https://defence-hub.pages.dev/" target="_blank" rel="noopener">Defence-Hub website &#8599;</a>'
        '<a class="btn sec" href="#incidents">Read my research</a></div></div>')
    stats = []
    if ctf:
        stats.append(("2nd Runner-Up", "Sentinel CTF, team"))
    stats += [("100%", "Sentinel coursework"), (str(len(inc)), "incidents studied"), (str(len(techniques)), "ATT&CK techniques mapped")]
    h.append('<ul class="stats" aria-label="At a glance">' + "".join(
        f'<li class="stat"><div class="v">{esc(v)}</div><div class="l">{esc(l)}</div></li>' for v, l in stats) + "</ul>")
    pillars = [
        ("build", "#flow", "Build", "Defence-Hub", "My own set of cyber defence tools and the hub that joins their alerts.", f"{sum(1 for x in projects if x['cat'] != 'around' and x['id'] != 'defence-hub-guard')} parts"),
        ("study", "#incidents", "Research", "Singapore incidents", "A list I compiled from 2022 to 2026, and what it says about how attacks happen.", f"{len(inc)} incidents"),
        ("share", "#work", "Teach and explore", "Beyond the hub", "Endpoint and network defence, binary analysis, secure messaging, a satellite link simulation, a CTF practice kit and more.", f"{len(others)} projects"),
        ("compete", "#sentinel", "Volunteer and compete", "Sentinel Programme", "Emceeing Cyber Sports Day, a CTF team placing, my coursework and what I have contributed.", "See what I did"),
    ]
    h.append('<ul class="pillars">' + "".join(
        f'<li class="pillar {k}"><a href="{u}"><span class="kind">{esc(a)}</span><h2>{esc(t)}</h2><p>{esc(d)}</p><span class="go">{esc(g)} <i aria-hidden="true">&rarr;</i></span></a></li>'
        for k, u, a, t, d, g in pillars) + "</ul>")
    h.insert(len(h) - 3, '<a class="spot" href="#sentinel"><img src="assets/photos/sentinel-dis-feature.webp" alt="" width="983" height="862">'
             '<span><b>Featured in the DIS\u2019s Instagram post</b>First photo, volunteering at the Sentinel lower secondary events, 27 Nov 2026</span><em>See more &rarr;</em></a>')
    h.append(f'<p class="goal"><b>Where I am heading.</b> {esc(p["goal"])}</p>')
    h.append(
        '<details class="term t-py"><summary><b>&gt;_</b> open terminal</summary><div class="body">'
        '<div id="pyout" class="pyout" role="log" aria-live="polite">'
        '<div class="boot" aria-label="Start-up log">'
        + "".join(f'<p style="--i:{i}"><span class="bt {c}">{t}</span> {esc(x)}</p>' for i, (c, t, x) in enumerate(boot))
        + '</div>'
        '<p class="hint">Type <code>help()</code>, <code>projects()</code> or <code>2**64</code>.</p></div>'
        '<form id="pyform" class="pyline" autocomplete="off"><label for="pyin">&gt;&gt;&gt;</label>'
        '<input id="pyin" name="cmd" spellcheck="false" autocapitalize="off" autocorrect="off" enterkeyhint="go" '
        'aria-label="Python prompt" placeholder="help()" disabled></form>'
        '</div></details>')
    h.append("</section>")

    h.append(sentinel_html(ctf is not None))

    # ---- how the set fits together
    names = {x["id"]: x["name"] for x in projects}
    h.append('<section id="flow" aria-labelledby="h-flow">'
             '<h2 id="h-flow">Defence-Hub</h2>'
             '<div class="what"><p class="lead"><b>Defence-Hub is my own cyber defence system.</b> '
             'It is a set of small tools that each watch one thing, such as sign-ins, web requests or files, plus a hub that reads what they report and connects the clues.</p>'
             '<ol class="steps"><li><b>Watch</b><span>Each tool raises an alert when something looks wrong.</span></li>'
             '<li><b>Join</b><span>The hub links alerts that share a machine, account or address.</span></li>'
             '<li><b>Rank</b><span>The worst incident comes first, shown as a timeline of the attack.</span></li></ol>'
             '<p class="aside">One clue can look harmless. Several together show an attack. Each tool also works on its own.</p>'
             '<p class="aside"><b>How it was tested:</b> by automated tests and my own review only. There has been no independent security review and no real-world trial. '
             '<a href="https://defence-hub.pages.dev/" rel="noopener" target="_blank">See the project site</a>.</p>'
             '<details class="codebox"><summary>Testing on 29 Dec 2026, counts only</summary>'
             '<p class="aside">Self-run tests, not an independent review: Linux, made-up data. Counts are from when each run was made; not every fault is fixed yet.</p><ul class="tested">'
             + "".join(f"<li><b>{a}</b>: {c}</li>" for a, c in [('Blind cases, 23 hub detectors', '380 of 431 planted items caught; 17 false alarms in 433 (first run)'), ('Tool reports into the hub', '1 critical (fixed), 3 high, 7 medium, 5 low'), ('Security of the platform itself', '0 critical, 0 high, 2 medium, 7 low'), ('Public sites and browser apps', '1 high (fixed), 2 medium, 3 low'), ('Damaged input, 1,394 cases', '0 critical, 9 high, 8 medium, 8 low'), ('Windows app', '6 high (since fixed), 6 medium, 6 low'), ('Blind cases, 17 standalone tools', '0 critical, 0 high, 7 medium, 6 low')])
             + '</ul></details>'
             '<p class="aside">Networks kept off the internet are covered by <a href="#project-gap-guard" data-open="gap-guard">Gap-Guard</a>, which checks what arrives on USB. On Windows, <a href="#project-defence-hub-guard" data-open="defence-hub-guard">Defence-Hub Guard</a> is a first tray app; it is not an antivirus.</p></div>'
             f'<div class="term">{tb("~/defence-hub/map")}<div class="body"><div class="flow">')
    for key, label in CATS[:-1]:
        h.append(f'<div class="layer">{icon(key)}<h3>{esc(label)}</h3><p>{esc(ASKS[key])}</p><ul>' + "".join(
            f'<li><a href="#project-{x["id"]}" data-open="{x["id"]}">{esc(x["name"])}</a></li>'
            for x in projects if x["cat"] == key and x["id"] != "defence-hub") + "</ul></div>")
    h.append('</div><div class="core"><p class="hubline"><a href="#project-defence-hub" data-open="defence-hub">Defence-Hub</a></p>'
             '<p>Joins alerts into ranked incidents</p></div></div></div></section>')

    # ---- the full report
    h.append('<section class="bento" id="report" aria-labelledby="h-report"><h2 id="h-report">Reports</h2>'
             f'<div class="term t-report">{tb("~/reports/defence-hub.pdf")}<div class="body">'
             '<img src="reports/defence-hub-cover.png" alt="Cover of the Defence-Hub report" width="455" height="643" loading="lazy">'
             '<div><h3>Defence-Hub</h3>'
             '<p>A short summary without code: what it is, how it was tested and what its limits are. 29 December 2026.</p>'
             '<div class="actions"><a class="btn pri" href="reports/defence-hub-report.pdf">Open the PDF</a></div></div></div></div>'
             f'<div class="term t-report">{tb("~/reports/gap-guard.pdf")}<div class="body">'
             '<img src="reports/gap-guard-cover.png" alt="Cover of the Gap-Guard report" width="455" height="644">'
             '<div><h3>Gap-Guard</h3>'
             '<p>Protection for isolated networks: what it does, the tests and the limits. A short summary without code, version 1.2.0.</p>'
             '<div class="actions"><a class="btn pri" href="reports/gap-guard-report.pdf">Open the PDF</a></div></div></div></div>'
             f'<div class="term t-report">{tb("~/reports/cipher-watch.pdf")}<div class="body">'
             '<img src="reports/cipher-watch-cover.png" alt="Cover of the Cipher-Watch report" width="455" height="644" loading="lazy">'
             '<div><h3>Cipher-Watch</h3>'
             '<p>Crypto misuse, not broken ciphers: the five checks, the entropy-threshold bug it caught, and the limits. A 28 December 2026 snapshot.</p>'
             '<div class="actions"><a class="btn pri" href="reports/cipher-watch-report.pdf">Open the PDF</a></div></div></div></div>'
             # The password goes straight to the Defence-Hub server, which checks it. It is never stored on this page.
             '<form class="aside unlock" method="post" action="https://defence-hub.pages.dev/unlock" target="_blank">'
             '<p>The full Defence-Hub and Gap-Guard reports include source code, so they are private.</p>'
             '<input type="hidden" name="to" value="/app/reports/">'
             '<label for="unlock-pw">Password</label> '
             '<input id="unlock-pw" name="password" type="password" autocomplete="current-password" required> '
             '<button class="btn" type="submit">Open</button></form></section>')

    # ---- projects
    counts = {c: sum(1 for x in projects if x["cat"] == c) for c, _ in CATS}
    h.append('<section id="projects" aria-labelledby="h-projects">'
             f'<h2 id="h-projects">Tools</h2>'
             '<div class="filters" role="group" aria-label="Filter projects">'
             f'<button type="button" data-cat="all" aria-pressed="true">All <b>{len(projects) - len(others)}</b></button>'
             + "".join(f'<button type="button" data-cat="{c}" aria-pressed="false">{esc(n)} <b>{counts[c]}</b></button>' for c, n in CATS if c != "around")
             + '</div><div class="pgrid">')
    order = sorted((x for x in projects if x["cat"] != "around"), key=lambda x: [c for c, _ in CATS].index(x["cat"]))
    h.extend(project_card(x) for x in order)
    h.append("</div></section>")

    h.append('<section id="work" aria-labelledby="h-work"><h2 id="h-work">Beyond the hub</h2><div class="pgrid">')
    h.extend(project_card(x).replace('id="p-', 'id="w-') for x in others)
    h.append("</div></section>")

    # ---- ATT&CK coverage map
    by_tech: dict[str, list[str]] = {}
    for x in projects:
        for t in x.get("attack", []):
            by_tech.setdefault(t, []).append(x["name"])
    h.append('<section id="attack" aria-labelledby="h-attack">'
             f'<h2 id="h-attack">ATT&amp;CK coverage</h2>'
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
    h.append('</div><p class="dim mapnote">Tiles link to MITRE ATT&amp;CK. '
             'Some techniques fit more than one tactic.</p></div></div></section>')

    h.append(incidents_html(site["incidents"]))
    h.append(cases_html(site["incidents"]))

    # ---- write-ups and reflections (the write-ups box appears once one is published)
    if site["writeups"]:
        h.append('<section class="bento two" id="writeups" aria-label="CTF write-ups and reflections">')
        h.append(f'<div class="term t-wu">{tb("~/writeups — bash")}<div class="body">'
                 '<h2>write-ups</h2>'
                 '<p class="prompt"><b>$</b> ls writeups/</p><ul class="posts">' + "".join(
            f'<li><a href="#read-{w["slug"]}" data-read="{w["slug"]}">{esc(w.get("title", w["slug"]))}</a>'
            f'<span>{esc(" · ".join(x for x in (w.get("event"), w.get("category"), w.get("difficulty")) if x))}</span></li>'
            for w in site["writeups"]) + "</ul></div></div>")
    else:
        h.append('<section class="bento" aria-label="Reflections">')
    h.append(f'<div class="term t-rf" id="reflections">{tb("~/reflections — bash")}<div class="body">'
             '<h2>Reflections</h2>')
    h.append('<ul class="posts">' + "".join(
        f'<li><a href="#reflection-{r["slug"]}" data-reflect="{r["slug"]}">{esc(r.get("title", r["slug"]))}</a>'
        f'<span>{esc(r.get("about", r.get("date", "")))}</span><em>{esc(r.get("summary", ""))}</em></li>'
        for r in site["reflections"]) + "</ul>" if site["reflections"] else '<p class="empty">total 0</p>')
    h.append("</div></div></section>")

    # ---- achievements
    h.append('<section id="achievements" aria-labelledby="h-ach">'
             '<h2 id="h-ach">Achievements</h2>'
             f'<div class="term t-log">{tb("~/achievements — git log")}<div class="body"><ol class="tl-log">')
    for a in p["achievements"]:
        top = " top" if "Runner-Up" in a["title"] else ""
        h.append(f'<li class="k-{esc(a["kind"])}{top}"><div class="meta"><span class="when">{esc(a["when"])}</span>'
                 '</div>'
                 f'<details class="msg"><summary><b>{esc(a["title"])}</b></summary><p>{esc(a["detail"])}</p></details></li>')
    h.append("</ol></div></div></section>")

    # ---- certifications
    h.append('<section class="bento two" id="certs" aria-label="Certifications">')
    h.append(f'<div class="term">{tb("~/certs/earned")}<div class="body"><h2>Certifications</h2><ul class="checks">'
             + "".join(f'<li><span class="box on" aria-hidden="true">[x]</span><span><strong>{esc(c["title"])}</strong><br><small>{esc(c["by"])}, {esc(c["when"])}</small></span></li>'
                       for c in p["certs"]["earned"]) + "</ul></div></div>")
    h.append(f'<div class="term">{tb("~/certs/planned")}<div class="body"><h2>Planned next</h2><ul class="checks">'
             + "".join(f'<li><span class="box" aria-hidden="true">[ ]</span><span>{esc(c)}</span></li>' for c in p["certs"]["planned"])
             + "</ul></div></div></section>")

    # ---- about
    sk = p["skills"]
    h.append('<section class="bento three" id="about" aria-label="About">')
    h.append(f'<div class="term">{tb("~/about.txt")}<div class="body"><h2>About me</h2>'
             f'<img class="portrait" src="assets/photos/portrait.webp" width="405" height="523" loading="lazy" alt="Portrait of Balamurugan Devadarshan">'
             f'<p><strong>Balamurugan {esc(p["goes_by"])}</strong>, {esc(p["role"])}, {esc(p["based_in"])}.</p>'
             f'<p>{esc(p["goal"])}</p></div></div>')
    h.append(f'<div class="term">{tb("~/skills")}<div class="body"><h2>Skills</h2>'
             + "".join(f'<h3>{esc(k[0].upper() + k[1:])}</h3>{chips(v, k)}' for k, v in sk.items()) + "</div></div>")
    h.append(f'<div class="term">{tb("~/contact")}<div class="body"><h2>Contact</h2><ul class="log">'
             + "".join(contact_item(l) for l in p["links"])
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
        "incidents": json.loads((ROOT / "content/incidents.json").read_text(encoding="utf-8")),
    }
    named = {t[0] for tac in site["attack"]["tactics"] for t in tac["techniques"]}
    missing = {t for x in site["projects"] for t in x.get("attack", [])} - named
    if missing:
        sys.exit(f"content/attack.json has no name for: {', '.join(sorted(missing))}")
    site["profile"]["achievements"].sort(key=lambda a: a["date"], reverse=True)

    slim = {k: v for k, v in site.items() if k != "incidents"}
    slim["causes"] = json.loads((ROOT / "content/causes.json").read_text(encoding="utf-8"))
    seen = ROOT / "content/reported.json"
    times = json.loads(seen.read_text(encoding="utf-8")) if seen.exists() else {}
    slim["cases"] = [{"t": times.get(f'{x["org"]}|{x["date"]}'), "d": x["date"], "o": x["org"], "k": x["kind"], "s": x["severity"], "st": x["status"], "w": x["what"], "u": x["source"]}
                     for x in site["incidents"]]
    data = json.dumps(slim, ensure_ascii=False, indent=1).replace("</", "<\\/")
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
