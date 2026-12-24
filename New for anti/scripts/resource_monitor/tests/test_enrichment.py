import json
import math
from datetime import date
from collections import Counter
import sys
import unittest

from fetch_gem import BUILD_SOURCES, DATA, HERE, SOURCES, verify
from extra_sources import rig_report
from validate import load_bundle
from usgs import SCOPE
sys.path.insert(0, str(HERE.parent/"wells"))
from build_anp import number


class EnrichmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = load_bundle(DATA)
        cls.facilities = [r for k,v in cls.files.items() if k.startswith("countries/") for r in v]
        cls.energy = json.loads((DATA.parent/"energy_production/national_v1.json").read_bytes())

    def test_energy_periods_and_sources(self):
        national = self.energy["countries"]
        self.assertEqual(SCOPE - national.keys(), {
            "AIA", "BLM", "CUW", "MAF", "SXM", "CCK", "CXR", "FSM", "HMD", "MHL", "MNP",
            "NFK", "PCN", "PLW", "TKL", "TUV", "UMI", "WLF",
            "AND", "LIE", "MCO", "SMR", "VAT"})
        self.assertEqual(len(national), 141 + 12 + 3 + 5 + 7 + 40)
        for name, country in national.items():
            # EIA has no crude oil rows for Kosovo.
            self.assertEqual(set(country), {"gas","coal"} if name == "XKX" else {"oil","gas","coal"})
            for key,entry in country.items():
                years = set()
                for field in ("production","source_estimates"):
                    for r in entry[field]:
                        self.assertNotIn(r["year"], years)
                        years.add(r["year"])
                        self.assertTrue(r["origin"] and r["unit"] and r["basis"] and r["row"] > 1)
                        self.assertEqual(r["source"], "eia_intl")
                        self.assertEqual(r["estimated"], field=="source_estimates")
                        self.assertEqual(float(r["raw"]), r["value"])
                        self.assertTrue(math.isfinite(r["value"]) and r["value"] >= 0)
        saudi = next(r for r in national["SAU"]["oil"]["production"] if r["year"] == 2025)
        self.assertEqual(saudi["raw"], "9548.7506301370")
        self.assertEqual(national["SAU"]["gas"]["production"][-1]["unit"],"billion cubic feet")

    def test_historical_participants(self):
        assets = [r for r in self.facilities if r["id"].startswith("icmm:")]
        owners = [r for r in assets if r["detail"].get("owner_history")]
        self.assertEqual(len(owners),160 + 3 + 33 + 10 + 6 + 11)
        self.assertTrue(all(r["owners"] is None for r in owners))
        self.assertEqual(sum(bool(r["operator"]) for r in assets),314 + 37 + 41 + 29 + 22 + 34 + 80)
        self.assertTrue(all(r["operator"].endswith(" (USGS 2024)") for r in assets if r["operator"]))
        self.assertEqual(sum(not r["owners"] and any(p["owners_raw"] for p in
                             r.get("detail",{}).get("projects",[])) for r in self.facilities),9 + 2)

    def test_refineries_and_national_steel(self):
        sites = [r for r in self.facilities if r["facility_type"]=="oil_refinery"]
        self.assertEqual(Counter(r["geo_check"] for r in sites), {"ok":230 + 18 + 149 + 162 + 29 + 91,"near_border":18 + 3 + 19 + 1 + 7})
        jazan, = [r for r in sites if r["id"]=="ct:3144215"]
        self.assertEqual((jazan["country_iso3"],jazan["metrics"][0]["value"]),("SAU",400000))
        self.assertEqual(self.files["index.json"]["SAU"]["oil"]["refinery_count"],10)
        rows = self.files["country_summary.json"]
        for k,n in (("iron_ore",203 + 32 + 12 + 27 + 20 + 36),("steel",180 + 36 + 9 + 22 + 12 + 131)):
            obs = [r for x in rows.values() for r in x[k]["production"]]
            self.assertEqual(len(obs),n)
            self.assertFalse(any(r["estimated"] or "Pig iron" in r["basis"] for r in obs))

    def test_anp_monthly_and_geometry(self):
        root = DATA.parent/"wells/BRA"
        meta = json.loads((root/"index.json").read_bytes())
        seen = set()
        periods = 0
        for k, count in meta["shards"].items():
            rows = json.loads((root/k).read_bytes())
            self.assertEqual(len(rows), count)
            for r in rows:
                self.assertNotIn(r["id"],seen)
                seen.add(r["id"])
                self.assertEqual(r["id"],"anp:"+r["name"])
                self.assertEqual(r["country_iso3"],"BRA")
                self.assertIn(r["geo_check"], ("ok","near_border","offshore_ok"))
                self.assertIsNone(r["owners"])
                self.assertTrue(r["monthly"] or r["volumes"] or r["status_raw"]=="PRODUZINDO")
                for month,(n,oil,gas) in r["monthly"].items():
                    self.assertRegex(month, r"^2023-(0[1-9]|1[0-2])$")
                    self.assertGreater(n,1)
                    self.assertTrue(all(x is None or math.isfinite(x) and x>=0 for x in (oil,gas)))
                    periods += 1
        self.assertEqual((len(seen),periods),(9971,75716))
        self.assertEqual(number("1.507,1234"),1507.1234)
        self.assertEqual(number(",501"),0.501)
        self.assertIsNone(number(""))
        with self.assertRaises(ValueError):
            number("NA")

    def test_watch_inputs(self):
        self.assertEqual(len(SOURCES.keys()-BUILD_SOURCES.keys()),64)
        self.assertTrue({"anp_months", "cl_copper_license"} <= SOURCES.keys())
        self.assertIn("latin_eez", BUILD_SOURCES)
        self.assertIn("ct",BUILD_SOURCES)
        with self.assertRaises(ValueError):
            verify("eia_coal", b"truncated")
        data = DATA.parent/"rig_count_v1.json"
        year = int(json.loads(data.read_bytes())["coverage"]["global_last"][:4])
        self.assertIn("review Baker Hughes export", rig_report(data, date(year+1, 3, 1)))
