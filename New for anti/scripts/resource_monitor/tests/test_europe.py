"""Europe and Türkiye: reviewed links, capacity apart from output, and honest gaps."""
from collections import Counter
import json
import unittest

from europe import HISTORY_LINKS, STEEL, STEEL_COUNTRY, YEARBOOK_LINKS
from fetch_gem import BUILD_SOURCES, DATA
import europe_official
import refresh_europe
from regional import EUROPE, GEM_ONLY

ROOT = DATA.parent


def read(path):
    return json.loads((ROOT / path).read_bytes())


class EuropeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        paths = [f"resource_monitor/countries/{iso}.json" for iso in EUROPE]
        cls.sites = {f["id"]: f for p in paths if (ROOT / p).exists() for f in read(p)}
        cls.summary = read("resource_monitor/country_summary.json")

    def test_facilities(self):
        self.assertEqual(GEM_ONLY, ())
        self.assertEqual(Counter(f["facility_type"] for f in self.sites.values()), {
            "oil_gas_field": 958, "coal_mine": 266, "steel_plant": 169, "metal_mine": 159, "oil_refinery": 98,
            "smelter": 47, "ore_mine": 31, "processing_plant": 2})
        # A country without a facility has a national entry and no empty file.
        for iso in ("AND", "EST", "FRO", "GIB", "LIE", "MCO", "MLT", "SMR", "VAT"):
            self.assertFalse((DATA / f"countries/{iso}.json").exists())
            self.assertIn(iso, self.summary)

    def test_refinery_capacity_is_not_output(self):
        plants = [f for f in self.sites.values() if f["facility_type"] == "oil_refinery"]
        for f in plants:
            self.assertEqual([m["kind"] for m in f["metrics"]], ["capacity"])
            self.assertIsNone(f["detail"]["owner_as_of"])
            self.assertIsNone(f["operator"])
            self.assertTrue(all(o["share_pct"] is None for o in f["owners"] or []))
            self.assertIn("ct_owner_" + f["id"][3:], BUILD_SOURCES)
        self.assertEqual(sum(f["metrics"][0]["value"] == 0 for f in plants), 10)
        self.assertEqual([f["country_iso3"] for f in plants if not f["owners"]], ["ALB"])

    def test_links(self):
        self.assertEqual((len(YEARBOOK_LINKS), len(HISTORY_LINKS)), (95, 23))
        refs = {r["id"]: r for iso in EUROPE for p in self.summary[iso].values() for r in p["facility_refs"]}
        for uid, (label, code, name) in YEARBOOK_LINKS.items():
            self.assertEqual((refs[uid]["name"], refs[uid]["linked_id"]), (label, "icmm:ICMM" + code))
            self.assertEqual(self.sites["icmm:ICMM" + code]["name"], name)
        # Two candidates, two operators or a different place.
        for uid in ("POL0043", "BGR0027", "SRB0022", "FIN0010", "FIN0007", "SWE0007", "GRC0027", "TUR0119", "POL0109"):
            self.assertIsNone(refs[uid]["linked_id"])

    def test_company_history(self):
        rows = [m for f in self.sites.values() for m in f["metrics"] if m.get("source_key") == "jasansky"]
        self.assertEqual((len(rows), {m["unit"] for m in rows}), (318 + 161, {"t"}))
        self.assertFalse([f for f in self.sites.values() if f["name"] == "Garpenberg" and f["metrics"]])

    def test_steel_history(self):
        self.assertEqual((len(STEEL), STEEL.keys()), (14, STEEL_COUNTRY.keys()))
        for uid, (target, _, name) in STEEL.items():
            site = self.sites[target]
            rows = [m for m in site["metrics"] if m.get("source_key") == "jasansky"]
            self.assertEqual((site["name"], site["country_iso3"]), (name, STEEL_COUNTRY[uid]))
            self.assertEqual({(m["facility_id"], m["commodity"], m["unit"]) for m in rows}, {(uid, "steel", "t")})
            # Two readings of one year stay two rows. They agree within the rounding of the annual report.
            gem = {m["year"]: m["value"] * 1000 for m in site["metrics"] if m["basis"].startswith("Crude steel production")}
            for m in rows:
                self.assertAlmostEqual(m["value"], gem.get(m["year"], m["value"]), delta=50_000)
        # A former owner in an old report is not the owner of today.
        zenica = self.sites[STEEL["COM01417.00"][0]]
        self.assertEqual([o["name"] for o in zenica["owners"]], ["Pavgord doo"])

    def test_gross_weight_and_content_stay_apart(self):
        reserves = {r["year"]: r for r in self.summary["FIN"]["chromium"]["reserves"]}
        self.assertIn("Reserves: Ore", reserves[2024]["basis"])
        self.assertIn("Cr2O3 content", reserves[2025]["basis"])
        uranium = [r["basis"] for r in self.summary["CZE"]["uranium_ore"]["production"] if r["year"] == 2020]
        self.assertEqual(sorted(uranium), ["Uranium / Mine / Concentrates / U content", "Uranium / Mine / Ore / U content"])

    def test_source_marks_are_not_values(self):
        marks = [m for iso in EUROPE for p in self.summary[iso].values() for m in p["not_published"]]
        self.assertEqual(Counter(m["raw"] for m in marks), {"—": 13, "NA": 1})
        self.assertFalse(any("value" in m for m in marks))

    def test_energy_gaps(self):
        annual, monthly = (read(f"energy_production/{n}_v1.json")["countries"] for n in ("national", "monthly"))
        # A missing series is absent. A zero that EIA prints stays a zero.
        self.assertNotIn("oil", annual["XKX"])
        self.assertNotIn("XKX", monthly)
        self.assertEqual(annual["EST"]["oil"]["production"][-1]["raw"], "0")
        # Earlier months are IEA figures, which are not republished.
        self.assertEqual({iso: min(monthly[iso]) for iso in ("NOR", "GBR", "TUR")},
                         {"NOR": "2008-01", "GBR": "2008-01", "TUR": "2003-01"})

    def test_official_monthly(self):
        docs = {p.stem: json.loads(p.read_bytes()) for p in (ROOT / europe_official.FOLDER).glob("*.json")}
        self.assertEqual(docs.keys(), set(europe_official.GEO.values()))
        # Eurostat allows only non-commercial reuse for these two.
        self.assertFalse({"GBR", "XKX"} & docs.keys())
        series = {(iso, s["key"]): s for iso, d in docs.items() for s in d["series"]}
        gas = series["POL", "eu_gas"]
        self.assertEqual((len(gas["withheld"]["Total"]), len(gas["areas"]["Total"]["values"])), (38, 117))
        # Not every month is reported. A gap is null, never zero.
        self.assertIn(None, series["TUR", "eu_hard_coal"]["areas"]["Total"]["values"])
        self.assertEqual(series["CZE", "eu_gas"]["flags"]["2026-11"], "e")
        units = {series["NOR", k]["unit"] for k in ("eu_crude", "no_oil", "eu_gas", "no_gas")}
        self.assertEqual(len(units), 4)
        self.assertEqual({iso for iso, k in series if k.startswith("no_")}, {"NOR"})

    def test_page_lists_the_official_files(self):
        page = (ROOT.parents[1] / "resource-monitor-detail.js").read_text()
        listed = page.split("for (const iso of '")[1].split("'")[0].split()
        self.assertEqual(sorted(listed), sorted(europe_official.GEO.values()))

    def test_drilling_and_ngpl(self):
        refresh_europe.validate_public()
        shards = read("wells/europe/index.json")["shards"]
        self.assertEqual((sum(shards.values()), shards["ESP/ihfc.json"], shards["TUR/ihfc.json"]), (751, 334, 241))
        # Counts only. Planned holes that were never drilled are not counted.
        nor = read("wells/europe/index.json")["summaries"]["NOR"]
        self.assertEqual((nor["count"], nor["counts"]["exploration"]["never_drilled"]), (8380, 44))
        nld = read("wells/europe/index.json")["summaries"]["NLD"]
        self.assertEqual((nld["count"], nld["counts"]["rows"]), (5613, 6740))
        self.assertNotIn("value", nld)


if __name__ == "__main__":
    unittest.main()
