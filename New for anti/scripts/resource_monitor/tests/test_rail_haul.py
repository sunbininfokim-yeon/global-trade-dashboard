import json
import unittest

from test_rail_africa import DATA, read, rail  # first: it puts the scripts on the path
import rail_haul as haul

INPUTS = json.loads((DATA.parents[1] / "scripts/resource_monitor/rail_haul_inputs.json").read_text(encoding="utf-8"))
MODULE = (DATA.parents[1] / "resource-monitor-rail.js").read_text(encoding="utf-8")


class HaulTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = read("resource_rail/haul_v1.json")
        cls.links = read("resource_rail/links_v1.json")
        cls.railways = {r["key"]: r for b in read("resource_rail/index.json")["bundles"] if b["key"] != "haul" for r in read(f"resource_rail/{b['file']}")["routes"]}

    def test_input_passes_and_is_what_was_published(self):
        self.assertEqual(rail.check(INPUTS, INPUTS["list"]), [])
        self.assertEqual([r["key"] for r in self.data["routes"]], [r["key"] for r in INPUTS["list"]])
        self.assertEqual(read("resource_rail/haul_news_v1.json"), INPUTS["news"])
        self.assertEqual({k for n in INPUTS["news"]["items"] for k in n["routes"]}, {r["key"] for r in INPUTS["list"]})
        for n in INPUTS["news"]["items"]:
            self.assertFalse(n["verified"])
            self.assertNotRegex(n["title_ko"] + n["summary_ko"], rail.FIGURE)

    def test_legs_follow_on_and_end_at_the_port(self):
        for r in self.data["routes"]:
            self.assertEqual((r["gauge"], r["path"]), (None, []))
            if r["legs"][0].get("to_end_of"):
                self.assertIn(r["legs"][0]["to_end_of"], self.railways)
                self.assertEqual(r["legs"][0]["path"], [])
                continue
            self.assertLess(rail.km(r["legs"][0]["path"][0], r["origin"]["at"]), 0.2)
            self.assertLess(rail.km(r["legs"][-1]["path"][-1], r["port"]["at"]), 1.1)
            for a, b in zip(r["legs"], r["legs"][1:]):
                self.assertLess(rail.km(a["path"][-1], b["path"][0]), 0.2, r["key"])
            for leg in r["legs"]:
                self.assertIn(leg["mode"], haul.MODES)
                if leg["mode"] != "barge":
                    self.assertEqual(len(leg["path"]), 2)  # never the shape of a road

    def test_rivers_run_down_to_the_sea(self):
        rows = {r["key"]: r for r in self.data["routes"]}
        self.assertGreater(len(rows["bra-corumba-paraguay"]["legs"][1]["path"]), 200)
        self.assertGreater(rows["idn-tuhup-barito"]["legs"][1]["km"], 400)

    def test_connections_name_a_route_and_a_source(self):
        for key, c in self.links["connect"].items():
            self.assertIn(key, self.railways)
            self.assertIn(c["mode"], haul.MODES)
            self.assertIn(c["end"], ("origin", "port", "all"))
            self.assertTrue(c["source_url"].startswith("https://") and c["note_ko"])
            self.assertNotRegex(c["note_ko"], rail.FIGURE)

    def test_module_knows_every_mode(self):
        for mode, ko in haul.MODES.items():
            self.assertIn(f"{mode}: '{ko}'", MODULE)


if __name__ == "__main__":
    unittest.main()
