"""Published power plant files: scope, units, estimates that stay out and the page's rules."""
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import re
import sys
import unittest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

import build_power_plants as pp

UI = HERE.parents[1]


class PublishedFiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = pp.load()
        cls.index = cls.files["index.json"]
        cls.plants = {p["id"]: (k[10:-5], p) for k, v in cls.files.items() if k.startswith("countries/") for p in v}
        cls.units = [(p, u) for _, p in cls.plants.values() for u in p["units"]]

    def test_files_are_consistent_and_current(self):
        pp.validate(self.files)
        for name, obj in self.files.items():
            self.assertEqual((pp.DATA / name).read_bytes(), pp.encode(name, obj), name)

    def test_only_operating_and_construction(self):
        self.assertEqual(Counter((p["id"][:4] == "gcpt", u["status"]) for p, u in self.units), {
            (True, "operating"): 6591, (True, "construction"): 474, (False, "operating"): 9777, (False, "construction"): 637})
        self.assertEqual(self.index["left_out_units"]["gcpt"]["retired"], 3212)

    def test_no_consumption_or_estimate_is_published(self):
        allowed = {"id", "name", "category", "families", "mw", "status", "year", "retire", "chp", *pp.PLANT_FIELDS}
        self.assertLessEqual({k for _, u in self.units for k in u}, allowed)
        words = ("co2", "capacity_factor", "heat_rate", "consumption", "generation", "twh")
        self.assertFalse([k for _, p in self.plants.values() for k in p if any(w in k.lower() for w in words)])
        self.assertTrue(any(p.get("owner_imputed") for _, p in self.plants.values()))

    def test_no_other_energy(self):
        self.assertEqual({u["category"] for _, u in self.units}, set(pp.CATEGORIES))
        for p, u in self.units:
            fuel = u.get("fuel") or p.get("fuel")
            if fuel:
                heads = {x.split(":")[0] for x in fuel.split(", ")}
                self.assertTrue({"fossil gas", "fossil liquids", "industrial by-product"} & heads or u["category"] == "other", fuel)
        self.assertEqual(sum(u["category"] == "other" for _, u in self.units), 6)

    def test_kept_apart_from_facilities(self):
        manifest = (pp.PUBLIC / "resource_monitor/manifest.json").read_text()
        self.assertNotIn("power_plants", manifest)
        self.assertFalse(set(self.index["countries"]) - {k[10:-5] for k in self.files if k != "index.json"})

    def test_known_plants(self):
        iso, p = self.plants["gcpt:L100000103457"]
        self.assertEqual((iso, p["name_local"], [u["mw"] for u in p["units"]]), ("KOR", "강릉 안인", [1040, 1040]))
        self.assertEqual(self.index["countries"]["KOR"]["coal"], {"operating": {"mw": 41745, "units": 81, "plants": 25}})
        # One source row is a whole expansion phase, not a single turbine.
        self.assertEqual(max(u["mw"] for _, u in self.units), 3200)

    def test_units_closed_after_the_release_stay_out(self):
        """Operators announced these closures. The plants keep their other units."""
        listed = self.index["retired_after_release"]
        self.assertEqual({r["id"]: {k: v for k, v in r.items() if k != "id"} for r in listed}, pp.RETIRED)
        self.assertFalse({u["id"] for _, u in self.units} & pp.RETIRED.keys())
        for r in listed:
            self.assertRegex(r["retired"], r"^20\d\d-(0[1-9]|1[0-2])$")
            self.assertTrue(r["source"].startswith("https://"))
            self.assertIn(r["plant"], self.plants)
        for plant, names, mw in (("gogpt:L100000405145", ["New 1", "New 2", "New 3"], 1950), ("gogpt:L100000405186", ["2", "3", "4"], 3000)):
            units = self.plants[plant][1]["units"]
            self.assertEqual(([u["name"] for u in units], sum(u["mw"] for u in units)), (names, mw))

    def test_points_that_miss_the_country_are_flagged_and_kept(self):
        flagged = [p for _, p in self.plants.values() if p.get("geo_check") == "mismatch"]
        self.assertEqual(len(flagged), self.index["geo_check"]["mismatch"])
        self.assertTrue(all(p["map_id"] and p["lat"] and p["lon"] for p in flagged))

    def test_tampering_stops(self):
        for change in (lambda f: f["countries/KOR.json"][0]["units"][0].update(mw=0),
                       lambda f: f["countries/KOR.json"][0]["units"][0].update(status="retired"),
                       lambda f: f["countries/KOR.json"].pop(),
                       lambda f: f["countries/KOR.json"].append(f["countries/KOR.json"][0]),
                       lambda f: f.pop("countries/KOR.json")):
            files = {k: deepcopy(v) if k in ("countries/KOR.json", "index.json") else v for k, v in self.files.items()}
            change(files)
            with self.assertRaises(ValueError):
                pp.validate(files)


class Rules(unittest.TestCase):
    def test_fuel_families(self):
        self.assertEqual(pp.category(pp.families("fossil gas: natural gas, fossil gas: LNG")), "gas")
        self.assertEqual(pp.category(pp.families("industrial by-product: blast furnace gas")), "byproduct")
        self.assertEqual(pp.category(pp.families("fossil gas: natural gas, fossil liquids: diesel")), "multi")
        self.assertEqual(pp.category(pp.families("other: other")), "other")
        for fuel in ("nuclear: uranium", "bioenergy: unknown"):
            with self.assertRaises(ValueError):
                pp.category(pp.families(fuel))

    def test_imputed_shares_are_dropped(self):
        self.assertEqual(pp.names_only("A Co [50%]; B Co [50.0%]"), "A Co; B Co")

    def test_plant_point_is_a_source_point(self):
        base = dict(plant="L1", plant_name="P", name_local=None, region=None, place=None, iso3="KOR", url=pp.WIKI + "P", status="operating",
                    category="gas", year=2000, name="1", owner="A")
        units = [dict(base, id="1", mw=100, lon=1, lat=1, accuracy="approximate"), dict(base, id="2", mw=50, lon=2, lat=2, accuracy="exact"),
                 dict(base, id="3", mw=60, lon=3, lat=3, accuracy="exact", owner="B")]
        plant = pp.group("gogpt", units)
        self.assertEqual((plant["lon"], plant["accuracy"], plant["points"]), (3, "exact", 3))
        self.assertNotIn("owner", plant)
        self.assertEqual([u["owner"] for u in plant["units"]], ["A", "A", "B"])

    def test_page_reads_reported_fuel_use_only(self):
        """The fuel file also holds an outlook. The page must not touch it, and the parts it shows must exist."""
        code = (UI / "resource-monitor-power.js").read_text()
        self.assertIn("series?.actual", code)
        self.assertIsNone(re.search(r"\.(months\b(?!\.)|outlook|point\b|normal\b|lo\b|hi\b)", code))
        burn = json.loads((pp.PUBLIC / "power_fuel_burn_v1.json").read_bytes())
        for iso, market in {**burn["markets"], **burn["eu_members"]}.items():
            self.assertTrue(market["scope"] and market["source"]["url"].startswith("https://"), iso)
            for fuel, series in market["fuels"].items():
                self.assertIn(series["unit"], ("tonne", "million_m3", "PJ"), (iso, fuel))
                periods = [r["period"] for r in series["actual"]]
                self.assertEqual(periods, sorted(set(periods)), (iso, fuel))
                self.assertTrue(all(r["value"] >= 0 for r in series["actual"]) and periods[-1] == series["actual_through"], (iso, fuel))
        total = json.loads((pp.PUBLIC / "fuel_consumption_v1.json").read_bytes())
        self.assertTrue(all(row[f]["pj"] >= 0 and row[f]["year"] for row in total["countries"].values() for f in ("coal", "gas", "oil") if f in row))

    def test_page_says_capacity_is_not_consumption(self):
        code = (UI / "resource-monitor-power.js").read_text()
        self.assertIn("설비 용량(MW)은 연료 소비량이 아닙니다", code)
        self.assertIn("0이 아님", code)


if __name__ == "__main__":
    unittest.main()
