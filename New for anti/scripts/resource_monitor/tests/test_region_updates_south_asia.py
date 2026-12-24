"""South Asia region updates: known ids, dated sources, no invented or zero-filled values."""
import json
import unittest

from fetch_gem import DATA
from regional import SOUTH_ASIA

ROOT = DATA.parent
PRODUCTION = {"commodity", "value", "unit", "year", "reporting_period", "basis", "scope"}
SOURCE = {"title", "publisher", "url", "date", "license_note"}


def read(path):
    return json.loads((ROOT / path).read_bytes())


class SouthAsiaUpdateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = read("resource_monitor/updates/south_asia.json")
        cls.sites = {f["id"]: iso for iso in SOUTH_ASIA for f in read(f"resource_monitor/countries/{iso}.json")}
        cls.metals = {i for i in cls.sites if i.startswith("icmm:")}
        cls.plants = {}
        for iso in SOUTH_ASIA:
            path = f"power_plants/countries/{iso}.json"
            if (ROOT / path).exists():
                raw = read(path)
                rows = raw if isinstance(raw, list) else next(v for v in raw.values() if isinstance(v, list))
                cls.plants.update({p["id"]: iso for p in rows})

    def check_source(self, source):
        self.assertEqual(set(source), SOURCE)
        self.assertTrue(all(source.values()))
        self.assertTrue(source["url"].startswith("https://"))
        # CEA/NPP need prior permission; the coal ministry forbids reproduction.
        for blocked in ("cea.nic.in", "npp.gov.in", "coal.gov.in", "coal.nic.in"):
            self.assertNotIn(blocked, source["url"])

    def test_header(self):
        self.assertEqual((self.data["schema_version"], self.data["region"]), ("region_updates_v1", "south_asia"))

    def test_records_match_existing_ids(self):
        for key, known in (("facilities", self.sites), ("power_plants", self.plants)):
            rows = self.data[key]
            self.assertEqual(len(rows), len({r["id"] for r in rows}))
            for r in rows:
                self.assertEqual(known[r["id"]], r["iso3"], r["id"])
                self.assertIn(r["status"], {"operating", "development", "shut_in", "closed"})
                self.assertRegex(r["status_as_of"], r"^20\d\d-(0[1-9]|1[0-2])$")
                self.check_source(r["source"])

    def test_production_is_dated_defined_and_never_zero(self):
        for r in self.data["facilities"] + self.data["power_plants"]:
            seen = set()
            for p in r["production"]:
                self.assertEqual(set(p) - {"source"}, PRODUCTION)
                self.assertGreater(p["value"], 0)
                self.assertGreaterEqual(p["year"], 2023)
                self.assertIn(p["scope"], {"mine", "operator", "project"})
                self.assertTrue(p["basis"] and p["unit"])
                self.assertIn(str(p["year"]), p["reporting_period"])
                if r["iso3"] == "IND":
                    self.assertTrue(p["reporting_period"].startswith(f"{p['year'] - 1}-04/{p['year']}-03"))
                if "source" in p:
                    self.check_source(p["source"])
                key = (p["commodity"], p["year"], p["basis"])
                self.assertNotIn(key, seen)
                seen.add(key)

    def test_source_figures(self):
        rows = {r["id"]: r for r in self.data["facilities"] + self.data["power_plants"]}
        def value(i, commodity, year):
            return [p["value"] for p in rows[i]["production"] if (p["commodity"], p["year"]) == (commodity, year)]
        self.assertEqual(value("icmm:ICMM08714", "zinc", 2026), [534])
        self.assertEqual(value("icmm:ICMM07257", "copper ore", 2026), [2425])
        self.assertEqual(value("icmm:ICMM08355", "aluminum", 2025), [1830])
        self.assertEqual(value("gcpt:L100000102371", "electricity", 2025), [36506])
        self.assertEqual(rows["icmm:ICMM08892"]["status"], "shut_in")
        self.assertEqual(rows["icmm:ICMM08921"]["status"], "closed")

    def test_power_fuel_is_consumption(self):
        for r in self.data["power_fuel"]:
            self.assertIn(r["iso3"], SOUTH_ASIA)
            self.assertIn(r["fuel"], {"coal", "gas", "oil"})
            self.assertGreater(r["value"], 0)
            self.assertTrue(r["period"] and r["unit"] and r["coverage"])
            self.check_source(r["source"])

    def test_every_metal_site_is_answered(self):
        gaps = self.data["not_confirmed"]
        self.assertEqual(len(gaps), len({g["id"] for g in gaps}))
        for g in gaps:
            self.assertTrue(g["reason"])
            self.assertIn(g["id"], self.sites.keys() | self.plants.keys())
        done = {r["id"] for r in self.data["facilities"]}
        self.assertEqual(len(self.metals), 37)
        self.assertEqual(self.metals - done - {g["id"] for g in gaps}, set())
        for g in gaps:
            if g["id"] in done:
                self.assertTrue(g["reason"].startswith("생산량:"), g["id"])


if __name__ == "__main__":
    unittest.main()
