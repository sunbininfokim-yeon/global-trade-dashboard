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
            self.assertLessEqual(len(data["facilities"]), 30)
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
