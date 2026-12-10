"""Offline: parse a real worldsteel release (October 2026) kept as a fixture."""
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import build  # noqa: E402

FIX = Path(__file__).parent / "fixtures" / "worldsteel_2026_10.txt"


class ParseTests(unittest.TestCase):
    def setUp(self):
        self.r = build.parse_release(FIX.read_text())

    def test_month_and_world(self):
        self.assertEqual(self.r["month"], "2026-10")
        self.assertEqual(self.r["world"], {"countries": 70, "mt": 142.4, "yoy_pct": -1.1, "ytd_mt": 1509.3, "ytd_yoy_pct": -0.8})

    def test_top10_as_published(self):
        c = {x["name"]: x for x in self.r["countries"]}
        self.assertEqual(len(c), 10)
        self.assertEqual((c["China"]["mt"], c["China"]["yoy_pct"], c["China"]["ytd_mt"]), (70.8, -1.6, 795.6))
        self.assertEqual((c["South Korea"]["mt"], c["South Korea"]["yoy_pct"]), (5.3, 3.7))
        self.assertTrue(c["USA"]["estimated"])
        self.assertTrue(c["Russia"]["estimated"])
        self.assertFalse(c["Japan"]["estimated"])
        self.assertIn("Turkey", c)
        self.assertIn("Vietnam", c)

    def test_regions(self):
        r = {x["name"]: x["mt"] for x in self.r["regions"]}
        self.assertEqual(len(r), 8)
        self.assertEqual(r["EU (27)"], 10.5)
        self.assertEqual(r["Europe, Other"], 3.8)

    def test_bad_page_raises(self):
        with self.assertRaises(ValueError):
            build.parse_release("Page not found")

    def test_months_back(self):
        self.assertEqual(build.months_back(date(2026, 1, 15), 2), [date(2025, 12, 1), date(2025, 11, 1)])

    def test_visible_text(self):
        self.assertEqual(build.visible_text("<p>China&nbsp;<b>70.8</b></p><script>x</script>"), "China 70.8")


if __name__ == "__main__":
    unittest.main()
