import json
import unittest

import shapely
from shapely.geometry import shape

import deposit_tables
import prospective
import prospective_metals as metals

DATA = metals.OUT
FIELDS = {"name", "iso3", "kind", "commodities", "assessed_year", "offshore", "identified",
          "undiscovered", "not_assessed", "rating", "source_url"}
OTHER_CODES = {"PRI", "VGB", "GUF", "ESH"}


def load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


class MetalLayerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = load("index.metals.json")
        cls.entries = {e["key"]: e for e in cls.index["layers"]}
        cls.layers = {k: load(e["file"])["features"] for k, e in cls.entries.items()}
        cls.tracts = [f for k, rows in cls.layers.items() if cls.entries[k].get("kind") != "deposit"
                      for f in rows]
        cls.known = {p.stem for p in (DATA.parent / "resource_provinces").glob("???.json")} | OTHER_CODES

    def test_index(self):
        self.assertEqual(self.index["schema_version"], "prospective_v1")
        self.assertEqual(list(self.layers), [k for k in metals.LAYERS if k in self.layers])
        others = {e["key"] for e in load("index.json")["layers"]}
        self.assertFalse(others & set(self.layers))
        for key, e in self.entries.items():
            self.assertEqual(e["count"], len(self.layers[key]))
            self.assertTrue(e["license"] and e["assessed"] and e["commodities"] and e["title_ko"])
            self.assertTrue(e["coverage"] == "world" or set(e["coverage"]) <= self.known)
            self.assertEqual(set(e["source"]), {"title", "publisher", "url", "date"})
            self.assertLess((DATA / e["file"]).stat().st_size, 3_000_000)

    def test_tract_fields(self):
        for key, rows in self.layers.items():
            ids = [f["id"] for f in rows]
            self.assertEqual(len(ids), len(set(ids)), key)
        for f in self.tracts:
            p = f["properties"]
            self.assertEqual(set(p), FIELDS, f["id"])
            self.assertTrue(p["name"] and p["kind"] and p["commodities"])
            self.assertLessEqual(set(p["iso3"]), self.known)
            self.assertRegex(p["source_url"], r"^https://")
            self.assertEqual(bool(p["undiscovered"]), p["not_assessed"] is None, f["id"])
            if p["rating"]:
                self.assertTrue(p["rating"]["scheme"] and p["rating"]["value"] and p["rating"]["definition"])

    def test_tract_geometry(self):
        for f in self.tracts:
            geom = shape(f["geometry"])
            self.assertIn(geom.geom_type, ("Polygon", "MultiPolygon"))
            self.assertTrue(geom.is_valid and not geom.is_empty, f["id"])
            x0, y0, x1, y1 = geom.bounds
            self.assertTrue(-180 <= x0 < x1 <= 180 and -90 <= y0 < y1 <= 90, f["id"])
            points = shapely.get_coordinates(geom)
            self.assertLess(abs(points - points.round(3)).max(), 1e-9)

    def test_amounts(self):
        for f in self.tracts:
            for e in f["properties"]["identified"]:
                self.assertEqual(set(e), {"commodity", "value", "unit", "note"})
                self.assertTrue(is_number(e["value"]) and e["unit"] and e["note"])
            for e in f["properties"]["undiscovered"]:
                self.assertLessEqual({"commodity", "mean", "unit", *prospective.QUANTILES}, set(e))
                present = [e[q] for q in prospective.QUANTILES if e[q] is not None]
                self.assertEqual(present, sorted(present), f["id"])
                # Either a distribution, or one value that says how it was made. Never both.
                self.assertNotEqual(is_number(e["mean"]), is_number(e.get("value")), f["id"])
                if "value" in e:
                    self.assertTrue(e["method"] and not present)

    def test_platinum_source_values(self):
        rows = {f["id"]: f["properties"] for f in self.layers["pge"]}
        self.assertEqual(len(rows), 6)
        north = {e["commodity"]: e for e in rows["002conPGE0002"]["undiscovered"]}
        self.assertEqual((north["platinum"]["mean"], north["platinum"]["p50"]), (660, 380))
        self.assertEqual((north["palladium"]["mean"], north["palladium"]["p5"]), (850, 2700))
        hartley = {e["commodity"]: e["value"] for e in rows["GreatDyke-Hartley"]["undiscovered"]}
        self.assertEqual(hartley["platinum"], 2200)
        self.assertEqual(rows["GreatDyke-Musengezi"]["identified"], [])

    def test_potash_source_values(self):
        rows = {f["id"]: f["properties"] for f in self.layers["potash"]}
        self.assertEqual(len(rows), 84)
        self.assertEqual({k for k, p in rows.items() if p["undiscovered"]},
                         {"142mxK0005a", "142sbK0005b", "150haK0042b"})
        self.assertEqual(rows["142sbK0005b"]["undiscovered"][0]["mean"], 41.1)
        self.assertEqual(rows["003sbK0001a"]["rating"]["value"], "R1")
        self.assertEqual(rows["150sbK0043"]["iso3"], ["BLR", "UKR"])

    def test_lithium_source_values(self):
        rows = {f["id"]: f["properties"] for f in self.layers["lithium_us"]}
        south = rows["lithium-south-domain-2"]["undiscovered"][0]
        self.assertEqual((south["mean"], south["p50"], south["p5"], south["unit"]), (3120, 1490, 11400, "kt Li2O"))
        north = rows["lithium-north-domain-1"]["undiscovered"][0]
        self.assertEqual((north["mean"], north["p95"], north["p50"], north["p10"], north["unit"]),
                         (2_220_000, 0, 837_000, 5_460_000, "t Li2O"))

    def test_grids_are_not_amounts(self):
        for key in (*metals.CANADA_GRIDS, "lead_zinc"):
            for f in self.layers[key]:
                p = f["properties"]
                self.assertEqual((p["identified"], p["undiscovered"]), ([], []))
                self.assertIn("매장량이나 자원량이 아니다", p["not_assessed"])
                self.assertTrue(p["rating"]["value"].startswith(">= "))
        for key in metals.CANADA_GRIDS:
            whole, top = (shape(f["geometry"]) for f in self.layers[key])
            self.assertGreater(top.intersection(whole).area / top.area, 0.95)

    def test_us_focus_areas(self):
        rows = [f for k in metals.US_HALVES for f in self.layers[k]]
        self.assertEqual(len(rows), 851)
        self.assertEqual(len({f["id"] for f in rows}), 851)
        first = next(f["properties"] for f in rows if f["id"] == "AK1001a")
        self.assertEqual(first["commodities"], ["antimony", "arsenic", "bismuth", "tellurium", "tungsten", "gold",
                                                "silver"])
        self.assertEqual(first["rating"]["documented"], [])

    def test_deposits(self):
        rows = self.layers["deposits_metals"]
        self.assertGreater(len(rows), 3000)
        seen = set()
        for f in rows:
            p = f["properties"]
            self.assertEqual(f["geometry"]["type"], "Point")
            lon, lat = f["geometry"]["coordinates"]
            self.assertTrue(-180 <= lon <= 180 and -90 <= lat <= 90)
            self.assertEqual(p["kind"], "deposit")
            self.assertTrue(p["name"] and p["commodities"] and p["sources"])
            self.assertLessEqual(set(p["commodities"]), set(metals.TARGETS))
            self.assertLessEqual(set(p["iso3"]), self.known | {"NCL", "XKX"})
            self.assertRegex(p["source_url"], r"^https://")
            seen |= set(p["commodities"])
        self.assertEqual(seen, set(metals.TARGETS))
        north = {f["properties"]["name"] for f in rows if f["properties"]["iso3"] == ["PRK"]}
        self.assertEqual(north, {"Geumdeogsan", "Jaeryeong", "Musan", "Yonghung-Kaechon area", "Songjin Deposits",
                                 "Jongju", "Komdok"})
        musan = next(f["properties"] for f in rows if f["properties"]["name"] == "Musan")
        self.assertIn("Musan", musan["facility"]["name"])

    def test_deposit_commodities(self):
        read = metals.deposit_commodities
        self.assertEqual(read("Zinc, Lead, Silver"), ["lead", "zinc"])
        self.assertEqual(read("Gold, PGE, Silver"), ["gold", "platinum"])
        self.assertEqual(read("Titanium-zirconium-REE"), ["rare_earths"])
        self.assertEqual(read("Aluminium", "Surficial"), ["bauxite"])
        self.assertEqual(read("Aluminium", "Igneous"), ["aluminum"])
        self.assertEqual(read("Titanium, platinized leadership"), [])

    def test_printed_tables(self):
        below = """
Deposit Name                  Country           Latitude        Longitude       Commodities                  Deposit Type        Reference
Aginskoe                      Russia            55 30 37N       157 51 54E      Gold, Silver, Copper,        Hydrothermal        A, 2000.
                                                                                Bismuth
Krasno                        Czech Republic 50 6 N             12 048 E        Tin, Tungsten                Hydrothermal        B, 1998.
Somewhere                     Chile             10 30 S         70 15 W         Iron                         Igneous             C, 1998.
"""
        a, b, c = deposit_tables.rows(below, name_first=True)
        self.assertEqual((a["name"], a["place"], a["commodities"]), ("Aginskoe", "Russia", "Gold, Silver, Copper, Bismuth"))
        self.assertAlmostEqual(a["lat"], 55.51028, places=4)
        self.assertEqual((b["place"], round(b["lon"], 3), b["commodities"]), ("Czech Republic", 12.8, "Tin, Tungsten"))
        self.assertEqual((c["lat"], c["lon"]), (-10.5, -70.25))
        centred = """
Country      Deposit Name           (DD)       (DD)        Commodities         Type           Reference
                                                           Copper,                            Landtwing
Argentina    Agua Rica              -27.3708    -66.2800                       Hydrothermal
                                                           molybdenum                         2002
             Salar del Hombre
Argentina                           -25.3833    -67.1000   Lithium, boron      Sedimentary    Godeas
             Muerto
"""
        a, b = deposit_tables.rows(centred, centred=True)
        self.assertEqual((a["name"], a["commodities"], a["type"]), ("Agua Rica", "Copper, molybdenum", "Hydrothermal"))
        self.assertEqual((b["name"], b["place"], b["commodities"]),
                         ("Salar del Hombre Muerto", "Argentina", "Lithium, boron"))

    def test_same_deposit_from_two_sources_is_one_point(self):
        def row(name, lon, iso="AUS"):
            return {"name": name, "iso3": [iso], "lon": lon, "lat": -20.0}
        rows = [row("Mount Isa mine", 139.0), row("Mount Isa (Hilton)", 139.1), row("Mount Isa", 145.0),
                row("George Fisher", 139.0)]
        self.assertEqual([len(g) for g in metals.merge_deposits(rows)], [2, 1, 1])

    def test_feature_needs_estimate_or_reason(self):
        with self.assertRaises(ValueError):
            metals.feature("x", shapely.box(0, 0, 1, 1), "x", [], "k", ["c"], 2000, "https://x")


if __name__ == "__main__":
    unittest.main()
