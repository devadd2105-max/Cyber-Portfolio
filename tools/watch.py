#!/usr/bin/env python3
"""Look for new Singapore cyber incidents, score them with the spreadsheet's own rules, and add them.

Sources: ransomware.live (leak-site claims, marked Claimed), the news outlets' own feeds and Google News (marked Reported).
The GitHub workflow publishes what this adds straight to the site, with no review step.
    python3 tools/watch.py            # fetch, add rows, rebuild the site
    python3 tools/watch.py --dry-run  # only show what it would add
Names in content/watch-ignore.txt (one per line) are never added."""
import argparse, copy, datetime, html, json, re, subprocess, sys, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHEET = ROOT / "reports/singapore-cyber-incidents.xlsx"
IGNORE = ROOT / "content/watch-ignore.txt"
NOTES = ROOT / "watch-report.md"
TIMES = ROOT / "content/reported.json"  # when each recent incident was first in the news
RANSOM = "https://api.ransomware.live/v2/countryvictims/SG"
NEWS = "https://news.google.com/rss/search?" + urllib.parse.urlencode(
    {"q": 'Singapore ("data breach" OR ransomware OR cyberattack OR "data leak" OR "IT security incident" OR "cybersecurity incident") when:14d', "hl": "en-SG", "gl": "SG", "ceid": "SG:en"})
FEEDS = (  # name, feed, True when the feed only carries Singapore stories
    ("CNA Singapore", "https://www.channelnewsasia.com/api/v1/rss-outbound-feed?_format=xml&category=10416", True),
    ("CNA latest", "https://www.channelnewsasia.com/api/v1/rss-outbound-feed?_format=xml", False),
    ("Straits Times Singapore", "https://www.straitstimes.com/news/singapore/rss.xml", True),
    ("Business Times", "https://www.businesstimes.com.sg/rss/singapore", True),
    ("Mothership", "https://mothership.sg/feed/", False),
    ("Yahoo Singapore", "https://sg.news.yahoo.com/rss/", False),
)
DAYS = 30  # how far back a run looks
# rows go live unread, so anything foreign, denied or speculative is left out
SKIP = re.compile(r"\b(?:australia\w*|malaysia\w*|indonesia\w*|india\w*|china|chinese firm|japan\w*|korea\w*|hong kong|taiwan\w*|thai\w*|vietnam\w*|philippine\w*|"
                  r"u\.?s\.?|uk|britain|british|europe\w*|russia\w*|canad\w*|denies|denied|no evidence|not affected|unaffected|hoax|fake|warns?|could|might|simulat\w+|exercise)(?!\w)", re.I)
NOT_ORGS = {"agency", "police", "minister", "ministers", "experts", "government", "firms", "companies", "businesses", "csa", "mas", "imda", "pdpc", "spf", "mha", "mps", "hacker", "scammers", "victims", "court", "man", "woman"}
EVENT = r"(?:data breach|data leak|ransomware|cyber[- ]?attack|cyber(?:security)? incident|(?:IT |data )?security incident)"
LOCAL = re.compile(r"^(?:the )?(?:straits times|cna|channel ?news ?asia|mothership(?:\.sg)?|business times|today(?: online)?|asiaone|ms news|mustsharenews|yahoo news singapore)$", re.I)
GENERIC = {"health", "healthcare", "group", "tech", "technology", "firm", "bank", "retailer", "school", "hospital", "clinic", "company"}  # not a name on their own
NOT_WORDS = {"becomes", "retailer", "local", "third", "second", "another", "latest", "after", "says", "customers", "data", "over"}
# companies where "Singapore" is part of the name, so it is not trimmed off
SINGAPORE_NAMES = ("Singapore Pools", "Singapore Airlines", "Singapore Post", "Singapore Exchange", "Singapore Turf Club")
NOT_NAMES = {"singapore", "hackers", "company", "firm", "police", "report", "new", "the", "a", "an", "global", "asia", "it", "more"}


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "incident-watch (personal research project)"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read(5_000_000)


def clean(text, limit=120) -> str:
    """Outside text becomes plain, short, and can never be read as a spreadsheet formula or a mention."""
    t = re.sub(r"[\x00-\x1f<>\[\]`|@]+", " ", html.unescape(str(text or "")).replace("\u2019", "'"))
    return re.sub(r"\s+", " ", t).strip().lstrip("=+-").strip()[:limit]


def key(name: str) -> str:
    n = re.sub(r"\(.*?\)", " ", name.lower())
    n = re.sub(r"\.(com|net|org|sg)\b|\b(pte|ltd|limited|llp|inc|group|holdings|singapore|sg)\b", " ", n)
    return re.sub(r"[^a-z0-9]", "", n)


# ---------------------------------------------------------------- my analysis, as rules
def people_count(text: str):
    m = re.search(r"([\d][\d,.]*)\s*(million|m\b|k\b)?\s*(?:\w+\s){0,2}?(?:people|customers|users|records|accounts|individuals|members|patients|employees)", text, re.I)
    if not m:
        return None
    try:
        n = float(m[1].replace(",", ""))
    except ValueError:
        return None
    return int(n * {"million": 1e6, "m": 1e6, "k": 1e3}.get((m[2] or "").lower(), 1))


def score(text: str, ransomware: bool):
    """Scale 0-4, data sensitivity 0-3, disruption 0-3: the thresholds on the 'Scoring and notes' sheet."""
    t, n = text.lower(), people_count(text)
    scale = 1 if n is None else 4 if n >= 500_000 else 3 if n >= 100_000 else 2 if n >= 10_000 else 1
    if re.search(r"\b(nric|passport|health|medical|patient|bank|credit card|financial)", t): sens, data = 3, "ID, health or financial details"
    elif re.search(r"\b(birth|address|employee|salary|payroll)", t): sens, data = 2, "Birth date, address or staff data"
    elif re.search(r"\b(email|phone|contact|names?)\b", t): sens, data = 1, "Names or contact details"
    else: sens, data = 1, "Not stated"
    if re.search(r"nationwide|critical infrastructure|mass outage|power grid|national", t): disruption = 3
    elif ransomware or re.search(r"disrupt|outage|shut ?down|halted", t): disruption = 2
    else: disruption = 1
    return scale, sens, disruption, n, data


def attack_type(text: str) -> str:
    t = text.lower()
    for pattern, label in ((r"ransom", "Ransomware"), (r"phishing|email compromise", "Phishing"), (r"ddos|denial of service", "DDoS"),
                           (r"password|credential", "Stolen credentials"), (r"vendor|third[- ]party|supplier", "Vendor breach"),
                           (r"cloud|bucket|s3\b", "Cloud breach"), (r"state[- ]backed|\bapt\b|unc\d+", "State-linked APT"),
                           (r"unpatched|vulnerabilit|flaw", "Software flaw")):
        if re.search(pattern, t):
            return label
    return "Data breach"


def sector(text: str) -> str:
    t = text.lower()
    for pattern, label in ((r"bank|insur|financ|capital|invest|lending|credit", "Finance"), (r"health|clinic|medic|hospital|dental|pharma", "Healthcare"),
                           (r"school|educat|universit|college|tuition", "Education"), (r"telco|telecom|broadband", "Telecoms"),
                           (r"retail|shop|store|commerce|fashion|jewel", "Retail"), (r"food|restaurant|beverage|cafe", "Food and beverage"),
                           (r"software|technology|\btech\b|\bit\b|digital|data cent", "Technology"),
                           (r"engineer|manufactur|construct|marine|industr", "Industrial"), (r"government|ministry|statutory", "Government")):
        if re.search(pattern, t):
            return label
    return "Other"


def candidate(org, when, text, source, status, ransomware, sector_hint=""):
    scale, sens, disruption, n, data = score(text, ransomware)
    kind = "Ransomware" if ransomware else attack_type(text)
    what = "Ransomware group claim, not verified" if status == "Claimed" else clean(text)
    return {"date": when, "org": org, "type": kind, "what": what, "people": n if n is not None else "Not stated", "data": data,
            "outcome": "Added automatically, not checked", "sector": sector(sector_hint + " " + org + " " + text), "status": status,
            "scale": scale, "sens": sens, "disruption": disruption, "source": source}


# ---------------------------------------------------------------- sources
def day(value: str):
    try:
        return datetime.date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def from_ransomware(raw: bytes):
    out = []
    for v in json.loads(raw):
        org = clean(v.get("victim") or v.get("post_title"), 80)
        when = day(v.get("attackdate") or v.get("discovered") or v.get("published") or "")
        link = next((u for u in (v.get("url"), v.get("permalink"))
                     if str(u).startswith(("https://www.ransomware.live/", "https://ransomware.live/"))), None)  # never a leak site
        if org and when and link:
            out.append(candidate(org, when, f"ransomware claim against {org}", link, "Claimed", True, clean(v.get("activity"))))
    return out


def org_from_headline(title: str):
    title = re.sub(r"^(?:music retailer|pawnbroker|retailer) (?=[A-Z])", "", title, flags=re.I)  # "Music retailer Swee Lee ..."
    for full in SINGAPORE_NAMES:
        if re.match(rf"{full}\b.*{EVENT}", title, re.I):
            return full
    for pattern in (rf"^(?:Singapore(?:'s|-based)? )?(.{{2,50}}?) (?:hit by|suffers|reports|confirms|discloses|probing|investigating|investigates|reveals|says it was hit by|becomes (?:the )?latest victim of|receives (?:a )?ransom (?:demand|note) (?:over|after)|falls victim to|suffered|notifies customers of|experiencing|managing|dealing with) [^:]*{EVENT}",
                    rf"^(.{{2,40}}?) (?:rewards |loyalty )?(?:app|website|platform) (?:is )?(?:back up|taken offline|down) after (?:a )?{EVENT}",
                    rf"{EVENT} (?:at|on|hits) (?:Singapore(?:'s)? )?([A-Z][\w&'. -]{{2,40}}?)(?= exposes| affects| leaks|[,:;]|$)"):
        m = re.search(pattern, title, re.I)
        if m:
            name = re.sub(r"^Singapore(?:'s|-based)?\s+", "", m[1].strip(" .,'-"))
            if name and name[0].isupper() and len(name.split()) <= 6 and name.split()[0].lower() not in NOT_NAMES and not (NOT_WORDS | NOT_ORGS) & set(name.lower().split()) and not set(name.lower().split()) <= GENERIC:
                return name
    return None


def from_news(raw: bytes, local_feed: bool = False):
    """Returns (rows it is fairly sure of, headlines a person should read)."""
    rows, unsure = [], []
    for item in ET.fromstring(raw).iter("item"):
        title = clean(item.findtext("title"), 200)
        publisher = item.findtext("source") or ""
        summary = clean(item.findtext("description"), 600)
        if publisher:
            title = re.sub(r"\s[-–]\s[^-–]{2,40}$", "", title)  # drop the publisher's name
        link = item.findtext("link") or ""
        try:
            when = parsedate_to_datetime(item.findtext("pubDate")).date()
        except (TypeError, ValueError):
            continue
        if not link.startswith("https://") or not re.search(EVENT, title, re.I) or SKIP.search(title):
            continue
        if not (local_feed or LOCAL.search(publisher.strip()) or re.search(r"singapore|s'pore", title + " " + summary, re.I)):
            continue
        org = org_from_headline(title)
        if org:
            rows.append(candidate(org, when, title, link, "Reported", bool(re.search("ransom", title, re.I))))
        else:
            unsure.append((when, title, link))
    return rows, unsure


def same(a: str, b: str) -> bool:
    """One name, or one containing the other (NHG and NHG Health)."""
    return a == b or (min(len(a), len(b)) >= 4 and (a.startswith(b) or b.startswith(a)))


def fresh(found, known, ignored, today):
    """Recent, not already listed, not ignored, one row per organisation."""
    out, seen = [], set(ignored)
    for c in sorted(found, key=lambda c: (c["status"] == "Claimed", c["date"])):
        k = key(c["org"])
        old = any(same(k, other) and abs((c["date"] - d).days) < 120 for other, d in known)
        if k and not any(same(k, s) for s in seen) and not old and 0 <= (today - c["date"]).days <= DAYS:
            out.append(c)
            seen.add(k)
    return out


def append(ws, rows):
    for c in rows:
        r = ws.max_row + 1
        values = [datetime.datetime.combine(c["date"], datetime.time()), c["org"],
                  f'=IF(O{r}<>"",O{r},IF(D{r}>=8,"Critical",IF(D{r}>=6,"High",IF(D{r}>=4,"Medium","Low"))))', f"=L{r}+M{r}+N{r}",
                  c["type"], c["what"], c["people"], c["data"], c["outcome"], c["sector"], c["status"],
                  c["scale"], c["sens"], c["disruption"], None, c["source"]]
        for col, value in enumerate(values, 1):
            cell = ws.cell(r, col, value)
            cell._style = copy.copy(ws.cell(2, col)._style)
    if ws.auto_filter.ref:
        ws.auto_filter.ref = f"A1:T{ws.max_row}"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    import openpyxl
    today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).date()
    found, unsure, failed, feeds = [], [], [], []
    sources = [(name, url, lambda raw, local=local: from_news(raw, local)) for name, url, local in FEEDS]  # direct links first
    sources += [("Google News", NEWS, from_news), ("ransomware.live", RANSOM, lambda raw: (from_ransomware(raw), []))]
    for name, url, parse in sources:
        try:
            raw = fetch(url)
            rows, maybe = parse(raw)
            if raw.lstrip().startswith(b"<"):
                feeds.append(raw)
            found += rows
            unsure += maybe
            print(f"{name}: ok, {len(rows)} incident headline(s)")
        except Exception as e:  # one source being down must not stop the others
            failed.append(f"{name}: {type(e).__name__}: {e}")
    if len(failed) == len(sources):
        sys.exit("Every source failed:\n" + "\n".join(failed))

    wb = openpyxl.load_workbook(SHEET)
    ws = wb["Incidents"]
    known, links = [], set()
    for r in ws.iter_rows(min_row=2, values_only=True):
        if r[0] and r[1]:
            d = r[0].date() if isinstance(r[0], datetime.datetime) else day(str(r[0])) or day(str(r[0]) + "-01")
            known.append((key(str(r[1])), d or datetime.date(2000, 1, 1)))
            links.add(r[15])
    ignored = {key(l) for l in IGNORE.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")} if IGNORE.exists() else set()
    new = fresh([c for c in found if c["source"] not in links], known, ignored, today)
    for c in new:
        print(f'{c["date"]}  {c["status"]:8}  {c["org"]}  ({c["type"]}, score {c["scale"] + c["sens"] + c["disruption"]})')
    print(f"{len(new)} new, {len(unsure)} headlines to read by hand", *failed, sep="\n")
    for when, title, link in sorted(set(unsure), reverse=True):  # in the run log, so misses can be spotted
        print(f"  skipped {when}: {title}")
    if args.dry_run:
        return
    if new:
        append(ws, new)
        wb.save(SHEET)
        for script in ("credibility.py", "incidents.py"):
            subprocess.run([sys.executable, str(ROOT / "tools" / script)], check=True)
    old_times = json.loads(TIMES.read_text(encoding="utf-8")) if TIMES.exists() else {}
    times = report_times(feeds, json.loads((ROOT / "content/incidents.json").read_text(encoding="utf-8")), old_times)
    if not new and times == old_times:
        return
    TIMES.write_text(json.dumps(times, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    subprocess.run([sys.executable, str(ROOT / "tools/build.py")], check=True)
    bump(ROOT / "index.html")
    NOTES.write_text(f"{len(new)} row(s) added\n\n" + "".join(f'- {c["date"]} [{c["org"]}]({c["source"]}): {c["status"]}, {c["type"]}\n' for c in new), encoding="utf-8")


def names(org: str):
    """What a headline might call an organisation: "IKEA Singapore (via Yotpo)" is "IKEA"."""
    out = re.split(r"\s*/\s*", re.sub(r"\s*\(.*?\)", "", org))
    out += [a for a in re.findall(r"\((.*?)\)", org) if not a.lower().startswith(("via ", "unconfirmed", "online", "student", "overseas"))]
    return [n for n in (re.sub(r"\s+Singapore$", "", n).strip() for n in out) if len(n) > 1]


def report_times(feeds, incidents, times):
    """When each recent incident was first in the news: the earliest feed item naming it, in Singapore time."""
    sgt = datetime.timezone(datetime.timedelta(hours=8))
    items = []
    for raw in feeds:
        for item in ET.fromstring(raw).iter("item"):
            try:
                at = parsedate_to_datetime(item.findtext("pubDate")).astimezone(sgt)
            except (TypeError, ValueError):
                continue
            utc = at.astimezone(datetime.timezone.utc)
            if utc.hour in (7, 8) and not utc.minute and not utc.second:  # Google News's stand-in when it knows only the date
                continue
            title = clean(item.findtext("title"), 200)
            if re.search(EVENT + r"|breach|hack|cyber", title, re.I):
                items.append((at, title))
    out = dict(times)
    for x in sorted(incidents, key=lambda x: x["date"], reverse=True)[:25]:
        when, k = day(x["date"]), f'{x["org"]}|{x["date"]}'
        if not when:
            continue
        for at, title in items:
            near = -1 <= (at.date() - when).days <= 7
            if near and any(re.search(rf"(?<!\w){re.escape(n)}(?!\w)", title, re.I) for n in names(x["org"])):
                out[k] = min(out.get(k, "9"), at.isoformat(timespec="seconds"))
    return out


def bump(page: Path):
    """New ?v= number, so browsers fetch the new data instead of the cached copy."""
    text = page.read_text(encoding="utf-8")
    page.write_text(re.sub(r"\?v=(\d+)", lambda m: f"?v={int(m[1]) + 1}", text), encoding="utf-8")


if __name__ == "__main__":
    main()
