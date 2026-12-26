import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import policy_news as pn  # noqa: E402

CONFIG = json.loads(pn.CONFIG.read_text(encoding="utf-8"))
SOURCES = {s["id"]: s for s in CONFIG["sources"]}


def row(title, source="eu_commission", date="2026-12-17", url="https://x.test/a"):
    return {"title": title, "url": url, "date": date, "source": source}


def topics(title, source="eu_commission"):
    hit = pn.classify(row(title), SOURCES[source], CONFIG)
    return hit and hit["topics"]


class PolicyNews(unittest.TestCase):
    def test_rss_keeps_the_publishers_day(self):
        body = """<rss xmlns:a10="http://www.w3.org/2005/Atom"><channel>
          <item><title>Press release - CBAM  step</title><link>https://x.test/1</link><pubDate>Tue, 01 Dec 2026 00:00:00 +0100</pubDate></item>
          <item><title>Council</title><link>https://x.test/2</link><a10:updated>2026-12-24T00:10:00+01:00</a10:updated></item>
          <item><title>No date</title><link>https://x.test/3</link></item></channel></rss>"""
        self.assertEqual(pn.parse(SOURCES["eu_council"], body), [
            {"title": "CBAM step", "url": "https://x.test/1", "date": "2026-12-01"},
            {"title": "Council", "url": "https://x.test/2", "date": "2026-12-24"}])

    def test_imo_cards(self):
        body = '<span class="badge badge-sm">04 December 2026</span><h3 class="card-title"><a href="/en/a.aspx">IMO moves &amp; cuts</a></h3>'
        self.assertEqual(pn.parse(SOURCES["imo"], body), [{"title": "IMO moves & cuts", "url": "https://www.imo.org/en/a.aspx", "date": "2026-12-04"}])

    def test_topics(self):
        self.assertEqual(topics("EU adopts 23rd package of sanctions against Russia"), ["sanctions"])
        self.assertEqual(topics("Extension of CBAM to Iceland and Norway"), ["cbam"])
        self.assertEqual(topics("IMO approves net-zero framework", "imo"), ["shipping"])
        self.assertIsNone(topics("Guatemala: Council upholds restrictive measures for another year"))
        self.assertIsNone(topics("EU bans battery black mass exports to non-OECD countries"))
        self.assertIsNone(topics("New export controls on rare earths"))

    def test_merge_keeps_history_translations_and_one_row_per_release(self):
        old = [{**row("CBAM news", url="https://x.test/old", date="2026-11-01"), "title_ko": "번역"},
               {**row("CBAM ancient", url="https://x.test/x", date="2026-01-01"), "title_ko": "번역"}]
        new = [row("CBAM step", url="https://x.test/1"), row("CBAM step", "eu_dg_taxud", url="https://x.test/2")]
        out = pn.merge(old, new, SOURCES, CONFIG, "2026-12-26")
        self.assertEqual([(r["url"], r["title_ko"]) for r in out], [("https://x.test/1", None), ("https://x.test/old", "번역")])


if __name__ == "__main__":
    unittest.main()
