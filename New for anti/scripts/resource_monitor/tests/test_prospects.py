from collections import Counter
from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from fetch_gem import DATA, SOURCES, public_file
import prospects


class ProspectTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shards = {p.stem: json.loads(p.read_bytes()) for p in (DATA / "countries").glob("*.json")}
        cls.doc = json.loads((DATA / prospects.OUTPUT).read_bytes())

    def test_stages_and_holds(self):
        prospects.validate(self.doc, self.shards)
        au = self.doc["countries"]["AUS"]
        self.assertFalse(self.doc["additive"])
        self.assertEqual(len(au["by_stage"]["discovered"]), 31)
        self.assertEqual(len(au["by_stage"]["in-development"]), 2)
        self.assertEqual(len(au["by_stage"]["proposed"]), 49)
        self.assertEqual(len(au["held"]), 2)
        extra = dict(id="gem-gcmt:test", facility_type="coal_mine", status_raw="Proposed",
                     phase_statuses=["Operating", "Proposed"])
        changed = dict(self.shards, AUS=self.shards["AUS"] + [extra])
        self.assertEqual(prospects.references(changed)["countries"]["AUS"], au)

    def test_non_additive_links_and_associated_products(self):
        rows = self.doc["australia_minerals"]
        self.assertEqual(Counter(r["geo_check"] for r in rows), {"ok": 488, "near_border": 3})
        self.assertEqual(sum(bool(r["exact_matches"]) for r in rows), 10)
        self.assertEqual(next(r["exact_matches"] for r in rows if r["name"] == "Manna"),
                         ["icmm:ICMM22171"])
        self.assertEqual(prospects.tags("Nickel +/- Cobalt +/- PGE"),
                         dict(commodities=["nickel"], possible_commodities=["cobalt", "platinum"]))
        self.assertEqual(prospects.tags("Vanadium +/- REE +/- Gallium")["commodities"], [])
        doc = deepcopy(self.doc)
        doc["australia_minerals"][0]["status_raw"] = "Operating"
        with self.assertRaises(ValueError):
            prospects.validate(doc, self.shards)

    def test_med_and_no_invented_block_point(self):
        med = self.doc["eastern_mediterranean"]
        self.assertEqual({k: len(v) for k, v in med.items()}, {"ISR": 9, "EGY": 6, "CYP": 5})
        self.assertIn("gem-goget:L100000300471", self.doc["countries"]["CYP"]["held"])
        self.assertIn("gem-goget:L100000318265", self.doc["countries"]["ISR"]["held"])
        areas = self.doc["areas"]
        self.assertEqual(areas["vliz:21796"]["parties"], ["KOR", "JPN"])
        self.assertIsNone(areas["knoc:7"]["geometry"])
        doc = deepcopy(self.doc)
        doc["areas"]["knoc:7"]["geometry"] = areas["vliz:21796"]["geometry"]
        with self.assertRaises(ValueError):
            prospects.validate(doc, self.shards)

    def test_coordinate_order_and_datum(self):
        areas = self.doc["areas"]
        ring = areas["oj:2025-3335:1"]["geometry"]["coordinates"][0]
        self.assertEqual(ring[0], [23.58273, 34.66561])
        self.assertEqual(ring[0], ring[-1])
        with self.assertRaises(ValueError):
            list(prospects.crete("C/2025/3335 other datum"))
        with self.assertRaises(ValueError):
            prospects.degrees("30", "60", "0")
        with self.assertRaises(ValueError):
            prospects.joint_zone(dict(crs=dict(properties=dict(name="EPSG:3857"))))

    @patch("fetch_gem.subprocess.check_output", return_value=b"")
    def test_empty_notice_is_a_download_error(self, run):
        with self.assertRaisesRegex(ValueError, "PDF"):
            public_file(SOURCES["crete_oj"])
        self.assertNotIn("--compressed", run.call_args.args[0])
