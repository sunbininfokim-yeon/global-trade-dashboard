"""Checks on the published files and the builder. No workbook needed."""
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import build_pipelines as b  # noqa: E402
from routes_src import CAPACITY_REVIEW, MANUAL, ROUTES  # noqa: E402

DATA = b.OUT


def load(p):
    return json.loads((DATA / p).read_text(encoding="utf-8"))


class Published(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.top = load("routes_v1.json")
        cls.shards = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in (DATA / "countries").glob("*.json")}

    def test_every_line_is_labelled_schematic(self):
        self.assertEqual({r["geometry"] for r in self.top["routes"]}, {"schematic"})
        self.assertIn("개략 경로", self.top["note_ko"])

    def test_paths_are_valid_and_joined(self):
        for r in self.top["routes"]:
            for leg in r["legs"]:
                self.assertGreaterEqual(len(leg["path"]), 2, r["key"])
                for lon, lat in leg["path"]:
                    self.assertTrue(-180 <= lon <= 180 and -60 <= lat <= 80, r["key"])
                for (x1, _), (x2, _) in zip(leg["path"], leg["path"][1:]):
                    self.assertLess(abs(x1 - x2), 40, r["key"])
            spec = next(s for s in ROUTES if s["key"] == r["key"])
            for a, c in zip(r["legs"][:len(spec["legs"])], r["legs"][1:len(spec["legs"])]):
                self.assertEqual(a["path"][-1], c["path"][0], r["key"])

    def test_counts_and_shards_agree(self):
        self.assertEqual(set(self.shards), set(self.top["country_counts"]))
        for iso, rows in self.shards.items():
            self.assertEqual(len(rows), sum(self.top["country_counts"][iso].values()))
            self.assertEqual(len({r["id"] for r in rows}), len(rows))
        ids = {r["id"] for rows in self.shards.values() for r in rows}
        self.assertEqual(len(ids), sum(s["rows_used"] for s in self.top["sources"].values()))

    def test_no_cancelled_or_shelved(self):
        self.assertFalse({r["status"] for rows in self.shards.values() for r in rows} & b.DROPPED)

    def test_capacity_sum_only_of_named_parallel_lines(self):
        rows = {r["id"]: r for s in self.shards.values() for r in s}
        for r in self.top["routes"]:
            if r["key"] == "greenstream":
                self.assertNotIn("boed", r)
                continue
            self.assertAlmostEqual(r["boed"], sum(rows[c["id"]]["boed"] for c in r["capacity"]), delta=1)

    def test_licence_and_source(self):
        for s in self.top["sources"].values():
            self.assertEqual(s["license"], "CC BY 4.0")
            self.assertEqual(len(s["sha256"]), 64)

    def test_risks_are_dated_and_sourced(self):
        found = [k for r in self.top["routes"] for k in r.get("risks", [])]
        self.assertTrue(found)
        for k in found:
            self.assertRegex(k["date"], r"^\d{4}-\d{2}(-\d{2})?$")
            self.assertTrue(k["url"].startswith("https://") and k["source"])


class Builder(unittest.TestCase):
    def test_places_resolve(self):
        places = json.loads((HERE.parent / "places.json").read_text(encoding="utf-8"))
        for r in ROUTES:
            for _, pts in r["legs"] + r.get("extra", []):
                for p in pts:
                    self.assertTrue(not isinstance(p, str) or p in MANUAL or p in places, p)

    def test_blank_capacity_is_missing_not_zero(self):
        row = {"ProjectID": "X", "PipelineName": "n", "Status": "idled", "Capacity": None, "CapacityUnits": "bpd", "CapacityBcm/y": "--", "CapacityBOEd": "--", "Owner": "unknown [unknown %]"}
        d = b.compact(row, "gas", ["RUS"])
        self.assertEqual(d["status"], "idle")
        self.assertFalse({"capacity", "unit", "bcm", "boed", "owner"} & set(d))

    def test_review_list_is_used(self):
        self.assertTrue(set(CAPACITY_REVIEW) <= {i for r in ROUTES for i in r["ids"]})


if __name__ == "__main__":
    unittest.main()
