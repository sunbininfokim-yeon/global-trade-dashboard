"""Regional layer isolation, source ID integrity and rig alignment."""
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from argentina_wells import PIN, read_rows, verify_release
from fetch_gem import DATA, SOURCES
import latin_locations
from refresh_latin import ROOT, read, validate
from regional import LATAM


class LatinLocationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = read(DATA / latin_locations.OUTPUT)
        cls.countries = cls.data["countries"]
        cls.files = {p.relative_to(ROOT).as_posix(): read(p) for p in ROOT.rglob("*.json")}

    def test_rigs_end_at_actual_observation(self):
        self.assertEqual(set(self.countries), set(LATAM))
        self.assertEqual(sum(v["rig_key"] is not None for v in self.countries.values()), 12)
        self.assertIsNone(self.countries["GUF"]["rig_key"])
        rigs = read(DATA.parent / "rig_count_v1.json")
        cross = read(DATA / "country_crosswalk.json")
        latin_locations.check_rigs(rigs, cross)
        peru = rigs["by_country"][self.countries["PER"]["rig_key"]]
        self.assertEqual(peru[-1], dict(period="2026-04", value=0))
        rigs["by_country_drill_for"]["Peru"]["oil"].pop()
        with self.assertRaisesRegex(ValueError, "alignment"):
            latin_locations.check_rigs(rigs, cross)

    def test_provinces_and_geological_records(self):
        mines = [r for c in self.countries.values() for r in c["coal_locations"].values()]
        self.assertEqual(len(mines), 52)
        self.assertTrue(all(x["source_region"] == x["map_region"] and x["check"] == "ok" for x in mines))
        layers = [v["rare_earth_geology"] for v in self.countries.values() if v["rare_earth_geology"]]
        pts = [x for g in layers for x in g["points"].values()]
        self.assertEqual(len(pts), 168)
        self.assertEqual(sum(x["category_raw"] == "Deposit" for x in pts), 37)
        self.assertEqual(Counter(v for g in layers for v in g["held"].values()),
                         {"boundary": 24, "location_note": 80})
        self.assertTrue(all("facility_type" not in p and "status" not in p for p in pts))

    def test_wells_and_separate_histories(self):
        validate(self.files)
        counts = Counter()
        stats = Counter()
        for key in self.files["index.json"]["shards"]:
            for row in self.files[key]:
                counts[row["country_iso3"]] += 1
                if key.startswith("ARG/"):
                    stats[row["type_raw"]] += 1
                    stats[row["status_raw"]] += 1
                elif key.endswith("/ihfc.json"):
                    self.assertIsNone(row["status_raw"])
                    self.assertIsNone(row["operator"])
        self.assertEqual(counts, {"ARG": 37668, "BOL": 1465, "MEX": 32840, "CHL": 1, "PER": 12980})
        self.assertEqual((stats["OIL"], stats["GAS"], stats["ACTIVE"]), (32760, 4908, 21856))
        self.assertIn("latin_eez", SOURCES)
        self.assertIn("ogim_release", SOURCES)

    def test_invalid_source_and_duplicate_ids(self):
        path = "ARG/active-9.json"
        bad = {**self.files, path: deepcopy(self.files[path])}
        first, second = bad[path][:2]
        self.assertEqual((first["id"], first["source_id"], first["row"]), ("ogim:2949353", "212", 22164))
        first["source_id"] = second["source_id"]
        with self.assertRaisesRegex(ValueError, "Repeated Argentine ID"):
            validate(bad)
        first["type_raw"] = "WATER INJECTION"
        with self.assertRaisesRegex(ValueError, "Argentine well"):
            validate(bad)
        bad = {**self.files, "MEX/ihfc.json": deepcopy(self.files["MEX/ihfc.json"])}
        bad["MEX/ihfc.json"][0]["status_raw"] = "ACTIVE"
        with self.assertRaisesRegex(ValueError, "Historical"):
            validate(bad)

    def test_version_and_range_guard(self):
        doc = dict(id=PIN["record"], metadata=dict(doi=PIN["doi"], license=dict(id="cc-by-4.0")),
                   files=[dict(size=PIN["bytes"], checksum=PIN["catalog_checksum"], links=dict(self=PIN["url"]))])
        verify_release(json.dumps(doc))
        doc["metadata"]["license"]["id"] = "unknown"
        with self.assertRaisesRegex(ValueError, "Review new OGIM"):
            verify_release(json.dumps(doc))
        with TemporaryDirectory() as folder:
            (Path(folder) / "0").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "OGIM range"):
                next(read_rows(Path(folder)))
