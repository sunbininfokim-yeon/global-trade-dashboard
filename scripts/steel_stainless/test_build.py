"""Offline: parse a real worldstainless release (Q3 2026) kept as a fixture."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import build  # noqa: E402

FIX = Path(__file__).parent / "fixtures" / "worldstainless_2026_q3.txt"

FEED = """<?xml version="1.0"?><rss><channel>
<item><title>Designing with Stainless Steels</title><link>https://worldstainless.org/a/</link></item>
<item><title>Stainless steel melt shop production increases by 4.2% in the first nine months of 2026</title>
<link>https://worldstainless.org/media/press-releases/x/</link></item></channel></rss>"""


class ParseTests(unittest.TestCase):
    def setUp(self):
        self.r = build.parse_release(FIX.read_text())

    def test_periods(self):
        self.assertEqual(self.r["periods"], ["Q3 2025", "Q3 2026", "Q1-Q3 2025", "Q1-Q3 2026"])
        self.assertEqual((self.r["quarter"], self.r["ytd"], self.r["published"]), ("Q3 2026", "Q1-Q3 2026", "2026-11-26"))

    def test_rows_as_published(self):
        r = {x["region"]: x for x in self.r["rows"]}
        self.assertEqual(list(r), ["Asia", "China", "EU", "USA", "Others", "Total"])
        self.assertEqual(r["China"]["kt"]["Q3 2026"], 11004)
        self.assertEqual(r["Total"]["kt"]["Q1-Q3 2026"], 49766)
        self.assertEqual(r["EU"]["yoy_pct"], {"Q3 2026": 1.4, "Q1-Q3 2026": -1.8})
        self.assertEqual(r["USA"]["yoy_pct"]["Q3 2026"], 19.9)
        self.assertIn("Brazil", self.r["others_note"])

    def test_first_quarter_two_columns(self):
        t = ("Region thousand tonnes % change Q1 2025 Q1 2026 Q1 '26/ Q1 '25 Asia 13,000 13,500 3.8% "
             "China 9,900 10,100 2.0% Total 15,000 15,400 2.7%")
        r = build.parse_release(t)
        self.assertEqual(r["quarter"], "Q1 2026")
        self.assertEqual(r["rows"][-1]["yoy_pct"], {"Q1 2026": 2.7})

    def test_feed_and_merge(self):
        self.assertTrue(build.find_release(FEED)["url"].endswith("/x/"))
        h = build.merge({"releases": [{"quarter": "Q2 2026"}, {"quarter": "Q3 2026", "old": 1}]}, self.r)
        self.assertEqual([x["quarter"] for x in h], ["Q3 2026", "Q2 2026"])
        self.assertNotIn("old", h[0])

    def test_bad_page_raises(self):
        with self.assertRaises(ValueError):
            build.parse_release("Page not found")


if __name__ == "__main__":
    unittest.main()
