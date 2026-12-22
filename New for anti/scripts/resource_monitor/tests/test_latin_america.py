import unittest
from collections import Counter

from latin_america import HISTORY_LINKS, YEARBOOK_LINKS
from regional import HISTORY_BASIS, LATAM, MENA, SEA, link_projects
from validate import DATA, load_bundle


class LatinAmericaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        files = load_bundle(DATA)
        cls.geo = files["audit/geo_check_report.json"]
        cls.audit = cls.geo["latin_america"]
        cls.facilities = {f["id"]: f for iso in LATAM for f in files.get(f"countries/{iso}.json", [])}
        cls.summary = {iso: files["country_summary.json"][iso] for iso in LATAM}
        cls.pending = {r["id"] for r in files["audit/review_queue.json"]["pending"]
                       if r["region"] == "latin_america"}

    def test_country_and_boundary_coverage(self):
        self.assertEqual(set(LATAM), {"GUF"} | {iso for iso, region in self.geo["boundary_regions"].items()
                          if region in ("Caribbean", "Central America", "South America")})
        self.assertTrue(set(LATAM).isdisjoint(MENA + SEA))
        self.assertEqual(len(set(LATAM)), 47)
        items = list(self.facilities.values())
        self.assertEqual(len({f["country_iso3"] for f in items}), 27)
        self.assertEqual(Counter(f["facility_type"] for f in items),
                         dict(oil_gas_field=1224, coal_mine=52, ore_mine=89, steel_plant=58, oil_refinery=61,
                              metal_mine=545, smelter=26, processing_plant=6))
        self.assertEqual(Counter(f["geo_check"] for f in items),
                         {"ok": 1668, "near_border": 6, "offshore_ok": 314, None: 60, "mismatch": 13})
        self.assertEqual(self.pending, {f["id"] for f in items if f["geo_check"] in (None, "mismatch")})
        self.assertTrue(all(f["location"]["lat"] is None for f in items if f["country_iso3"] == "GRD"))
        self.assertIsNone(self.audit["countries"]["HTI"]["facilities"])
        self.assertIsNone(self.audit["countries"]["CRI"]["facilities"])
        self.assertEqual(sum(len(v["production"]) for v in self.summary["CRI"].values()), 2)

    def test_joint_projects_keep_source_country(self):
        links = self.audit["cross_border_links"]
        self.assertEqual(len(links), 3)
        for link in links:
            f = self.facilities["gem-goget:" + link["field_id"]]
            self.assertEqual(f["country_iso3"], "TTO")
            self.assertEqual(f["detail"]["projects"][0]["country_iso3"], "VEN")
            self.assertEqual(f["detail"]["projects"][0]["id"], link["project_id"])
        fake = {"Country/Area": "Venezuela", "Project ID": "L100000320702",
                "Project Name": "Unrelated", "Units (list of IDs)": "L100000310909"}
        with self.assertRaisesRegex(ValueError, "Cross-country"):
            link_projects([(1, fake)], {"L100000310909": {"country_iso3": "TTO"}},
                          {"Venezuela": "VEN"}, {}, LATAM)

    def test_furnaces_and_annual_coal(self):
        units = [u for f in self.facilities.values() for u in f.get("detail", {}).get("units", [])]
        self.assertEqual(Counter(r["type"] for r in units), dict(EAF=71, BF=42, BOF=37, DRI=36))
        self.assertEqual(len({r["id"] for r in units}), 186)
        history = {(k, m["year"]): m["value"] for k, f in self.facilities.items()
                   for m in f["metrics"] if m["basis"] == HISTORY_BASIS}
        self.assertEqual(len(history), 65)
        self.assertEqual(history["gem-gcmt:M0440", 2025], 14)
        self.assertNotIn(("gem-gcmt:M0440", 2024), history)

    def test_country_production_and_source_estimates(self):
        entries = [e for country in self.summary.values() for e in country.values()]
        self.assertEqual([sum(len(e[k]) for e in entries) for k in
                          ("production", "reserves", "source_estimates", "facility_refs")],
                         [612, 40, 278, 609])
        self.assertEqual(sum(bool(any(e["production"] for e in c.values()))
                             for c in self.summary.values()), 20)
        self.assertTrue(all(m["year"] <= 2024 and not m["estimated"]
                            for e in entries for m in e["production"]))
        self.assertEqual(sum(m["year"] == 2025 for e in entries for m in e["source_estimates"]), 45)
        for iso, key in (("BRA", "rare_earths"), ("CUB", "cobalt")):
            self.assertFalse(self.summary[iso][key]["production"])
            self.assertTrue(self.summary[iso][key]["source_estimates"])
        ree = self.summary["BRA"]["rare_earths"]["facility_refs"]
        self.assertEqual({r["id"] for r in ree}, {"BRA0246", "BRA0288"})
        self.assertTrue(all(r["linked_id"] is None for r in ree))

    def test_project_and_national_lithium_are_separate(self):
        mine = self.facilities["icmm:ICMM15709"]
        m, = mine["metrics"]
        self.assertEqual((m["facility_id"], m["scope"], m["year"], m["unit"], m["value"]),
                         ("ARG0049", "project", 2024, "t", 25400))
        arg = self.summary["ARG"]["lithium"]
        self.assertIn(69515, [x["value"] for x in arg["production"]
                              if x["year"] == 2024 and "Lithium carbonate" in x["basis"]])
        self.assertEqual(next(r["linked_id"] for r in arg["facility_refs"] if r["id"] == "ARG0049"),
                         mine["id"])

    def test_verified_mine_links_and_no_cuban_proxy(self):
        entries = [r for country in self.summary.values() for e in country.values() for r in e["facility_refs"]]
        self.assertEqual(len({r["id"] for r in entries}), 443)
        self.assertEqual({r["id"] for r in entries if r["linked_id"]}, YEARBOOK_LINKS.keys())
        history = [m for f in self.facilities.values() for m in f["metrics"] if m.get("source_key") == "jasansky"]
        self.assertEqual({m["facility_id"] for m in history}, HISTORY_LINKS.keys())
        self.assertEqual((len(history), len(HISTORY_LINKS), len(YEARBOOK_LINKS)), (1404, 100, 146))
        self.assertNotIn("COM00828.00", HISTORY_LINKS)
        self.assertFalse(self.facilities["icmm:ICMM14463"]["metrics"])
        site = self.facilities["icmm:ICMM01433"]
        row, = [m for m in site["metrics"] if m["row"] == "commodities:2855"]
        self.assertEqual((row["commodity"], row["year"], row["value"]), ("copper", 2018, 1167900))
