"""CIS and Central Asia: exact additions, separate definitions and honest gaps."""
from collections import Counter
import copy
import json
import unittest

from cis import HISTORY_LINKS, YEARBOOK_LINKS
import cis_draft
from fetch_gem import BUILD_SOURCES, DATA, SOURCES
import refresh_cis
from regional import CIS, GEM_PENDING, REGIONS, in_scope
from validate import load_bundle, validate_record

ROOT = DATA.parent


def read(path):
    return json.loads((ROOT / path).read_bytes())


class CISTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = load_bundle(DATA)
        cls.sites = {f["id"]: f for iso in CIS for f in cls.files[f"countries/{iso}.json"]}
        cls.summary = cls.files["country_summary.json"]

    def test_scope_excludes_non_members(self):
        self.assertEqual(REGIONS["cis_central_asia"], CIS)
        self.assertEqual(len(CIS), 10)
        self.assertFalse({"RUS", "UKR", "MNG"} & set(CIS))
        self.assertEqual(self.files["manifest.json"]["regional_detail"]["cis_central_asia"], list(CIS))

    def test_facility_additions(self):
        self.assertEqual(Counter(f["facility_type"] for f in self.sites.values()), {
            "oil_gas_field": 111, "metal_mine": 54, "coal_mine": 42, "steel_plant": 18, "ore_mine": 14,
            "oil_refinery": 12, "smelter": 7})
        self.assertEqual(Counter(f["country_iso3"] for f in self.sites.values() if f["facility_type"] == "oil_refinery"),
                         {"KAZ": 4, "UZB": 3, "TKM": 2, "BLR": 2, "AZE": 1})

    def test_gem_detail_is_reported_as_pending(self):
        self.assertEqual(GEM_PENDING, ("cis_central_asia", "ukraine", "mongolia", "northeast_asia"))
        countries = self.files["audit/geo_check_report.json"]["cis_central_asia"]["countries"]
        self.assertEqual({v["status"] for v in countries.values()}, {"gem_detail_pending"})
        for f in self.sites.values():
            if f["id"].startswith("gem-"):
                self.assertNotIn("detail", f)
                self.assertFalse(in_scope(f["country_iso3"], f["facility_type"]))

    def test_refinery_capacity_is_not_output(self):
        for f in self.sites.values():
            if f["facility_type"] != "oil_refinery":
                continue
            self.assertEqual([m["kind"] for m in f["metrics"]], ["capacity"])
            self.assertIsNone(f["detail"]["owner_as_of"])
            self.assertIsNone(f["operator"])
            self.assertTrue(all(o["share_pct"] is None for o in f["owners"] or []))
            self.assertIn("ct_owner_" + f["id"][3:], BUILD_SOURCES)
            wrong = copy.deepcopy(f)
            wrong["metrics"][0]["kind"] = "production"
            with self.assertRaises(ValueError):
                validate_record(wrong, f["country_iso3"])
        self.assertIsNone(self.sites["ct:712773"]["owners"])

    def test_uranium_content_and_estimates(self):
        kaz = self.summary["KAZ"]["uranium_ore"]
        self.assertEqual([(m["year"], m["value"]) for m in kaz["production"]],
                         [(2020, 19587), (2021, 21834), (2022, 21279), (2023, 21112), (2024, 23270)])
        self.assertTrue(all("U content" in m["basis"] for m in kaz["production"]))
        uzb = self.summary["UZB"]["uranium_ore"]
        self.assertEqual([m["year"] for m in uzb["source_estimates"]], [2020, 2024])
        self.assertEqual([m["year"] for m in uzb["production"]], [2021, 2022, 2023])

    def test_missing_national_metals_stay_missing(self):
        self.assertEqual({v["status"] for v in self.summary["TKM"].values()}, {"none_in_source"})
        self.assertEqual(self.summary["KAZ"]["lithium"]["status"], "none_in_source")

    def test_links_need_exact_names(self):
        refs = {r["id"]: r for iso in CIS for p in self.summary[iso].values() for r in p["facility_refs"]}
        for uid, (label, code, name) in YEARBOOK_LINKS.items():
            self.assertEqual((refs[uid]["name"], refs[uid]["linked_id"]), (label, "icmm:ICMM" + code))
            self.assertEqual(self.sites["icmm:ICMM" + code]["name"], name)
        for uid in ("KAZ0075", "KAZ0069", "ARM0008", "UZB0016", "TJK0033"):
            self.assertIsNone(refs[uid]["linked_id"])

    def test_history_is_dated_and_has_no_calculated_metal(self):
        rows = [m for f in self.sites.values() for m in f["metrics"] if m.get("source_key") == "jasansky"]
        self.assertEqual(len(rows), 85)
        self.assertEqual({m["facility_id"] for m in rows}, set(HISTORY_LINKS))
        self.assertNotIn("COM00089.00", HISTORY_LINKS)
        # Metal content calculated from grades is only accepted where the report states gold output itself.
        self.assertEqual({m["facility_id"] for m in rows if m["basis"].startswith("Mass of commodity")},
                         {"COM01253.00", "COM01418.00"})
        for f in self.sites.values():
            if f.get("detail", {}).get("owner_history"):
                self.assertIsNone(f["owners"])

    def test_pending_locations_were_not_filled(self):
        self.assertEqual(Counter(f["country_iso3"] for f in self.sites.values() if f["geo_check"] is None),
                         {"TKM": 20, "AZE": 3})
        for iso, uid in (("RUS", "L100000312326"), ("RUS", "L100000313933"),
                         ("RUS", "L100000313934"), ("RUS", "L100000318575")):
            site, = [f for f in self.files[f"countries/{iso}.json"] if f["id"] == "gem-goget:" + uid]
            self.assertEqual(site["geo_check"], "mismatch")

    def test_annual_energy_and_reported_zero(self):
        data = read("energy_production/national_v1.json")["countries"]
        last = {iso: data[iso]["oil"]["production"][-1] for iso in CIS}
        self.assertEqual({r["year"] for r in last.values()}, {2025})
        self.assertEqual((last["ARM"]["value"], last["ARM"]["raw"]), (0, "0"))
        self.assertAlmostEqual(last["KAZ"]["value"], 2046.61, 2)

    def test_monthly_definitions_and_no_forecast(self):
        doc = read("energy_production/cis_monthly_v1.json")
        self.assertEqual(set(doc["steo"]["countries"]), {"AZE", "KAZ"})
        for item in doc["steo"]["countries"].values():
            self.assertEqual((item["last_historical"], max(item["history"])), ("2026-08", "2026-08"))
            self.assertNotIn("outlook_only", item)
        self.assertEqual(set(doc["ngpl"]["countries"]), set(CIS))
        self.assertEqual(doc["inputs"]["eiao"]["sha256"], SOURCES["monthly_eiao"]["sha256"])

    def test_drilling_sites_are_historical(self):
        index = read("wells/cis/index.json")
        self.assertEqual(index["shards"], {"AZE/ihfc.json": 6, "KAZ/ihfc.json": 1})
        refresh_cis.validate_public()
        rows = read("wells/cis/AZE/ihfc.json")
        self.assertTrue(all(r["status_raw"] is None and r["operator"] is None for r in rows))
        self.assertIn("Not a count of current wells", index["changes"])

    def test_stage_refuses_other_country_changes(self):
        old = {"index.json": {"SAU": {"oil": 1}}, "manifest.json": {"sources": {}}}
        files = {"index.json": {"SAU": {"oil": 2}}, "manifest.json": {"sources": {}}}
        with self.assertRaises(ValueError):
            cis_draft.guard(old, files)


if __name__ == "__main__":
    unittest.main()
