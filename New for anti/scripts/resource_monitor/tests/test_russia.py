"""Russian coverage, role separation, country identity and source evidence."""
from collections import Counter
from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from production import paired_coal
from refresh_africa import guard, MONTHLY, RUS_MONTHLY, WELLS

from build import owners
from fetch_gem import DATA, RUS_GLEIF, SOURCES
from regional import HISTORY_BASIS, REGIONS
from russia_supply import ALIASES, validate
from validate import validate_record


def read(name):
    return json.loads((DATA.parent / name).read_bytes())


class RussiaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sites = read("resource_monitor/countries/RUS.json")
        cls.ids = {r["id"]: r for r in cls.sites}
        cls.summary = read("resource_monitor/country_summary.json")["RUS"]
        cls.supply = read("resource_monitor/russia_supply.json")

    def test_scope_and_location_review(self):
        self.assertEqual([k for k, group in REGIONS.items() if "RUS" in group], ["russia"])
        self.assertEqual(Counter(r["facility_type"] for r in self.sites),
                         dict(oil_gas_field=332, oil_refinery=38, coal_mine=223, ore_mine=32,
                              steel_plant=31, smelter=13, processing_plant=1, metal_mine=73))
        self.assertEqual(Counter(r["geo_check"] for r in self.sites),
                         {"ok": 696, "offshore_ok": 39, "near_border": 2, "mismatch": 5, None: 1})
        self.assertIsNone(self.ids["gem-gcmt:M5660"]["location"]["lat"])
        self.assertEqual([r["shared_with"] for r in self.sites if r["shared_with"]], [["KAZ"], ["KAZ"]])
        self.assertTrue(all(r["geo_check"] == "mismatch" for r in self.sites if r["shared_with"]))

    def test_reported_history_and_operators(self):
        fields = [x for x in self.sites if x["facility_type"] == "oil_gas_field"]
        self.assertEqual(sum(bool(x["operator"]) for x in fields), 299)
        self.assertEqual(sum(bool(x["detail"].get("projects")) for x in fields), 52)
        self.assertEqual(sum(len(x["detail"].get("units", [])) for x in self.sites), 119)
        self.assertEqual(sum(m["basis"] == HISTORY_BASIS for x in self.sites for m in x["metrics"]), 692)
        self.assertEqual(sum(m.get("source_key") == "jasansky" for x in self.sites for m in x["metrics"]), 564)
        for x in self.sites:
            if x["facility_type"] == "oil_refinery":
                self.assertTrue(x["owners"])
                self.assertEqual(x["metrics"][0]["kind"], "capacity")
                self.assertEqual(x["detail"]["owner_source_key"], "ct_owner_" + x["id"][3:])
        bad = deepcopy(self.ids["ct:1753742"])
        bad["owners"][0]["share_pct"] = 50
        with self.assertRaises(ValueError):
            validate_record(bad, "RUS")

    def test_monthly_and_annual(self):
        annual = read("energy_production/national_v1.json")["countries"]["RUS"]
        self.assertEqual(set(annual), {"oil", "gas", "coal"})
        for name in annual:
            self.assertEqual([v["year"] for v in annual[name]["production"]], list(range(2000, 2026)))
        crude = read("energy_production/monthly_v1.json")["countries"]["RUS"]
        supplement = read("energy_production/russia_monthly_v1.json")
        self.assertEqual(supplement["inputs"]["eiao"]["sha256"], SOURCES["monthly_eiao"]["sha256"])
        self.assertNotIn("steo", supplement)
        liquids = supplement["ngpl"]["countries"]["RUS"]
        self.assertEqual((len(crude), min(crude), max(crude)), (224, "2008-01", "2026-08"))
        self.assertEqual(crude["2026-08"][1], "9281.8304843900")
        self.assertEqual(liquids["2026-08"][1], "624.7200189951")
        self.assertNotIn("RUS", read("energy_production/africa_monthly_v1.json")["ngpl"]["countries"])

    def test_drilling_sites_and_observations(self):
        points = read("wells/IHFC/RUS.json")
        self.assertEqual(len(points), 155)
        self.assertEqual(sum(len(x["reference_ids"]) for x in points), 246)
        self.assertEqual(len({x["id"] for x in points}), len(points))
        for x in points:
            if x["location"]["setting"] == "offshore":
                self.assertEqual((x["country_basis"], x["geo_check"]), ("VLIZ:5690", "offshore_ok"))
                self.assertNotIn("map_region", x)
            else:
                self.assertEqual((x["country_basis"], x["geo_check"]), ("NE10m+world", "ok"))
                self.assertTrue(x["map_region"].startswith("RU-"))
            self.assertIsNone(x["field"])
            self.assertIsNone(x["uwi"])
            self.assertIsNone(x["operator"])
            self.assertNotIn(x["id"], self.ids)

    def test_materials_and_ownership_conflict(self):
        self.assertEqual(self.summary["uranium_ore"]["production"][-1]["value"], 2738)
        self.assertEqual(self.summary["lithium"]["production"], [])
        smz, = self.supply["processing_references"]
        self.assertEqual((smz["facility_id"], smz["commodity"]), ("RUS0200", "rare_earths"))
        self.assertNotIn("location", smz)
        udokan = self.ids["icmm:ICMM14127"]
        self.assertNotIn("equity_history", udokan["detail"])
        m, = udokan["metrics"]
        self.assertEqual((m["value"], m["basis"], m["year"]), (160000, "Udokan GOK / Copper concentrate", 2024))
        invalid = deepcopy(self.summary)
        ref, = [r for r in invalid["copper"]["facility_refs"] if r["id"] == "RUS0067"]
        ref["equity"] = {"owners": []}
        with self.assertRaisesRegex(ValueError, "Udokan"):
            validate(self.supply, self.sites, invalid, owners)

    def test_company_registration_and_role(self):
        links = self.supply["facility_links"]
        self.assertEqual(len(links), 322)
        self.assertEqual(len(self.supply["yearbook_links"]), 43)
        company = self.supply["companies"][ALIASES["Gazprom Neft PJSC"]]
        self.assertEqual(company["relationship_review"], "LAPSED")
        self.assertIsNone(company["ultimate_accounting_parent"])
        self.assertNotEqual(ALIASES["Gazprom Neft PJSC"], ALIASES["Gazprom PJSC"])
        self.assertNotIn("Gazprom JSC", ALIASES)
        for lei in RUS_GLEIF:
            for part in ("entity", "ultimate"):
                self.assertEqual(SOURCES[f"gleif_{lei}_{part}"]["license"], "CC0-1.0")

    def test_coal_rows_must_match(self):
        mined = dict(id="968", facility_id="COM00158.00", type="Coal mined",
                     year="2007", material="Coking Coal", value_tonnes="1203000")
        clean = dict(mined, id="967", type="Clean coal")
        with patch("production.read_rows", return_value=[clean, mined]):
            self.assertEqual(list(paired_coal(None)), [dict(mined, paired_row="coal:967")])
        for rows in ([mined], [mined, clean, clean], [mined, dict(clean, value_tonnes="100")]):
            with patch("production.read_rows", return_value=rows), self.assertRaises(ValueError):
                list(paired_coal(None))

    def test_gem_history_evidence(self):
        expected = {"gem-gcmt:M0779": ("coal:968", 2007, 1203000),
                    "gem-giomt:P100000128605": ("minerals:10418", 2005, 10800000),
                    "gem-gist:P100000120812": ("processing:2632", 2010, 3270000)}
        for fid, (row, year, value) in expected.items():
            site = deepcopy(self.ids[fid])
            m, = [r for r in site["metrics"] if r.get("row") == row]
            self.assertEqual((m["year"], m["value"], m["unit"]), (year, value, "t"))
            validate_record(site, "RUS")
            if fid.startswith("gem-gcmt:"):
                self.assertEqual(m.pop("paired_row"), "coal:967")
                with self.assertRaises(ValueError):
                    validate_record(site, "RUS")
                m["paired_row"] = "coal:967"
            m.pop("source_key")
            with self.assertRaises(ValueError):
                validate_record(site, "RUS")
            m.update(source_key="jasansky", facility_id="COM01142.00")
            with self.assertRaises(ValueError):
                validate_record(site, "RUS")

    def test_smelter_reporting_units(self):
        site = deepcopy(self.ids["icmm:ICMM13814"])
        units = [m for m in site["metrics"] if m.get("source_key") == "jasansky" and m["year"] == 2019]
        self.assertCountEqual([(m["reporting_unit"], m["value"]) for m in units],
                              [("Khakas Aluminium Smelter", 294000), ("Sayanogorsk Aluminium Smelter", 539000)])
        units[0]["reporting_unit"] = units[1]["reporting_unit"]
        with self.assertRaises(ValueError):
            validate_record(site, "RUS")

    def test_russian_supplement_coverage(self):
        series = read(RUS_MONTHLY)
        for key, start, count, raw in [
                ("crude_ngpl_other", "2000-01", 320, "9906.5505033851"),
                ("total_petroleum_liquids", "2000-01", 320, "9934.0509017351"),
                ("other_liquids", "2004-01", 272, "0"),
                ("refinery_gain", "2000-01", 320, "27.5003983500")]:
            records = series[key]["countries"]["RUS"]
            self.assertEqual(series[key]["unit"], "thousand barrels per day")
            self.assertEqual(min(records), start)
            self.assertGreaterEqual(len(records), count)
            self.assertEqual(records["2026-08"][:2], [float(raw), raw])
        files = {p.relative_to(DATA.parent): json.loads(p.read_bytes())
                 for p in (DATA.parent / WELLS).glob("*.json")}
        files.update({RUS_MONTHLY: series, MONTHLY: read(MONTHLY)})
        guard(files, DATA.parent)
        del series["refinery_gain"]["countries"]["RUS"]["2001-01"]
        with self.assertRaisesRegex(ValueError, "refinery_gain"):
            guard(files, DATA.parent)

    def test_location_notes_do_not_approve_pending_sites(self):
        review = self.supply["location_review"]
        self.assertEqual(set(review), {x["id"] for x in self.sites if x["geo_check"] in (None, "mismatch")})
        self.assertEqual(sum(bool(r["reference"]) for r in review.values()), 4)
        self.assertEqual(review["gem-gcmt:M5660"]["reason"], "missing_coordinates")
        invalid = deepcopy(self.supply)
        invalid["location_review"]["gem-goget:L100000313934"]["approved"] = True
        with self.assertRaisesRegex(ValueError, "location evidence"):
            validate(invalid, self.sites, self.summary, owners)

    def test_drilling_label_scope_and_depth(self):
        from russia_drilling import label_scope
        points = read("wells/IHFC/RUS.json")
        self.assertEqual(Counter(x["label_scope"] for x in points),
                         dict(single_number=126, multiple_or_range=28, unclassified=1))
        for name in ["A-1/4", "B-1,3", "C-1-3"]:
            self.assertEqual(label_scope(name), "multiple_or_range")
        self.assertEqual([x["name"] for x in points if "depth_review" in x], ["GCS_RUSSIA_2011"])
        self.assertEqual({x["name"]: x["depth"]["value"] for x in points if "depth" in x},
                         {"Dolinovskaya-2": 2360, "Nizhnekvakchinskaya-3": 2750})
        self.assertEqual(sum(x["geo_check"] == "offshore_ok" for x in points), 10)
        self.assertFalse(any(x["name"] == "Peschanoozerskoye_19" for x in points))
        self.assertIn("marine_sha256", SOURCES["russia_arctic"])

    def test_arctic_excludes_land_and_overlapping_zones(self):
        from types import SimpleNamespace
        from shapely import Point, STRtree, box
        from russia_drilling import marine_match
        point = Point(55, 72)
        area = box(50, 70, 60, 75)
        sea = SimpleNamespace(tree=STRtree([]), check=lambda *_: ("offshore_ok", {}))
        land = SimpleNamespace(tree=STRtree([area]))
        zone = dict(mrgid=5690, pol_type="200NM", iso_ter1="RUS", iso_ter2=None)
        arctic = (STRtree([area]), [zone])
        self.assertTrue(marine_match(point, sea, sea, arctic))
        self.assertFalse(marine_match(point, land, sea, arctic))
        self.assertFalse(marine_match(point, sea, land, arctic))
        self.assertFalse(marine_match(point, sea, sea, (STRtree([area, area]), [zone, zone])))
        self.assertFalse(marine_match(point, sea, sea, (arctic[0], [dict(zone, iso_ter2="NOR")])))

    def test_coal_province_review(self):
        notes = self.supply["coal_locations"]
        self.assertEqual(Counter(r["check"] for r in notes.values()),
                         {"ok": 214, "review": 4, "map_only": 4, "no_point": 1})
        self.assertEqual(notes["gem-gcmt:M5660"]["map_region"], None)
        self.assertEqual(notes["gem-gcmt:M0783"]["map_region"], "RU-ZAB")
        for uid in ("M5659", "M5664", "M5668"):
            self.assertEqual(notes["gem-gcmt:" + uid],
                             dict(check="review", source_region="RU-PRI", map_region="RU-SAK"))
        bad = deepcopy(self.supply)
        bad["coal_locations"]["gem-gcmt:M5664"]["check"] = "ok"
        with self.assertRaisesRegex(ValueError, "coal region"):
            validate(bad, self.sites, self.summary, owners)

    def test_rare_earth_occurrences_are_separate(self):
        geo = self.supply["rare_earth_geology"]
        self.assertEqual(SOURCES[geo["source_key"]]["license"], "CC0-1.0")
        self.assertEqual(len(geo["points"]), 111)
        self.assertEqual(geo["held"]["9005"], "boundary")
        self.assertEqual(geo["held"]["9021"], "location_note")
        self.assertEqual(geo["points"]["9058"]["name"], "Karnasurt")
        self.assertEqual(geo["points"]["9098"]["region"], "RU-MUR")
        self.assertEqual(geo["points"]["9162"]["name"], "Tomtor")
        self.assertEqual(sum(p["category_raw"] == "Deposit" for p in geo["points"].values()), 23)
        bad = deepcopy(self.supply)
        bad["rare_earth_geology"]["points"]["9058"]["status"] = "operating"
        with self.assertRaisesRegex(ValueError, "rare earth point"):
            validate(bad, self.sites, self.summary, owners)

    def test_rig_absence_is_not_zero(self):
        from extra_sources import rig_report
        self.assertIsNone(self.supply["rig_count"]["value"])
        self.assertEqual(self.supply["rig_count"]["status"], "not_covered")
        data = read("rig_count_v1.json")
        self.assertNotIn("Russia", data["by_country"])
        data["by_country"]["Russia"] = []
        with patch("pathlib.Path.read_bytes", return_value=json.dumps(data).encode()), \
                self.assertRaisesRegex(ValueError, "Russian rig coverage"):
            rig_report(DATA.parent / "rig_count_v1.json")
