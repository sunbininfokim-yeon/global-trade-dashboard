import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DATA = json.loads((ROOT / "public/data/resource_news_v1.json").read_text(encoding="utf-8"))
MENU = set(re.findall(r"\['(\w+)', '", re.search(r"const GROUPS = \[(.*?)\n    \];", (ROOT / "resource-monitor.js").read_text(encoding="utf-8"), re.S).group(1)))
SEGMENTS = {"crude", "products", "lng", "lpg", "coal", "iron_ore", "bauxite"}


class NewsTest(unittest.TestCase):
    def test_fields(self):
        ids = [x["id"] for x in DATA["items"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len(ids), len({x["url"] for x in DATA["items"]}))
        for x in DATA["items"]:
            self.assertTrue(x["url"].startswith("https://"), x["id"])
            self.assertRegex(x["date"] or "2026-01", r"^20\d\d-\d\d(-\d\d)?$", x["id"])
            self.assertLessEqual(x["date"] or "", DATA["collected"], x["id"])
            self.assertTrue(x["title"] and x["title_ko"] and x["summary_ko"] and x["agency"], x["id"])
            self.assertTrue(x["commodities"] and set(x["commodities"]) <= MENU, x["id"])
            self.assertLessEqual(set(x["segments"]), SEGMENTS, x["id"])
            self.assertTrue(all(re.fullmatch(r"[A-Z]{3}", c) for c in x["countries"]), x["id"])

    def test_unopened_article_shows_no_figure(self):
        for x in DATA["items"]:
            if not x["verified"]:
                self.assertEqual(x["figures"], [], x["id"])
                self.assertNotRegex(x["title_ko"] + x["summary_ko"], r"[$¥€%]|\d+(\.\d+)?\s*(달러|위안|원|퍼센트|만 톤|톤)", x["id"])
            for f in x["figures"]:
                self.assertTrue(f["as_of"] and f["unit"] and f["agency"], x["id"])

    def test_export_controls_stay_on_their_own_page(self):
        for x in DATA["items"]:
            self.assertNotRegex(x["title"].lower() + x["title_ko"] + x["summary_ko"], r"export (ban|control|quota|curb)|sanction|수출 ?(통제|금지|제한)|제재", x["id"])

    def test_every_menu_commodity_has_one(self):
        have = {c for x in DATA["items"] for c in x["commodities"]}
        self.assertEqual(MENU - {"oil_gas"} - have, set())


if __name__ == "__main__":
    unittest.main()
