import json
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import site_fixes  # noqa: E402
import us_bsee as U  # noqa: E402

SITES = {f["id"]: f for f in json.loads(U.GEM.read_text(encoding="utf8"))}
DOC = json.loads(U.OUT.read_text(encoding="utf8"))


def row(month, oil, gas, api, who, field):
    r = [""] * 19
    r[2], r[5], r[6], r[8], r[12], r[13] = month, str(oil), str(gas), api, who, field
    return ",".join(f'"{c}"' for c in r)


class Files(unittest.TestCase):
    def test_wells_add_up_by_field_and_operator(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "o.zip"
            with ZipFile(p, "w") as z:
                z.writestr("o.txt", "\n".join([row("202401", 5, 7, "1", "A", "GC640"), row("202401", 3, 0, "2", "B", "GC640"), row("202402", 0, 0, "3", "B", "GC640")]))
            months, shares, wells = U.one(p)
        self.assertEqual(months["GC640", "2024-01"], [8, 7])
        self.assertEqual(shares["GC640", "2024"], {"A": [5, 7], "B": [3, 0]})
        self.assertEqual(wells["GC640"], {"1", "2"})

    def test_codes_in_names(self):
        for name, code in (("Tahiti/Cae/Tong (GC640) - Anadarko", "GC640"), ("HI545A - Arena", "HI545A"), ("(WLDMC943) - Shell", "MC943"), ("Sunspear - Talos", None)):
            m = U.CODE.search(name)
            self.assertEqual(m and m[1], code)

    def test_a_field_without_output_has_no_series(self):
        self.assertEqual(U.series({"2024-01": [0, 0]}, "2024-12"), {})


class Records(unittest.TestCase):
    def test_every_federal_asset_is_accounted_for(self):
        self.assertEqual(set(DOC["fields"]), {k for k, f in SITES.items() if "Federal offshore" in f["name"] and f["facility_type"] == "oil_gas_field"})

    def test_parts_carry_no_stage(self):
        for r in DOC["fields"].values():
            if r["how"] == "part":
                self.assertFalse({"stage", "discovered", "gem_stage", "start_diff"} & r.keys(), r["name"])

    def test_field_codes_are_not_repeated(self):
        used = {r["code"] for r in DOC["fields"].values() if r["how"] == "name"}
        self.assertFalse(used & {r["code"] for r in DOC["extra"].values()})

    def test_moved_points_are_published(self):
        for uid, fix in site_fixes.US.items():
            self.assertEqual((SITES[uid]["location"]["lon"], SITES[uid]["location"]["lat"]), fix["point"])


if __name__ == "__main__":
    unittest.main()
