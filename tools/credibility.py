#!/usr/bin/env python3
"""Add source and data-quality columns to the incident spreadsheet, worked out by fixed rules so anyone can repeat them.
It grades where each row's link points, not whether the row is true. Run again after editing the sheet."""
import collections, copy, datetime, re
from pathlib import Path
from urllib.parse import urlsplit
import openpyxl

PATH = Path(__file__).resolve().parent.parent / "reports/singapore-cyber-incidents.xlsx"
GOVERNMENT = ("gov.sg",)
NEWS = ("malaymail.com", "theonlinecitizen.com", "yahoo.com", "asiaone.com", "mothership.sg", "theindependent.sg",
        "therecord.media", "govinfosecurity.com", "marketing-interactive.com", "reinasia.com", "itiger.com",
        "thetechoutlook.com", "cybersecasia.net",
        "asianews.network", "bleepingcomputer.com", "businesstoday.com.my", "channelnewsasia.com", "cna.asia", "goodyfeed.com", "longbridge.com",
        "mustsharenews.com", "scan.netsecurity.ne.jp", "securityweek.com", "technode.global", "theedgemalaysia.com", "thestar.com.my")
HEADS = ["Source class", "Date precision", "Figure quality", "Same organisation again"]


def source_class(url):
    host = urlsplit(url).netloc.lower().removeprefix("www.")
    if any(host == d or host.endswith("." + d) for d in GOVERNMENT): return "A: government or regulator"
    if any(host == d or host.endswith("." + d) for d in NEWS): return "B: news report"
    return "C: tracker, vendor or other page"


def figure(text):
    t = str(text).strip().lower()
    if t == "not stated": return "Not stated"
    if t.startswith(("about", "around", "more than", "over", "nearly", "up to")) or "potential" in t: return "Approximate or bound"
    if re.fullmatch(r"[\d,]+", t): return "Exact figure as reported"
    return "Described in words or mixed"


def day(value):
    if isinstance(value, datetime.datetime): return "Day given"
    return "Day given" if re.fullmatch(r"\d{4}-\d\d-\d\d.*", str(value)) else "Month or year only"


def main():
    wb = openpyxl.load_workbook(PATH)
    ws = wb["Incidents"]
    rows = [r for r in range(2, ws.max_row + 1) if ws.cell(r, 1).value]
    name = lambda r: re.sub(r"\s*\(.*", "", str(ws.cell(r, 2).value)).lower().strip()
    seen = collections.Counter(name(r) for r in rows)
    tally = collections.Counter()
    for col, head in enumerate(HEADS, 17):
        c = ws.cell(1, col, head); c._style = copy.copy(ws.cell(1, 16)._style)
        ws.column_dimensions[c.column_letter].width = 30
    for r in rows:
        values = [source_class(str(ws.cell(r, 16).value)), day(ws.cell(r, 1).value), figure(ws.cell(r, 7).value),
                  "Yes, check it is a separate event" if seen[name(r)] > 1 else "No"]
        for col, v in enumerate(values, 17):
            ws.cell(r, col, v)._style = copy.copy(ws.cell(r, 15)._style)
            tally[HEADS[col - 17], v] += 1
    if "Credibility" in wb.sheetnames: del wb["Credibility"]
    s = wb.create_sheet("Credibility")
    s.append(["Measure", "Value", "Rows"])
    for (h, v), n in sorted(tally.items()): s.append([h, v, n])
    for note in ("The class describes the page linked, not proof that the incident happened as written.",
                 "The date column does not separate when an attack happened from when it was made public.",
                 "Severity = Scale + Data sensitivity + Disruption (8+ Critical, 6+ High, 4+ Medium, else Low), unless overridden."):
        s.append(["Note", note])
    s.column_dimensions["A"].width, s.column_dimensions["B"].width = 26, 100
    wb.save(PATH)
    for k, v in sorted(tally.items()): print(k, v)


if __name__ == "__main__":
    main()
