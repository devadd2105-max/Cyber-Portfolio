#!/usr/bin/env python3
"""Turn reports/singapore-cyber-incidents.xlsx into content/incidents.json (needs openpyxl).
Run after editing the spreadsheet, then run tools/build.py."""
import datetime, json
from pathlib import Path
import openpyxl

ROOT = Path(__file__).resolve().parent.parent


def kind(t: str, w: str) -> str:
    t, w = t.lower(), w.lower()
    if "ransomware" in t: return "Ransomware"
    if "password" in t or "credential" in t or "password" in w: return "Stolen or weak password"
    if "ddos" in t: return "Request flood (DDoS)"
    if "phishing" in t or "email compromise" in t: return "Phishing and email fraud"
    if "apt" in t or "state" in t: return "State-linked intrusion"
    if "cloud" in t: return "Cloud or storage"
    if "vendor" in t or ("third party" in w and "unknown" not in w): return "Supplier or vendor"
    if "human" in t or "insider" in t or "exposure" in t: return "Human error or insider"
    if "flaw" in t or "unpatched" in t or any(x in w for x in ("flaw", "unpatched", "bug", "software migration")): return "Web or software flaw"
    return "Method not public"


def main():
    rows = []
    for r in openpyxl.load_workbook(ROOT / "reports/singapore-cyber-incidents.xlsx").worksheets[0].iter_rows(min_row=2, max_col=19, values_only=True):
        date, org, _, _, atype, what, people, data, outcome, sector, status, a, b, c, override, src, srcclass, dateq, figq = r
        score = a + b + c
        severity = override or ("Critical" if score >= 8 else "High" if score >= 6 else "Medium" if score >= 4 else "Low")
        date = date.strftime("%Y-%m-%d") if isinstance(date, datetime.datetime) else str(date)
        rows.append({"date": date, "org": org, "severity": severity, "kind": kind(atype, what), "type": atype, "what": what,
                     "people": str(people), "data": data, "outcome": outcome, "sector": sector, "status": status, "source": src,
                     "srcclass": srcclass[0], "dateq": dateq, "figq": figq})
    rows.sort(key=lambda x: x["date"], reverse=True)
    (ROOT / "content/incidents.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(len(rows), "incidents")


if __name__ == "__main__":
    main()
