import copy
import unittest
from collections import Counter

from build import BORDER_KM, DATA, add_metric, facility, owners, point, shared
from fetch_gem import verify
from geo import World
from regional import EXTRACTION
from metals import PRODUCTS, icmm_site
from validate import load_bundle, validate, validate_record


def square(iso, x):
    ring = [[x, 0], [x+1, 0], [x+1, 1], [x, 1], [x, 0]]
    return dict(id=iso, properties={"name": iso}, geometry=dict(type="Polygon", coordinates=[ring]))


class GeoTests(unittest.TestCase):
    def setUp(self):
        self.world = World(dict(features=[square("AAA", 0), square("BBB", 1), square("ATA", 3)]))

    def check(self, lon, lat, setting="unknown"):
        loc = dict(lon=lon, lat=lat, setting=setting)
        return self.world.check("AAA", loc, BORDER_KM)[0]

    def test_border_order_and_offshore(self):
        self.assertNotIn("ATA", self.world.countries)
        self.assertEqual(self.check(.2, .9), "ok")
        self.assertEqual(self.check(1.001, .9), "mismatch")
        self.assertEqual(self.check(-.08, .5), "near_border")
        self.assertEqual(self.check(-.2, .5), "mismatch")
        self.assertEqual(self.check(-.2, .5, "offshore"), "offshore_ok")
        self.assertEqual(self.check(2.2, .5, "offshore"), "mismatch")
        self.assertIsNone(self.check(None, None))

    def test_no_coord_repair(self):
        audit = {"invalid_coordinates": []}
        p = point({"Latitude": 144.16, "Longitude": -38.3}, audit, "A")
        self.assertIsNone(p["lon"])
        self.assertEqual(audit["invalid_coordinates"][0]["Latitude"], 144.16)
        p = point({"Coordinates": "12.123456, -17.665544"}, audit, "B")
        self.assertEqual((p["lon"], p["lat"]), (-17.66554, 12.12346))


class IngestTests(unittest.TestCase):
    def test_unknown_country_fails_without_fuzzy_match(self):
        with self.assertRaises(KeyError):
            facility("gcmt", "A", "Test", "Saudi arabia", {}, None, None, {},
                     {"Saudi Arabia": "SAU"})

    def test_joint_area(self):
        cross = {"Kuwait": "KWT", "Saudi Arabia": "SAU"}
        self.assertEqual(shared("Wafra Oil Field (Kuwait, Saudi Arabia)", "Kuwait", cross), ["SAU"])
        with self.assertRaises(KeyError):
            shared("Wafra Oil Field (Kuwait, Saudi Arabia)", "Kuwait", {"Kuwait": "KWT"})

    def test_no_implied_share(self):
        self.assertIsNone(owners("unknown"))
        self.assertEqual(owners("A [20%]; B"), [{"name": "A", "share_pct": 20},
                                               {"name": "B", "share_pct": None}])

    def test_metric_year_and_zero(self):
        audit = {"incomplete_metrics": Counter()}
        f = {"source": {"dataset": "test"}, "metrics": []}
        for value, year in [(0, 2020), (45, None), (3, "2017-2019"), ("unknown", 2024)]:
            add_metric(f, "production", value, "Mtpa", year, "Production (Mtpa)", audit)
        self.assertEqual([m["value"] for m in f["metrics"]], [0])

    def test_unknown_release_rejected(self):
        with self.assertRaises(ValueError):
            verify("giomt", b"unexpected release")


class SnapshotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = load_bundle(DATA)

    def test_bundle(self):
        self.assertEqual(validate(self.files)["mismatch"], 95)
        self.assertEqual(len(self.files["country_crosswalk.json"]), 256 + 6 + 2 + 5 + 7 + 30)

    def test_boundary_and_display_are_independent(self):
        audit = self.files["audit/geo_check_report.json"]
        self.assertEqual(audit["boundary_source"], "ne10m")
        self.assertIn("BHR", audit["no_map_feature"])
        self.assertEqual(audit["no_boundary_feature"], ["GUF"])
        codes = {x.get("adm0_a3"): x["id"] for x in audit["boundary_exceptions"]}
        self.assertEqual([codes[k] for k in ("KOS", "CYN", "SOL", "FRA", "NOR")],
                         ["XKX", "NE:CYN", "NE:SOL", "FRA", "NOR"])
        self.assertEqual(len(self.files["index.json"]), 227 + 7)
        self.assertEqual(Counter(r["reason"] for r in audit["mismatches"]),
                         {"offshore_other": 52, "inside_other": 29, "outside_tolerance": 14})
        with self.assertRaises(ValueError):
            verify("ne10m", b"changed")

    def test_refineries_do_not_inflate_the_combined_field_view(self):
        index = self.files["index.json"]
        for iso, row in index.items():
            oil, gas = row["oil"], row["gas"]
            records = self.files.get(f"countries/{iso}.json", [])
            fields = [r for r in records if r["facility_type"] == "oil_gas_field"]
            # Same fallback as the world ranking, including gas-only producers.
            displayed = oil.get("field_count", max(oil["count"] or 0, gas["count"] or 0))
            self.assertEqual(displayed, len(fields), iso)
            if oil.get("refinery_count") and not fields:
                self.assertEqual(oil["field_status"], "not_covered")
                self.assertEqual(oil["count"], oil["refinery_count"])
                self.assertIsNone(gas["count"])
        self.assertEqual(index["SGP"]["oil"]["count"], 3)
        self.assertEqual(index["SGP"]["oil"]["field_count"], 0)

    def test_saudi(self):
        facilities = self.files["countries/SAU.json"]
        fields = [f for f in facilities if f["facility_type"] == "oil_gas_field"]
        self.assertEqual(Counter(f["operator"] for f in fields), {"Saudi Arabian Oil": 29})
        self.assertEqual(len(facilities), 65)
        self.assertEqual(sum(len(f["commodities"]) == 2 for f in fields), 11)
        index = self.files["index.json"]["SAU"]
        self.assertIsNone(index["coal"]["count"])
        self.assertEqual((index["oil"]["field_count"], index["oil"]["both_count"]), (29, 11))
        self.assertEqual((index["oil"]["count"], index["gas"]["count"]), (33, 17))
        self.assertFalse(any(f["geo_check"] in (None, "mismatch") for f in facilities))
        abqaiq = next(f for f in fields if f["id"] == "gem-goget:L100000314119")
        self.assertEqual(abqaiq["location"]["lon"], 49.7841)
        self.assertEqual(abqaiq["metrics"][0], dict(kind="production", value=400000,
                                                    unit="bbl/d", year=2007, basis="oil / production"))
        self.assertEqual(abqaiq["metrics"][1]["basis"], "oil / EUR")
        self.assertEqual(sum("SAU" in f["shared_with"] for f in self.files["countries/KWT.json"]), 7)

    def test_unattributed_metric_rejected(self):
        f = next(r for r in self.files["countries/SAU.json"] if r["metrics"])
        for key in ("basis", "unit", "year"):
            bad = copy.deepcopy(f)
            bad["metrics"][0][key] = None
            with self.assertRaises(ValueError):
                validate_record(bad, "SAU")
        with self.assertRaises(ValueError):
            validate_record(dict(f, source={}), "SAU")


class RegionalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = load_bundle(DATA)
        cls.region = cls.files["audit/geo_check_report.json"]["mena"]
        cls.records = [f for iso in cls.region["countries"]
                       for f in cls.files.get("countries/" + iso + ".json", []) if f["id"].startswith("gem-")]

    def test_scope_and_map_exclusions(self):
        countries = self.region["countries"]
        self.assertEqual(len(countries), 18)
        self.assertNotIn("SAU", countries)
        # Saudi Arabia is its own region. Its detail was added after the pilot.
        self.assertTrue(all("detail" in x for x in self.files["countries/SAU.json"]
                            if x["id"].startswith("gem-")))
        self.assertEqual(countries["LBN"], {"status": "not_covered", "facilities": None})
        self.assertEqual(countries["BHR"]["markers"], 3)
        self.assertEqual(len(self.records), 714)
        self.assertEqual(sum(r.get("markers", 0) for r in countries.values()), 661)
        self.assertEqual(sum(len(r.get("missing_points", [])) for r in countries.values()), 32)
        self.assertEqual(sum(len(r.get("mismatches", [])) for r in countries.values()), 21)

    def test_gist_unit_identity(self):
        plants = [r for r in self.records if r["facility_type"] == "steel_plant"]
        self.assertEqual(len(plants), 101)
        units = [u for r in plants for u in r["detail"]["units"]]
        self.assertEqual(len(units), 339)
        self.assertEqual(len({u["id"] for u in units}), 339)
        self.assertEqual(Counter(u["type"] for u in units),
                         {"EAF": 165, "DRI": 122, "IF": 30, "BF": 11, "BOF": 11})
        sample = next(r for r in plants if r["id"] == "gem-gist:P100000120444")
        self.assertTrue(any(u["id"] == "U100000140982" and u["start_date"] == 1958
                            and u["retired_date"] == 2021 for u in sample["detail"]["units"]))

    def test_projects_are_not_facilities(self):
        fields = [r for r in self.records if r["facility_type"] == "oil_gas_field"]
        self.assertEqual(len(fields), 560)
        projects = [p["id"] for f in fields for p in f["detail"].get("projects", [])]
        self.assertEqual((len(projects), len(set(projects))), (86, 28))
        self.assertEqual(len(self.region["self_references"]), 34)
        self.assertFalse(any("projects" in f["detail"] for f in fields if f["name"].startswith("Belayim ")))

    def test_no_date_invention(self):
        mine = next(r for r in self.records if r["id"] == "gem-giomt:P100000128558")
        self.assertIsNone(mine["detail"]["start_date"])
        self.assertEqual(self.region["date_review"], [{"id": mine["id"], "start_date": "1905-07-09"}])

    def test_foreign_project_rejected(self):
        from regional import link_projects
        r = {"Country/Area": "Egypt", "Project ID": "L1", "Project Name": "Test",
             "Units (list of IDs)": "L2"}
        with self.assertRaises(ValueError):
            link_projects([(2, r)], {"L2": {"country_iso3": "IRQ"}}, {"Egypt": "EGY"}, {})


class SoutheastAsiaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = load_bundle(DATA)
        cls.audit = cls.files["audit/geo_check_report.json"]["southeast_asia"]
        cls.countries = cls.audit["countries"]
        cls.records = {f["id"]: f for iso in cls.countries for f in cls.files[f"countries/{iso}.json"]
                       if f["facility_type"] in EXTRACTION}

    def test_extraction_scope(self):
        self.assertEqual(len(self.countries), 11)
        self.assertEqual(self.countries["SGP"]["types"], {"steel_plant": 1})
        self.assertEqual(self.countries["TLS"]["markers"], 1)
        self.assertEqual(len(self.countries["TLS"]["missing_points"]), 1)
        self.assertEqual(Counter(r["facility_type"] for r in self.records.values()),
                         {"coal_mine": 628, "oil_gas_field": 250, "ore_mine": 46})
        self.assertTrue(all("detail" in f for iso in self.countries
                            for f in self.files[f"countries/{iso}.json"] if f["facility_type"] == "steel_plant"))

    def test_location_groups(self):
        self.assertEqual(Counter(r["geo_check"] for r in self.records.values()),
                         {"ok": 702, "offshore_ok": 175, "near_border": 6, "mismatch": 12, None: 29})
        self.assertEqual(sum(r.get("distinct_points", 0) for r in self.countries.values()), 847 + 87)
        for iso, data in self.countries.items():
            for group in data.get("coincident_markers", []):
                self.assertGreater(len(set(group["ids"])), 1)
                for fid in group["ids"]:
                    f = self.records.get(fid) or next(x for x in self.files[f"countries/{iso}.json"] if x["id"] == fid)
                    self.assertEqual(f["country_iso3"], iso)
                    self.assertIn(f["geo_check"], ("ok", "near_border", "offshore_ok"))
                    self.assertEqual((f["location"]["lon"], f["location"]["lat"]),
                                     (group["lon"], group["lat"]))

    def test_explicit_joint_links_keep_field_country(self):
        fields = [f for f in self.records.values() if f["facility_type"] == "oil_gas_field"]
        links = [p for f in fields for p in f["detail"].get("projects", [])]
        self.assertEqual((len(links), len({p["id"] for p in links})), (72, 34))
        for uid, country in [("L100000317990", "THA"), ("L100000313927", "BRN")]:
            r = self.records["gem-goget:" + uid]
            self.assertEqual(r["country_iso3"], country)
            self.assertEqual(r["detail"]["projects"][0]["country_iso3"], "MYS")
        self.assertEqual(self.records["gem-goget:L100000317990"]["geo_check"], "mismatch")

    def test_output_and_rate_are_distinct(self):
        from regional import HISTORY_BASIS
        sebuku = self.records["gem-gcmt:M0696"]
        self.assertEqual(sebuku["detail"]["district"], "Kotabaru")
        self.assertEqual({(m["unit"], m["value"]) for m in sebuku["metrics"] if m["year"] == 2020},
                         {("Mt", 0.392), ("Mtpa", 1.62)})
        reported = [(r["id"], m["year"]) for r in self.records.values() for m in r["metrics"]
                    if m["basis"] == HISTORY_BASIS]
        self.assertEqual((len(reported), len(set(reported))), (1081, 1081))
        self.assertIn(("gem-gcmt:M0696", 2017), reported)
        self.assertNotIn(("gem-gcmt:M4185", 2023), reported)
        self.assertEqual(len(self.audit["excluded_history"]), 4)

    def test_repeated_accuracy_headers(self):
        from types import SimpleNamespace
        from regional import reported_history
        headers = ("GEM Mine ID", "Country", "Coal Output (Annual, Mt) 2025",
                   "Coal Output (Annual, Mst) 2025", "Output Accuracy",
                   "Coal Output (Annual, Mt) 2024", "Coal Output (Annual, Mst) 2024", "Output Accuracy")
        row = ("M1", "Indonesia", 0, None, "Reported", 2, None, "Estimated")
        args = ({"Indonesia": "IDN"}, {"M1": [{"Country / Area": "Indonesia"}]}, {"excluded_history": []})
        self.assertEqual(list(reported_history(SimpleNamespace(values=[headers, row]), *args)),
                         [("M1", 2025, 0)])
        with self.assertRaises(ValueError):
            list(reported_history(SimpleNamespace(values=[headers[:-1], row]), *args))
        # A repeated row counts once. A year with two different values is left out and recorded.
        self.assertEqual(list(reported_history(SimpleNamespace(values=[headers, row, row]), *args)), [("M1", 2025, 0)])
        other = row[:2] + (3,) + row[3:]
        self.assertEqual(list(reported_history(SimpleNamespace(values=[headers, row, other]), *args)), [])
        self.assertEqual(args[2]["conflicting_history"], [{"id": "M1", "year": 2025}])


class MetalsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = load_bundle(DATA)
        cls.sites = {f["id"]: f for k, rows in cls.files.items() if k.startswith("countries/")
                     for f in rows if not f["id"].startswith(("gem-", "ct:", "africa_gis:"))}

    def test_global_scope(self):
        mines = [f for f in self.sites.values() if f["facility_type"] == "metal_mine"]
        self.assertEqual(len(mines), 2414 + 4 + 35)
        self.assertEqual(len({f["country_iso3"] for f in mines}), 110)
        counts = Counter(c for f in mines for c in f["commodities"])
        self.assertEqual(set(counts), set(PRODUCTS) | {"uranium_ore"})
        self.assertEqual((counts["copper"], counts["nickel"], counts["cobalt"], counts["lithium"]),
                         (768, 246, 99, 44))
        self.assertEqual(Counter(f["geo_check"] for f in self.sites.values()),
                         {"ok": 2504 + 6 + 25 + 124 + 17 + 49 + 39, "near_border": 17 + 10 + 3 + 10, "mismatch": 13})
        self.assertTrue(all(f["status"] == "unknown" for f in mines))

    def test_related_processing_not_dedicated(self):
        ree = [f for f in self.sites.values() if "rare_earths" in f["commodities"]]
        self.assertEqual(Counter(f["facility_type"] for f in ree),
                         {"metal_mine": 13, "processing_plant": 7, "refinery": 5, "smelter": 2})
        self.assertEqual(Counter(f["geo_check"] for f in ree), {"ok": 26, "near_border": 1})
        for uid in ("icmm:ICMM06424", "icmm:ICMM06886"):
            site = self.sites[uid]
            self.assertEqual(site["facility_type"], "smelter")
            self.assertEqual(site["detail"]["primary"], "lead")
            self.assertEqual(site["detail"]["rare_earth_role"], "other")
            bad = copy.deepcopy(site)
            bad["detail"]["rare_earth_role"] = "primary"
            with self.assertRaises(ValueError):
                validate_record(bad, site["country_iso3"])
        self.assertEqual(self.sites["icmm:ICMM20714"]["facility_type"], "processing_plant")

    def test_project_status_preserved(self):
        refs = [f for f in self.sites.values() if f["facility_type"] == "refinery"]
        self.assertEqual(Counter(f["status_raw"] for f in refs), {"planned": 4, "under construction": 1})
        self.assertEqual(self.files["index.json"]["AUS"]["rare_earths"]["types"]["refinery"], 5)
        self.assertTrue(all(f["status"] == "development" and not f["metrics"] for f in refs))

    def test_reference_without_pin(self):
        refs = self.files["manifest.json"]["rare_earth_refinery_references"]
        self.assertEqual(refs["MYS"]["owner"], "Lynas")
        for iso in ("MYS", "VNM", "EST", "FRA"):
            item = self.files["index.json"][iso]["rare_earths"]
            self.assertTrue(item["refinery_reference"])
            self.assertEqual(item["count"], {"MYS": 1, "VNM": 8}.get(iso))
            self.assertNotIn("location", refs[iso])

    def test_multimetal_and_primary_iron_exclusion(self):
        row = ["ICMM123", "High", "Site", None, 1, 2, "Mine", "Test", "Test", "copper", "nickel",
               "nickel; bopper; chromite; chromium"]
        self.assertEqual(icmm_site(row, "AAA")["commodities"], ["copper", "nickel", "chromium"])
        row[9] = "iron"
        self.assertIsNone(icmm_site(row, "AAA"))
        self.assertEqual(len(self.files["audit/geo_check_report.json"]["icmm"]["secondary_ree_excluded"]), 3)

    def test_regional_coverage_and_unknowns(self):
        regions = self.files["audit/geo_check_report.json"]["regional_metals"]
        for key, mines, smelters, cobalt, nickel, values in [
            ("mena", 28, 14, 1, 1, 35), ("southeast_asia", 189, 17, 8, 74, 334)
        ]:
            data = regions[key]
            self.assertEqual(data["types"]["metal_mine"], mines)
            self.assertEqual(data["types"]["smelter"], smelters)
            items = data["products"]
            self.assertEqual((items["cobalt"]["facilities"], items["nickel"]["facilities"]),
                             (cobalt, nickel))
            self.assertEqual(sum(len(self.sites[x]["metrics"]) for x in data["facilities_with_history"]),
                             values)
            self.assertIsNone(items["lithium"]["facilities"])
            self.assertEqual(items["lithium"]["production_status"], "none_in_source")
            self.assertIsNone(items["lithium"]["observations"])
            self.assertEqual(items["rare_earths"]["observations"], 2 if key == "southeast_asia" else None)
            self.assertEqual(items["cobalt"]["observations"], 1 if key == "mena" else None)
        self.assertEqual(regions["southeast_asia"]["refinery_references"], ["MYS", "VNM"])

    def test_ore_is_not_cobalt_output(self):
        f = self.sites["icmm:ICMM22553"]
        self.assertIn("cobalt", f["commodities"])
        self.assertEqual(len(f["metrics"]), 11)
        self.assertTrue(all(m["commodity"] == "nickel" and m["basis"] == "Ore mined / Nickel dominant ore"
                            for m in f["metrics"]))
        sample, = [m for m in f["metrics"] if m["year"] == 2019]
        self.assertEqual((sample["value"], sample["unit"], sample["report_id"]), (9668802, "t", "det_1447"))

    def test_metal_history_sources_and_periods(self):
        sukari = self.sites["icmm:ICMM08850"]
        sample, = [m for m in sukari["metrics"] if m["row"] == "commodities:8127"]
        self.assertEqual((sample["year"], sample["value"], sample["commodity"]), (2018, 14.692, "gold"))
        self.assertEqual(sample["source_key"], "jasansky")
        self.assertIn(sample["report_id"], self.files["manifest.json"]["production_reports"])
        fujairah = self.sites["icmm:ICMM08231"]
        self.assertEqual({m["reporting_period"] for m in fujairah["metrics"]}, {"April-March"})
        self.assertEqual(len(self.files["audit/geo_check_report.json"]
                             ["production_exclusions"]["source_or_comment"]), 1415 + 212 + 228 + 54 + 4 + 94)

    def test_metal_history_rejects_wrong_source_and_site(self):
        for k, v in [("source_key", "icmm"), ("facility_id", "COM01208.00"), ("commodity", "lithium")]:
            f = copy.deepcopy(self.sites["icmm:ICMM08850"])
            f["metrics"][0][k] = v
            with self.assertRaises(ValueError):
                validate_record(f, "EGY")


class USGSTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = load_bundle(DATA)
        cls.data = cls.files["country_summary.json"]

    def test_source_estimates_are_separate(self):
        from usgs import parse_value
        self.assertIsNone(parse_value("-999"))
        self.assertIsNone(parse_value("—"))
        self.assertIsNone(parse_value("s"))
        self.assertEqual(parse_value("0"), 0)
        self.assertEqual(parse_value("1,286"), 1286)
        with self.assertRaises(ValueError):
            parse_value("12,3")
        self.assertEqual(len(self.data), 159 + 12 + 3 + 5 + 7 + 45)
        self.assertIn("SAU", self.data)
        cobalt = self.data["IDN"]["cobalt"]
        self.assertFalse(any(m["year"] == 2025 for m in cobalt["production"]))
        estimate, = [m for m in cobalt["source_estimates"] if m["year"] == 2025]
        self.assertEqual((estimate["value"], estimate["estimated"], estimate["source"]), (44000, True, "mcs"))
        self.assertEqual(self.data["MYS"]["lithium"]["status"], "none_in_source")
        self.assertFalse(any(m["value"] < 0 for t in self.data.values() for e in t.values()
                             for k in ("production", "reserves", "source_estimates") for m in e[k]))

    def test_lynas_country_and_operator_are_distinct(self):
        rare = self.data["MYS"]["rare_earths"]
        national, = [m for m in rare["production"] if m["year"] == 2023]
        site, = [r for r in rare["facility_refs"] if r["id"] == "MYS0067"]
        self.assertEqual(national["value"], 13998)
        self.assertEqual([(m["year"], m["value"]) for m in site["production"]], [(2024, 11072), (2023, 14000)])
        f, = [f for f in self.files["countries/MYS.json"] if f["id"] == site["linked_id"]]
        self.assertEqual(f["metrics"][0]["scope"], "operator")
        self.assertEqual(f["detail"]["location_source_id"], "MYS108")
        self.assertEqual((f["location"]["lon"], f["location"]["lat"]), (103.3718, 4.0028))

    def test_ore_is_not_refined_metal(self):
        refs = {r["id"]: r for r in self.data["MAR"]["cobalt"]["facility_refs"]}
        self.assertEqual(refs["MAR0055"]["production"][0]["value"], 150000)
        self.assertEqual(refs["MAR0056"]["production"][0]["value"], 1286)
        self.assertIsNone(refs["MAR0056"]["linked_id"])
        mine, = [f for f in self.files["countries/MAR.json"] if f["id"] == refs["MAR0055"]["linked_id"]]
        self.assertEqual([m["facility_id"] for m in mine["metrics"]], ["MAR0055"])
        self.assertIn("gross weight", mine["metrics"][0]["basis"])

    def test_no_inferred_point_or_restricted_location(self):
        refs = {r["id"]: r for r in self.data["VNM"]["rare_earths"]["facility_refs"]}
        self.assertIsNone(refs["VNM0153"]["linked_id"])
        self.assertEqual(refs["VNM0149"]["linked_id"], "usgs:VNM0149")
        self.assertEqual(len(self.data["MMR"]["rare_earths"]["facility_refs"]), 278)
        self.assertTrue(all(r["linked_id"] is None for r in self.data["MMR"]["rare_earths"]["facility_refs"]))
        self.assertEqual(self.files["audit/geo_check_report.json"]["usgs"]["new_points"], 43 + 7 + 52)

    def test_catalog_addition_and_incomplete_results(self):
        from check_usgs import discover
        from fetch_gem import SOURCES
        items = [{"id": SOURCES[k]["catalog_id"], "title": v} for k, v in (
            ("mcs", "Mineral Commodity Summaries 2026 Data Release"),
            ("myb_production", "2024 Minerals Yearbook, volume III"),
            ("indopac", "Geospatial Data for the Indo-Pacific"),
            ("africa_gis", "Geospatial Data for the Mineral Industries of Africa"))]
        self.assertEqual(discover(dict(total=4, items=items), SOURCES), [])
        items.append(dict(id="new", title="Mineral Commodity Summaries 2027 Data Release"))
        self.assertEqual(discover(dict(total=5, items=items), SOURCES)[0][0], items[-1]["title"])
        with self.assertRaises(ValueError):
            discover(dict(total=6, items=items), SOURCES)
