import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import au_fields as A  # noqa: E402
import site_fixes  # noqa: E402

SITES = {f["id"]: f for f in json.loads(A.GEM.read_text(encoding="utf8"))}
DOC = json.loads(A.OUT.read_text(encoding="utf8"))
ALL = [*DOC["fields"].values(), *DOC["extra"].values()]


class Records(unittest.TestCase):
    def test_a_missing_report_is_not_an_ending(self):
        late = int(DOC["output_through"][:4])
        for r in ALL:
            if r["agency"].startswith("퀸즐랜드") and "stage_from" in r:
                self.assertEqual(int(r["last_report"][:4]), late, r["name"])
            if r["agency"].startswith("퀸즐랜드") and int(r["last_report"][:4]) < late:
                self.assertIn(r.get("stage", "unknown"), ("unknown",), r["name"])

    def test_the_old_western_register_never_overrides_gem(self):
        for uid, r in DOC["fields"].items():
            if r["agency"].startswith("서호주"):
                self.assertNotIn("gem_stage", r)
                self.assertEqual("stage" in r, SITES[uid]["status"] == "unknown", r["name"])

    def test_a_borehole_position_needs_the_exact_name(self):
        for r in DOC["fields"].values():
            if "bore" in r:
                self.assertEqual(A.key(r["bore"]["name"]), A.key(r["name"]) + " 1")

    def test_coal_seam_gas_is_kept_apart(self):
        for r in ALL:
            if r.get("kind") == "unconventional" and not r.get("notes"):
                self.assertFalse(any(y[4] for y in r.get("annual", [])), r["name"])

    def test_corrected_and_settled_sites_are_published(self):
        for uid, fix in site_fixes.AU.items():
            self.assertEqual((SITES[uid]["location"]["lon"], SITES[uid]["location"]["lat"]), fix["point"])
        for uid in site_fixes.COUNTRY_OK:
            self.assertEqual((SITES[uid]["geo_check"], SITES[uid]["related_iso3"]), ("offshore_ok", []))
        self.assertEqual(site_fixes.country_ok({"id": "other", "detail": {}}, "mismatch"), "mismatch")


if __name__ == "__main__":
    unittest.main()
