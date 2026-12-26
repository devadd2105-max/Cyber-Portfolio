"""The three case studies. Test figures are copied from each repository's own reports and reruns (linked in the text);
incident figures are counted from content/incidents.json each time the site is built."""
import html
from collections import Counter

GH = "https://github.com/devadd2105-max/"


def a(url, text):
    return f'<a href="{url}" rel="noopener" target="_blank">{text}</a>'


def table(head, rows):
    def cell(v):
        mark = " class=cs-bad" if v.startswith(("500", "120", "Missed")) else " class=cs-ok" if v.startswith(("0", "Caught")) else ""
        return f"<td{mark}>{v}</td>"
    return ('<div class="cs-table"><table><thead><tr>' + "".join(f"<th>{h}</th>" for h in head) + "</tr></thead><tbody>"
            + "".join("<tr><td>" + r[0] + "</td>" + "".join(cell(v) for v in r[1:]) + "</tr>" for r in rows) + "</tbody></table></div>")


def code(text):
    return f'<pre class="cs-code"><code>{html.escape(text)}</code></pre>'


def part(title, body):
    return f'<div class="cs-part"><h4>{title}</h4>{body}</div>'


def case(n, key, kind, title, result, parts, opened=False):
    return (f'<details class="cs" id="case-{key}"{" open" if opened else ""}><summary><span class="n">Case {n} · {kind}</span>'
            f'<span class="t">{title}</span><span class="r">{result}</span><span class="o"></span></summary><div class="cs-body">'
            + "".join(part(*p) for p in parts) + "</div></details>")


def simulation():
    rows = [["Scan for hidden files", "0", "0", "0"], ["Download a forgotten backup", "500", "0", "0"],
            ["SQL injection", "500", "0", "0"], ["SQL injection, disguised", "500", "0", "0"],
            ["SQL injection inside the shop's own encoding", "500", "500", "0"],
            ["Walk through customer numbers, fast", "500", "120", "20"],
            ["Walk through them from 5 addresses", "500", "500", "100"],
            ["Guess the admin password fast", "500", "0", "0"], ["Guess it and stop early", "500", "500", "0"],
            ["Use a stolen admin password", "500", "500", "0"]]
    return case(1, "attack", "Attack and defence", "Ten attacks on a practice shop",
                "Records could be taken by 9 attacks with no defence, 5 with the first set, 2 after the fix", [
        ("Scope", "<p>A deliberately weak shop holding 500 invented customers, on one machine inside an isolated network namespace. "
                  "The shop, the attacks and the defences were all written for this test. No real system was touched.</p>"),
        ("Method", "<p>Each attack came from its own address, so every result can be traced to one attacker. The measure is simple: "
                   "how many customer records came back. The same script ran three times, with no protection, with "
                   f"{a(GH + 'Front-Gate', 'Front-Gate')} (web filter), {a(GH + 'Login-Shield', 'Login-Shield')} (sign-in guessing) and "
                   f"{a(GH + 'Reflex', 'Reflex')} (response), then with Data-Guard added. tcpdump captured the traffic.</p>"
                   + code("unshare -n sh lab.sh open         # no protection\nunshare -n sh lab.sh protected    # first set of defences\nunshare -n sh lab2.sh guarded     # plus Data-Guard")),
        ("Evidence: records taken", table(["Attack", "No defence", "First set", "With Data-Guard"], rows)
            + "<p>A real visitor could still search and sign in during all three runs. The firewall rule Login-Shield wrote during the fast guessing:</p>"
            + code("table inet loginshield {\n  set block4 {\n    type ipv4_addr\n    flags timeout\n    elements = { 11.1.8.1 timeout 10m }\n  }\n}")),
        ("Root cause", "<p><b>High severity.</b> The first defences judge what comes in. Four attacks looked like ordinary requests: "
                       "a payload wrapped in the shop's own encoding, a correct or stolen password, and record numbers asked for slowly "
                       "enough or from several addresses. Fast number walking was cut only after 120 records.</p>"),
        ("Fix", "<p>Data-Guard checks what goes out instead. It counts how many people's records each reply carries and holds the reply "
                "once a visitor passes 20, or all visitors together pass 100, in an hour.</p>"),
        ("Retest", "<p>Rerun on 26 Dec 2026 with the same results as the published "
                   f"{a(GH + 'Defence-Hub/blob/main/reports/live-attack-test.md', 'test report')}. Eight of the ten attacks "
                   "got nothing; the two number-walking attacks still got 20 and 100.</p>"),
        ("Limits", "<p>Data-Guard was written after seeing what got through, so this shows it closes those holes, not how it handles new "
                   "ones. 100 records still left in one case. Encoded or encrypted replies would pass unseen. The real fix is in the shop: "
                   "parameterised queries, an ownership check on each record and a second sign-in factor for admins.</p>")], True)


def detection():
    rows = [["Extra spaces, quoted paths, long flag names, quoted registry path (4 cases)", "Caught", "Caught"],
            ["Caret inside the word", "Missed", "Caught"], ["Short encoded-command switch", "Missed", "Caught"],
            ["Quotes inside the word", "Missed", "Missed"], ["Renamed copy of the program", "Missed", "Missed"],
            ["Word built from a variable", "Missed", "Missed"], ["Same job through WMI", "Missed", "Missed"]]
    return case(2, "detection", "Detection engineering", "Closing a gap in Windows log detection",
                "10 disguised commands: 4 caught before, 6 after, 4 still missed", [
        ("Scope", f"<p>{a(GH + 'Host-Watch', 'Host-Watch')} reads Windows event logs and raises alerts. Attackers disguise commands so "
                  "text rules do not match, for example when clearing the Security log to hide their tracks "
                  f"({a('https://attack.mitre.org/techniques/T1070/001/', 'ATT&amp;CK T1070.001')}).</p>"),
        ("Method", "<p>Ten ways of writing the same hostile commands are kept in one script, so any rule change can be measured.</p>"
                   + code('python3 scripts/hard_cases.py\n\nwevtutil cl Security      # the plain command\nwev^tutil cl Security     # cmd.exe drops the ^ and runs the same thing')),
        ("Root cause", "<p><b>Medium severity.</b> The rules matched the command line as written. Windows runs it after removing a lone "
                       "caret, so the log held text the rule did not recognise.</p>"),
        ("Fix", "<p>Read the command the way cmd.exe does before matching. The alert still shows the original line, so the disguise is visible.</p>"
                + code('def uncaret(cmd):\n    """cmd.exe drops a lone ^ before running a command. ^^ means one real ^."""\n    return re.sub(r"\\^(.)", r"\\1", cmd)\n\n- if pattern.search(cmd):\n+ if pattern.search(uncaret(cmd)):')
                + f"<p>{a(GH + 'Host-Watch/commit/920c3ba', 'See the change')}. The short switch was fixed in a later review.</p>"),
        ("Retest", table(["Disguise", "Before", "After"], rows)
                   + "<p>On a fresh Windows machine with Sysmon, 8 of 8 harmless imitations were caught, including the caret one, and two "
                     f"minutes of ordinary commands raised no alert ({a(GH + 'Host-Watch/blob/main/reports/windows-test.md', 'Windows test')}).</p>"),
        ("Limits", "<p>Text rules cannot keep up with every rewrite. A renamed program is better caught by the original file name that "
                   "Sysmon records, and the WMI route needs its own rule. These are the next things to try. A quiet test machine says little about false alarms.</p>")])


def research(inc):
    n = len(inc)
    kinds = Counter(x["kind"] for x in inc)
    unknown = kinds["Method not public"]
    ransom, supplier = kinds["Ransomware"], kinds["Supplier or vendor"]
    src = Counter(x["srcclass"] for x in inc)
    confirmed = sum(x["status"] == "Confirmed" for x in inc)
    return case(3, "research", "Threat research", "What goes wrong in Singapore",
                f"{n} incidents: ransomware is the largest known cause, and {round(100 * unknown / n)}% never said how", [
        ("Question", "<p>Which failures show up most in publicly reported Singapore incidents, and what would reduce them?</p>"),
        ("Method", f"<p>One row per incident from public sources, each with a link. Severity is scored the same way every time: scale of "
                   "people affected (0 to 4), data sensitivity (0 to 3) and disruption (0 to 3). 8 or more is Critical, 6 High, 4 Medium.</p>"
                   + code("severity = scale + data sensitivity + disruption")),
        ("Evidence", table(["Finding", "Count"], [["Incidents listed", str(n)], ["Confirmed", str(confirmed)], ["Ransomware", str(ransom)],
                     ["Came through a supplier", str(supplier)], ["Cause not made public", str(unknown)]])
                     + f"<p>{a('#incidents', 'Explore the full data and charts')}.</p>"),
        ("What to do about it", "<ul><li>Against ransomware: offline backups that are restored in practice, and multi-factor sign-in on remote access.</li>"
                                "<li>Against supplier breaches: know which vendors hold your data, give them only what they need, and delete it when the contract ends.</li>"
                                "<li>Against silence: publish the cause once it is safe, so others can learn from it.</li></ul>"),
        ("Checking the data", f"<p>{src['A']} links are government or regulator pages, {src['B']} are news reports and {src['C']} are other pages. "
                              "Checking the links turned up errors. In one, a row marked Low with no figure was a breach of about 200,000 email "
                              "addresses, according to the regulator. It was corrected.</p>"),
        ("Limits", "<p>This is not every incident. Recent months were collected more fully, so the list cannot show that attacks are rising. "
                   "Not every figure was checked against its link, and the severity score is a judgement.</p>")])


def cases_html(inc):
    return ('<section id="cases" aria-labelledby="h-cases"><h2 id="h-cases">Case studies</h2>'
            '<p class="lede">Three pieces of work from start to finish: what was in scope, what was done, the evidence, the fix and what still fails.</p>'
            + simulation() + detection() + research(inc) + "</section>")
