import json
import unittest
from pathlib import Path

import pyproj
import shapely
from shapely.geometry import shape

import prospective

DATA = prospective.OUT
KINDS = {"copper": {"porphyry_copper", "sediment_hosted_copper"}, "oil_gas": {"petroleum"}}
COMMODITIES = {"copper": {"copper"}, "oil_gas": {"oil", "gas", "ngl"}}
FIELDS = {"name", "iso3", "kind", "assessed_year", "offshore", "identified", "undiscovered",
          "not_assessed", "source_url"}
# Territories without a file in resource_provinces.
OTHER_CODES = {"PRI", "VGB", "GUF", "ESH", "FRO", "FLK"}


def load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


class ProspectiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = load("index.json")
        cls.layers = {e["key"]: load(e["file"]) for e in cls.index["layers"]}
        cls.rows = [(k, f) for k, layer in cls.layers.items() for f in layer["features"]]

    def test_index(self):
        self.assertEqual(self.index["schema_version"], "prospective_v1")
        self.assertEqual(list(self.layers), ["copper", "oil_gas"])
        for e in self.index["layers"]:
            self.assertEqual(e["count"], len(self.layers[e["key"]]["features"]))
            self.assertEqual(self.layers[e["key"]]["schema_version"], "prospective_v1")
            self.assertTrue(e["license"] and e["assessed"] and e["commodities"])
            self.assertEqual(set(e["source"]), {"title", "publisher", "url", "date"})
            self.assertLess((DATA / e["file"]).stat().st_size, 3_000_000)

    def test_ids_and_fields(self):
        for key, layer in self.layers.items():
            ids = [f["id"] for f in layer["features"]]
            self.assertEqual(len(ids), len(set(ids)))
            for f in layer["features"]:
                p = f["properties"]
                self.assertEqual(set(p), FIELDS)
                self.assertTrue(p["name"])
                self.assertIn(p["kind"], KINDS[key])
                self.assertIn(p["offshore"], (True, False, None))
                self.assertTrue(p["assessed_year"] is None or 1990 <= p["assessed_year"] <= 2020)
                self.assertRegex(p["source_url"], r"^https://")

    def test_iso3(self):
        known = {p.stem for p in (DATA.parent / "resource_provinces").glob("???.json")} | OTHER_CODES
        for _, f in self.rows:
            codes = f["properties"]["iso3"]
            self.assertEqual(len(codes), len(set(codes)))
            self.assertLessEqual(set(codes), known, f["id"])

    def test_geometry(self):
        for _, f in self.rows:
            geom = shape(f["geometry"])
            self.assertIn(geom.geom_type, ("Polygon", "MultiPolygon"))
            self.assertTrue(geom.is_valid and not geom.is_empty, f["id"])
            x0, y0, x1, y1 = geom.bounds
            self.assertTrue(-180 <= x0 < x1 <= 180 and -90 <= y0 < y1 <= 90, f["id"])
            points = shapely.get_coordinates(geom)
            self.assertLess(abs(points - points.round(3)).max(), 1e-9)

    def test_values(self):
        for key, f in self.rows:
            p = f["properties"]
            for e in p["identified"]:
                self.assertEqual(set(e), {"commodity", "value", "unit", "note"})
                self.assertTrue(is_number(e["value"]) and e["value"] >= 0 and e["unit"] and e["note"])
            for e in p["undiscovered"]:
                extra = {"field_type"} if key == "oil_gas" else set()
                self.assertEqual(set(e), {"commodity", "mean", "unit", *prospective.QUANTILES, *extra})
                self.assertIn(e.get("field_type"), (None, "oil_field", "gas_field"))
                self.assertIn(e["commodity"], COMMODITIES[key])
                self.assertTrue(is_number(e["mean"]) and e["unit"])
                present = [e[q] for q in prospective.QUANTILES if e[q] is not None]
                self.assertTrue(all(is_number(v) and v >= 0 for v in present))
                # Exceedance: a higher probability means a smaller amount.
                self.assertEqual(present, sorted(present), f["id"])
            names = [(e["commodity"], e.get("field_type")) for e in p["undiscovered"]]
            self.assertEqual(len(names), len(set(names)))
            self.assertEqual(bool(p["undiscovered"]), p["not_assessed"] is None, f["id"])

    def test_copper_source_values(self):
        rows = {f["id"]: f["properties"] for f in self.layers["copper"]["features"]}
        self.assertEqual(len(rows), 240)
        self.assertEqual(sum(p["kind"] == "porphyry_copper" for p in rows.values()), 192)
        self.assertEqual(sum(bool(p["undiscovered"]) for p in rows.values()), 163 + 35)
        chuqui = rows["005pCu1010"]
        self.assertEqual(chuqui["identified"][0]["value"], 340_000_000)
        self.assertEqual({k: v for k, v in chuqui["undiscovered"][0].items()},
                         dict(commodity="copper", mean=210_000_000, p95=22_000_000, p90=46_000_000,
                              p50=190_000_000, p10=400_000_000, p5=470_000_000, unit="t"))
        # A zero in the source stays 0; a blank gives no entry.
        self.assertEqual(rows["142pCu8507"]["identified"][0]["value"], 0)
        self.assertEqual(rows["142pCu7201"]["identified"], [])
        self.assertIn("142pCu7301b", rows["142pCu7301a"]["not_assessed"])
        self.assertEqual({k for k, p in rows.items() if "PRK" in p["iso3"]}, {"142pCu8509"})
        self.assertEqual(rows["142pCu8506"]["iso3"], ["CHN", "MNG"])

    def test_oil_source_values(self):
        rows = {f["id"]: f["properties"] for f in self.layers["oil_gas"]["features"]}
        self.assertEqual(len(rows), 339)
        self.assertEqual(sum(not p["undiscovered"] for p in rows.values()), 26)
        santos = rows["60360103"]
        self.assertTrue(santos["offshore"])
        self.assertEqual(santos["undiscovered"][0], dict(
            commodity="oil", mean=45736.76, p95=19838.32, p90=santos["undiscovered"][0]["p90"],
            p50=42548.88, p10=santos["undiscovered"][0]["p10"], p5=82511.87, unit="MMBO",
            field_type="oil_field"))
        self.assertTrue(all(p["identified"] == [] for p in rows.values()))
        self.assertEqual(rows["71460101"]["iso3"], ["TCD", "CAF", "SDN", "SSD", "KEN", "TZA", "ETH"])
        self.assertNotIn("PRK", {c for p in rows.values() for c in p["iso3"]})

    def test_offshore_countries(self):
        rows = {f["id"]: f["properties"]["iso3"] for f in self.layers["oil_gas"]["features"]}
        # Beyond every 200-mile zone: off Newfoundland, and the central Arctic Ocean.
        self.assertEqual({k for k, v in rows.items() if not v}, {"52150103", "00010201"})
        self.assertEqual(rows["60360103"], ["BRA"])
        self.assertEqual(rows["40250102"], ["GBR"])
        self.assertEqual(rows["60600101"], ["FLK", "GBR", "ARG"])  # every claimant

    def test_zone_countries(self):
        def zone(kind, territory, sovereign):
            return {"pol_type": kind, **{f"iso_ter{i}": c for i, c in enumerate(territory, 1)},
                    **{f"iso_sov{i}": c for i, c in enumerate(sovereign, 1)}}
        none = None
        self.assertEqual(prospective.zone_countries(
            zone("200NM", ("GUF", none, none), ("FRA", none, none))), ["GUF"])
        self.assertEqual(prospective.zone_countries(
            zone("Overlapping claim", ("FLK", "FLK", none), ("GBR", "ARG", none))), ["FLK", "GBR", "ARG"])
        self.assertEqual(prospective.zone_countries(
            zone("200NM", ("SJM", none, none), ("NOR", none, none))), ["NOR"])

    def test_polygons_filed_under_the_wrong_code(self):
        shapes = {f["id"]: shape(f["geometry"]) for f in self.layers["oil_gas"]["features"]}
        # Fact Sheet 2012-3029, figure 1: Bintuni lies east of Sulawati.
        self.assertGreater(shapes["38050101"].centroid.x, shapes["38050102"].centroid.x)
        self.assertGreater(shapes["60350101"].area, shapes["60350102"].area)
        self.assertGreater(shapes["71920102"].area, shapes["71920101"].area)

    def test_missing_code_is_not_a_value(self):
        self.assertIsNone(prospective.number(-9999.0))
        self.assertIsNone(prospective.number(float("nan")))
        self.assertEqual(prospective.number(0.0), 0)

    def test_neighbours_share_a_border_after_simplifying(self):
        wave = [(x / 50, 1 + 0.01 * (x % 3)) for x in range(101)]
        low = shapely.Polygon([(0, 0), *wave, (2, 0)])
        high = shapely.Polygon([(0, 2), *wave, (2, 2)])
        a, b = prospective.simplify([low, high], 0.1, 0, 0)
        self.assertLess(shapely.get_num_coordinates(a), 60)
        self.assertEqual(a.intersection(b).area, 0)
        self.assertAlmostEqual(a.union(b).area, 4)

    def test_polar_polygons_are_cut_at_the_date_line(self):
        ring = [(lon, 85) for lon in range(-180, 180, 10)]
        crs = "+proj=stere +lat_0=90 +lat_ts=75 +lon_0=0 +ellps=WGS84"
        to_polar = pyproj.Transformer.from_crs("EPSG:4326", crs, always_xy=True)
        cap = prospective.polar_to_lonlat(shapely.Polygon([to_polar.transform(*p) for p in ring]), crs)
        self.assertEqual(cap.geom_type, "Polygon")
        x0, y0, x1, y1 = cap.bounds
        self.assertEqual((x0, x1, y1), (-180, 180, 90))
        self.assertAlmostEqual(y0, 85, places=3)
        self.assertGreater(cap.area, 360 * 4.9)
        # A square across the date line becomes one part on each side.
        box = [(175, 70), (-175, 70), (-175, 72), (175, 72)]
        parts = prospective.polar_to_lonlat(shapely.Polygon([to_polar.transform(*p) for p in box]), crs)
        self.assertEqual(shapely.get_num_geometries(parts), 2)
        self.assertLess(parts.area, 25)


if __name__ == "__main__":
    unittest.main()
