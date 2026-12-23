import unittest
from copy import deepcopy

from build import HISTORY_BASIS
from fetch_gem import DATA
from gem_draft import check_published, is_target, merge
from metals import icmm_site
from regional import HISTORY_REGION, LATER_DETAIL, REGIONS
from validate import load_bundle

BASE = dict(id="gem-gcmt:M1", name="Mine", country_iso3="KAZ", facility_type="coal_mine", location=dict(lon=1, lat=2),
            metrics=[dict(kind="production", value=1, basis="Production (Mtpa)", unit="Mtpa", year=2024)])


class GemDraftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = load_bundle(DATA)

    def site(self):
        site = deepcopy(BASE)
        site["metrics"].append(dict(kind="production", value=2, basis=HISTORY_BASIS, unit="Mt", year=2024))
        site["detail"] = dict(coal_type="Bituminous")
        return site

    def test_only_detail_and_annual_output_are_added(self):
        old = dict(deepcopy(BASE), geo_check="ok", related_iso3=[])
        check_published(self.site(), old)
        result = merge(self.site(), old)
        self.assertEqual({k: result[k] for k in old if k != "metrics"}, {k: old[k] for k in old if k != "metrics"})
        self.assertEqual(len(result["metrics"]), 2)
        self.assertEqual(merge(self.site(), result), result)

    def test_key_order_matches_the_full_build(self):
        old = dict(deepcopy(BASE), source={}, geo_check="ok", related_iso3=[])
        self.assertEqual(list(merge(self.site(), old))[-3:], ["detail", "geo_check", "related_iso3"])
        for name, rows in self.files.items():
            if name.startswith("countries/"):
                for f in rows:
                    if f["id"].startswith("gem-") and "detail" in f:
                        self.assertLess(list(f).index("detail"), list(f).index("geo_check"), f["id"])

    def test_countries_without_a_map_shape_are_counted(self):
        listed = self.files["audit/geo_check_report.json"]["no_map_feature"]
        self.assertEqual(listed, {iso: len(self.files[f"countries/{iso}.json"]) for iso in listed})
        self.assertEqual(listed["SGP"], 6)

    def test_a_changed_published_value_stops_the_run(self):
        for key, value in (("name", "Other"), ("location", dict(lon=9, lat=2)), ("metrics", [])):
            with self.assertRaises(ValueError):
                check_published(self.site(), dict(deepcopy(BASE), **{key: value}))

    def test_finished_regions_are_not_targets(self):
        self.assertFalse(is_target(dict(country_iso3="RUS", facility_type="coal_mine")))
        self.assertFalse(is_target(dict(country_iso3="IDN", facility_type="coal_mine")))
        self.assertTrue(is_target(dict(country_iso3="IDN", facility_type="steel_plant")))

    def test_every_later_region_has_detail_and_no_estimates(self):
        audit = self.files["audit/geo_check_report.json"]
        for name in LATER_DETAIL:
            left_out = {(r["id"], r["year"]) for k in ("excluded_history", "conflicting_history") for r in audit[name].get(k, [])}
            for iso in REGIONS[name]:
                for f in self.files.get(f"countries/{iso}.json", []):
                    if not f["id"].startswith("gem-"):
                        continue
                    self.assertIn("detail", f)
                    self.assertEqual(HISTORY_REGION[iso], name)
                    for m in f["metrics"]:
                        if m["basis"] == HISTORY_BASIS:
                            self.assertNotIn((f["id"].split(":")[1], m["year"]), left_out)

    def test_conflicting_source_rows(self):
        self.assertEqual(self.files["audit/geo_check_report.json"]["north_america"]["conflicting_history"], [dict(id="M4638", year=2021)])

    def test_europe_has_gem_detail_only(self):
        self.assertEqual((len(REGIONS["europe"]), len(set(REGIONS["europe"]))), (45, 45))
        self.assertNotIn("PRK", {iso for scope in REGIONS.values() for iso in scope})
        rows = [f for iso in REGIONS["europe"] for f in self.files.get(f"countries/{iso}.json", [])]
        annual = {(f["id"], m["year"]): m["value"] for f in rows for m in f["metrics"] if m["basis"] == HISTORY_BASIS}
        self.assertEqual((len(annual), len({i for i, _ in annual})), (571, 108))
        self.assertEqual(sum(len(f.get("detail", {}).get("units", [])) for f in rows), 408)
        # The December 2024 history supplement of the same tracker gives the same figure.
        self.assertEqual(annual["gem-gcmt:M0460", 2017], 22.1)
        # Nothing national has been read for Europe, so no file may claim an empty national result.
        manifest = self.files["manifest.json"]
        self.assertIn("europe", manifest["regional_detail"])
        for names in (manifest["metal_regions"], manifest["country_summary"]["regions"]):
            self.assertNotIn("europe", names)
        self.assertNotIn("POL", self.files["country_summary.json"])

    def test_saudi_detail_does_not_widen_the_icmm_scope(self):
        # Otherwise cis_draft.py meets an unpublished smelter and stops for every region.
        row = ["ICMM08715", "High", "Ras Al Khair Refinery", "Ras Al Khair Smelter", 27.5, 49.2, "Smelter; Refinery; Plant",
               "Saudi Arabia", "Africa and the Middle East", "alumina", "aluminium", ""]
        self.assertIsNone(icmm_site(row, "SAU"))
        self.assertEqual(icmm_site(row, "ARE")["facility_type"], "smelter")
        saudi = [f for f in self.files["countries/SAU.json"] if f["id"].startswith("icmm:")]
        self.assertTrue(saudi)
        self.assertTrue(all("group_names" not in f["detail"] for f in saudi))


if __name__ == "__main__":
    unittest.main()
