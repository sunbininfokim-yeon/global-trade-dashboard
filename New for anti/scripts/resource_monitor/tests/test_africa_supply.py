import hashlib
import unittest
from collections import Counter
from copy import deepcopy
from unittest.mock import patch

from africa_supply import ALIASES, OUTPUT, validate
from build import owners
from fetch_gem import DATA, SOURCES, verify
from validate import load_bundle


class SupplyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        files = load_bundle(DATA)
        cls.supply = files[OUTPUT]
        cls.shards = {k[10:-5]: v for k, v in files.items() if k.startswith("countries/")}
        cls.summary = files["country_summary.json"]
        cls.index = files["index.json"]
        cls.facilities = {r["id"]: r for rows in cls.shards.values() for r in rows}

    def test_kamoa_scope(self):
        mine = self.facilities["usgs:COD0031"]
        self.assertEqual((mine["geo_check"], mine["location"]["accuracy"]), ("ok", "approximate"))
        self.assertEqual(mine["detail"]["location_source_id"], "Q138158169")
        self.assertEqual([(x["year"], x["value"], x["scope"]) for x in mine["metrics"]],
                         [(2024, 437061, "project")])
        self.assertFalse(any(m.get("facility_id") == "COD0031"
                             for m in self.facilities["icmm:ICMM13575"]["metrics"]))
        owners_by_name = self.supply["yearbook_links"]["FAC_COD0031_01"]["owner_leis"]
        countries = {self.supply["companies"][lei]["legal_address_country"] for lei in owners_by_name.values()}
        self.assertEqual(countries, {"CA", "CN"})
        self.assertNotIn("529900ABI5CBFXD01Q05", self.supply["companies"])  # duplicate LEI

    def test_uranium_and_smelter(self):
        self.assertEqual({iso for iso, d in self.index.items() if "uranium_ore" in d}, {"NAM", "NER", "RUS", "AUS", "KAZ", "UZB", "UKR", "CAN", "USA", "CHN", "IND", "CZE", "DEU"})
        for iso, value in (("NAM", 7333), ("NER", 962)):
            self.assertEqual(self.index[iso]["uranium_ore"]["count"], 3)
            last = self.summary[iso]["uranium_ore"]["production"][-1]
            self.assertEqual((last["year"], last["unit"], last["value"]), (2024, "Metric tons", value))
            self.assertIn("U content", last["basis"])
        self.assertEqual(self.facilities["usgs:NER0012"]["status_raw"], "Inactive")
        site = self.facilities["usgs:ZMB0050"]
        self.assertEqual((site["facility_type"], site["location"]["accuracy"]), ("smelter", "approximate"))

    def test_parent_exceptions_and_country(self):
        companies = self.supply["companies"]
        glencore = companies[ALIASES["Glencore plc"]]
        self.assertEqual((glencore["legal_address_country"], glencore["headquarters_country"]), ("JE", "CH"))
        self.assertIsNone(glencore["ultimate_accounting_parent"])
        for row in ("FAC_GHA0009_01", "FAC_GHA0010_01"):
            lei = self.supply["yearbook_links"][row]["operator_lei"]
            parent = companies[lei]["ultimate_accounting_parent"]
            self.assertEqual(companies[parent["lei"]]["legal_address_country"], "ZA")
            self.assertTrue(parent["periods"])
        wrong = deepcopy(self.supply)
        wrong["yearbook_links"]["FAC_GHA0009_01"]["operator_lei"] = ALIASES["Glencore plc"]
        with self.assertRaisesRegex(ValueError, "yearbook_links"):
            validate(wrong, self.summary, self.shards, owners)

    def test_gem_and_missing_points(self):
        parents = self.supply["gem_reported_parents"]
        self.assertEqual([p["share_pct"] for p in parents["gem-giomt:P100000128452"]], [85, 15])
        self.assertEqual([p["share_pct"] for p in parents["gem-giomt:P100000128453"]], [None] * 4)
        missing = self.supply["nga_fields_without_coordinates"]
        self.assertEqual(len(missing), 118)
        self.assertEqual(sum(any(p["lei"] for p in parents.get(k, [])) for k in missing), 33)
        self.assertTrue(all(self.facilities[k]["location"]["lon"] is None for k in missing))

    def test_projects_and_group_output(self):
        rows = self.supply["projects"]
        self.assertEqual(Counter(r["commodity"] for r in rows), {"graphite": 17, "rare_earths": 8})
        self.assertTrue(all("location" not in r and "production" not in r for r in rows))
        self.assertEqual({r["country_iso3"] for r in rows if r["name"] == "Orom-Cross"}, {"UGA"})
        self.assertEqual(sum(r["participant_country"] == "CHN" for r in self.supply["events"]), 3)
        combined, operator, mine = self.supply["reported_output"]
        self.assertEqual(combined["usgs_ids"], ["COD0011", "COD0140"])
        self.assertEqual(combined["metrics"][0]["value"], 650161)
        self.assertEqual(operator["usgs_ids"], [])
        self.assertEqual(mine["metrics"][0]["basis"], "Copper concentrates")
        self.assertFalse(any(m["value"] == 650161 for r in self.shards["COD"] for m in r["metrics"]))

    def test_watch_ignores_only_envelope(self):
        key = "gleif_example"
        pin = {"data_sha256": hashlib.sha256(b'{"id":"abc"}').hexdigest()}
        with patch.dict(SOURCES, {key: pin}):
            verify(key, b'{"meta":{"date":"other"},"data":{"id":"abc"}}')
            with self.assertRaises(ValueError):
                verify(key, b'{"data":{"id":"def"}}')
