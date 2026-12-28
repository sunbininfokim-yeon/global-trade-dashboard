from collections import Counter
from copy import deepcopy
import json
import unittest

from latin_draft import MONTHLY, candidate, check_monthly, check_history, read, receipt
from latin_locations import OUTPUT
from refresh_latin import ROOT, validate
from regional import LATAM
from validate import DATA, validate_record


class LatinEnrichmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.countries = read(DATA / OUTPUT)["countries"]
        cls.rows = [r for iso in LATAM if (DATA / "countries" / (iso + ".json")).exists()
                    for r in read(DATA / "countries" / (iso + ".json"))]

    def test_refinery_ownership(self):
        sites = [r for r in self.rows if r["facility_type"] == "oil_refinery"]
        self.assertEqual(Counter(len(r["owners"]) for r in sites), {1: 42, 2: 15, 3: 3, 4: 1})
        for r in sites:
            self.assertIsNone(r["operator"])
            self.assertTrue(all(o["share_pct"] is None for o in r["owners"]))
        for mutate in ("operator", "share", "missing"):
            bad = deepcopy(sites[0])
            if mutate == "operator":
                bad["operator"] = bad["owners"][0]["name"]
            elif mutate == "share":
                bad["owners"][0]["share_pct"] = 100
            else:
                bad["owners"] = None
            with self.assertRaises(ValueError):
                validate_record(bad, bad["country_iso3"])

    def test_draft_keeps_current_snapshot(self):
        site = next(r for r in self.rows if r["facility_type"] == "oil_refinery")
        point = dict(longitude=site["location"]["lon"], latitude=site["location"]["lat"], srid=4326)
        raw = dict(id=site["id"][3:], country=site["country_iso3"], name=site["name"], centroid=point,
                   subsector="oil-and-gas-refining", owners=[dict(id="test", name="Test owner")])
        old = deepcopy(site)
        self.assertEqual(candidate(site, json.dumps(raw)), [dict(name="Test owner", source_id="test", share_pct=None)])
        self.assertEqual(site, old)
        raw["centroid"]["longitude"] += 1
        with self.assertRaises(ValueError):
            candidate(site, json.dumps(raw))
        pin = receipt(b"new", {"sha256": "old"})
        self.assertEqual(receipt(b"new", pin), pin)
        self.assertNotEqual(receipt(b"revision", pin)["sha256"], pin["sha256"])

    def test_field_and_boundary_audit(self):
        fields = [r for r in self.rows if r["facility_type"] == "oil_gas_field"]
        review = {k: v for c in self.countries.values() for k, v in c["owner_review"].items()}
        self.assertEqual(set(review), {r["id"] for r in fields if not r["owners"]})
        self.assertEqual((len(review), sum(bool(r["government_id"]) for r in review.values())), (648, 225))
        self.assertEqual(sum(bool(r["detail"]["government_unit_id_raw"]) for r in fields), 482)
        issues = [v for c in self.countries.values() for v in c["location_review"].values()]
        self.assertEqual(Counter(r["reason"] for r in issues), {"no_point": 60, "inside_other": 7, "offshore_other": 6})
        self.assertEqual(sum(bool(r.get("sole_match")) for r in issues), 4)
        self.assertEqual(sum(bool(r.get("outline_available")) for r in issues), 5)

    def test_processing_is_not_a_map_point(self):
        sites = self.countries["BRA"]["rare_earth_sites"]
        self.assertEqual(sites["BRA0246"]["status_raw"], "Inactive")
        self.assertEqual(sites["BRA0288"]["owners"], [dict(name="Serra Verde Group", share_pct=100)])
        self.assertEqual(sites["BRA0288"]["status_raw"], "Assumed active")
        for site in sites.values():
            self.assertIsNone(site["location"])
            self.assertTrue(site["capacity"]["estimated"])
            self.assertNotIn("production", site)

    def test_monthly_basis_and_missing_history(self):
        doc = read(MONTHLY)
        check_monthly(doc)
        self.assertEqual(len(doc["countries"]), 42)
        self.assertEqual(doc["countries"]["MEX"]["2026-08"][:2], [121.09, "121.0900000000"])
        with self.assertRaises(ValueError):
            check_history({"MEX": {}}, doc["countries"])
        doc["basis"] = "dry natural gas"
        with self.assertRaises(ValueError):
            check_monthly(doc)

    def test_well_layers_do_not_imply_activity(self):
        files = {p.relative_to(ROOT).as_posix(): read(p) for p in ROOT.rglob("*.json")}
        rows = [r for path, records in files.items() if "/inventory-" in path for r in records]
        self.assertEqual(Counter(r["country_iso3"] for r in rows), dict(MEX=32740, BOL=1457, PER=12972))
        self.assertEqual(sum(r["status_ogim"] == "PRODUCING" for r in rows), 6680)
        self.assertEqual(sum(r["geo_check"] == "offshore_ok" for r in rows), 3033)
        next(r for r in rows if r["country_iso3"] == "PER")["status_raw"] = "ACTIVE"
        with self.assertRaisesRegex(ValueError, "Invalid OGIM"):
            validate(files)
