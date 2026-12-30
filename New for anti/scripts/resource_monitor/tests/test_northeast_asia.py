"""China, Japan, South Korea, Taiwan and Hong Kong: stages, zeros and scope stay as the sources give them."""
from collections import Counter
import json
import unittest

from fetch_gem import DATA, HERE
from northeast_asia import HISTORY_LINKS, YEARBOOK_LINKS, quota_stages
import northeast_asia_supply
import refresh_northeast_asia
from regional import NORTHEAST_ASIA, REGIONS
from validate import load_bundle

ROOT = DATA.parent


def read(path):
    return json.loads((ROOT / path).read_bytes())


class NortheastAsiaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = load_bundle(DATA)
        cls.sites = {iso: {f["id"]: f for f in cls.files[f"countries/{iso}.json"]} for iso in NORTHEAST_ASIA}
        cls.summary = cls.files["country_summary.json"]

    def test_refineries_are_not_oil_fields(self):
        counts = {iso: Counter(f["facility_type"] for f in s.values()) for iso, s in self.sites.items()}
        self.assertEqual({iso: c["oil_refinery"] for iso, c in counts.items()},
                         {"CHN": 148, "JPN": 21, "KOR": 9, "TWN": 3, "HKG": 0})
        self.assertEqual({iso: c["oil_gas_field"] for iso, c in counts.items()},
                         {"CHN": 263, "JPN": 1, "KOR": 0, "TWN": 0, "HKG": 0})
        for sites in self.sites.values():
            for f in sites.values():
                if f["facility_type"] == "oil_refinery":
                    self.assertEqual((f["status"], f["operator"], f["detail"]["owner_as_of"]), ("unknown", None, None))
                    self.assertEqual([m["kind"] for m in f["metrics"]], ["capacity"])

    def test_rare_earth_quota_stages(self):
        rows = [r for r in self.summary["CHN"]["rare_earths"]["production"] if r["source"] == "myb_production"]
        self.assertEqual({(r["year"], r["stage"]): r["value"] for r in rows if r["year"] >= 2023},
                         {(2023, "mining"): 255000, (2023, "smelting_separation"): 243850,
                          (2024, "mining"): 270000, (2024, "smelting_separation"): 254000})
        self.assertEqual(Counter(r["stage"] for r in rows), {"mining": 5, "smelting_separation": 5})
        self.assertTrue(all(r["measure"] == "quota" for r in rows))
        with self.assertRaises(ValueError):
            quota_stages([], ["The country report no longer supports the stage."])
        others = [r for iso, v in self.summary.items() for item in v.values()
                  for r in item["production"] + item["source_estimates"] if "measure" in r]
        self.assertEqual(Counter(r["source"] for r in others), {"myb_production": 10, "mcs": 1})

    def test_estimates_are_marked(self):
        for iso in NORTHEAST_ASIA:
            for item in self.summary[iso].values():
                self.assertFalse(any(r["estimated"] for r in item["production"]))
                self.assertTrue(all(r["estimated"] for r in item["source_estimates"]))
        self.assertFalse(any(v[k] for v in self.summary["HKG"].values()
                             for k in ("production", "source_estimates", "reserves", "facility_refs")))

    def test_reviewed_links(self):
        for uid, (_, code, name) in YEARBOOK_LINKS.items():
            site = self.sites[uid[:3]]["icmm:ICMM" + code]
            self.assertEqual(site["name"], name)
            self.assertIn(uid, site["detail"]["usgs_refs"])
        for uid, (code, iso, name) in HISTORY_LINKS.items():
            rows = [m for m in self.sites[iso]["icmm:" + code]["metrics"] if m.get("facility_id") == uid]
            self.assertTrue(rows and all(m["year"] <= 2020 for m in rows), name)
            self.assertIsNone(self.sites[iso]["icmm:" + code]["owners"])
        seokpo = self.sites["KOR"]["icmm:ICMM13835"]["metrics"]
        self.assertEqual({m["year"]: (m["value"], m["scope"]) for m in seokpo},
                         {2023: (320000, "operator"), 2024: (208000, "operator")})

    def test_energy(self):
        refresh_northeast_asia.validate_public()
        national = read("energy_production/national_v1.json")["countries"]
        crude = read("energy_production/monthly_v1.json")["countries"]
        # Reported zeros stay zeros. They do not mean that data are missing.
        self.assertEqual({r["value"] for r in national["HKG"]["oil"]["production"]}, {0.0})
        self.assertGreater(national["CHN"]["oil"]["production"][-1]["value"], 4000)
        self.assertNotIn(2020, {r["year"] for r in national["TWN"]["gas"]["production"]})
        self.assertEqual({iso: max(crude[iso]) for iso in NORTHEAST_ASIA}, dict.fromkeys(NORTHEAST_ASIA, "2026-08"))
        taiwan = read("energy_production/northeast_asia_monthly_v1.json")["official"]["TWN"]
        self.assertEqual(taiwan["unit_raw"], "千公噸油當量")
        self.assertEqual({k: (min(v), len(v)) for k, v in taiwan["series"].items()},
                         dict.fromkeys(("crude", "natural_gas"), ("2007-01", 238)))
        self.assertEqual(taiwan["series"]["natural_gas"]["2026-10"][1], "3.6496104")
        index = read("wells/northeast_asia/index.json")
        self.assertEqual(index["shards"], {"CHN/ihfc.json": 125, "JPN/ihfc.json": 14, "KOR/ihfc.json": 1, "TWN/ihfc.json": 32})

    def test_geology_is_not_a_facility(self):
        doc = self.files[northeast_asia_supply.OUTPUT]
        northeast_asia_supply.validate(doc)
        layers = {iso: v["rare_earth_geology"] for iso, v in doc["countries"].items()}
        self.assertEqual({iso: len(g["points"]) for iso, g in layers.items() if g}, {"CHN": 69, "JPN": 4, "KOR": 8, "TWN": 0})
        self.assertIsNone(layers["HKG"])
        self.assertFalse(self.files["index.json"]["CHN"]["rare_earths"]["count"])

    def test_north_korea_is_stored_but_not_published(self):
        self.assertNotIn("PRK", {iso for scope in REGIONS.values() for iso in scope})
        self.assertNotIn("PRK", self.summary)
        self.assertNotIn("PRK", read("energy_production/national_v1.json")["countries"])
        self.assertEqual(len(self.files["countries/PRK.json"]), 40)
        doc = json.loads((HERE / "deferred/PRK.json").read_bytes())
        self.assertIs(doc["published"], False)
        self.assertFalse(any(item["production"] for item in doc["usgs"].values()))
        self.assertTrue(all(r["estimated"] for item in doc["usgs"].values() for r in item["source_estimates"]))
        bank = [r for k in ("iron_ore", "steel") for r in doc["usgs"][k]["source_estimates"] if "estimate_origin" in r]
        self.assertEqual(len(bank), 12)


if __name__ == "__main__":
    unittest.main()
