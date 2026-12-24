"""동북아 확인 자료(updates/northeast_asia.json)의 형식과 연결을 검사한다."""
import json
import math
import re
import unittest
from pathlib import Path

DATA = Path(__file__).resolve().parents[3] / "public" / "data"
MONITOR = DATA / "resource_monitor"
ISO = ("CHN", "JPN", "KOR", "TWN", "HKG")
SOURCE_KEYS = {"title", "publisher", "url", "date", "license_note"}


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


class NortheastAsiaUpdates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = load(MONITOR / "updates" / "northeast_asia.json")
        cls.facilities, cls.plants = {}, {}
        for iso in ISO:
            cls.facilities.update((r["id"], r) for r in load(MONITOR / "countries" / f"{iso}.json"))
            path = DATA / "power_plants" / "countries" / f"{iso}.json"
            cls.plants.update((r["id"], iso) for r in load(path))

    def check_source(self, source):
        self.assertEqual(set(source), SOURCE_KEYS)
        self.assertTrue(all(isinstance(v, str) and v for v in source.values()), source)
        self.assertTrue(source["url"].startswith("https://"))

    def check_value(self, value):
        self.assertIsInstance(value, (int, float))
        self.assertTrue(math.isfinite(value) and value > 0)

    def test_header(self):
        self.assertEqual(self.doc["schema_version"], "region_updates_v1")
        self.assertEqual(self.doc["region"], "northeast_asia")

    def test_facilities_link_to_existing_metal_sites(self):
        rows = self.doc["facilities"]
        self.assertLessEqual(len(rows), 30)
        self.assertEqual(len({r["id"] for r in rows}), len(rows))
        for r in rows:
            self.assertIn(r["id"], self.facilities)
            site = self.facilities[r["id"]]
            self.assertEqual(site["country_iso3"], r["iso3"])
            self.assertIn(site["facility_type"], ("metal_mine", "smelter"))

    def test_plants_link_to_existing_plants(self):
        rows = self.doc["power_plants"]
        self.assertEqual(len({r["id"] for r in rows}), len(rows))
        for r in rows:
            self.assertEqual(self.plants.get(r["id"]), r["iso3"])
            self.assertEqual(r["production"], [])  # 설비 용량을 생산량으로 쓰지 않는다
            self.assertTrue(set(r["fuel"]) <= {"coal", "gas", "oil"} and r["fuel"])

    def test_status_and_sources(self):
        for r in self.doc["facilities"] + self.doc["power_plants"]:
            self.assertIn(r["status"], ("operating", "development", "shut_in", "closed"))
            self.assertRegex(r["status_as_of"], r"^20\d\d-(0[1-9]|1[0-2])$")
            self.check_source(r["source"])

    def test_production_is_actual_and_labelled(self):
        for r in self.doc["facilities"]:
            seen = set()
            for p in r["production"]:
                self.check_value(p["value"])
                self.assertGreaterEqual(p["year"], 2023)
                self.assertLessEqual(p["year"], int(r["status_as_of"][:4]))
                self.assertIn(p["scope"], ("mine", "operator", "project"))
                self.assertTrue(p["unit"] and p["basis"])
                self.assertIsNone(re.search("할당|quota|계획|capacity", p["basis"], re.I))
                key = (p["commodity"], p["year"], p["reporting_period"])
                self.assertNotIn(key, seen)
                seen.add(key)
                if "source" in p:
                    self.check_source(p["source"])

    def test_no_overlap_with_published_production(self):
        for r in self.doc["facilities"]:
            have = {m.get("year") for m in self.facilities[r["id"]].get("metrics") or []
                    if m.get("kind") == "production"}
            self.assertFalse(have & {p["year"] for p in r["production"]}, r["id"])

    def test_power_fuel_fills_only_missing_country(self):
        existing = (DATA / "power_fuel_burn_v1.json").read_text(encoding="utf-8")
        self.assertEqual({r["iso3"] for r in self.doc["power_fuel"]}, {"HKG"})
        self.assertNotIn('"HKG"', existing)
        for r in self.doc["power_fuel"]:
            self.assertEqual(r["fuel"], "coal")  # 가스·석유는 합산 통계라 나눌 수 없다
            self.check_value(r["value"])
            self.assertTrue(r["unit"] and r["period"] and r["coverage"])
            self.check_source(r["source"])

    def test_not_confirmed_has_reasons_and_no_duplicates(self):
        confirmed = {r["id"] for r in self.doc["facilities"] + self.doc["power_plants"]}
        ids = [r["id"] for r in self.doc["not_confirmed"]]
        self.assertEqual(len(set(ids)), len(ids))
        for r in self.doc["not_confirmed"]:
            self.assertTrue(r["reason"])
            self.assertNotIn(r["id"], confirmed)
            if not r["id"].startswith("power_fuel:"):
                self.assertTrue(r["id"] in self.facilities or r["id"] in self.plants, r["id"])


if __name__ == "__main__":
    unittest.main()
