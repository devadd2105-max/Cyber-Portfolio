import datetime, json, sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import watch  # noqa: E402

TODAY = datetime.date(2026, 12, 26)


class Watch(unittest.TestCase):
    def test_scoring_follows_the_sheet(self):
        scale, sens, disruption, n, _ = watch.score("NRIC numbers of 150,000 customers exposed in ransomware attack", True)
        self.assertEqual((scale, sens, disruption, n), (3, 3, 2, 150000))
        self.assertEqual(watch.score("Something happened", False)[:3], (1, 1, 1))

    def test_outside_text_cannot_be_a_formula(self):
        self.assertFalse(watch.clean('=HYPERLINK("x")').startswith("="))

    def test_leak_site_links_are_refused(self):
        rows = watch.from_ransomware(json.dumps([
            {"victim": "Acme", "attackdate": "2026-12-20", "url": "http://abc.onion/x"},
            {"victim": "Beta", "attackdate": "2026-12-20", "url": "https://www.ransomware.live/id/abc"}]).encode())
        self.assertEqual([r["org"] for r in rows], ["Beta"])

    def test_headlines(self):
        self.assertEqual(watch.org_from_headline("Acme Foods hit by ransomware attack in Singapore"), "Acme Foods")
        self.assertIsNone(watch.org_from_headline("Singapore sees more ransomware"))
        self.assertIsNone(watch.org_from_headline("Ikea Singapore becomes third local retailer hit by data breach"))
        self.assertEqual(watch.org_from_headline(watch.clean("Singapore\u2019s NHG Health reports data breach")), "NHG Health")

    def test_app_outage_and_described_retailer_headlines(self):
        self.assertEqual(watch.org_from_headline("CapitaStar rewards app back up after data breach; some unauthorised voucher redemptions made"), "CapitaStar")
        self.assertEqual(watch.org_from_headline("Music retailer Swee Lee hit by data breach at service provider"), "Swee Lee")

    def test_victim_and_ransom_demand_headlines(self):
        self.assertEqual(watch.org_from_headline("Singapore Pools becomes latest victim of data breach"), "Singapore Pools")
        self.assertEqual(watch.org_from_headline("Action for AIDS Singapore receives ransom demand over alleged data breach"), "Action for AIDS Singapore")

    def test_more_victim_wordings(self):
        for verb in ("falls victim to", "suffered", "notifies customers of"):
            self.assertEqual(watch.org_from_headline(f"Acme Foods {verb} data breach"), "Acme Foods")

    def test_report_time_is_the_earliest_mention_in_singapore_time(self):
        item = "<item><title>{}</title><pubDate>{}</pubDate></item>"
        feed = ("<rss><channel>" + item.format("IKEA customer info exposed in data breach", "Sun, 20 Dec 2026 09:00:00 GMT")
                + item.format("IKEA data breach: what to do", "Sun, 20 Dec 2026 02:05:00 GMT")
                + item.format("IKEA hit by cyberattack", "Sat, 19 Dec 2026 08:00:00 GMT")  # date only, no real time
                + item.format("IKEA opens a new store", "Sat, 19 Dec 2026 17:00:00 GMT") + "</channel></rss>").encode()
        got = watch.report_times([feed], [{"org": "IKEA Singapore (via Yotpo)", "date": "2026-12-20"}], {})
        self.assertEqual(got, {"IKEA Singapore (via Yotpo)|2026-12-20": "2026-12-20T10:05:00+08:00"})

    def test_local_report_without_singapore_in_the_headline(self):
        feed = (b"<rss><channel><item><title>Mount Alvernia Hospital investigating 'IT security incident' - CNA</title>"
                b"<link>https://news.google.com/x</link><pubDate>Sat, 26 Dec 2026 04:46:00 GMT</pubDate><source>CNA</source></item></channel></rss>")
        self.assertEqual([r["org"] for r in watch.from_news(feed)[0]], ["Mount Alvernia Hospital"])

    def test_foreign_denied_and_agency_headlines_are_not_published(self):
        titles = ["Australia's home affairs department investigating data breach", "Acme denies data breach",
                  "Police investigating ransomware attack",
                  "Singapore Health Group Investigates Cyberattack"]
        feed = "".join(f"<item><title>{t}</title><link>https://example.com/a</link><pubDate>Sat, 26 Dec 2026 04:46:00 GMT</pubDate></item>" for t in titles)
        self.assertEqual(watch.from_news(f"<rss><channel>{feed}</channel></rss>".encode(), True)[0], [])

    def test_known_and_old_rows_are_skipped(self):
        c = lambda org, d: watch.candidate(org, d, "data breach", "https://x", "Reported", False)
        got = watch.fresh([c("Acme Pte Ltd", TODAY), c("Old Co", datetime.date(2026, 1, 1)), c("New Co", TODAY)],
                          [(watch.key("Acme"), TODAY)], set(), TODAY)
        self.assertEqual([r["org"] for r in got], ["New Co"])


if __name__ == "__main__":
    unittest.main()
