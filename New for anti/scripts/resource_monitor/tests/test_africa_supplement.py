import json
import unittest
from collections import Counter
from copy import deepcopy

from africa_energy import FILL, NEW, supplement
from extra_sources import marine_digest
from fetch_gem import DATA, SOURCES, verify
from regional import AFRICA
from refresh_africa import MONTHLY, WELLS, guard, read
from validate import load_bundle, validate_record


class AfricaSupplementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = load_bundle(DATA)
        cls.sites = {f["id"]: f for iso in AFRICA for f in data.get("countries/" + iso + ".json", [])}
        cls.index = read(DATA.parent / WELLS / "index.json")
        cls.monthly = read(DATA.parent / MONTHLY)
        cls.summary = data["country_summary.json"]

    def test_separate_field_locations(self):
        self.assertEqual(len(NEW), 73)
        for fid, (gid, _) in FILL.items():
            f = self.sites[fid]
            self.assertEqual(f["detail"]["location_source_id"], gid)
            self.assertEqual(f["location"]["accuracy"], "approximate")
            self.assertIn(f["geo_check"], ("ok", "offshore_ok"))
            self.assertTrue(f["source"]["dataset"].startswith("GEM"))
        site = self.sites[next(iter(FILL))]
        with self.assertRaises(ValueError):
            list(supplement([site], {site["detail"]["location_source_id"]: {}}))
        for gid in NEW:
            f = self.sites["africa_gis:" + gid]
            self.assertEqual(f["facility_type"], "oil_gas_field")
            self.assertEqual(f["status"], "unknown")
            self.assertEqual(f["source"]["license"], "USGS public domain")
        self.assertEqual(self.sites["africa_gis:NER001"]["detail"]["scope"], "field_group")

    def test_borehole_not_measurement_count(self):
        idx = self.index
        self.assertEqual(len(idx["shards"]), 34)
        self.assertEqual(idx["shards"]["NGA.json"], 97)
        records, observations, coordinates = set(), set(), set()
        checks = Counter()
        for filename, expected in idx["shards"].items():
            rows = read(DATA.parent / WELLS / filename)
            self.assertEqual(len(rows), expected)
            for r in rows:
                self.assertTrue(r["id"].startswith("ihfc:R24-P"))
                self.assertNotIn(r["id"], records)
                self.assertEqual(r["country_iso3"] + ".json", filename)
                self.assertIn(r["country_iso3"], AFRICA + ("RUS",))
                self.assertIsNone(r["status_raw"])
                self.assertIsNone(r["owners"])
                self.assertEqual(r["type_raw"], "Hydrocarbon")
                self.assertEqual(r["facility_type"], "well")
                self.assertTrue(r["reference_ids"])
                self.assertFalse(observations.intersection(r["reference_ids"]))
                observations.update(r["reference_ids"])
                records.add(r["id"])
                loc = r["location"]
                self.assertTrue(-180 <= loc["lon"] <= 180 and -90 <= loc["lat"] <= 90)
                coordinates.add((loc["lon"], loc["lat"]))
                checks[r["geo_check"]] += 1
                if loc["setting"] == "offshore":
                    self.assertTrue(r["country_basis"].startswith("VLIZ:"))
                    self.assertEqual(r["geo_check"], "offshore_ok")
                else:
                    self.assertEqual(r["country_basis"], "NE10m+world" if r["country_iso3"] == "RUS" else "NE10m")
                    self.assertEqual(r["geo_check"], "ok")
        self.assertEqual(len(coordinates), len(records))
        self.assertEqual(sum(idx["shards"].get(iso + ".json", 0) for iso in AFRICA), 802)
        self.assertEqual(len(records), 957)
        self.assertGreater(len(observations), len(records))
        self.assertEqual(checks, {"ok": 433, "offshore_ok": 524})
        self.assertEqual(checks, idx["geo"])

    def test_no_silent_well_deletion(self):
        with self.assertRaisesRegex(ValueError, "removed or moved"):
            guard({WELLS / "index.json": self.index}, DATA.parent)

    def test_monthly_cutoff_and_units(self):
        data = self.monthly
        self.assertEqual(set(data["ngpl"]["countries"]), set(AFRICA))
        self.assertEqual(data["ngpl"]["countries"]["NGA"]["2026-08"][1], "52.7583562081")
        self.assertEqual(data["ngpl"]["unit"], "thousand barrels per day")
        steo = data["steo"]["countries"]
        self.assertEqual(set(steo), {"SDN", "SSD", "GNQ", "COG", "GAB", "NGA"})
        for r in steo.values():
            self.assertEqual(r["unit"], "million barrels per day")
            self.assertEqual(max(r["history"]), r["last_historical"])
            self.assertEqual(r["last_historical"], "2026-08")
            self.assertTrue(all(m > r["last_historical"] for m in r["outlook_only"]))
            for m, (value, raw) in {**r["history"], **r["outlook_only"]}.items():
                self.assertEqual(float(raw), value, m)
        self.assertEqual(steo["NGA"]["outlook_only"]["2026-11"][1], "1.39")

    def test_dated_mine_equity_and_outputs(self):
        site = self.sites["icmm:ICMM07550"]
        self.assertIsNone(site["owners"])
        stake = site["detail"]["equity_history"][0]
        self.assertEqual((stake["year"], stake["owners"][0]["share_pct"]), (2024, 95))
        metals = {(m["year"], m["commodity"]): m["value"] for m in site["metrics"]
                  if m.get("source_key") == "myb_reports"}
        self.assertEqual(metals, {(2024, "copper"): 33900, (2023, "copper"): 35100,
                                  (2024, "cobalt"): 7900, (2023, "cobalt"): 11200})
        refs = self.summary["COD"]["copper"]["facility_refs"]
        kamo = [r for r in refs if r["id"] == "COD0031" and r.get("production")]
        self.assertEqual(len(kamo), 1)
        self.assertEqual(kamo[0]["production"][0]["value"], 437061)
        self.assertEqual(kamo[0]["linked_id"], "usgs:COD0031")
        smelter, = [r for r in refs if r["row"] == "FAC_COD0031_02"]
        self.assertIsNone(smelter["linked_id"])
        self.assertNotIn("production", smelter)
        for uid in ("MDG0031", "MDG0032"):
            self.assertEqual(self.sites["usgs:" + uid]["commodities"], ["graphite"])

    def test_no_invented_refinery_shares_or_throughput(self):
        ct = [r for r in self.sites.values() if r["facility_type"] == "oil_refinery"]
        self.assertEqual(sum(bool(r["owners"]) for r in ct), 25)
        self.assertEqual(sum("historical_refinery" in r["detail"] for r in ct), 17)
        self.assertTrue(all(r["operator"] is None and r["metrics"][0]["kind"] == "capacity" for r in ct))
        self.assertIsNone(self.sites["ct:40040662"]["owners"])
        f = deepcopy(self.sites["ct:712785"])
        self.assertEqual(f["owners"][0]["name"], "Dangote Industries Ltd")
        f["owners"][0]["share_pct"] = 100
        with self.assertRaises(ValueError):
            validate_record(f, "NGA")

    def test_watch_new_editions_and_volatile_metadata(self):
        self.assertTrue({"africa_eez", "africa_ihfc", "africa_steo", "ct_owner_712785"} <= SOURCES.keys())
        with self.assertRaises(ValueError):
            verify("africa_ihfc_directory", b'<a href="replacement.zip">')
        def digest(stamp, ident):
            return marine_digest(json.dumps({"timeStamp": stamp, "features": [{"id": ident}]}).encode())
        self.assertEqual(digest(1, "eez.1"), digest(2, "eez.1"))
        self.assertNotEqual(digest(1, "eez.1"), digest(1, "eez.2"))
