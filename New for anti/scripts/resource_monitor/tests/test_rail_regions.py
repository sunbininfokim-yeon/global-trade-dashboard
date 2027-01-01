import copy
import json
import re
import unittest

from test_rail_africa import DATA, read, rail  # first: it puts the scripts on the path
import rail_gauge
import rail_regions as regions

MODULE = (DATA.parents[1] / "resource-monitor-rail.js").read_text(encoding="utf-8")
NEWS_KEYS = {"id", "title", "title_from", "title_ko", "outlet", "date", "url", "summary_ko", "topic", "commodities", "countries", "routes", "agency", "verified", "figures"}
STATIONS = ("bra-trombetas", "kaz-uranium-aktau", "geo-chiatura-poti", "blr-rus-ust-luga", "mar-khouribga-casablanca", "tun-metlaoui-sfax", "gha-nsuta-takoradi",
            "nam-ariamsvlei-luderitz", "chl-andina-ventanas", "per-pillones-matarani", "vnm-lao-cai-hai-phong", "sau-jalamid-ras-al-khair")  # their only position is OpenStreetMap's, so it is not in our file


class RegionsTest(unittest.TestCase):
    """The rules test_rail_africa.py holds Africa to, for every other region."""

    @classmethod
    def setUpClass(cls):
        cls.sets = [(key, spec, regions.inputs(key), read(f"resource_rail/{key}_v1.json")) for key, spec in regions.REGIONS.items()]

    def test_input_passes_and_is_what_was_published(self):
        for key, spec, inputs, data in self.sets:
            self.assertEqual(rail.check(inputs, spec["routes"]), [], key)
            self.assertEqual([r["key"] for r in data["routes"]], [r["key"] for r in spec["routes"]])
            self.assertEqual((data["schema_version"], data["note_ko"], data["groups"]), ("resource_rail_v2", rail.NOTE, spec["groups"]))
            for r in data["routes"]:
                for k in ("owners", "funders", "missing"):
                    self.assertEqual(r[k], inputs["routes"][r["key"]][k], r["key"])
            self.assertEqual(read(f"resource_rail/{key}_news_v1.json"), inputs["news"])

    def test_check_uses_the_routes_it_is_given(self):
        _, spec, inputs, _ = self.sets[0]
        self.assertTrue(rail.check(inputs))  # Africa's routes
        broken = copy.deepcopy(inputs)
        next(o for r in broken["routes"].values() for o in r["owners"] if o["share_pct"])["verified"] = False
        self.assertTrue(rail.check(broken, spec["routes"]))

    def test_places_are_the_published_ones(self):
        ports = {p["portid"]: p["coordinates"] for c in read("resource_ports_v1.json")["countries"] for p in c["ports"]}
        for _, spec, _, data in self.sets:
            facilities = rail.load_facilities({c for r in spec["routes"] for c in r["countries"]})
            for r, asked in zip(data["routes"], spec["routes"]):
                if r["origin"]["facility_id"]:
                    place = facilities[r["origin"]["facility_id"]]["location"]
                    self.assertEqual(r["origin"]["at"], [place["lon"], place["lat"]])
                else:  # cargo that starts at a port, a town or a station
                    self.assertIn(r["key"], ("pak-karachi-sahiwal", "pak-chn-khunjerab", "lao-chn-kunming", "uzb-rus-navoi", "tjk-uzb-coal", "chn-kgz-uzb", "aze-geo-poti",
                                              "zwe-gwanda-maputo", "nam-tsumeb-walvis-bay", "chl-teniente-ventanas", "per-cerro-callao", "mex-nacozari-guaymas", *STATIONS))
                    self.assertEqual(r["origin"]["at"] is None, r["key"] in STATIONS)
                    if r["key"] in STATIONS:
                        continue
                self.assertTrue(r["origin"]["source"], r["key"])
                if r["port"]["id"]:
                    self.assertEqual(r["port"]["at"], ports[r["port"]["id"]])
                else:  # a town from Natural Earth, or nothing at all
                    self.assertEqual(r["port"]["at"] is not None, "end_town" in asked, r["key"])

    def test_every_end_is_near_or_reported(self):
        for _, _, _, data in self.sets:
            for r in data["routes"]:
                if r["line_status"] == "no_track":
                    self.assertEqual((r["path"], r["km"], r["gaps"]), ([], None, []))
                    continue
                reported = {g["at"]: g["km"] for g in r["gaps"]}
                port = rail.port_label(r["port"]["id"], r["port"]["name_ko"])
                self.assertTrue(set(reported) <= {r["origin"]["name_ko"], port}, r["key"])
                for name, end, at in ((r["origin"]["name_ko"], r["path"][0], r["origin"]["at"]), (port, r["path"][-1], r["port"]["at"])):
                    gap = rail.km(end, at)
                    if name in reported:
                        self.assertAlmostEqual(gap, reported[name], delta=1)
                    else:
                        self.assertLess(gap, rail.GAP_KM + 0.5, r["key"])
                self.assertEqual(r["line_status"], "partial" if r["gaps"] else "drawn")

    def test_lines_stop_where_the_source_does(self):
        rows = {r["key"]: r for _, _, _, data in self.sets for r in data["routes"]}
        for key in ("chn-shuohuang", "chn-haoji", "mng-tavantolgoi-gantsmod", "rus-chn-tongjiang-iron", "mng-chn-khangi", "pak-chn-khunjerab", "lao-chn-kunming", "uzb-tkm-almalyk", "kgz-kara-keche", "chn-kgz-uzb", "ukr-pivdennyi", *STATIONS):
            self.assertEqual(rows[key]["line_status"], "no_track")
        # Not round by Beijing or by Rio's commuter lines.
        self.assertLess(rows["chn-daqin"]["path"][-1][0], 116)
        self.assertLess(rows["bra-minas-itaguai"]["path"][-1][0], -43.6)

    def test_index_answers_for_every_region(self):
        index = read("resource_rail/index.json")
        self.assertEqual(index, rail.index({k: read(f"resource_rail/{k}_v1.json") for k in rail.REGIONS}))
        self.assertEqual([b["key"] for b in index["bundles"]], ["russia_coal", *rail.REGIONS])
        keys = [r["key"] for b in index["bundles"] for r in read(f"resource_rail/{b['file']}")["routes"]]
        self.assertEqual(len(keys), len(set(keys)))

    def test_module_has_a_colour_and_a_name_for_everything(self):
        colours, goods = (re.search(rf"const {n} = \{{(.*?)\n?\s*\}};", MODULE, re.S).group(1) for n in ("COLOR", "COMMODITY"))
        for _, spec, inputs, data in self.sets:
            for group in spec["groups"]:
                self.assertRegex(colours, rf"(^|[\s,'])'?{re.escape(group)}'?: \[")
            for r in data["routes"]:
                self.assertIn(r["group"], spec["groups"])
                self.assertTrue(all(f"{c}: '" in goods for c in r["commodities"]))
                self.assertTrue(set(r["countries"]) <= set(inputs["country_names"]))

    def test_news(self):
        for _, spec, inputs, _ in self.sets:
            news, routes = inputs["news"], {r["key"] for r in spec["routes"]}
            self.assertEqual({k for n in news["items"] for k in n["routes"]}, routes)
            for field in ("id", "url"):
                self.assertEqual(len({n[field] for n in news["items"]}), len(news["items"]))
            for n in news["items"]:
                self.assertEqual(set(n), NEWS_KEYS, n["id"])
                self.assertIn(n["title_from"], {"page", "url"})
                self.assertIn(n["topic"], news["topics"])
                self.assertTrue(n["url"].startswith("https://"))
                self.assertTrue(n["date"] is None or re.fullmatch(r"\d{4}-\d\d-\d\d", n["date"]), n["id"])
                if not n["verified"]:
                    self.assertEqual(n["figures"], [], n["id"])
                    self.assertNotRegex(n["title_ko"] + n["summary_ko"], rail.FIGURE, n["id"])
                for f in n["figures"]:
                    self.assertEqual(set(f), {"label", "value", "unit", "as_of", "agency"})


class OsmTest(unittest.TestCase):
    """OpenStreetMap's lines: credited, licensed, and kept out of the other files."""

    @classmethod
    def setUpClass(cls):
        cls.files = [(read(f"resource_rail/{b['tracks']}"), b["file"]) for b in read("resource_rail/index.json")["bundles"] if "tracks" in b]
        cls.rows = [(key, t, {r["key"]: r for r in read(f"resource_rail/{base}")["routes"]}[key]) for osm, base in cls.files for key, t in osm["routes"].items()]

    def test_licence_and_credit(self):
        self.assertEqual(len(self.files), 10)
        for osm, _ in self.files:
            s = osm["source"]
            self.assertEqual((s["attribution"], s["license"]), ("© OpenStreetMap contributors", "ODbL 1.0"))
            self.assertIn("Open Database License", osm["notice"])
            self.assertTrue(osm["changes_ko"] and s["sha256"])
            for digest in s["sha256"].values():
                self.assertRegex(digest, r"^[0-9a-f]{64}$")
        self.assertIn("t.source.attribution", MODULE)
        self.assertIn("tracksOf(routes) ? `<span>${osm(tracksOf(routes))}", MODULE)  # on the map's legend

    def test_nothing_else_is_in_the_file_and_it_is_in_nothing_else(self):
        for key, t, r in self.rows:
            self.assertEqual(set(t) - {"more", "base_to"}, {"line_status", "km", "gaps", "railways", "adds_to_line", "base_from", "path"})
            self.assertTrue(r["path"] or not t["adds_to_line"], key)  # a whole line may also replace one drawn from Natural Earth
        for _, base in self.files:
            self.assertNotIn("OpenStreetMap", (DATA / "resource_rail" / base).read_text(encoding="utf-8"))

    def test_ends_are_near_or_reported(self):
        for key, t, r in self.rows:
            said = {g["at"]: g["km"] for g in t["gaps"]}
            if "more" in t:  # two pieces that stop on either side of a border
                gap = rail.km(t["path"][-1], t["more"][0])
                self.assertAlmostEqual(gap, said["국경 부근"], delta=1)
                for x, y in (t["path"][-1], t["more"][0]):  # the Amur bridge, not Khabarovsk
                    self.assertTrue(132.3 < x < 133 and 47.6 < y < 48.1, (key, x, y))
                self.assertLess(rail.km(t["path"][0], r["origin"]["at"]), rail.GAP_KM + 0.5)
                continue
            if "base_to" in t:  # a branch from the route's own line to the port
                self.assertLess(rail.km(t["path"][0], r["path"][t["base_to"]]), 0.1)
                self.assertEqual((t["base_from"], t["gaps"]), (0, []))
                self.assertLess(rail.km(t["path"][-1], r["port"]["at"]), rail.GAP_KM + 0.5, key)
                continue
            if t["adds_to_line"] and not t["railways"]:  # a branch: mine to the route's own line
                self.assertLess(rail.km(t["path"][-1], r["path"][t["base_from"]]), 0.1)
                gap, name = rail.km(t["path"][0], r["origin"]["at"]), r["origin"]["name_ko"]
                self.assertTrue(abs(gap - said[name]) <= 1 if name in said else gap < rail.GAP_KM + 0.5, (key, gap))
                self.assertTrue(gap < rail.km(r["path"][0], r["origin"]["at"]))
                continue
            begin = ("노선 중간", r["path"][-1]) if t["adds_to_line"] else (r["origin"]["name_ko"], r["origin"]["at"])
            for (name, at), end in ((begin, t["path"][0]), ((rail.port_label(r["port"]["id"], r["port"]["name_ko"]), r["port"]["at"]), t["path"][-1])):
                if at is None:  # no port on record: nothing to measure to
                    continue
                gap = rail.km(end, at)
                self.assertTrue(abs(gap - said[name]) <= 1 if name in said else gap < rail.GAP_KM + 0.5, (key, name, gap))

    def test_lines_stay_in_their_own_countries(self):
        """Aktau's line has a short cut through Uzbekistan in the tracks of all countries together."""
        rows = {key: t for key, t, _ in self.rows}
        self.assertGreater(max(y for _, y in rows["kaz-uranium-aktau"]["path"]), 48)
        self.assertLess(max(y for _, y in rows["uzb-tkm-almalyk"]["path"]), 42)

    def test_mines_with_a_railway_of_their_own(self):
        """These stand apart from the national network, which is the larger one."""
        rows = {key: t for key, t, _ in self.rows}
        for key, km in (("per-cuajone-ilo", 209), ("col-cerrejon", 153), ("gha-nsuta-takoradi", 61)):
            self.assertAlmostEqual(rows[key]["km"], km, delta=10)

    def test_no_line_jumps(self):
        """A long straight step would be a missing stretch drawn as if it were track."""
        for key, t, _ in self.rows:
            for line in (t["path"], t.get("more", [])):
                self.assertLess(max((rail.km(a, b) for a, b in zip(line, line[1:])), default=0), 120, key)


class GaugeTest(unittest.TestCase):
    def test_every_route_says_its_gauge(self):
        seen = set()
        for b in read("resource_rail/index.json")["bundles"]:
            data = read(f"resource_rail/{b['file']}")
            self.assertTrue(data["gauge_source"]["url"].startswith("https://"))
            if b["key"] == "haul":  # no railway, no gauge
                continue
            for r in data["routes"]:
                self.assertEqual(r["gauge"], {"mm": [1520], "note_ko": ""} if b["key"] == "russia_coal" else rail_gauge.gauge(r["key"]))
                self.assertTrue(r["gauge"]["mm"] and set(r["gauge"]["mm"]) <= {914, 1000, 1067, 1435, 1520, 1600, 1676}, r["key"])
                self.assertTrue(len(r["gauge"]["mm"]) == 1 or r["gauge"]["note_ko"], r["key"])
                seen.add(r["key"])
        self.assertEqual({k for k in rail_gauge.GAUGE if k not in seen}, set())

    def test_two_gauges_where_the_railways_meet(self):
        rows = {r["key"]: r for region in ("eurasia", "cis") for r in read(f"resource_rail/{region}_v1.json")["routes"]}
        for key, r in rows.items():
            other = {"PAK": 1676, "CHN": 1435, "LAO": 1435}  # Mongolia and the former Soviet Union: 1520
            self.assertEqual(set(r["gauge"]["mm"]), {other.get(c, 1520) for c in r["countries"]}, key)


if __name__ == "__main__":
    unittest.main()
