import json
import unittest
from collections import Counter
from copy import deepcopy

from africa import GIS_LINKS, HISTORY_LINKS, YEARBOOK_LINKS
from check_usgs import discover
from fetch_gem import DATA, SOURCES
from regional import AFRICA, LATAM, MENA, SEA
from validate import load_bundle, validate_record


class AfricaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle = load_bundle(DATA)
        cls.rows = [r for iso in AFRICA for r in cls.bundle.get(f"countries/{iso}.json", [])]
        cls.sites = {r["id"]: r for r in cls.rows}

    def test_scope_and_geography(self):
        self.assertEqual(len(set(AFRICA)), 52)
        self.assertFalse(set(AFRICA).intersection(MENA + SEA + LATAM + ("SAU",)))
        self.assertTrue(set(AFRICA) <= self.bundle["index.json"].keys())
        self.assertEqual(len(self.rows), len(self.sites))
        self.assertEqual(len({r["country_iso3"] for r in self.rows}), 38)
        self.assertEqual(Counter(r["geo_check"] for r in self.rows),
                         {"ok": 847, "near_border": 6, "offshore_ok": 245, "mismatch": 9, None: 124})
        self.assertEqual(Counter(r["facility_type"] for r in self.rows),
                         dict(oil_gas_field=516, oil_refinery=31, metal_mine=359, coal_mine=205,
                              ore_mine=74, steel_plant=26, smelter=15, processing_plant=5))
        self.assertNotIn("countries/REU.json", self.bundle)
        self.assertIsNone(self.bundle["index.json"]["REU"]["oil"]["count"])

    def test_energy_and_joint_project(self):
        f = self.sites["gem-goget:L100000313151"]
        project, = f["detail"]["projects"]
        self.assertEqual((f["country_iso3"], project["country_iso3"], project["id"]),
                         ("MRT", "SEN", "L100000313150"))
        self.assertEqual(self.sites["gem-goget:L100000318588"]["shared_with"], ["COG"])
        dangote = self.sites["ct:712785"]
        capacity, = dangote["metrics"]
        self.assertEqual((dangote["country_iso3"], capacity["kind"], capacity["value"], capacity["unit"]),
                         ("NGA", "capacity", 650000, "BBL per day"))
        fields = [r for r in self.rows if r["facility_type"] == "oil_gas_field"]
        self.assertEqual(sum(bool(r["owners"]) for r in fields), 402)
        self.assertEqual(sum(bool(r["operator"]) for r in fields), 410)

    def test_country_series_keep_two_congos_separate(self):
        root = DATA.parent / "energy_production"
        monthly = json.loads((root / "monthly_v1.json").read_bytes())["countries"]
        national = json.loads((root / "national_v1.json").read_bytes())["countries"]
        self.assertTrue(set(AFRICA) <= national.keys())
        self.assertEqual(sum(len(monthly[i]) for i in AFRICA), 14429)
        for iso, value in (("COD", 14), ("COG", 283), ("SDN", 30), ("SSD", 130)):
            self.assertEqual(monthly[iso]["2026-08"][0], value)
        self.assertEqual(monthly["NGA"]["2026-08"][1], "1698.2377088130")
        last = national["REU"]["gas"]["production"][-1]
        self.assertEqual((last["year"], last["raw"]), (2011, "0"))
        self.assertEqual(national["REU"]["coal"]["production"][-1]["year"], 2021)
        self.assertTrue(set(AFRICA) <= self.bundle["country_summary.json"].keys())

    def test_mineral_links_and_provenance(self):
        self.assertEqual((len(HISTORY_LINKS), len(YEARBOOK_LINKS), len(GIS_LINKS)), (55, 117, 31))
        self.assertFalse(GIS_LINKS.keys() & YEARBOOK_LINKS.keys())
        self.assertFalse({"MOZ001", "MOZ002"} & {v[0] for v in GIS_LINKS.values()})
        for uid, (gid, _, _, name) in GIS_LINKS.items():
            site = self.sites["usgs:" + uid]
            detail = site["detail"]
            self.assertEqual((site["name"], detail["location_source_key"], detail["location_source_id"]),
                             (name, "africa_gis", gid))
        for uid in ("BDI0024", "MDG0040"):
            mine = deepcopy(self.sites["usgs:" + uid])
            self.assertEqual(mine["commodities"], ["rare_earths"])
            self.assertEqual(mine["location"]["accuracy"], "approximate")
            mine["detail"]["location_source_key"] = "indopac"
            with self.assertRaises(ValueError):
                validate_record(mine, uid[:3])

    def test_new_africa_gis_edition_triggers_review(self):
        items = [{"id": SOURCES[k]["catalog_id"], "title": v} for k, v in (
            ("mcs", "Mineral Commodity Summaries 2026 Data Release"),
            ("myb_production", "2024 Minerals Yearbook, volume III"),
            ("indopac", "Geospatial Data for the Indo-Pacific"),
            ("africa_gis", "Geospatial Data for the Mineral Industries of Africa"))]
        items.append(dict(id="new", title="Geospatial Data for the Mineral Industries of Africa 2027"))
        changes = discover(dict(total=len(items), items=items), SOURCES)
        self.assertEqual([title for title, _ in changes], [items[-1]["title"]])
