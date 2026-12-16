from datetime import date
import unittest

from usa_foreign_government_meetings import (
    headline_country, meeting_claim, meeting_record, merge_meetings, official_entries, official_feed, search_entries,
)


class ForeignGovernmentMeetingsTest(unittest.TestCase):
    today = date(2026, 12, 14)

    def test_incident_and_speculation_do_not_get_promoted(self):
        self.assertIsNone(meeting_claim("Serbia investigates a munitions factory explosion"))
        self.assertIsNone(meeting_claim("Serbia could convene a national security council meeting"))
        self.assertIsNone(meeting_claim("An MP called for an emergency cabinet meeting"))
        self.assertIsNone(meeting_claim("The national security council held a meeting last year"))
        self.assertIsNone(meeting_claim("The UN Security Council met to discuss Serbia"))

    def test_serbian_languages_and_emergency_distinction(self):
        self.assertEqual(meeting_claim("Čupić sazvao sednicu Saveta za nacionalnu bezbednost za sutra"),
                         ("security_council", "announced", False, 1))
        self.assertEqual(meeting_claim("Обраћање након седнице Савета за националну безбедност",
                                       "Обратио се након завршене седнице Савета за националну безбедност поводом трагедије."),
                         ("security_council", "held", True, 0))
        self.assertEqual(meeting_claim("The prime minister held an emergency cabinet meeting"),
                         ("emergency_cabinet", "held", True, 0))
        self.assertEqual(meeting_claim("The council met", "The National Security Council met today to discuss policy."),
                         ("security_council", "held", False, 0))
        self.assertEqual(meeting_claim("首相は国家安全保障会議を開催した"),
                         ("security_council", "held", False, 0))

    def test_announced_and_held_versions_merge_without_merging_cabinet(self):
        def record(title, posted, stream, host):
            return meeting_record(title, "", posted, f"https://{host}/statement", host, stream, "SRB", self.today)

        announced = record("Serbia calls a national security council meeting tomorrow after the explosion",
                           date(2026, 12, 12), "news", "press.example")
        held = record("Serbia held a national security council meeting after the explosion",
                      date(2026, 12, 13), "official", "gov.example")
        cabinet = record("Serbia held an emergency cabinet meeting", date(2026, 12, 12), "official", "gov.example")
        stale = {**held, "id": "expired", "date": "2026-12-01"}
        self.assertEqual(announced["id"], held["id"])
        self.assertIn("Southern Europe", held["regions"])
        rows = merge_meetings([announced, stale], [held, cabinet], self.today)
        self.assertEqual([row["id"] for row in rows], [held["id"], cabinet["id"]])
        self.assertEqual((rows[0]["status"], len(rows[0]["sources"])), ("held", 2))
        self.assertEqual(rows[0]["sources"][0]["stream"], "official")

    def test_official_index_reads_local_date_and_ignores_untrusted_urls(self):
        source = {"url": "https://example.gov/news", "country": "SRB", "label": "Parliament",
                  "article_path": r"/news/[0-9]+", "title_tag": "h2", "date_class": "posted",
                  "lead_class": "preamble"}
        pages = {
            source["url"]: '<a href="https://elsewhere.gov/news/1">external</a><a href="/news/2">domestic</a>',
            "https://example.gov/news/2": (
                '<p class="posted">Nedelja, 13. decembar 2026.</p><h2>Saopštenje</h2>'
                '<p class="preamble">Nakon sednice Saveta za nacionalnu bezbednost, održane povodom tragedije usled eksplozije.</p>'
            ),
        }
        row = official_entries(source, pages.__getitem__, self.today)[0]
        self.assertEqual((row["id"], row["incident"]), ("SRB:security_council:2026-12-13", "explosion"))

    def test_official_atom_and_media_feed_use_distinct_attribution(self):
        atom = """<feed xmlns="http://www.w3.org/2005/Atom"><entry>
            <title>Prime Minister's statement</title><published>2026-12-13T13:40:00Z</published>
            <summary>The Prime Minister chaired an emergency cabinet meeting today.</summary>
            <link href="https://gov.example/briefing"/>
            </entry></feed>"""
        official = official_feed({"url": "https://gov.example/feed", "country": "GBR", "label": "Government"},
                                 lambda _: atom, self.today)
        self.assertEqual(official[0]["sources"][0]["stream"], "official")
        rss = """<rss version="2.0"><channel><item><title>Serbia held a national security council meeting - Press</title>
            <link>https://news.google.com/rss/articles/one</link><pubDate>Sun, 13 Dec 2026 13:00:00 GMT</pubDate>
            <source url="https://press.example">Press</source></item></channel></rss>"""
        press = search_entries({"locale": "US:en", "query": "meeting"}, lambda _: rss, self.today,
                               {"official_publishers": {}}, {"press.example": "Press"})
        self.assertEqual(press[0]["country"], "SRB")
        self.assertEqual(press[0]["sources"][0]["stream"], "news")
        self.assertIsNone(headline_country("Serbia and Croatia call a national security council meeting"))
        self.assertIsNone(headline_country("U.S. National Security Council held a meeting on Serbia"))
