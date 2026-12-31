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


class Register(unittest.TestCase):
    def test_join_is_by_name_only(self):
        for uid, r in DOC["fields"].items():
            name = U.key(SITES[uid]["name"])
            if name not in U.REVIEWED and "name" in r:
                self.assertEqual(U.key(r["name"]), name)

    def test_a_part_does_not_take_the_status_of_the_whole_field(self):
        for r in DOC["fields"].values():
            if r["how"] == "part":
                self.assertFalse({"status", "first", "discovered", "consents"} & r.keys())
                self.assertEqual(r.get("stage_from", "output"), "output")

    def test_every_difference_in_stage_is_listed(self):
        for uid, r in DOC["fields"].items():
            theirs = U.GEM_STAGE.get(SITES[uid]["status"], "ended")
            self.assertEqual(r.get("gem_stage"), theirs if r.get("stage") and r["stage"] != theirs else None, uid)

    def test_years_follow_the_months(self):
        full = 0
        for r in [*DOC["fields"].values(), *DOC["extra"].values()]:
            for y in r.get("annual", []):
                rows = [m for m in r.get("monthly", []) if m[0].startswith(str(y[0]))]
                if len(rows) == y[1]:
                    full += 1
                    for i in range(1, 5):
                        got = [m[i] for m in rows if m[i] is not None]
                        self.assertEqual(y[i + 1] is None, not got)
                        self.assertAlmostEqual(y[i + 1] or 0, sum(got), delta=1)
        self.assertGreater(full, 300)

    def test_extra_fields_are_apart_from_gem(self):
        taken = {U.key(r["name"]) for r in DOC["fields"].values() if "name" in r}
        for uid, e in DOC["extra"].items():
            self.assertNotIn(U.key(e["name"]), taken)
            self.assertTrue(-9 < e["pos"][0] < 4 and 49 < e["pos"][1] < 63, uid)

    def test_blank_months_stay_blank(self):
        self.assertIsNone(U.add(None, None))
        self.assertEqual(U.add(None, 0), 0)


if __name__ == "__main__":
    unittest.main()
