"""Updates for the five southern regions keep the shared region_updates_v1 format."""
from collections import Counter
import json
import re
import unittest

from build import encode
from fetch_gem import DATA
import regional

SCOPES = {"latin_america": regional.LATAM, "oceania": regional.OCEANIA, "africa": regional.AFRICA,
          "russia": regional.RUSSIA, "mena": regional.MENA + regional.SAUDI_ARABIA}
FILES = {name: DATA / f"updates/{name}.json" for name in SCOPES}
KEYS = {"schema_version", "region", "facilities", "power_plants", "power_fuel", "not_confirmed"}


class RegionSouthTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {name: json.loads(path.read_bytes()) for name, path in FILES.items() if path.exists()}
        cls.known = {f["id"]: f["country_iso3"] for path in (DATA / "countries").glob("*.json")
                     for f in json.loads(path.read_bytes())}
        cls.plants = {f["id"]: path.stem for path in (DATA.parent / "power_plants/countries").glob("*.json")
                      for f in json.loads(path.read_bytes())}

    def test_format(self):
        self.assertTrue(self.rows)
        for name, data in self.rows.items():
            self.assertEqual(FILES[name].read_bytes(), encode(f"{name}.json", data))
            self.assertEqual(set(data), KEYS)
            self.assertEqual((data["schema_version"], data["region"]), ("region_updates_v1", name))

    def test_facilities(self):
        for name, data in self.rows.items():
            self.assertLessEqual(len(data["facilities"]), 50)
            for group, known in (("facilities", self.known), ("power_plants", self.plants)):
                counts = Counter(f["id"] for f in data[group])
                self.assertEqual([k for k, n in counts.items() if n > 1], [], name)
                for f in data[group]:
                    self.assertEqual(known[f["id"]], f["iso3"], f["id"])
                    self.assertIn(f["iso3"], SCOPES[name])
                    self.assertIn(f["status"], ("operating", "development", "shut_in", "closed"))
                    self.assertRegex(f["status_as_of"], r"^20\d\d-(0[1-9]|1[0-2])$")
                    self.check_source(f["source"])
                    for m in f["production"]:
                        self.assertGreater(m["value"], 0, f["id"])
                        self.assertGreaterEqual(m["year"], 2023)
                        self.assertTrue(m["unit"] and m["basis"] and m["commodity"])
                        self.assertIn(m["scope"], ("mine", "operator", "project"))

    def test_reserves(self):
        # Codelco publishes totals only, without a class.
        reserves = {"proven", "probable", "proven_probable", "unspecified"}
        resources = {"measured", "indicated", "inferred", "measured_indicated",
                     "measured_indicated_inferred", "unspecified"}
        for name, data in self.rows.items():
            for f in data["facilities"]:
                keys = Counter()
                for m in f.get("reserves", ()):
                    self.assertIn(m["category"], {"reserves": reserves, "resources": resources}[m["kind"]], f["id"])
                    self.assertIn(m["quantity"], ("ore", "contained_metal"))
                    self.assertIn(m["standard"], ("JORC", "NI 43-101", "S-K 1300", "SAMREC", "GB/T 17766-2020", "Ley 20.235"))
                    self.assertRegex(m["as_of"], r"^20\d\d-(0[1-9]|1[0-2])$")
                    self.assertTrue(m["basis"] and m["commodity"] and m["unit"])
                    self.assertGreater(m["value"], 0)
                    self.assertIn(m["scope"], ("mine", "project"))
                    if m["quantity"] == "contained_metal":
                        self.assertIsNone(m["grade"])
                    self.check_source(m["source"])
                    keys[m["kind"], m["category"], m["quantity"], m["commodity"], m["basis"], m["as_of"]] += 1
                self.assertTrue(all(n == 1 for n in keys.values()), (f["id"], keys))

    def test_reserve_totals(self):
        """Published totals match proven plus probable within the source's rounding."""
        for name, data in self.rows.items():
            for f in data["facilities"]:
                rows = {(m["basis"], m["commodity"], m["category"]): m["value"]
                        for m in f.get("reserves", ()) if m["quantity"] == "ore" and m["kind"] == "reserves"}
                for (basis, commodity, category), total in rows.items():
                    parts = [rows.get((basis, commodity, c)) for c in ("proven", "probable")]
                    if category == "proven_probable" and None not in parts:
                        self.assertLess(abs(sum(parts) - total) / total, 0.07, (f["id"], commodity))

    def test_same_value_is_not_given_to_two_facilities(self):
        for name, data in self.rows.items():
            seen = {}
            for f in data["facilities"]:
                for m in f["production"]:
                    key = (f["iso3"], m["commodity"], m["value"], m["year"], f["source"]["url"])
                    self.assertEqual(seen.setdefault(key, f["id"]), f["id"], key)

    def test_power_fuel(self):
        national = set(json.loads((DATA.parent / "fuel_consumption_v1.json").read_bytes())["countries"])
        for name, data in self.rows.items():
            keys = Counter((f["iso3"], f["fuel"], f["period"]) for f in data["power_fuel"])
            self.assertTrue(all(n == 1 for n in keys.values()))
            for f in data["power_fuel"]:
                self.assertIn(f["iso3"], SCOPES[name])
                self.assertIn(f["fuel"], ("coal", "gas", "oil"))
                self.assertGreater(f["value"], 0)
                self.check_source(f["source"])
                if f["coverage"].startswith("국가 전체 소비"):
                    self.assertNotIn(f["iso3"], national)
                    self.assertIn("발전용만의 값이 아님", f["coverage"])
                else:
                    self.assertTrue(f["coverage"].startswith("발전용"), f["coverage"])

    def test_not_confirmed(self):
        for data in self.rows.values():
            for f in data["not_confirmed"]:
                self.assertTrue(f["reason"])
                self.assertTrue(f["id"] in self.known or f["id"] in self.plants or re.fullmatch("[A-Z]{3}", f["id"]), f["id"])

    def check_source(self, source):
        self.assertTrue(source["url"].startswith("https://"))
        self.assertTrue(all(source[k] for k in ("title", "publisher", "date", "license_note")))


if __name__ == "__main__":
    unittest.main()
