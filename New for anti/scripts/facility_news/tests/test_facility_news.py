import json
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import facility_news as F  # noqa: E402
import match  # noqa: E402

CFG = F.load(F.HERE / "config.json")


class Matching(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = F.matcher(CFG)

    def names(self, title, strong=False):
        return {t.name for t, why in self.m.match(title) if not strong or why != match.WEAK}

    def test_name_with_company_or_country_is_enough(self):
        for title, want in [
            ("Fire at BP's Whiting refinery shuts crude unit", "BP Whiting Refinery"),
            ("Tata Steel's Kalinganagar plant expansion approved", "Tata Steel Kalinganagar steel plant"),
            ("Hyundai Steel Dangjin plant strike enters second week", "Hyundai Steel Dangjin steel plant"),
            ("Anglo American's Quellaveco copper mine in Peru resumes output", "Quellaveco, Yacimiento"),
            ("Russia's Novorossiysk oil terminal resumes loadings", "Novorossiysk"),
            ("포스코 광양제철소 화재…인명피해 없어", "POSCO Gwangyang steel plant"),
        ]:
            self.assertEqual(self.names(title, strong=True), {want}, title)

    def test_name_alone_is_only_a_candidate(self):
        for title in ["Houston refinery fire injures two", "Newcastle United beat Arsenal", "Dangote refinery cuts petrol price", "Jubilee celebrations in Ghana"]:
            self.assertEqual(self.names(title, strong=True), set(), title)

    def test_not_a_site(self):
        for title in ["Hope fades for trapped miners in Turkey", "Santos signs LNG deal with Korean buyer", "OceanaGold targets rare earth recovery from South Carolina mine water",
                      "China's Norinco takes control of Zimbabwe platinum project", "Bodies of four miners found in Indian coal mine"]:
            self.assertEqual(self.names(title), set(), title)

    def test_controls_stay_in_their_own_monitor(self):
        for title in ["Trump imposes sanctions on Omsk refinery", "Indonesia bans nickel ore exports from Weda Bay", "포항제철소 수출통제 대응"]:
            self.assertEqual(self.names(title), set(), title)

    def test_config_ids_exist(self):
        known = {t.id for t in match.load_targets(CFG["ko_names"])}
        self.assertEqual({i for k in ("ko_names", "en_names") for i in CFG[k]} - known, set())


class Output(unittest.TestCase):
    now = datetime(2026, 12, 26, tzinfo=timezone.utc)

    def row(self, i, title="Big mine opens new pit after long delay", date="2026-12-20", fac=("a",)):
        return dict(id=str(i), ref=str(i), title=title, title_ko=None, lang="en", url=f"https://x.com/{i}", outlet="X", date=date, topic=None, checked=True, facilities=list(fac))

    def test_merge(self):
        rows = [self.row(1), self.row(2), self.row(3, "Workers strike at the pit in the north"), self.row(4, date="2025-01-01"), self.row(5, "Another thing happened at the plant", fac=("gone",))]
        self.assertEqual({r["id"] for r in F.merge([], rows, {"a"}, self.now)}, {"2", "3"})

    def test_cap_per_site(self):
        rows = [self.row(i, f"w{i}a w{i}b w{i}c w{i}d") for i in range(60)]
        self.assertEqual(len(F.merge([], rows, {"a"}, self.now)), F.PER_FACILITY)

    def test_reader_overrules_rules(self):
        t = match.Target("a", "metal_mine", "CHL", "A", "A", [], [])
        self.assertEqual(F.decide({"hits": [(t, "이름·나라")]}, {"about": []}), [])
        self.assertEqual(F.decide({"hits": [(t, "이름·나라")]}, None), ["a"])
        self.assertEqual(F.decide({"hits": [(t, match.WEAK)]}, None), [])

    def test_answer_cannot_name_other_sites(self):
        t = match.Target("a", "metal_mine", "CHL", "A", "A", [], [])

        class Asker:
            error, model_used, models, api_key, timeout, calls = None, None, ["m"], "k", 1, 0

            def post(self, *a):
                return {"candidates": [{"content": {"parts": [{"text": json.dumps([{"key": "1", "ko": "가", "about": ["a", "zzz"], "topic": "bad"}])}]}}]}
        self.assertEqual(F.review([{"id": "1", "title": "x", "hits": [(t, "후보")]}], Asker()), {"1": {"ko": "가", "about": ["a"], "topic": "other"}})

    def test_search_page(self):
        body = '<rss><item><title>Mine reopens - Reuters</title><link>https://news.google.com/rss/articles/abc</link><pubDate>Fri, 25 Dec 2026 01:00:00 GMT</pubDate><source url="https://www.reuters.com">Reuters</source></item></rss>'
        r = F.parse_search(body, "en")[0]
        self.assertEqual((r["title"], r["outlet"], r["date"]), ("Mine reopens", "Reuters", "2026-12-25"))


if __name__ == "__main__":
    unittest.main()
