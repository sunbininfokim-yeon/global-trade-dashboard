"""Checked-in intra-Asia sea lanes and the corridor test."""

from __future__ import annotations

import json
import unittest
from itertools import combinations
from pathlib import Path

from jsonschema import Draft202012Validator

from shipping_capacity.intra_asia_lanes import corridors_crossed, simplify, unwrap

ROOT = Path(__file__).resolve().parents[1]
LANES = json.loads((ROOT.parents[1] / "public" / "data" / "intra_asia_lanes_v1.json").read_text())
CONFIG = json.loads((ROOT / "config" / "intra_asia_lanes.json").read_text())
SCHEMA = json.loads((ROOT / "schemas" / "intra_asia_lanes_v1.schema.json").read_text())


def lane(a, b):
    return next(l for l in LANES["lanes"] if {l["a"], l["b"]} == {a, b})


class LaneFileTests(unittest.TestCase):
    def test_file_is_valid_and_matches_config(self):
        Draft202012Validator(SCHEMA).validate(LANES)
        self.assertEqual(LANES["ports"], CONFIG["ports"])
        self.assertEqual(LANES["corridors"], CONFIG["corridors"])
        expected = {frozenset(p) for p in combinations([p["node"] for p in CONFIG["ports"]], 2)}
        self.assertEqual({frozenset((l["a"], l["b"])) for l in LANES["lanes"]}, expected)

    def test_lanes_start_and_end_at_the_configured_ports(self):
        ports = {p["node"]: p["coordinates"] for p in CONFIG["ports"]}
        for l in LANES["lanes"]:
            self.assertEqual(l["path"][0], ports[l["a"]])
            self.assertEqual(l["path"][-1], ports[l["b"]])

    def test_known_geography(self):
        self.assertIn("korea_strait", lane("KOR", "JPN")["corridors"])
        self.assertIn("malacca", lane("CHN_N", "MYS")["corridors"])  # Shanghai -> Port Klang
        # South China sails straight into the South China Sea; only the north crosses the Taiwan Strait.
        self.assertIn("taiwan_strait", lane("CHN_N", "VNM")["corridors"])
        self.assertNotIn("taiwan_strait", lane("CHN_S", "VNM")["corridors"])
        # Hong Kong <-> south China is overland/river: on no sea corridor.
        hk = lane("HKG", "CHN_S")
        self.assertEqual((hk["overland"], hk["corridors"]), (True, []))
        # Gulf of Thailand lanes run east of the peninsula, not through Malacca.
        self.assertNotIn("malacca", lane("SGP", "THA")["corridors"])
        self.assertNotIn("malacca", lane("IDN", "THA")["corridors"])


class GeometryTests(unittest.TestCase):
    def test_simplify_keeps_ends_and_drops_collinear_points(self):
        self.assertEqual(simplify([[0, 0], [1, 0.01], [2, 0], [3, 0]]), [[0, 0], [3, 0]])
        self.assertEqual(len(simplify([[0, 0], [1, 2], [2, 0]])), 3)

    def test_a_pacific_crossing_is_not_drawn_round_the_globe(self):
        africa = [{"id": "cape", "bboxes": [[15.0, -38.5, 26.0, -33.8]]}]
        # Savannah -> Panama -> Pacific in searoute's continuous longitudes (past -180),
        # then the pinned Melbourne endpoint at +144.9.
        path = [[-81.1, 32.1], [-79.6, 9.0], [-150.0, -20.0], [-215.1, -37.9], [144.9, -37.85]]
        self.assertEqual(corridors_crossed(path, africa), [])
        self.assertEqual(unwrap([[179.0, 0.0], [-179.0, 0.0]]), [[179.0, 0.0], [181.0, 0.0]])

    def test_long_segment_through_a_box_is_detected(self):
        corridors = [{"id": "box", "bboxes": [[4.9, -1, 5.1, 1]]}]
        self.assertEqual(corridors_crossed([[0, 0], [10, 0]], corridors), ["box"])
        self.assertEqual(corridors_crossed([[0, 5], [10, 5]], corridors), [])


if __name__ == "__main__":
    unittest.main()
