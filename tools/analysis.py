"""The charts under the incident table. Every number is counted from content/incidents.json."""
import math
import re
from collections import Counter
from html import escape as esc

KINDS = ["Ransomware", "Supplier or vendor", "Web or software flaw", "Human error or insider", "Other known causes", "Method not public"]
KIND_COLOUR = dict(zip(KINDS, ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#56678f"]))
SEVERITY = {"Critical": "#ffd0c8", "High": "#ff8f7d", "Medium": "#d65a49", "Low": "#8a4446"}
SECTORS = [("Retail and e-commerce", r"retail|e-commerce"), ("Finance", r"financ|fintech|account|moneylend"),
           ("Food and drink", r"f&b|food|agri"), ("Education", r"educat"), ("Healthcare", r"health"),
           ("Telecoms", r"telecom"), ("Tech and software", r"software|technology|^it$|semiconductor|electronics|media"),
           ("Industry and engineering", r"manufact|engineer|construct|shipbuild|recycl|logistic|automotive|design and build")]
DATA_TYPES = [("Names or contact details", r"name|contact|email|phone|mobile|address"),
              ("NRIC, passport or other ID", r"nric|passport|\bfin\b|ic numbers|id numbers|identity|id documents"),
              ("Bank, card, pay or loan details", r"bank|card (digit|number)|cards|financ|salary|payroll|income|loan|transaction|credit"),
              ("Date of birth", r"birth"), ("Passwords or credentials", r"password|credential")]
PERSON = ('<svg width="0" height="0" aria-hidden="true" style="position:absolute"><symbol id="person" viewBox="0 0 24 18">'
          '<path fill-rule="evenodd" d="M3 2a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v11H3zM5.5 2.500v8h13v-8zM0 14.500h24v1a2.500 2.500 0 0 1-2.500 2.500h-19A2.500 2.500 0 0 1 0 15.500z"/></symbol></svg>')


def pct(a: int, b: int) -> int:
    return round(100 * a / b)


def grouped_kind(x: dict) -> str:
    return x["kind"] if x["kind"] in KINDS else "Other known causes"


def sector(x: dict) -> str:
    return next((name for name, pat in SECTORS if re.search(pat, x["sector"].lower())), "Government, services and other")


def card(title: str, body: str, note: str = "", wide: bool = False) -> str:
    return (f'<figure class="an-card{" wide" if wide else ""}"><h3>{esc(title)}</h3>{body}'
            + (f"<figcaption>{esc(note)}</figcaption>" if note else "") + "</figure>")


def legend(items: list, total: int) -> str:
    return '<ul class="an-key">' + "".join(
        f'<li><i style="background:{c}"></i><span>{esc(k)}</span><b>{v}</b><em>{pct(v, total)}%</em></li>' for k, v, c in items) + "</ul>"


def donut(items: list, centre: str, sub: str) -> str:
    total = sum(v for _, v, _ in items)
    r, at, arcs = 40, -math.pi / 2, ""
    for k, v, c in items:
        end = at + 2 * math.pi * v / total
        x1, y1, x2, y2 = (50 + r * math.cos(at), 50 + r * math.sin(at), 50 + r * math.cos(end), 50 + r * math.sin(end))
        arcs += (f'<path d="M{x1:.2f} {y1:.2f}A{r} {r} 0 {int(v * 2 > total)} 1 {x2:.2f} {y2:.2f}" stroke="{c}">'
                 f"<title>{esc(k)}: {v} of {total}</title></path>")
        at = end
    return (f'<div class="an-donut"><svg viewBox="0 0 100 100" role="img" aria-label="{esc(sub)}">{arcs}'
            f'<text x="50" y="50">{esc(centre)}</text><text class="s" x="50" y="63">{esc(sub)}</text></svg>{legend(items, total)}</div>')


def hbars(items: list, total: int = 0, pick: bool = False, colour: str = "var(--coral)") -> str:
    """items: (label, value, shown text). With pick, a bar filters the table above."""
    top = max(v for _, v, _ in items)
    out = ""
    for k, v, shown in items:
        tag = f'button type="button" data-kind="{esc(k)}" aria-pressed="false"' if pick else "div"
        out += (f'<{tag} class="an-bar"><span>{esc(k)}</span><b>{esc(shown)}</b>'
                f'<i style="width:{max(1.5, 100 * v / top) if v else 0:.1f}%;background:{colour}"></i></{tag.split()[0]}>')
    return f'<div class="an-bars">{out}</div>'


def people(groups: list, label: str) -> str:
    """One figure per unit, coloured by group."""
    figs = "".join(f'<svg viewBox="0 0 12 20" style="fill:{colour}"><title>{esc(title)}</title><use href="#person"/></svg>'
                   for colour, title in groups)
    return f'<div class="an-people" role="img" aria-label="{esc(label)}">{figs}</div>'


def in_ten(a: int, b: int, text: str) -> str:
    k = round(10 * a / b)
    figs = people([("var(--coral)" if i < k else "#2b3a63", "") for i in range(10)], f"{k} in 10 {text}")
    return f'<div class="an-ten">{figs}<p><b>{k} in 10</b> {esc(text)}</p><small>{a} of {b}, or {pct(a, b)}%</small></div>'


def columns(inc: list) -> str:
    years = sorted({x["date"][:4] for x in inc})
    top = max(Counter(x["date"][:4] for x in inc).values())
    cols = ""
    for y in years:
        c = Counter(x["severity"] for x in inc if x["date"][:4] == y)
        stack = "".join(f'<i style="height:{100 * c[s] / top:.2f}%;background:{col}"><title></title></i>'.replace("<title></title>", "")
                        for s, col in SEVERITY.items() if c[s])
        tip = ", ".join(f"{c[s]} {s.lower()}" for s in SEVERITY if c[s])
        cols += f'<div title="{y}: {tip}"><b>{sum(c.values())}</b><span class="stack">{stack}</span><small>{y}</small></div>'
    key = "".join(f'<li><i style="background:{col}"></i><span>{s}</span></li>' for s, col in SEVERITY.items())
    return f'<div class="an-cols">{cols}</div><ul class="an-key row">{key}</ul>'


def heat(inc: list) -> str:
    cols = ["Ransomware", "Supplier or vendor", "Web or software flaw", "Other known causes", "Method not public"]
    cell = Counter((sector(x), grouped_kind(x) if grouped_kind(x) in cols else "Other known causes") for x in inc)
    rows = Counter(sector(x) for x in inc).most_common()
    rows.sort(key=lambda r: r[0].startswith("Government"))
    top = max(cell.values())
    head = "".join(f"<th>{esc(c)}</th>" for c in cols)
    body = "".join(
        f'<tr><th scope="row">{esc(s)}</th>' + "".join(
            f'<td style="background:rgba(255,122,102,{0.12 + 0.78 * cell[s, c] / top if cell[s, c] else 0:.2f})">{cell[s, c] or "·"}</td>'
            for c in cols) + f"<td class=t>{n}</td></tr>"
        for s, n in rows)
    return f'<div class="an-scroll"><table class="an-heat"><thead><tr><th>Sector</th>{head}<th>All</th></tr></thead><tbody>{body}</tbody></table></div>'


def counted(inc: list) -> list:
    """Reported head or record counts that can be compared. Claims and figures given only in words are left out."""
    out = []
    for x in inc:
        if x["status"] == "Claimed" or x["figq"] not in ("Exact figure as reported", "Approximate or bound"):
            continue
        m = re.search(r"([\d][\d,]*(?:\.\d+)?)(\s*million)?", x["people"])
        if m and "%" not in x["people"]:
            out.append((float(m[1].replace(",", "")) * (1_000_000 if m[2] else 1), x))
    return sorted(out, key=lambda t: -t[0])


def sizes(inc: list) -> list:
    n = [v for v, _ in counted(inc)]
    bands = [("Under 1,000", 0, 1_000), ("1,000 to 9,999", 1_000, 10_000), ("10,000 to 99,999", 10_000, 100_000), ("100,000 or more", 100_000, float("inf"))]
    return [(label, sum(lo <= v < hi for v in n)) for label, lo, hi in bands] + [("No usable figure", len(inc) - len(n))]


def fines(inc: list) -> list:
    out, seen = [], {}
    for x in inc:
        m = re.search(r"(?:[Ff]ined|fine of) S\$([\d,]+)|S\$([\d,]+) fine", x["outcome"])
        if not m:
            continue
        amount = int((m[1] or m[2]).replace(",", ""))
        shared = x["outcome"].startswith("Part of")  # one fine covering two rows is counted once
        if shared and x["outcome"] in seen:
            continue
        seen[x["outcome"]] = True
        name = re.sub(r" \(.*\)", "", x["org"])
        out.append((("Ascentis" if x["outcome"].startswith("Ascentis") else name) + (" (two cases)" if shared else ""), amount))
    return sorted(out, key=lambda t: -t[1])


def outcome(x: dict) -> str:
    o = x["outcome"].lower()
    if re.search(r"\bfine", o) and "s$" in o:
        return "Fine"
    if "undertaking" in o:
        return "Undertaking to the privacy regulator"
    if o == "not stated" or o.startswith("not stated"):
        return "Nothing public yet"
    return "Other action or investigation"


ABOUT = {"Overview": "Every incident as a system", "Causes": "How attackers got in, by year", "Sectors": "Who gets hit, and how badly",
         "Data and penalties": "What leaked and what it cost", "How far to trust it": "Sources, figures and limits"}


def analysis_html(inc: list) -> str:
    n = len(inc)
    kinds = Counter(x["kind"] for x in inc)
    known = n - kinds["Method not public"]
    sev = Counter(x["severity"] for x in inc)
    grave = sev["Critical"] + sev["High"]
    ransom = [x for x in inc if x["kind"] == "Ransomware"]
    money = fines(inc)
    total = sum(v for _, v in money)
    typed = [x for x in inc if any(re.search(p, x["data"].lower()) for _, p in DATA_TYPES)]
    types = [(k, sum(bool(re.search(p, x["data"].lower())) for x in typed)) for k, p in DATA_TYPES]
    ident = types[1][1]
    official = sum(x["srcclass"] == "A" for x in inc)
    late = sum(x["date"] >= "2026-11" for x in inc)

    tiles = [(n, "incidents listed, 2022 to 2026"), (f"{pct(kinds['Ransomware'], known)}%", "of known causes are ransomware"),
             (f"{pct(grave, n)}%", "scored High or Critical"), (f"S${total / 1e6:.2f}m", f"in {len(money)} fines recorded")]
    tiles_html = '<ul class="an-tiles">' + "".join(f"<li><b>{a}</b><span>{b}</span></li>" for a, b in tiles) + "</ul>"

    order = [k for k in KINDS]
    g = Counter(grouped_kind(x) for x in inc)
    everyone = sorted(inc, key=lambda x: order.index(grouped_kind(x)))
    overview = (
        card("Every laptop is one incident, coloured by cause",
             people([(KIND_COLOUR[grouped_kind(x)], f"{x['org']}: {x['kind']}") for x in everyone], f"{n} incidents by cause")
             + legend([(k, g[k], KIND_COLOUR[k]) for k in KINDS], n), wide=True)
        + card("In every ten", in_ten(kinds["Method not public"], n, "never said how it happened")
               + in_ten(ident, len(typed), "that named the data exposed included ID numbers")
               + in_ten(grave, n, "scored High or Critical on my scale"), wide=True))

    causes = (
        card("Share of causes", donut([(k, g[k], KIND_COLOUR[k]) for k in KINDS], str(n), "incidents"))
        + card("How serious", donut([(s, sev[s], c) for s, c in SEVERITY.items()], f"{pct(grave, n)}%", "High or above"),
               "Severity is my own score: people affected, data sensitivity and disruption.")
        + card("Every cause (tap one to filter the table)",
               hbars([(k, v, str(v)) for k, v in kinds.most_common()], pick=True), wide=True)
        + card("By year and severity", columns(inc),
               f"Recent years were collected more fully: {late} of the {n} are from November and December 2026. This is not proof that attacks rose.", True))

    top_sector, top_n = Counter(s for s in map(sector, inc) if not s.startswith("Government")).most_common(1)[0]
    grave_by = [(s, sum(x["severity"] in ("Critical", "High") for x in inc if sector(x) == s), c)
                for s, c in Counter(sector(x) for x in inc).most_common() if c >= 5]
    grave_by.sort(key=lambda t: -t[1] / t[2])
    sectors = (
        card("Sector against cause", heat(inc),
             f"Among named sectors, {top_sector.lower()} appears most, with {top_n} incidents. I merged similar sector labels; small groups can swing on one case.", True)
        + card("Share of each sector's incidents scored High or Critical",
               hbars([(s, h / c, f"{pct(h, c)}%  ({h} of {c})") for s, h, c in grave_by]), "Sectors with five or more incidents.", True))

    out = Counter(outcome(x) for x in inc)
    impact = (
        card("What was exposed", hbars([(k, v, f"{pct(v, len(typed))}%  ({v})") for k, v in sorted(types, key=lambda t: -t[1])]),
             f"Out of the {len(typed)} incidents that named a kind of data. One incident can expose several.")
        + card("What happened afterwards", donut([(k, out[k], c) for k, c in zip(
               ["Fine", "Undertaking to the privacy regulator", "Other action or investigation", "Nothing public yet"],
               ["#e76624", "#338ced", "#00a888", "#56678f"])], str(out["Fine"]), "rows with a fine"),
               "A recent case with nothing public may still be under investigation.")
        + '<div class="an-col">'
        + card("Largest reported counts", hbars([(re.sub(r" \(.*\)", "", x["org"]) + f", {x['date'][:4]}", v,
               f"{'about ' if x['figq'].startswith('Approx') else ''}{v:,.0f}") for v, x in counted(inc)[:10]], colour="#338ced"),
               "People or records, as reported. Claims and figures given only in words are left out.")
        + card("How big each incident was", hbars([(label, c, f"{c}") for label, c in sizes(inc)], colour="#00a888"),
               "People or records per incident. The last bar is claims and incidents with no comparable figure.")
        + '</div>'
        + card("Fines recorded", hbars([(k, v, f"S${v:,}") for k, v in money], colour="#e76624"),
               f"S${total:,} in total. Fines are often decided years after the incident."))

    src = Counter(x["srcclass"] for x in inc)
    figq = Counter(x["figq"] for x in inc)
    status = Counter(x["status"] for x in inc)
    trust = (
        card("Where the links go", donut([("Government or regulator", src["A"], "#338ced"), ("News report", src["B"], "#00a888"),
                                          ("Tracker, vendor or other page", src["C"], "#e76624")], str(official), "official"),
             f"{src['A']} of {n} links are official sources and {src['B']} are news reports. A link shows where to check, not that every figure was checked.")
        + card("How firm the counts are", donut([("Exact figure as reported", figq["Exact figure as reported"], "#338ced"),
               ("Approximate or bound", figq["Approximate or bound"], "#00a888"),
               ("Described in words or mixed", figq["Described in words or mixed"], "#d28e05"),
               ("Not stated", figq["Not stated"], "#56678f")], str(figq["Not stated"]), "no figure"))
        + card("Status", donut([("Confirmed", status["Confirmed"], "#338ced"), ("Reported", status["Reported"], "#d28e05"),
                                ("Claimed", status["Claimed"], "#e24d8b")], f"{pct(status['Confirmed'], n)}%", "confirmed"))
        + card("What the list cannot tell you",
               "<ul class=an-limits><li>It is not every incident in Singapore.</li>"
               "<li>A date may be when it happened or when it became public.</li>"
               "<li>Unknown causes may hide more ransomware or phishing.</li>"
               f"<li>Ransomware: {len(ransom)} rows here, but victims who stayed quiet are missing.</li></ul>"))

    views = [("Overview", overview), ("Causes", causes), ("Sectors", sectors), ("Data and penalties", impact), ("How far to trust it", trust)]
    return (PERSON + '<h2 class="give">What the list shows</h2>' + tiles_html
            + '<h3 class="an-pick">Explore the data: five views, tap each one</h3><div class="an-tabs" role="group" aria-label="Choose an analysis"></div>'
            + "".join(f'<div class="an-view" data-name="{esc(k)}" data-about="{ABOUT[k]}"><div class="an-grid">{v}</div></div>' for k, v in views))
