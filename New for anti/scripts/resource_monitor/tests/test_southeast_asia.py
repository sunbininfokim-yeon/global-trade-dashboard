"""Southeast Asian supplement: reviewed links, exact points, dated histories and gaps that stay open."""
from collections import Counter
from copy import deepcopy
import json
import unittest

from cis_draft import only_added
from fetch_gem import DATA
from production import GEM_HISTORY, LINKS, gem_country, history_target
from regional import SEA
import site_fixes
from southeast_asia import APPROXIMATE, COAL, HISTORY_LINKS, POINTS, PROCESSING_SITES, YEARBOOK_LINKS
from validate import validate_record


def read(path):
    return json.loads((DATA / path).read_bytes())


class SoutheastAsiaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sites = {f["id"]: f for iso in SEA for f in read(f"countries/{iso}.json")}
        cls.summary = read("country_summary.json")

    def history(self, fid):
        return [m for m in self.sites[fid]["metrics"] if m.get("source_key") == "jasansky"]

    def test_new_points_are_reviewed_and_exact_pairs(self):
        points = [self.sites["usgs:" + uid] for uid in POINTS]
        self.assertEqual(Counter(f["country_iso3"] for f in points), {"VNM": 24, "MYS": 12, "PHL": 9, "MMR": 5, "SGP": 2})
        for uid, (gid, _, old, new) in POINTS.items():
            f = self.sites["usgs:" + uid]
            self.assertEqual((f["name"], f["detail"]["location_source_id"], f["detail"]["location_name"]), (new, gid, old))
            self.assertIn(f["geo_check"], ("ok", "near_border"))
            self.assertIsNone(f["owners"])
            self.assertNotEqual(f["detail"]["subnational"], "NA")
        self.assertEqual({self.sites["usgs:" + u]["location"]["accuracy"] for u in APPROXIMATE}, {"approximate"})
        self.assertFalse(POINTS.keys() & YEARBOOK_LINKS.keys())

    def test_held_facilities_stay_unlinked(self):
        refs = {r["id"]: r for iso in SEA for item in self.summary[iso].values() for r in item["facility_refs"]}
        for uid in ("PHL0046", "PHL0063", "PHL0025", "PHL0045", "LAO0022", "IDN0088",
                    "MMR0046", "MMR0099", "MMR0100", "VNM0096", "VNM0097"):
            self.assertIsNone(refs[uid]["linked_id"], uid)

    def test_wetar_is_indonesian(self):
        # ICMM files the island under Timor-Leste. The point is on Indonesian land and USGS lists the mine in Maluku.
        f = self.sites["icmm:ICMM08937"]
        self.assertEqual((f["country_iso3"], f["geo_check"], f["detail"]["country_raw"]), ("IDN", "ok", "TLS"))
        self.assertEqual(f["operator"], "PT Batutua Tembaga Raya (USGS 2024)")
        self.assertNotIn(f["id"], {r["id"] for r in read("countries/TLS.json")})
        self.assertEqual(site_fixes.country("ICMM08937", "Wetar", "TLS"), "IDN")
        self.assertEqual(site_fixes.country("ICMM08280", "Grasberg", "IDN"), "IDN")
        for name, iso in (("Wetar", "IDN"), ("Wetar North", "TLS")):
            with self.assertRaises(ValueError):  # ICMM changed the row
                site_fixes.country("ICMM08937", name, iso)

    def test_links_never_name_one_operator_for_two(self):
        monywa = self.sites["icmm:ICMM14287"]
        self.assertEqual(len({r["operator"] for r in monywa["detail"]["operator_history"]}), 2)
        self.assertIsNone(monywa["operator"])
        for uid, (_, code, name) in YEARBOOK_LINKS.items():
            f = self.sites["icmm:ICMM" + code]
            self.assertEqual(f["name"], name)
            self.assertIn(uid, f["detail"]["usgs_refs"])
            self.assertIsNone(f["owners"])

    def test_coal_history(self):
        same = "Coal mined / Clean coal (same reported value) / "
        kinds = Counter()
        for uid, (fid, _, name) in COAL.items():
            f, rows = self.sites[fid], self.history(fid)
            self.assertEqual((f["name"], f["country_iso3"], {m["facility_id"] for m in rows}), (name, "IDN", {uid}))
            self.assertEqual(gem_country(uid), "IDN")
            bases = {m["basis"].split(" / ")[0] if not m["basis"].startswith(same) else "same" for m in rows}
            self.assertIn(bases, ({"same"}, {"Coal mined", "Clean coal"}))
            kinds[len(bases)] += 1
            self.assertEqual(len({(m["year"], m["basis"]) for m in rows}), len(rows))
            self.assertTrue(all(m["unit"] == "t" and 2000 <= m["year"] <= 2020 for m in rows))
        self.assertEqual(sum(kinds.values()), 36)
        kpc = {m["basis"]: m["value"] for m in self.history("gem-gcmt:M0678") if m["year"] == 2013}
        self.assertEqual(kpc, {"Coal mined / Coal (unspecified)": 49800000, "Clean coal / Coal (unspecified)": 53400000})

    def test_coal_history_agrees_with_gem_where_years_overlap(self):
        for fid, year, tonnes in (("gem-gcmt:M0662", 2019, 15400000), ("gem-gcmt:M0661", 2020, 30480000)):
            gem, = [m for m in self.sites[fid]["metrics"] if m["year"] == year and "Coal Output" in m["basis"]]
            old, = [m for m in self.history(fid) if m["year"] == year]
            self.assertEqual((old["value"], round(gem["value"] * 1e6)), (tonnes, tonnes))

    def test_metal_history(self):
        self.assertEqual({m["reporting_period"] for m in self.history("icmm:ICMM14195")}, {None, "July-June"})
        self.assertNotIn(2008, {m["year"] for m in self.history("icmm:ICMM14195")})
        smelter, mine = self.history("icmm:ICMM18181"), self.history("icmm:ICMM22370")
        self.assertEqual({m["basis"] for m in smelter}, {"Mass of output materials / Nickel in ferronickel"})
        self.assertEqual([m["year"] for m in smelter], list(range(2000, 2020)))
        self.assertEqual({m["basis"] for m in mine}, {"Ore mined / Nickel dominant ore"})
        self.assertEqual(history_target("COM01002.00", "processing"), "icmm:" + PROCESSING_SITES["COM01002.00"][0])
        self.assertTrue(HISTORY_LINKS.keys() <= LINKS.keys() and COAL.keys() <= GEM_HISTORY.keys())

    def test_operator_total_is_not_a_product_the_site_lacks(self):
        maco = self.sites["icmm:ICMM06124"]
        self.assertEqual([(m["commodity"], m["year"]) for m in maco["metrics"]], [("gold", 2024)])
        ref, = [r for r in self.summary["PHL"]["silver"]["facility_refs"] if r["id"] == "PHL0042"]
        self.assertEqual(ref["production"][0]["year"], 2024)

    def test_open_gaps_are_not_zero(self):
        self.assertEqual(Counter(f["country_iso3"] for f in self.sites.values() if f["geo_check"] is None),
                         {"MYS": 12, "IDN": 9, "THA": 4, "VNM": 2, "BRN": 1, "TLS": 1})
        for iso in ("BRN", "TLS"):
            for item in self.summary[iso].values():
                self.assertEqual((item["production"], item["production_status"]), ([], "none_in_source"))

    def test_validator_and_guard_reject_changes(self):
        site = self.sites["gem-gcmt:M0678"]
        validate_record(site, "IDN")
        bad = deepcopy(site)
        next(m for m in bad["metrics"] if m.get("source_key"))["basis"] = "Coal sold / Coal (unspecified)"
        with self.assertRaises(ValueError):
            validate_record(bad, "IDN")
        only_added(site, deepcopy(site))
        for key, value in (("status", "closed"), ("metrics", site["metrics"][1:])):
            with self.assertRaises(ValueError):
                only_added(site, dict(site, **{key: value}))


if __name__ == "__main__":
    unittest.main()
