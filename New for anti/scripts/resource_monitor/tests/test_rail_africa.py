import copy
import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rail_africa as rail  # noqa: E402

DATA = Path(__file__).resolve().parents[3] / "public/data"


def read(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


INPUTS = json.loads(rail.INPUTS.read_text(encoding="utf-8"))


class CheckTest(unittest.TestCase):
    """The rules on owners: the published input passes, each breach is caught."""

    def broken(self, change, key="zaf-coal-richards-bay", role="mine"):
        inputs = copy.deepcopy(INPUTS)
        change(next(o for o in inputs["routes"][key]["owners"] if o["role"] == role))
        return rail.check(inputs)

    def test_published_input_passes(self):
        self.assertEqual(rail.check(INPUTS), [])

    def test_unopened_source_carries_no_share(self):
        self.assertTrue(self.broken(lambda o: o.update(verified=False)))
        self.assertTrue(self.broken(lambda o: o.update(note_ko="지분 51%"), role="track"))

    def test_zero_is_not_unknown(self):
        self.assertTrue(self.broken(lambda o: o.update(share_pct=0)))

    def test_shares_do_not_pass_100(self):
        self.assertTrue(self.broken(lambda o: o.update(other_holders=[{"name": "x", "country": "ZAF", "share_pct": 40, "equal": False}])))

    def test_equal_holders_are_said(self):
        self.assertTrue(self.broken(lambda o: o.update(note_ko="."), "lobito"))
        self.assertTrue(self.broken(lambda o: o["other_holders"][0].update(equal=False), "lobito"))

    def test_unknown_country_and_missing_role(self):
        self.assertTrue(self.broken(lambda o: o.update(holder_country="XXX")))
        inputs = copy.deepcopy(INPUTS)
        inputs["routes"]["tazara"]["missing"] = []
        self.assertTrue(rail.check(inputs))


class LogicTest(unittest.TestCase):
    def test_junction_is_the_last_shared_point(self):
        graph = {"a": {"b": 1}, "b": {"a": 1, "c": 1, "d": 1}, "c": {"b": 1}, "d": {"b": 1}}
        self.assertEqual(rail.junction(graph, "a", "c", "d"), "b")


class RouteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = read("resource_rail/africa_v1.json")
        cls.routes = cls.data["routes"]

    def test_file_matches_the_input(self):
        self.assertEqual([r["key"] for r in self.routes], [r["key"] for r in rail.ROUTES])
        self.assertEqual(self.data["note_ko"], "대표 노선이며 실제 열차 경로가 아님")
        for r in self.routes:
            for k in ("owners", "funders", "missing"):
                self.assertEqual(r[k], INPUTS["routes"][r["key"]][k], r["key"])
        self.assertEqual(read("resource_rail/africa_news_v1.json"), INPUTS["news"])

    def test_places_are_the_published_ones(self):
        ports = {p["portid"]: p["coordinates"] for c in read("resource_ports_v1.json")["countries"] for p in c["ports"]}
        for r in self.routes:
            self.assertEqual(r["port"]["at"], ports[r["port"]["id"]])
            o = r["origin"]
            if o["facility_id"]:
                found = [f for iso in r["countries"] if (DATA / f"resource_monitor/countries/{iso}.json").exists()
                         for f in read(f"resource_monitor/countries/{iso}.json") if f["id"] == o["facility_id"]]
                self.assertEqual(o["at"], [found[0]["location"]["lon"], found[0]["location"]["lat"]])

    def test_every_end_is_near_or_reported(self):
        for r in self.routes:
            if r["line_status"] == "no_track":
                self.assertEqual((r["path"], r["km"], r["gaps"]), ([], None, []))
                continue
            reported = {g["at"]: g["km"] for g in r["gaps"]}
            for name, end, at in ((r["origin"]["name_ko"], r["path"][0], r["origin"]["at"]), (f"{r['port']['name_ko']}항", r["path"][-1], r["port"]["at"])):
                gap = rail.km(end, at)
                if name in reported:
                    self.assertAlmostEqual(gap, reported[name], delta=1)
                else:
                    self.assertLess(gap, rail.GAP_KM + 0.5, r["key"])
            self.assertEqual(r["line_status"], "partial" if r["gaps"] else "drawn")
            self.assertTrue(all("자료 없음" in g["ko"] for g in r["gaps"]))

    def test_simandou_has_no_line(self):
        self.assertEqual(next(r for r in self.routes if r["key"] == "gin-simandou")["line_status"], "no_track")

    def test_index_answers_for_every_route(self):
        index = read("resource_rail/index.json")
        russia, africa = index["bundles"][:2]
        self.assertEqual([russia, africa], rail.index({"africa": self.data})["bundles"])
        self.assertEqual(russia["scope"], {"RUS": ["coal"]})
        keys = [r["key"] for b in (russia, africa) for r in read(f"resource_rail/{b['file']}")["routes"]]
        self.assertEqual(len(keys), len(set(keys)))
        for b in (russia, africa):
            self.assertTrue((DATA / "resource_rail" / b["news"]).exists())
        for r in self.routes:
            for iso in r["countries"]:
                self.assertTrue(set(r["commodities"]) <= set(africa["scope"][iso]))


class NewsTest(unittest.TestCase):
    def test_items(self):
        news = INPUTS["news"]
        keys = {"id", "title", "title_from", "title_ko", "outlet", "date", "url", "summary_ko", "topic", "commodities", "countries", "routes", "agency", "verified", "figures"}
        routes = {r["key"] for r in rail.ROUTES}
        self.assertEqual({k for n in news["items"] for k in n["routes"]}, routes)
        for field in ("id", "url"):
            self.assertEqual(len({n[field] for n in news["items"]}), len(news["items"]))
        for n in news["items"]:
            self.assertEqual(set(n), keys, n["id"])
            self.assertIn(n["title_from"], {"page", "url"})
            self.assertIn(n["topic"], news["topics"])
            self.assertTrue(n["routes"] and set(n["routes"]) <= routes)
            self.assertTrue(n["url"].startswith("https://"))
            self.assertTrue(n["date"] is None or re.fullmatch(r"\d{4}-\d\d-\d\d", n["date"]), n["id"])
            if not n["verified"]:
                self.assertEqual(n["figures"], [], n["id"])
                self.assertNotRegex(n["title_ko"] + n["summary_ko"], rail.FIGURE, n["id"])
            for f in n["figures"]:
                self.assertEqual(set(f), {"label", "value", "unit", "as_of", "agency"})


if __name__ == "__main__":
    unittest.main()
