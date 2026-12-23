"""South Asia: exact additions, source marks, fiscal years and honest gaps."""
from collections import Counter
import json
import unittest

from fetch_gem import BUILD_SOURCES, DATA
import refresh_south_asia
from regional import GEM_PENDING, REGIONAL_TYPES, SOUTH_ASIA
from south_asia import HISTORY_LINKS, YEARBOOK_LINKS

ROOT = DATA.parent


def read(path):
    return json.loads((ROOT / path).read_bytes())


class SouthAsiaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sites = {f["id"]: f for iso in SOUTH_ASIA for f in read(f"resource_monitor/countries/{iso}.json")}
        cls.summary = read("resource_monitor/country_summary.json")

    def test_scope_and_pending_detail(self):
        self.assertEqual(SOUTH_ASIA, ("IND", "PAK", "BGD", "LKA", "NPL", "BTN", "AFG"))
        self.assertIn("south_asia", GEM_PENDING)
        self.assertEqual(REGIONAL_TYPES["south_asia"], [])
        for f in self.sites.values():
            if f["id"].startswith("gem-"):
                self.assertNotIn("detail", f)
        countries = read("resource_monitor/audit/geo_check_report.json")["south_asia"]["countries"]
        self.assertEqual({v["status"] for v in countries.values()}, {"gem_detail_pending"})

    def test_facilities_and_open_locations(self):
        self.assertEqual(Counter(f["facility_type"] for f in self.sites.values()), {
            "coal_mine": 621, "ore_mine": 272, "steel_plant": 131, "oil_gas_field": 63, "oil_refinery": 30,
            "metal_mine": 20, "smelter": 15, "processing_plant": 2})
        self.assertEqual(Counter(f["country_iso3"] for f in self.sites.values() if f["geo_check"] is None),
                         {"PAK": 13, "IND": 3, "BGD": 3})
        self.assertEqual([f["country_iso3"] for f in self.sites.values() if f["geo_check"] == "mismatch"], ["BTN"])

    def test_refinery_capacity_is_not_output(self):
        plants = [f for f in self.sites.values() if f["facility_type"] == "oil_refinery"]
        self.assertEqual(Counter(f["country_iso3"] for f in plants), {"IND": 22, "PAK": 5, "BGD": 1, "LKA": 1, "AFG": 1})
        for f in plants:
            self.assertEqual([m["kind"] for m in f["metrics"]], ["capacity"])
            self.assertIsNone(f["detail"]["owner_as_of"])
            self.assertIsNone(f["operator"])
            self.assertTrue(all(o["share_pct"] is None for o in f["owners"] or []))
            self.assertIn("ct_owner_" + f["id"][3:], BUILD_SOURCES)

    def test_source_marks(self):
        ind = self.summary["IND"]
        mark, = ind["rare_earths"]["not_published"]
        self.assertEqual((mark["raw"], mark["meaning"], mark["kind"], mark["year"]), ("NA", "not_available", "reserves", 2025))
        self.assertNotIn("value", mark)
        self.assertEqual(ind["rare_earths"]["reserves"], [])
        self.assertEqual({m["year"] for m in ind["uranium_ore"]["production"]}, {2020, 2021})
        self.assertEqual({m["year"] for m in ind["uranium_ore"]["source_estimates"]}, {2022, 2023, 2024})
        self.assertEqual(self.summary["BGD"]["steel"]["production"], [])
        self.assertEqual(len(self.summary["BGD"]["steel"]["source_estimates"]), 5)
        self.assertEqual({v["status"] for k, v in self.summary["NPL"].items() if k not in ("lead", "zinc")}, {"none_in_source"})

    def test_links(self):
        self.assertEqual((len(YEARBOOK_LINKS), len(HISTORY_LINKS)), (33, 10))
        refs = {r["id"]: r for iso in SOUTH_ASIA for p in self.summary[iso].values() for r in p["facility_refs"]}
        for uid, (label, code, name) in YEARBOOK_LINKS.items():
            self.assertEqual((refs[uid]["name"], refs[uid]["linked_id"]), (label, "icmm:ICMM" + code))
            self.assertEqual(self.sites["icmm:ICMM" + code]["name"], name)
        for uid in ("IND0812", "IND0574", "IND0362", "IND0358"):
            self.assertIsNone(refs[uid]["linked_id"])

    def test_company_years_are_fiscal(self):
        rows = [m for f in self.sites.values() for m in f["metrics"] if m.get("source_key") == "jasansky"]
        self.assertEqual(len(rows), 124)
        self.assertEqual({m["reporting_period"] for m in rows}, {"April-March"})
        # Weights that the database calculated from ore grades never reach the site.
        agucha = self.sites["icmm:ICMM08714"]["metrics"]
        self.assertEqual({m["year"] for m in agucha}, {2017, 2018, 2019})

    def test_energy(self):
        annual, monthly = (read(f"energy_production/{n}_v1.json")["countries"] for n in ("national", "monthly"))
        self.assertEqual({iso: len(monthly[iso]) for iso in SOUTH_ASIA},
                         dict(IND=224, PAK=320, BGD=308, LKA=272, NPL=272, BTN=272, AFG=272))
        # The earlier Indian months are IEA figures, which are not republished.
        self.assertEqual(min(monthly["IND"]), "2008-01")
        self.assertEqual([r["year"] for r in annual["IND"]["oil"]["production"]], list(range(2000, 2026)))
        self.assertEqual({r["year"] for r in annual["PAK"]["gas"]["production"]}, set(range(2000, 2026)) - {2014, 2015, 2018})
        self.assertEqual(annual["AFG"]["gas"]["production"][-1]["year"], 2020)
        zero = annual["LKA"]["coal"]["production"][-1]
        self.assertEqual((zero["value"], zero["raw"]), (0, "0"))

    def test_drilling_and_ngpl(self):
        refresh_south_asia.validate_public()
        self.assertEqual(read("wells/south_asia/index.json")["shards"], {"IND/ihfc.json": 6})
        ngpl = read("energy_production/south_asia_monthly_v1.json")["ngpl"]["countries"]
        self.assertEqual((min(ngpl["IND"]), max(ngpl["IND"]), max(ngpl["PAK"])), ("2008-01", "2019-12", "2016-12"))


if __name__ == "__main__":
    unittest.main()
