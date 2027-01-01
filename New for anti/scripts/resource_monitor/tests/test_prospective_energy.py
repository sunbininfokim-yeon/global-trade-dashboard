import json
import tempfile
import unittest
from pathlib import Path

import shapely
from shapely.geometry import shape

import prospective
import prospective_energy as energy

DATA = prospective.OUT
FIELDS = {"name", "iso3", "kind", "assessed_year", "offshore", "identified", "undiscovered",
          "not_assessed", "source_url"}
COAL_KINDS = {"coal_field", "coal_basin", "coal_bearing_area", "coal_mining_area"}


def load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


class PublishedFiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = load("index.energy.json")
        cls.entries = {e["key"]: e for e in cls.index["layers"]}
        cls.layers = {k: load(e["file"])["features"] for k, e in cls.entries.items()}
        cls.rows = [(k, f) for k, layer in cls.layers.items() for f in layer]
        cls.by_id = {k: {f["id"]: f["properties"] for f in layer} for k, layer in cls.layers.items()}

    def test_index(self):
        self.assertEqual(list(self.entries), ["oil_gas_us", "oil_gas_update", "unconventional", "coal_basins"])
        for key, e in self.entries.items():
            self.assertEqual(load(e["file"])["schema_version"], "prospective_v1")
            self.assertEqual(e["count"], len(self.layers[key]))
            self.assertEqual(set(e["source"]), {"title", "publisher", "url", "date"})
            self.assertEqual(e["coverage"], sorted({c for f in self.layers[key] for c in f["properties"]["iso3"]}))
            self.assertLess((DATA / e["file"]).stat().st_size, 3_000_000)

    def test_features(self):
        for key, layer in self.layers.items():
            self.assertEqual(len({f["id"] for f in layer}), len(layer), key)
            for f in layer:
                p = f["properties"]
                self.assertEqual(set(p), FIELDS | ({"coal_rank", "geologic_age"} if key == "coal_basins" else set()))
                self.assertTrue(p["name"])
                self.assertRegex(p["source_url"], r"^https://")
                self.assertTrue(all(len(c) == 3 and c.isupper() for c in p["iso3"]), f["id"])
                self.assertEqual(len(p["iso3"]), len(set(p["iso3"])))
                self.assertEqual(p["identified"], [])
                self.assertEqual(bool(p["undiscovered"]), p["not_assessed"] is None, f["id"])
                if key in ("oil_gas_us", "oil_gas_update"):
                    self.assertEqual(p["kind"], "petroleum")
                elif key == "unconventional":
                    self.assertIn(p["kind"], set(energy.KINDS.values()))
                else:
                    self.assertIn(p["kind"], COAL_KINDS)
                    self.assertEqual(p["undiscovered"], [])

    def test_geometry(self):
        for _, f in self.rows:
            geom = shape(f["geometry"])
            self.assertIn(geom.geom_type, ("Polygon", "MultiPolygon"))
            self.assertTrue(geom.is_valid and not geom.is_empty, f["id"])
            x0, y0, x1, y1 = geom.bounds
            self.assertTrue(-180 <= x0 < x1 <= 180 and -90 <= y0 < y1 <= 90, f["id"])

    def test_percentiles_are_exceedance_probabilities(self):
        for _, f in self.rows:
            for e in f["properties"]["undiscovered"]:
                self.assertEqual(set(e), {"commodity", "mean", "unit", "field_type", *prospective.QUANTILES})
                self.assertIsNone(e["p90"])  # these results are printed as F95, F50 and F5 only
                self.assertIsNone(e["p10"])
                present = [e[q] for q in prospective.QUANTILES if e[q] is not None]
                self.assertEqual(present, sorted(present), f["id"])
                self.assertTrue(e["mean"] >= 0)

    def test_values_against_fact_sheets(self):
        def oil(layer, code):
            e = next(e for e in self.by_id[layer][code]["undiscovered"] if e["commodity"] == "oil")
            return e["p95"], e["p50"], e["p5"], e["mean"]

        def gas(layer, code):
            e = next(e for e in self.by_id[layer][code]["undiscovered"]
                     if e["commodity"] == "gas" and e["field_type"] == "gas_field")
            return e["p95"], e["p50"], e["p5"], e["mean"]
        self.assertEqual(oil("oil_gas_us", "50010701"), (1271, 4042, 11162, 4862))        # FS 2017-3088
        self.assertEqual(oil("unconventional", "50440183"), (8406, 12791, 19556, 13229))  # FS 2018-3073
        self.assertEqual(gas("unconventional", "50670762"), (18277, 84451, 248739, 102655))  # FS 2019-3044
        self.assertEqual(gas("oil_gas_update", "11740103"), (241970, 562198, 1123210, 606147))  # FS 2022-3047
        self.assertEqual(oil("oil_gas_update", "70130101"), (5749, 12748, 26079, 13929))  # FS 2022-3080

    def test_layers_do_not_mix(self):
        self.assertFalse(set(self.by_id["oil_gas_us"]) & set(self.by_id["unconventional"]))
        self.assertFalse(set(self.by_id["oil_gas_update"]) & set(self.by_id["unconventional"]))
        self.assertTrue(all(not c.startswith("50") or len(c) < 8 for c in self.by_id["oil_gas_update"]))
        self.assertFalse(set(energy.SUPERSEDED) & (set(self.by_id["oil_gas_us"]) | set(self.by_id["unconventional"])))
        # The 2016 results whose codes went to other units in 2025 stay out.
        self.assertEqual(self.by_id["oil_gas_us"]["50490118"]["name"], "Bossier Conventional Oil and Gas")
        self.assertEqual(self.by_id["unconventional"]["50490163"]["name"], "Bossier Interplatform Shale Gas")

    def test_replaced_units(self):
        old = {f["id"] for f in load("oil_gas.json")["features"]}
        entry = self.entries["oil_gas_update"]
        self.assertEqual(set(entry["replaces"]["oil_gas"]), old & set(self.by_id["oil_gas_update"]))
        self.assertLessEqual(set(entry["overlaps"]["oil_gas"]), old)
        self.assertFalse(set(entry["overlaps"]["oil_gas"]) & set(entry["replaces"]["oil_gas"]))

    def test_polygons_filed_under_the_wrong_code(self):
        shapes = {f["id"]: shape(f["geometry"]) for f in self.layers["oil_gas_update"]}
        self.assertGreater(shapes["38050101"].centroid.x, shapes["38050102"].centroid.x)  # Bintuni is east
        self.assertGreater(shapes["31440501"].area, shapes["31440401"].area)
        self.assertGreater(shapes["52080107"].centroid.y, shapes["52080106"].centroid.y)  # Northwest Greenland
        self.assertGreater(shapes["60590101"].centroid.x, shapes["60590102"].centroid.x)  # the Andes are west

    def test_offshore_units_have_countries(self):
        record = load("maritime_claims.json")
        units = {f["id"]: f["properties"] for f in load("oil_gas.json")["features"]}
        self.assertEqual(len(record["filled"]["oil_gas"]), 76)
        empty = {k for k, p in units.items() if not p["iso3"]}
        self.assertEqual(empty, {"00010201", "52150103"})  # beyond every 200-mile zone
        self.assertEqual(units["60360103"]["iso3"], ["BRA"])
        self.assertEqual(set(units["60600101"]["iso3"]), {"FLK", "GBR", "ARG"})
        for layer, claims in record["claims"].items():
            for code, rows in claims.items():
                for c in rows:
                    self.assertIn(c["status"], ("disputed", "joint"))
                    self.assertTrue(0.5 <= c["share_percent"] <= 100)
                    if code in record["filled"].get(layer, []):
                        self.assertLessEqual(set(c["iso3"]), set(units[code]["iso3"]))

    def test_shale_table(self):
        table = load("shale_eia_2013.json")["rows"]
        self.assertEqual(self.index["tables"][0]["count"], len(table))
        horn = next(r for r in table if r["basin"] == "Horn River" and r["formation"] == "Muskwa/Otter Park")
        values = {(r["commodity"], r["measure"]): (r["value"], r["unit"]) for r in horn["resources"]}
        self.assertEqual(horn["iso3"], ["CAN"])
        self.assertEqual(values["gas", "risked_in_place"], (375.687478, "Tcf"))
        self.assertEqual(values["gas", "technically_recoverable"], (93.921869, "Tcf"))
        self.assertEqual(values["oil", "technically_recoverable"], (0, "billion bbl"))


class Rules(unittest.TestCase):
    def test_transcribed_tables_add_up_to_the_printed_totals(self):
        for sheet, data in energy.INPUTS["fact_sheets"].items():
            for total, keys in zip(data["total"], (("oil",), ("ag", "gas"), ("agl", "ngl"))):
                sums = [sum(u.get(k, [0] * 4)[i] for u in data["units"].values() for k in keys) for i in range(4)]
                if total:
                    self.assertEqual(sums, total, sheet)

    def test_reused_code_needs_the_same_name(self):
        self.assertTrue(energy.same_name("Eocene-Coalbed Gas", "Eocene Coalbed Gas"))
        self.assertFalse(energy.same_name("Delaware/Pecos Basins Woodford Continuous", "Barnett Central Basin Platform"))
        self.assertFalse(energy.same_name("", "Barnett"))

    def test_file_names_that_are_not_units(self):
        self.assertRegex("tps2801g", energy.NOT_UNITS)
        self.assertRegex("pr22bndg", energy.NOT_UNITS)
        self.assertNotRegex("MiddleDevonianMarcellusShaleAUs", energy.NOT_UNITS)

    def test_publication_ids(self):
        self.assertEqual(energy.paper("FS2018-3019"), "fs20183019")
        self.assertEqual(energy.paper("FS2002-15702"), "fs15702")
        self.assertEqual(energy.paper("FS2011-2020"), "fs20113020")  # mistyped in the source
        self.assertIsNone(energy.paper("DDS-36"))

    def test_blank_is_not_zero(self):
        self.assertIsNone(energy.amount(""))
        self.assertEqual(energy.amount("1,351"), 1351)
        row = {"ACCUMTYPE": "Gas", "OIL_MN_MMB": "0", "NAGAS_MN_BCF": "5", "NAGL_MN_MMB": "0"}
        self.assertEqual([(e["commodity"], e["mean"]) for e in energy.estimates(row)], [("gas", 5), ("ngl", 0)])
        self.assertEqual(energy.estimates({"OIL_MN_MMB": "", "NAGAS_MN_BCF": "0", "NAGAS_F95_BCF": "0"})[0]["mean"], 0)

    def test_latest_row_wins(self):
        rows = [{"ASSESSAREACODE": "1", "ASSESSYEAR": y} for y in ("2016", "2025", "2010")]
        self.assertEqual([r["ASSESSYEAR"] for r in energy.latest(rows)], ["2025"])

    def test_every_claimant_is_listed(self):
        row = {"iso_ter1": "FLK", "iso_sov1": "GBR", "iso_ter2": "FLK", "iso_sov2": "ARG", "iso_ter3": None, "iso_sov3": None}
        self.assertEqual(energy.Seas.claimants(row), ["FLK", "GBR", "ARG"])
        row |= {"iso_ter1": None, "iso_sov1": "SDN", "iso_ter2": None, "iso_sov2": "EGY"}
        self.assertEqual(energy.Seas.claimants(row), ["SDN", "EGY"])

    def test_country_names(self):
        self.assertEqual(energy.named_countries("Argentina Chile"), ["ARG", "CHL"])
        self.assertEqual(energy.named_countries("Lithuania/Kaliningrad"), ["LTU", "RUS"])
        with self.assertRaises(KeyError):
            energy.named_countries("Atlantis")

    def test_split_at_the_date_line(self):
        geom = energy.split_180(shapely.box(175, 60, 185, 62))
        self.assertEqual(geom.bounds, (-180, 60, 180, 62))
        self.assertAlmostEqual(geom.area, 20)

    def test_results_table_with_old_encoding(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "r.csv"
            path.write_bytes("A,B\nPaleozoic\x96Mesozoic,1\n".encode("latin-1"))
            self.assertEqual(energy.result_rows(path), [{"A": "Paleozoic–Mesozoic", "B": "1"}])

    def test_svalbard_is_found_under_norway(self):
        self.assertEqual(energy.with_norway(["RUS", "SJM", "GRL"]), ["RUS", "SJM", "NOR", "GRL"])
        self.assertEqual(energy.with_norway(["NOR", "SJM", "RUS"]), ["NOR", "SJM", "RUS"])
        for name in ("oil_gas.json", "oil_gas_update.json"):
            for f in json.loads((energy.OUT / name).read_text(encoding="utf-8"))["features"]:
                codes = f["properties"]["iso3"]
                self.assertTrue("SJM" not in codes or "NOR" in codes, f["id"])


if __name__ == "__main__":
    unittest.main()
