import json
from collections import Counter
from copy import deepcopy
import unittest

import mena_sea
import refresh_mena_sea as external
from fetch_gem import DATA, SOURCES, verify
from validate import validate_record


def read(path):
    return json.loads(path.read_bytes())


class RegionalSupply(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shards = {p.stem: read(p) for p in (DATA / "countries").glob("*.json")
                      if p.stem in mena_sea.SCOPE}
        cls.sites = {f["id"]: f for rows in cls.shards.values() for f in rows}
        cls.doc = read(DATA / mena_sea.OUTPUT)
        cls.cross = read(DATA / "country_crosswalk.json")

    def test_refinery_roles(self):
        rows = [f for f in self.sites.values() if f["facility_type"] == "oil_refinery"]
        self.assertEqual((len(rows), sum(bool(r["owners"]) for r in rows),
                          sum(bool(r["operator"]) for r in rows)), (111, 107, 39))
        self.assertTrue(all(o["share_pct"] is None for f in rows for o in f["owners"] or []))
        old = self.sites["ct:3144171"]["detail"]["historical_refinery"]
        self.assertEqual([r["share_pct"] for r in old["interests"]], [35.1, 35.1, 25.1, 4.7])
        changed = deepcopy(self.sites["ct:3144020"])
        self.assertIsNone(changed["operator"])
        changed["operator"] = changed["detail"]["operator_records"][0]["name"]
        with self.assertRaises(ValueError):
            validate_record(changed, "MYS")

    def test_secondary_locations_and_outlines(self):
        mena_sea.validate(self.doc, self.shards, self.cross)
        self.assertEqual(len(self.doc["field_outlines"]), 54)
        self.assertEqual(len(self.doc["held_outlines"]), 9)
        gardan = "gem-goget:L100000319100"
        self.assertIn(gardan, self.doc["field_outlines"])
        self.assertIsNone(self.sites[gardan]["location"]["lon"])
        self.assertEqual(self.sites["gem-goget:L100000313117"]["detail"]["location_source_id"], "VNx021")
        self.assertEqual(Counter(r["source_key"] for r in self.doc["usgs_observations"]),
                         {"indopac": 224, "africa_gis": 108})
        invalid = deepcopy(self.doc)
        invalid["rig_keys"]["IRN"] = "Iraq"
        with self.assertRaises(ValueError):
            mena_sea.validate(invalid, self.shards, self.cross)

    def test_equity_and_reported_output(self):
        mine = self.sites["icmm:ICMM08349"]
        stake, = mine["detail"]["equity_history"]
        self.assertEqual((stake["year"], stake["facility_id"]), (2024, "SAU0036"))
        self.assertEqual([r["share_pct"] for r in stake["owners"]], [50.0, 50.0])
        record, = [m for m in mine["metrics"] if m.get("facility_id") == "SAU0036"]
        self.assertEqual((record["scope"], record["value"], record["unit"]), ("operator", 65000, "t"))
        self.assertIn("Cu content", record["basis"])

    def test_drilling_and_monthly(self):
        external.validate_public()
        folder = DATA.parent / external.WELLS
        doc = read(folder / "index.json")
        self.assertEqual((sum(doc["shards"].values()), doc["named_wells"]["count"]), (2005, 9))
        self.assertTrue(set(doc["field_review"]).isdisjoint(mena_sea.FIELDS))
        self.assertEqual(len(doc["field_review"]), 91)
        gas = read(DATA.parent / "energy_production/thgas_v1.json")
        self.assertIsNone(gas["rate_basis"])
        self.assertEqual(gas["field_refs"]["เอราวัณ"], "gem-goget:L100000305078")
        self.assertNotIn("ไพลิน / มรกต", gas["field_refs"])
        self.assertEqual(len(read(DATA.parent / external.NGPL)["countries"]), 30)

    def test_reviewed_block_links_are_row_limited(self):
        gas = read(DATA.parent / "energy_production/thgas_v1.json")
        groups = gas["groups"]
        refs = external.block_refs(groups)
        self.assertEqual(len(refs), 7)
        self.assertEqual(sum(len(r["csv_records"]) for r in refs.values()), 607)
        self.assertNotEqual(refs["ไพลิน"]["id"], refs["ไพลินเหนือ"]["id"])
        self.assertNotIn("กลุ่มไพลิน", refs)
        self.assertTrue(all(r[-1] not in refs["นงเยาว์"]["csv_records"]
                            for r in groups["นงเยาว์"] if r[2] is None))
        groups["นงเยาว์"][0][2] = "G1/48"
        with self.assertRaises(ValueError):
            external.block_refs(groups)

    def test_steo_country_and_forecast_guards(self):
        doc = read(DATA.parent / external.STEO)
        external.validate_steo(doc)
        self.assertEqual(self.doc["steo_crude"], str(external.STEO))
        self.assertNotIn("BHR", doc["countries"])
        self.assertEqual(len(doc["countries"]), 9)
        self.assertEqual(sum(len(s["history"]) for s in doc["countries"].values()), 2880)
        sa = doc["countries"]["SAU"]
        self.assertEqual(sa["last_historical"], "2026-08")
        self.assertNotIn("outlook_only", sa)
        sa["history"]["2026-09"] = [1.0, "1"]
        with self.assertRaises(ValueError):
            external.validate_steo(doc)
        del sa["history"]["2026-09"]
        sa["series"] = "STEO.COPR_BA.M"
        with self.assertRaises(ValueError):
            external.validate_steo(doc)

    def test_metadata_change(self):
        self.assertTrue({"ms_eez", "ms_thgas", "ms_catalog_thgas"} <= SOURCES.keys())
        pin = SOURCES["ms_catalog_thgas"]["dmf"]
        record = dict(license_title=pin["license"], unit_of_measure=pin["unit"], unit_of_multiplier="",
                      resources=[dict(url=pin["url"], format="CSV", last_modified=pin["modified"])])
        verify("ms_catalog_thgas", json.dumps(dict(result=record)))
        record["unit_of_measure"] = "changed"
        with self.assertRaises(ValueError):
            verify("ms_catalog_thgas", json.dumps(dict(result=record)))
