import json
import unittest

import shapely
from shapely.geometry import shape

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

    def test_feature_needs_estimate_or_reason(self):
        with self.assertRaises(ValueError):
            metals.feature("x", shapely.box(0, 0, 1, 1), "x", [], "k", ["c"], 2000, "https://x")


if __name__ == "__main__":
    unittest.main()
