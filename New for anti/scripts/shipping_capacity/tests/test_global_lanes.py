"""Checked-in global lanes: chokepoint crossings and closure detours."""

from __future__ import annotations

import json
import unittest
from itertools import combinations
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
LANES = json.loads((ROOT.parents[1] / "public" / "data" / "global_lanes_v1.json").read_text())
CONFIG = json.loads((ROOT / "config" / "global_lanes.json").read_text())
CHOKEPOINTS = {c["id"] for c in json.loads((ROOT / "config" / "chokepoints.json").read_text())}


def lane(a, b):
    return next(l for l in LANES["lanes"] if {l["a"], l["b"]} == {a, b})


class GlobalLaneTests(unittest.TestCase):
    def test_valid_complete_and_keyed_to_the_monitor(self):
        Draft202012Validator(json.loads((ROOT / "schemas" / "intra_asia_lanes_v1.schema.json").read_text())).validate(LANES)
        self.assertEqual(LANES["schema_version"], "global_lanes_v1")
        nodes = [p["node"] for p in CONFIG["ports"]]
        self.assertEqual({frozenset((l["a"], l["b"])) for l in LANES["lanes"]}, {frozenset(p) for p in combinations(nodes, 2)})
        # Corridor ids join the chokepoint monitor (Taiwan Strait is the one extra).
        self.assertLessEqual({c["id"] for c in CONFIG["corridors"]} - CHOKEPOINTS, {"taiwan_strait"})

    def test_main_routes(self):
        self.assertTrue({"malacca", "bab_el_mandeb", "suez", "gibraltar"} <= set(lane("CHN_N", "NLD")["corridors"]))
        self.assertEqual(lane("CHN_N", "USA_E")["corridors"], ["panama"])
        self.assertEqual(lane("JPN", "USA_W")["corridors"], [])

    def test_malaysia_is_split_at_the_strait(self):
        # Port Klang is inside Malacca (no detour); Tanjung Pelepas is outside it.
        self.assertTrue(lane("MYS_W", "NLD")["closure_detours"]["malacca"]["no_alternative"])
        self.assertFalse(lane("MYS_S", "NLD")["closure_detours"]["malacca"]["no_alternative"])
        self.assertNotIn("malacca", lane("MYS_S", "CHN_N")["corridors"])
        self.assertTrue(lane("MYS_W", "MYS_S")["overland"])

    def test_klang_can_leave_by_the_north_end_if_only_the_south_is_shut(self):
        to_china = lane("CHN_N", "MYS_W")["closure_detours"]["malacca"]["inside_exit"]
        self.assertGreater(to_china["extra_nm"], 1000)  # round Sumatra
        self.assertEqual(lane("MYS_W", "NLD")["closure_detours"]["malacca"]["inside_exit"]["extra_nm"], 0)  # already exits north

    def test_a_pacific_crossing_does_not_cross_africa(self):
        # Was ['panama', 'cape_good_hope'] when the pinned endpoint broke longitude continuity.
        self.assertEqual(lane("USA_E", "AUS")["corridors"], ["panama"])

    def test_closure_detours(self):
        suez = lane("CHN_N", "NLD")["closure_detours"]["suez"]
        self.assertFalse(suez["no_alternative"])
        self.assertGreater(suez["extra_nm"], 3000)  # round the Cape
        self.assertTrue(lane("ARE", "IND")["closure_detours"]["hormuz"]["no_alternative"])  # inside the Gulf
        # Panama closed: Chile -> US East Coast still has a way (was wrongly "none" via a waypoint).
        self.assertFalse(lane("CHL", "USA_E")["closure_detours"]["panama"]["no_alternative"])
        self.assertFalse(lane("TUR", "IND")["closure_detours"]["suez"]["no_alternative"])

    def test_no_way_round_is_never_recorded_as_a_free_detour(self):
        for lane in LANES["lanes"]:
            for corridor, detour in lane["closure_detours"].items():
                if not detour.get("no_alternative"):
                    self.assertGreaterEqual(detour["distance_nm"], lane["distance_nm"], (lane["a"], lane["b"], corridor))

    def test_overland_neighbours_cross_no_sea_corridor(self):
        for a, b in (("USA_E", "CAN"), ("HKG", "CHN_S"), ("NLD", "DEU")):
            self.assertTrue(lane(a, b)["overland"])
            self.assertEqual(lane(a, b)["corridors"], [])


if __name__ == "__main__":
    unittest.main()
