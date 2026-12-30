import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rail_russia as rail  # noqa: E402

DATA = Path(__file__).resolve().parents[3] / "public/data"
TOPICS = ["가격(FOB)", "넷백", "철도 운임", "화차 임대료·회차", "항만 하역비", "수송 능력·물량"]


def read(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


class LogicTest(unittest.TestCase):
    def test_shortest_follows_track_and_never_jumps(self):
        graph = {(0, 0): {(1, 0): 1}, (1, 0): {(0, 0): 1, (2, 0): 1}, (2, 0): {(1, 0): 1}, (9, 9): {}}
        self.assertEqual(rail.shortest(graph, (0, 0), (2, 0)), [(0, 0), (1, 0), (2, 0)])
        with self.assertRaises(ValueError):
            rail.shortest(graph, (0, 0), (9, 9))

    def test_trim_drops_spurs(self):
        self.assertEqual(rail.trim(list("abcdcbe")), list("abe"))

    def test_stop_short_ends_before_the_branch_turns_away(self):
        path = [(37.5, 45.1), (37.275, 45.189), (37.003, 45.208), (37.0, 45.33), (36.674, 45.343)]
        out, gap = rail.stop_short(path, (36.67567, 45.14006))
        self.assertEqual(out[-1], (37.003, 45.208))
        self.assertAlmostEqual(gap, 27, delta=1)

    def test_foreign_track_is_left_out(self):
        line = {"geometry": {"type": "LineString", "coordinates": [[30, 50], [31, 50], [32, 50], [33, 50]]}}
        graph = rail.network([line], rail.shapely.box(31.5, 49, 32.5, 51))
        self.assertEqual(set(graph), {(30, 50), (31, 50)})


class RouteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = read("resource_rail/russia_coal_v1.json")

    def test_routes_and_wording(self):
        self.assertEqual([r["key"] for r in self.data["routes"]], [r[0] for r in rail.ROUTES] + [r["key"] for r in rail.MORE])
        self.assertEqual(self.data["note_ko"], "대표 노선이며 실제 열차 경로가 아님")

    def test_ports_are_the_published_ones(self):
        rus = next(c for c in read("resource_ports_v1.json")["countries"] if c["iso3"] == "RUS")
        ports = {p["portid"]: p["coordinates"] for p in rus["ports"]}
        for r in self.data["routes"]:
            self.assertEqual(r["port"]["at"], ports[r["port"]["id"]] if r["port"]["id"] else None)

    def test_origin_is_a_published_mine(self):
        origin = self.data["origin"]
        mine = next(f for f in read("resource_monitor/countries/RUS.json") if f["id"] == origin["facility_id"])
        self.assertEqual(origin["at"], [mine["location"]["lon"], mine["location"]["lat"]])
        self.assertIn("coal", mine["commodities"])

    def test_every_end_is_near_or_reported(self):
        for r in self.data["routes"][:len(rail.ROUTES)]:
            self.assertLess(rail.km(r["path"][0], self.data["origin"]["at"]), rail.GAP_KM)
            end = rail.km(r["path"][-1], r["port"]["at"])
            if r["gaps"]:
                self.assertAlmostEqual(end, r["gaps"][0]["km"], delta=1)
            else:
                self.assertLess(end, rail.GAP_KM + 0.5)

    def test_other_basins_start_at_their_own_mine(self):
        mines = {f["id"]: f for f in read("resource_monitor/countries/RUS.json")}
        for r, asked in zip(self.data["routes"][len(rail.ROUTES):], rail.MORE):
            place = mines[asked["start"]]["location"]
            self.assertEqual(r["origin"]["at"], [place["lon"], place["lat"]])
            if r["line_status"] == "no_track":
                self.assertEqual((asked["port"], r["path"]), (None, []))
                continue
            said = {g["at"]: g["km"] for g in r["gaps"]}
            for name, end, at in ((r["origin"]["name_ko"], r["path"][0], r["origin"]["at"]), (f"{r['port']['name_ko']}항", r["path"][-1], r["port"]["at"])):
                gap = rail.km(end, at)
                self.assertTrue(abs(gap - said[name]) <= 1 if name in said else gap < rail.GAP_KM + 0.5, (r["key"], name, gap))

    def test_south_does_not_cross_to_crimea(self):
        for r in self.data["routes"]:
            self.assertFalse([p for p in r["path"] if 32 < p[0] < 36.7 and 44 < p[1] < 46.3])


class NewsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = read("resource_rail/news_v1.json")

    def test_items(self):
        keys = {"id", "title", "title_from", "title_ko", "outlet", "date", "url", "summary_ko", "topic", "commodities", "countries", "routes", "agency", "verified", "figures"}
        items = self.data["items"]
        self.assertEqual(self.data["topics"], TOPICS)
        self.assertEqual(len({n["id"] for n in items}), len(items))
        self.assertEqual(len({n["url"] for n in items}), len(items))
        for n in items:
            self.assertEqual(set(n), keys, n["id"])
            self.assertIn(n["title_from"], {"page", "url"})
            self.assertIn(n["topic"], TOPICS)
            self.assertTrue(n["routes"] and set(n["routes"]) <= {"east", "west", "south", "all", *(r["key"] for r in rail.MORE)})
            self.assertTrue(n["url"].startswith("https://"))
            self.assertTrue(n["date"] is None or re.fullmatch(r"\d{4}-\d\d-\d\d", n["date"]))

    def test_unopened_articles_carry_no_figures(self):
        for n in self.data["items"]:
            if not n["verified"]:
                self.assertEqual(n["figures"], [], n["id"])
                self.assertNotRegex(n["title_ko"] + n["summary_ko"], r"%|\d+(\.\d+)?\s*(달러|루블|만 톤|톤)", n["id"])
            for f in n["figures"]:
                self.assertEqual(set(f), {"label", "value", "unit", "as_of", "agency"})


if __name__ == "__main__":
    unittest.main()
