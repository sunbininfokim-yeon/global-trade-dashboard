"""Southeast Asia region updates: known ids, dated sources, no invented or zero-filled values."""
import json
import unittest

from build import encode
from fetch_gem import DATA

ROOT = DATA.parent
FILE = DATA / "updates/southeast_asia.json"
COUNTRIES = {"BRN", "KHM", "IDN", "LAO", "MYS", "MMR", "PHL", "SGP", "THA", "TLS", "VNM"}
PRODUCTION = {"commodity", "value", "unit", "year", "reporting_period", "basis", "scope"}
SOURCE = {"title", "publisher", "url", "date", "license_note"}

RESERVE = {"kind", "commodity", "value", "unit", "quantity", "grade", "category", "standard", "as_of", "basis", "scope"}
CATEGORIES = {"reserves": {"proven", "probable", "proven_probable"},
              "resources": {"measured", "indicated", "inferred", "measured_indicated", "indicated_inferred",
                            "measured_indicated_inferred", "unspecified"}}


def read(path):
    return json.loads((ROOT / path).read_bytes())


class SoutheastAsiaUpdateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(FILE.read_bytes())
        cls.sites = {f["id"]: iso for iso in COUNTRIES for f in read(f"resource_monitor/countries/{iso}.json")}
        cls.plants = {}
        for iso in COUNTRIES:
            raw = read(f"power_plants/countries/{iso}.json")
            rows = raw if isinstance(raw, list) else next(v for v in raw.values() if isinstance(v, list))
            cls.plants.update({p["id"]: iso for p in rows})
        cls.records = cls.data["facilities"] + cls.data["power_plants"]
        cls.by_id = {r["id"]: r for r in cls.records}

    def check_source(self, source):
        self.assertEqual(set(source), SOURCE)
        self.assertTrue(all(source.values()))
        self.assertTrue(source["url"].startswith("https://"))

    def values(self, uid, commodity, basis=""):
        return {p["year"]: p["value"] for p in self.by_id[uid]["production"]
                if p["commodity"] == commodity and basis in p["basis"]}

    def test_header_and_encoding(self):
        self.assertEqual((self.data["schema_version"], self.data["region"]), ("region_updates_v1", "southeast_asia"))
        self.assertEqual(FILE.read_bytes(), encode(FILE.name, self.data))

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
        for r in self.records:
            seen = set()
            for p in r["production"]:
                self.assertEqual(set(p) - {"source"}, PRODUCTION)
                self.assertGreater(p["value"], 0)
                self.assertGreaterEqual(p["year"], 2023)
                self.assertIn(p["scope"], {"mine", "operator", "project"})
                self.assertTrue(p["basis"] and p["unit"])
                self.assertRegex(p["reporting_period"], rf"^20\d\d-\d\d/{p['year']}-\d\d$")
                if "source" in p:
                    self.check_source(p["source"])
                key = (p["commodity"], p["year"], p["basis"])
                self.assertNotIn(key, seen)
                seen.add(key)

    def test_source_figures(self):
        self.assertEqual(self.values("icmm:ICMM08280", "copper"), {2023: 1660, 2024: 1800, 2025: 1015})
        self.assertEqual(self.values("icmm:ICMM08706", "copper", "정련 구리"), {2023: 212000, 2024: 335200, 2025: 207200})
        self.assertEqual(self.values("icmm:ICMM07983", "gold")[2025], 102758)
        self.assertEqual(self.values("icmm:ICMM08824", "nickel")[2023], 70728)
        self.assertEqual(self.values("icmm:ICMM13710", "gold")[2025], 98110)
        self.assertEqual((self.by_id["icmm:ICMM08937"]["iso3"], self.values("icmm:ICMM08937", "copper")),
                         ("IDN", {2024: 13902, 2025: 10454}))
        self.assertEqual(self.by_id["usgs:MYS0086"]["status"], "closed")
        self.assertEqual(self.by_id["icmm:ICMM13729"]["status"], "shut_in")

    def test_nickel_is_contained_metal(self):
        rows = [p for r in self.records for p in r["production"] if p["commodity"] == "nickel"]
        self.assertTrue(rows)
        for p in rows:
            self.assertIn("니켈 함유량", p["basis"])

    def test_company_totals_are_not_mine_values(self):
        for uid in ("usgs:MYS0067", "usgs:MYS0087", "gogpt:L100000405353"):
            for p in self.by_id[uid]["production"]:
                self.assertEqual(p["scope"], "operator")
                self.assertIn("회사 전체", p["basis"])

    def test_reserves_are_defined_and_not_mixed(self):
        found = {r["id"]: r["reserves"] for r in self.data["facilities"] if "reserves" in r}
        self.assertEqual(len(found), 10)
        for uid, rows in found.items():
            seen = set()
            for r in rows:
                self.assertEqual(set(r) - {"source"}, RESERVE)
                self.assertGreater(r["value"], 0)
                self.assertIn(r["quantity"], {"ore", "contained_metal"})
                self.assertIn(r["category"], CATEGORIES[r["kind"]])
                self.assertIn(r["scope"], {"mine", "project"})
                self.assertRegex(r["as_of"], r"^20\d\d-(0[1-9]|1[0-2])$")
                self.assertTrue(r["standard"] and r["basis"] and r["unit"])
                if "source" in r:
                    self.check_source(r["source"])
                if r["commodity"] == "nickel":
                    self.assertEqual(sum(k in r["basis"] for k in ("리모나이트", "사프로라이트")), 1)
                key = (r["kind"], r["commodity"], r["quantity"], r["category"], r["basis"])
                self.assertNotIn(key, seen, uid)
                seen.add(key)

    def test_reserve_source_figures(self):
        def value(uid, kind, commodity, quantity, basis=""):
            return [r["value"] for r in self.by_id[uid]["reserves"] if (r["kind"], r["commodity"], r["quantity"])
                    == (kind, commodity, quantity) and basis in r["basis"]]
        self.assertEqual(value("icmm:ICMM08280", "reserves", "copper", "contained_metal"), [24.2])
        self.assertEqual(value("icmm:ICMM07983", "reserves", "copper", "ore"), [777])
        self.assertEqual(value("icmm:ICMM08824", "reserves", "nickel", "ore", "사프로라이트"), [63.33, 28.13])
        self.assertEqual(value("icmm:ICMM08778", "reserves", "gold", "contained_metal"), [22.85])

    def test_power_fuel_is_plant_consumption(self):
        rows = self.data["power_fuel"]
        self.assertEqual(len(rows), 12)
        self.assertEqual(len(rows), len({(r["iso3"], r["fuel"], r["period"], r["coverage"]) for r in rows}))
        for r in rows:
            self.assertEqual(set(r), {"iso3", "fuel", "period", "value", "unit", "coverage", "source"})
            self.assertEqual(r["iso3"], "IDN")
            self.assertIn(r["fuel"], {"coal", "gas", "oil"})
            self.assertGreater(r["value"], 0)
            self.assertIn("전체가 아님", r["coverage"])
            self.check_source(r["source"])
        self.assertEqual({r["period"]: r["value"] for r in rows if r["fuel"] == "coal"},
                         {"2023": 69222936, "2024": 71719964, "2025": 78406414})

    def test_gaps_have_reasons(self):
        gaps = self.data["not_confirmed"]
        self.assertEqual(len(gaps), len({g["id"] for g in gaps}))
        for g in gaps:
            self.assertEqual(set(g), {"id", "reason"})
            self.assertIn(g["id"], self.sites.keys() | self.plants.keys())
            self.assertEqual(g["id"] in self.by_id, g["reason"].startswith("생산량:"), g["id"])


if __name__ == "__main__":
    unittest.main()
