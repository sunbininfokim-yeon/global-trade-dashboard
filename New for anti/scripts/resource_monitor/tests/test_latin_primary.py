from collections import Counter
from copy import deepcopy
import json
import unittest

from extra_sources import rig_report
from fetch_gem import DATA, SOURCES, verify
import latin_primary as lp
from regional import LATAM


class PrimaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads((DATA / lp.OUTPUT).read_bytes())
        cls.shards = {iso: json.loads((DATA / "countries" / (iso + ".json")).read_bytes())
                      for iso in LATAM if (DATA / "countries" / (iso + ".json")).exists()}

    def test_brazil_months_and_raw_values(self):
        lp.validate(self.doc, self.shards)
        monthly = self.doc["BRA"]["monthly"]
        self.assertEqual(set(monthly["unit"]), {"oil", "gas"})
        months = monthly["months"]
        self.assertEqual(len(months), 22)
        self.assertEqual(months["2025-12"]["page"], 21)
        self.assertEqual(months["2026-10"]["oil"], [4488458.49, "4.488.458,49"])
        self.assertEqual(months["2026-10"]["gas"], [207053.83, "207.053,83"])
        bad = deepcopy(self.doc)
        bad["BRA"]["monthly"]["months"]["2026-10"]["gas"][0] = 0
        with self.assertRaisesRegex(ValueError, "ANP monthly"):
            lp.validate(bad, self.shards)
        with self.assertRaises(ValueError):
            lp.br_number("4,488,458.49")

    def test_ecuador_identity_and_exclusions(self):
        data = self.doc["ECU"]
        self.assertEqual(len(data["wells"]), 194)
        self.assertEqual(Counter(data["held"].values()), dict(coastline_review=30,
                         missing_longitude=2, shared_coordinates=2))
        self.assertEqual(data["held"]["MEY089"], "missing_longitude")
        self.assertFalse(any("production" in r or "status" in r for r in data["wells"]))
        bad = deepcopy(self.doc)
        a, b = bad["ECU"]["wells"][:2]
        b["location"] = a["location"]
        with self.assertRaisesRegex(ValueError, "Ecuador"):
            lp.validate(bad, self.shards)

    def test_concession_roles(self):
        br = self.doc["BRA"]["concessions"]
        self.assertEqual(len(br["fields"]), 110)
        self.assertEqual(sum(len(f["participants"]) for f in br["fields"].values()), 157)
        key = "gem-goget:L100000300002"
        f = br["fields"][key]
        self.assertEqual(f["code"], "823")
        self.assertNotIn("owners", f)
        self.assertEqual([p["share_pct"] for p in f["participants"] if p["operator"]], [50])
        bad = deepcopy(self.doc)
        bad["BRA"]["concessions"]["fields"][key]["participants"][0]["operator"] = True
        with self.assertRaises(ValueError):
            lp.validate(bad, self.shards)

    def test_rig_series_dates(self):
        report = rig_report(DATA.parent / "rig_count_v1.json")
        from latin_locations import RIG_KEYS
        for label in RIG_KEYS.values():
            self.assertIn(label + " 20", report)

    def test_monthly_mine_series(self):
        series = self.doc["CHL"]["copper"]["series"]
        self.assertEqual(len({s["id"] for s in series.values()}), 25)
        self.assertEqual(sum(len(s["months"]) for s in series.values()), 3978)
        self.assertEqual(series["27"]["id"], series["28"]["id"])
        self.assertNotEqual(series["27"]["label"], series["28"]["label"])
        self.assertEqual(series["10"]["months"]["2026-09"], [93.832, 172])
        self.assertNotIn("2026-10", series["10"]["months"])
        self.assertEqual(series["12"]["months"]["2026-09"][0], 0)
        bad = deepcopy(self.doc)
        bad["CHL"]["copper"]["series"]["10"]["id"] = series["12"]["id"]
        with self.assertRaisesRegex(ValueError, "COCHILCO"):
            lp.validate(bad, self.shards)

    def test_historical_operator_not_share(self):
        br = self.doc["BRA"]["refinery_groups"]
        self.assertEqual(len(br["sites"]), 13)
        self.assertTrue(all(v["operator"] is None and v["share_pct"] is None for v in br["sites"].values()))
        self.assertEqual(br["operator_changes"]["ct:1753431"]["operator"], "Acelen")
        self.assertEqual(br["operator_changes"]["ct:712280"]["year"], 2023)
        bad = deepcopy(self.doc)
        bad["BRA"]["refinery_groups"]["sites"]["ct:1753431"]["share_pct"] = 1.8
        with self.assertRaises(ValueError):
            lp.validate(bad, self.shards)

    def test_release_watch(self):
        self.assertTrue(lp.PINS.keys() <= SOURCES.keys())
        links = "".join('href="' + pin["download"] + '"' for key, pin in lp.PINS.items()
                        if key.startswith("anp_bulletin_"))
        verify("anp_months", links.encode())
        with self.assertRaisesRegex(ValueError, "bulletin"):
            verify("anp_months", (links + 'href="https://example.org/arquivos-bmppgn/2026/novembro.pdf"').encode())
        with self.assertRaisesRegex(ValueError, "COCHILCO"):
            verify("cl_copper_license", b'{"result":{"license_id":"unknown"}}')
        with self.assertRaises(ValueError):
            verify("cochilco_cu", b"corrupt")
