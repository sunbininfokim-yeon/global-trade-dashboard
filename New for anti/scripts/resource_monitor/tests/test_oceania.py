from collections import Counter
from copy import deepcopy
import json
import unittest

from fetch_gem import DATA, SOURCES
import oceania
from site_fixes import COUNTRY_OK
from regional import HISTORY_BASIS, OCEANIA, REGIONS
from refresh_oceania import CRUDE, NGPL, ROOT, WELLS, check_months, validate_wells


def read(path):
    return json.loads(path.read_bytes())


class PacificTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shards = {iso: read(path) for iso in OCEANIA
                      if (path := DATA / "countries" / (iso + ".json")).exists()}
        cls.sites = {r["id"]: r for rows in cls.shards.values() for r in rows}
        cls.cross = read(DATA / "country_crosswalk.json")
        cls.doc = read(DATA / oceania.OUTPUT)
        cls.wells = {p.relative_to(ROOT / WELLS).as_posix(): read(p) for p in (ROOT / WELLS).rglob("*.json")}

    def test_territories_and_missing_data(self):
        self.assertEqual(len(set(OCEANIA)), 29)
        self.assertFalse(any(set(OCEANIA).intersection(v) for k, v in REGIONS.items() if k != "oceania"))
        self.assertEqual({k: len(v) for k, v in self.shards.items()},
                         dict(AUS=907, NZL=41, PNG=13, NCL=12, SLB=1, FJI=1))
        self.assertEqual(set(self.doc["countries"]), set(OCEANIA))
        self.assertEqual(self.doc["countries"]["AUS"]["rig_key"], "Australia")
        self.assertIsNone(self.doc["countries"]["TKL"]["facilities"])
        self.assertEqual(self.doc["countries"]["TKL"]["status"], "not_covered")
        checks = Counter(s["geo_check"] for s in self.sites.values())
        self.assertEqual(checks,
                         {"ok": 802, "near_border": 10, "offshore_ok": 59, "mismatch": 1, None: 103})
        self.assertEqual(sum(len(c["held"]) for c in self.doc["countries"].values()), checks[None] + checks["mismatch"])

    def test_eez_alone_settles_nothing(self):
        review = self.doc["offshore_review"]
        self.assertEqual(Counter(x["territory"] for x in review.values()), {"AUS": 4, "IDN": 1})
        self.assertFalse(review["gem-goget:L100000310067"]["sole_match"])
        # Each was settled by a government register, or by the zone and the government's own well list together.
        self.assertEqual(review.keys(), COUNTRY_OK.keys())
        for uid, basis in COUNTRY_OK.items():
            self.assertEqual((self.sites[uid]["geo_check"], self.sites[uid]["detail"]["country_basis"]), ("offshore_ok", basis))
            self.assertNotIn(uid, self.doc["countries"]["AUS"]["held"])
            self.assertTrue(basis == "register" or review[uid]["sole_match"])
        bad = deepcopy(self.doc)
        bad["offshore_review"]["gem-goget:L100000310067"]["sole_match"] = True
        with self.assertRaisesRegex(ValueError, "EEZ"):
            oceania.validate(bad, self.shards, self.cross)

    def test_refinery_owner_is_not_a_parent_percentage(self):
        sites = [self.sites[uid] for uid in oceania.REFINERIES]
        self.assertEqual(sorted(f["metrics"][0]["value"] for f in sites), [0, 0, 0, 0, 42000, 109000, 120000])
        for f in sites:
            self.assertEqual(f["status"], "unknown")
            self.assertIsNone(f["owners"][0]["share_pct"])
            self.assertTrue(f["detail"]["owner_rows"])
        bad = deepcopy(self.shards)
        next(r for r in bad["AUS"] if r["id"] == "ct:3143734")["owners"][0]["share_pct"] = 100
        with self.assertRaisesRegex(ValueError, "owner"):
            oceania.validate(self.doc, bad, self.cross)

    def test_mines_and_units(self):
        self.assertEqual(sum(m["basis"] == HISTORY_BASIS for s in self.sites.values() for m in s["metrics"]), 726)
        history = [m for f in self.sites.values() for m in f["metrics"] if m.get("source_key") == "jasansky"]
        self.assertEqual((len(history), len({m["facility_id"] for m in history})), (533, 47))
        self.assertEqual(sum(m["reporting_period"] == "July-June" for m in history), 219)
        ore = self.sites["icmm:ICMM06668"]
        self.assertIn("AUS0228", ore["detail"]["usgs_refs"])
        self.assertIn("Ore mined / Lithium ore", {m["basis"] for m in ore["metrics"]})
        self.assertIn("AUS0261", self.sites["icmm:ICMM14208"]["detail"]["usgs_refs"])
        summary = read(DATA / "country_summary.json")["AUS"]
        self.assertFalse(summary["rare_earths"]["production"])
        self.assertTrue(summary["rare_earths"]["source_estimates"])
        self.assertEqual(summary["uranium_ore"]["production"][-1]["value"], 4640)

    def test_independent_monthly_series(self):
        crude, ngpl = read(ROOT / CRUDE), read(ROOT / NGPL)
        check_months(ngpl, crude)
        self.assertEqual(crude["countries"]["AUS"]["2026-08"][0], 223)
        self.assertEqual(ngpl["countries"]["AUS"]["2026-08"][0], 97)
        self.assertEqual(max(ngpl["countries"]["NZL"]), "2016-12")
        self.assertEqual(max(crude["countries"]["PNG"]), "2019-12")
        ngpl["countries"]["AUS"]["2026-08"][0] = 223
        with self.assertRaisesRegex(ValueError, "NGPL"):
            check_months(ngpl, crude)

    def test_well_inventory(self):
        validate_wells(self.wells)
        self.assertIn("oceania_eez", SOURCES)
        au = [r for k, v in self.wells.items() if k.startswith("AUS/") for r in v]
        self.assertEqual(Counter(r["location"]["setting"] for r in au), {"onshore": 20574, "offshore": 1594})
        self.assertEqual(Counter(r["source_key"] for r in au),
                         {"ogim240": 17666, "ogim104": 2368, "ogim107": 1557, "ogim108": 577})
        self.assertNotIn("AUS/ihfc.json", self.wells)
        self.assertEqual(len(self.wells["NZL/ihfc.json"]), 125)
        self.assertEqual(len(self.wells["PNG/ihfc.json"]), 47)
        bad = deepcopy(self.wells)
        bad["AUS/inventory-1.json"][0]["type_raw"] = "WATER - OBSERVATION BORE"
        with self.assertRaisesRegex(ValueError, "identity"):
            validate_wells(bad)
