import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import site_fixes  # noqa: E402
import uk_nsta as U  # noqa: E402

SITES = {f["id"]: f for f in json.loads(U.GEM.read_text(encoding="utf8"))}
DOC = json.loads(U.OUT.read_text(encoding="utf8"))


class Fixes(unittest.TestCase):
    def test_published_sites_carry_the_fix_and_the_original(self):
        points = {p[0]: p for p in json.loads((U.GEM.parents[1] / "points/oil_gas.json").read_text(encoding="utf8"))}
        for uid in site_fixes.UK.keys() | site_fixes.SETTING.keys():
            f = SITES[uid]
            before = copy.deepcopy(f)
            before["location"].update(before["detail"].pop("location_raw", {}))
            if uid in site_fixes.SETTING:
                before["location"]["setting"] = before["detail"].pop("setting_raw")
                del before["detail"]["setting_basis"]
            for k in ("location_source_key", "location_source_id", "location_name"):
                before["detail"].pop(k, None)
            site_fixes.apply(before)
            self.assertEqual(before, f)
            with self.assertRaises(ValueError):
                site_fixes.apply(before)
            # Marked onshore at sea, these were left off the map.
            self.assertEqual(points[uid][3:5], [round(f["location"][k], 3) for k in ("lon", "lat")])

    def test_moved_points_lie_in_their_block(self):
        # UK blocks: 30 to a degree square, numbered from the north-west, 12' by 10'.
        for uid, west, north, block in (("L100000301942", 1, 55, 19), ("L100000302069", 2, 55, 23), ("L100000302086", 2, 55, 28),
                                        ("L100000313116", 2, 57, 12), ("L100000317492", 1, 58, 24), ("L100000317409", 0, 58, 3),
                                        ("L100000317406", 0, 61, 15)):
            p = SITES["gem-goget:" + uid]["location"]
            row, col = divmod(block - 1, 5)
            self.assertTrue(west + col * .2 <= p["lon"] <= west + (col + 1) * .2, uid)
            self.assertTrue(north - (row + 1) / 6 <= p["lat"] <= north - row / 6, uid)


class Lists(unittest.TestCase):
    def test_join_is_by_name_only(self):
        for uid, r in DOC["fields"].items():
            name = U.key(SITES[uid]["name"])
            wanted = U.REVIEWED.get(name, (name,))[0]
            self.assertIn(wanted, {U.key(n) for n in r["names"]}, SITES[uid]["name"])

    def test_absence_is_not_closure_and_phases_are_not_compared(self):
        for r in DOC["fields"].values():
            self.assertNotIn("closed", [d[2] for d in r["diff"]])
            if r["how"] == "part":
                self.assertEqual(r["diff"], [])
            self.assertEqual("first" in r, r["producing"])
        self.assertFalse(any("pos" in e for e in DOC["extra"]))


if __name__ == "__main__":
    unittest.main()
