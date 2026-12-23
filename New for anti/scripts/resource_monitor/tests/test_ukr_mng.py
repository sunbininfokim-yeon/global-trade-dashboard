"""Ukraine and Mongolia: separate regions, separate files, pending GEM detail."""
from collections import Counter
import json
import unittest

from fetch_gem import DATA
import refresh_cis
from regional import CIS, REGIONS
from ukr_mng import YEARBOOK_LINKS
from validate import load_bundle

ROOT = DATA.parent


def read(path):
    return json.loads((ROOT / path).read_bytes())


class UkraineMongoliaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = load_bundle(DATA)
        cls.sites = {iso: {f["id"]: f for f in cls.files[f"countries/{iso}.json"]} for iso in ("UKR", "MNG")}
        cls.summary = cls.files["country_summary.json"]

    def test_not_grouped_with_the_cis(self):
        self.assertEqual((REGIONS["ukraine"], REGIONS["mongolia"]), (("UKR",), ("MNG",)))
        self.assertFalse({"UKR", "MNG"} & set(CIS))
        self.assertFalse(any(k.startswith(("UKR", "MNG")) for k in read("wells/cis/index.json")["shards"]))
        self.assertFalse({"UKR", "MNG"} & read("energy_production/cis_monthly_v1.json")["ngpl"]["countries"].keys())

    def test_facilities(self):
        self.assertEqual(Counter(f["facility_type"] for f in self.sites["UKR"].values()), {
            "coal_mine": 57, "ore_mine": 16, "oil_gas_field": 16, "steel_plant": 13, "oil_refinery": 6, "metal_mine": 3})
        self.assertEqual(Counter(f["facility_type"] for f in self.sites["MNG"].values()), {
            "coal_mine": 30, "ore_mine": 17, "metal_mine": 4, "oil_gas_field": 1})
        for f in self.sites["UKR"].values():
            if f["facility_type"] == "oil_refinery":
                self.assertEqual((f["status"], f["operator"], f["detail"]["owner_as_of"]), ("unknown", None, None))
                self.assertEqual([m["kind"] for m in f["metrics"]], ["capacity"])

    def test_oyu_tolgoi_history(self):
        site = self.sites["MNG"]["icmm:ICMM13722"]
        rows = [m for m in site["metrics"] if m.get("source_key") == "jasansky"]
        self.assertEqual(Counter(m["commodity"] for m in rows), {"copper": 5, "gold": 5})
        self.assertEqual({m["year"] for m in rows}, set(range(2014, 2019)))
        self.assertIsNone(site["owners"])
        for uid, (_, code, name) in YEARBOOK_LINKS.items():
            self.assertEqual(self.sites["MNG"]["icmm:ICMM" + code]["name"], name)

    def test_small_output_is_not_zero(self):
        graphite = self.summary["UKR"]["graphite"]
        self.assertFalse(any(m["value"] == 0 and m["source"] == "mcs"
                             for k in ("production", "source_estimates") for m in graphite[k]))
        self.assertEqual([(m["year"], m["value"]) for m in self.summary["UKR"]["uranium_ore"]["production"]],
                         [(2020, 744), (2021, 455), (2022, 100), (2023, 340), (2024, 288)])

    def test_monthly_and_drilling_files(self):
        refresh_cis.validate_public()
        doc = read("energy_production/ukr_mng_monthly_v1.json")
        self.assertNotIn("steo", doc)
        self.assertEqual({k: max(v) for k, v in doc["ngpl"]["countries"].items()}, {"UKR": "2016-12", "MNG": "2026-08"})
        index = read("wells/ukr_mng/index.json")
        self.assertEqual(index["shards"], {"UKR/ihfc.json": 267})
        rows = read("wells/ukr_mng/UKR/ihfc.json")
        # Both maps must agree, so sites where the two maps disagree stay out.
        self.assertTrue(all(r["geo_check"] == "ok" and r["status_raw"] is None for r in rows))


if __name__ == "__main__":
    unittest.main()
