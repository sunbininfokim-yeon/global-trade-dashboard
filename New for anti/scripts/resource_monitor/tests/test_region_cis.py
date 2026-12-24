"""updates/cis.json: confirmed facts only, for the twelve CIS-region countries."""
import json
import re
import unittest

from fetch_gem import DATA

ISO = {"KAZ", "UZB", "TKM", "AZE", "KGZ", "TJK", "ARM", "GEO", "MDA", "BLR", "UKR", "MNG"}
SOURCE = {"title", "publisher", "url", "date", "license_note"}


def read(path):
    return json.loads(path.read_bytes())


class RegionCisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = read(DATA / "updates" / "cis.json")
        cls.sites = {f["id"]: iso for iso in ISO for f in read(DATA / "countries" / f"{iso}.json")}
        plants = DATA.parent / "power_plants" / "countries"
        cls.plants = {p["id"]: iso for iso in ISO if (plants / f"{iso}.json").exists() for p in read(plants / f"{iso}.json")}

    def check_source(self, source):
        self.assertEqual(SOURCE, set(source))
        self.assertTrue(all(source.values()))
        self.assertTrue(source["url"].startswith("https://"))

    def test_shape(self):
        self.assertEqual(["schema_version", "region", "facilities", "power_plants", "power_fuel", "not_confirmed"], list(self.doc))
        self.assertEqual(("region_updates_v1", "cis"), (self.doc["schema_version"], self.doc["region"]))

    def test_records_match_existing_ids_and_countries(self):
        for key, known in (("facilities", self.sites), ("power_plants", self.plants)):
            ids = [r["id"] for r in self.doc[key]]
            self.assertEqual(len(ids), len(set(ids)))
            for r in self.doc[key]:
                with self.subTest(id=r["id"]):
                    self.assertEqual(known.get(r["id"]), r["iso3"])
                    self.assertIn(r["status"], {"operating", "development", "shut_in", "closed"})
                    self.assertRegex(r["status_as_of"], r"^20\d\d-(0[1-9]|1[0-2])$")
                    self.check_source(r["source"])

    def test_production_is_defined_positive_and_recent(self):
        for r in self.doc["facilities"] + self.doc["power_plants"]:
            keys = [(p["commodity"], p["year"], p["reporting_period"]) for p in r["production"]]
            self.assertEqual(len(keys), len(set(keys)))
            for p in r["production"]:
                with self.subTest(id=r["id"], commodity=p["commodity"], year=p["year"]):
                    self.assertGreater(p["value"], 0)
                    self.assertTrue(2023 <= p["year"] <= 2025)
                    self.assertTrue(p["unit"] and p["basis"])
                    self.assertIn(p["scope"], {"mine", "operator", "project"})

    def test_company_totals_are_not_mine_output(self):
        got = {r["id"]: r["production"] for r in self.doc["facilities"]}
        # Muruntau, Zarmitan and the Kazzinc mines publish company totals only.
        for n in ("07001", "07028", "06900", "08377", "08378", "08380", "05950"):
            self.assertEqual([], got[f"icmm:ICMM{n}"])
        self.assertEqual({"operator"}, {p["scope"] for p in got["icmm:ICMM13285"]})

    def test_power_fuel_is_national_consumption(self):
        rows = {(r["iso3"], r["fuel"], r["period"]): r for r in self.doc["power_fuel"]}
        self.assertEqual(len(rows), len(self.doc["power_fuel"]))
        for r in rows.values():
            self.assertIn(r["iso3"], ISO)
            self.assertGreater(r["value"], 0)
            self.assertIn(r["unit"], {"thousand tonnes", "million m3"})
            self.assertTrue(r["coverage"])
            self.check_source(r["source"])
        self.assertAlmostEqual(33883.488 + 19353.611 + 2706.067, rows["KAZ", "coal", "2025"]["value"], 2)
        self.assertEqual(592.5, rows["GEO", "gas", "2024"]["value"])
        self.assertEqual(5725.8, rows["AZE", "gas", "2025"]["value"])

    def test_every_metal_site_is_answered(self):
        confirmed = {r["id"] for r in self.doc["facilities"] + self.doc["power_plants"]}
        missing = set()
        for r in self.doc["not_confirmed"]:
            self.assertEqual({"id", "reason"}, set(r))
            self.assertIn(r["id"], self.sites.keys() | self.plants.keys())
            # A confirmed site may appear only for its missing output.
            self.assertEqual(r["id"] in confirmed, r["reason"].startswith("생산량: "), r["id"])
            missing.add(r["id"])
        metal = {i for i in self.sites if re.match(r"icmm:", i)}
        self.assertEqual(68, len(metal))
        self.assertEqual(set(), metal - confirmed - missing)


if __name__ == "__main__":
    unittest.main()
