"""United States, Canada and Greenland, the Mexican domestic series and United States port cargo."""
from collections import Counter
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from north_america import HISTORY_LINKS, OWNER_KEY, REFINERIES, YEARBOOK_LINKS, validate_refinery
from refresh_north_america import CARGO, CARGOES, DOMESTIC, INTL, PORTS, dense, no_loss, number, validate_public
from regional import LATAM, NORTH_AMERICA, REGIONAL_TYPES
from shards import load_shards
import usgs

DATA = HERE.parents[1] / "public/data"
RM = DATA / "resource_monitor"


def load(path):
    return json.loads((DATA / path).read_bytes())


class NorthAmericaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        shards = load_shards(RM)
        cls.sites = {iso: shards[iso] for iso in NORTH_AMERICA}
        cls.summary = load("resource_monitor/country_summary.json")
        cls.domestic = {iso: load(path) for iso, path in DOMESTIC.items()}
        cls.cargo = load(CARGO)

    def series(self, iso, key):
        item, = [s for s in self.domestic[iso]["series"] if s["key"] == key]
        return item

    def test_scope_and_gem_detail(self):
        self.assertEqual(REGIONAL_TYPES["north_america"], ["oil_gas_field", "coal_mine", "ore_mine", "steel_plant"])
        self.assertIn("MEX", LATAM)
        self.assertNotIn("MEX", NORTH_AMERICA)
        for site in (f for rows in self.sites.values() for f in rows if f["id"].startswith("gem-")):
            self.assertIn("detail", site)

    def test_facilities(self):
        count = {iso: Counter(f["facility_type"] for f in rows) for iso, rows in self.sites.items()}
        self.assertEqual(count["USA"], dict(oil_gas_field=2009, coal_mine=1809, metal_mine=301, oil_refinery=134, steel_plant=90,
                                            ore_mine=10, processing_plant=8, smelter=5))
        self.assertEqual(count["CAN"], dict(oil_gas_field=1216, metal_mine=107, coal_mine=49, oil_refinery=18, smelter=12, ore_mine=11, steel_plant=8))
        self.assertEqual(count["GRL"], dict(ore_mine=1))

    def test_refineries_are_capacity_only(self):
        plants = [f for iso in ("USA", "CAN") for f in self.sites[iso] if f["facility_type"] == "oil_refinery"]
        self.assertEqual({f["id"] for f in plants if f["country_iso3"] == "USA"}, set(REFINERIES))
        for f in plants:
            self.assertTrue(validate_refinery(f), f["id"])
            self.assertEqual([m["kind"] for m in f["metrics"]], ["capacity"])
            self.assertEqual(f["detail"]["owner_source_key"], OWNER_KEY)
        listed = [f["detail"]["eia_refinery"] for f in plants if f["country_iso3"] == "USA" and f["detail"]["eia_refinery"]["listed"]]
        self.assertEqual((len(listed), sum(e["capacity"]["operable"] for e in listed)), (124, 18160493))
        # A plant missing from the EIA list is not given a zero.
        gone = [f["detail"]["eia_refinery"] for f in plants if f["country_iso3"] == "USA" and not f["detail"]["eia_refinery"]["listed"]]
        self.assertEqual(len(gone), 10)
        self.assertTrue(all("capacity" not in e for e in gone))

    def test_withheld_is_not_zero(self):
        lithium = self.summary["USA"]["lithium"]
        self.assertEqual({(m["year"], m["raw"], m["meaning"]) for m in lithium["not_published"]}, {(y, "W", "withheld") for y in range(2021, 2026)})
        self.assertEqual((lithium["production"], lithium["source_estimates"]), ([], []))
        self.assertEqual({m["raw"] for m in self.summary["USA"]["nickel"]["not_published"]}, {"W"})
        self.assertEqual({m["raw"] for m in self.summary["USA"]["manganese"]["not_published"]}, {"—"})
        for iso in NORTH_AMERICA:
            for item in self.summary[iso].values():
                self.assertTrue(all("value" not in m for m in item["not_published"]))
        self.assertTrue(all("not_published" not in v for iso in ("MEX", "AUS", "KAZ") for v in self.summary[iso].values()))
        for raw in ("W", "—", "s", "NA"):
            self.assertIsNone(usgs.parse_value(raw))

    def test_us_national_series(self):
        copper = self.summary["USA"]["copper"]
        mine = {r["year"]: r["value"] for k in ("production", "source_estimates") for r in copper[k] if "Mine" in r["basis"]}
        self.assertEqual(mine, {2021: 1230, 2022: 1230, 2023: 1130, 2024: 1050, 2025: 1000})
        for item in self.summary["USA"].values():
            rows = [(r["basis"], r["year"]) for k in ("production", "source_estimates") for r in item[k]]
            self.assertEqual(len(rows), len(set(rows)))
            self.assertFalse([b for b, _ in rows if "scrap" in b.lower() or "secondary (" in b.lower()])
        self.assertEqual(len(self.summary["CAN"]["uranium_ore"]["production"]), 5)

    def test_links(self):
        self.assertEqual((len(YEARBOOK_LINKS), len(HISTORY_LINKS)), (44, 53))
        for held in ("CAN0059", "CAN0062", "CAN0057", "CAN0200", "CAN0116"):
            self.assertNotIn(held, YEARBOOK_LINKS)
        for held in ("COM00488.00", "COM01107.00", "COM00991.00", "COM01277.00"):
            self.assertNotIn(held, HISTORY_LINKS)
        used = [f for iso in ("USA", "CAN") for f in self.sites[iso] if any(m.get("source_key") == "jasansky" for m in f["metrics"])]
        self.assertEqual(len(used), 53)

    def test_national_energy(self):
        annual, monthly = (load(f"energy_production/{n}_v1.json")["countries"] for n in ("national", "monthly"))
        self.assertEqual({iso: len(monthly[iso]) for iso in NORTH_AMERICA}, dict(USA=320, CAN=320, GRL=272))
        for iso in ("USA", "CAN"):
            for key in ("oil", "gas", "coal"):
                self.assertEqual([r["year"] for r in annual[iso][key]["production"]], list(range(2000, 2026)))
        extra = load(INTL)
        mexico = extra["steo"]["countries"]["MEX"]
        self.assertEqual(max(mexico["history"]), mexico["last_historical"])
        self.assertNotIn("outlook_only", mexico)

    def test_domestic_series(self):
        validate_public()
        oil = self.series("USA", "oil_state")
        self.assertEqual((oil["unit"], oil["areas"]["United States"]["values"][-1], len(oil["areas"])), ("thousand barrels per day", 13991, 35))
        self.assertFalse([a for a in oil["areas"] if "PADD" in a])
        coal = self.series("CAN", "coal_total")
        # Provinces whose output the statistics office suppresses have no number at all.
        self.assertNotIn("Nova Scotia", coal["areas"])
        self.assertIn("Nova Scotia", coal["withheld"])
        self.assertEqual(self.series("USA", "uranium")["withheld"], {"United States": ["2020"]})
        self.assertIsNone(self.series("USA", "uranium")["areas"]["United States"]["values"][20])
        self.assertEqual({s["unit"] for s in self.domestic["MEX"]["series"]}, {"Kilogramos", "Toneladas"})
        self.assertNotIn("tin", {s["commodity"] for s in self.domestic["MEX"]["series"]})
        mines = self.domestic["USA"]["coal_mines"]
        self.assertEqual(sum(r[6] for r in mines["rows"]), self.series("USA", "coal_state")["areas"]["United States"]["values"][-1])

    def test_gaps_and_loss(self):
        self.assertEqual(dense({"2020-11": 1, "2021-01": 3}), dict(start="2020-11", values=[1, None, 3]))
        with self.assertRaises(ValueError):
            number("-1")
        doc = lambda v: dict(series=[dict(key="a", areas={"X": dict(start="2020-01", values=v)})])
        no_loss(doc([1, None]), doc([1, 2]))
        with self.assertRaises(ValueError):
            no_loss(doc([1, 2]), doc([1, None]))

    def test_port_cargo(self):
        ports = {p["portid"]: p for c in load("resource_ports_v1.json")["countries"] if c["iso3"] == "USA" for p in c["ports"]}
        self.assertEqual(set(self.cargo["ports"]) | {u["portid"] for u in self.cargo["unlinked"]}, set(ports))
        self.assertEqual(len(self.cargo["ports"]), 93)
        value = lambda pid, raw, flow: sum(c["value"] for c in self.cargo["ports"][pid]["cargo"] if (c["cargo_raw"], c["flow"]) == (raw, flow))
        self.assertEqual(value("port264", "Crude Petroleum", "export"), 106977146)
        self.assertEqual(value("port818", "Coal & Lignite", "export"), 20738640)
        self.assertEqual({k for k, _ in CARGOES.values() if k}, {"coal", "oil", "iron_ore", "copper", "bauxite", "manganese"})
        self.assertIsNone(CARGOES[2640][0])  # LNG and LPG share one code.
        self.assertEqual({k: v for k, v in self.cargo["coverage"].items() if k != "USA"},
                         dict(CAN="license_pending", MEX="source_unavailable", GRL="no_ports_in_source"))
        self.assertTrue(all("value" not in h for h in self.cargo["held"]))
        codes = [c for v in PORTS["links"].values() for c in v["codes"]]
        self.assertEqual(len(codes), len(set(codes)))
        self.assertNotIn("5700", codes)  # Port of Virginia would count Newport News and Norfolk twice.


if __name__ == "__main__":
    unittest.main()
