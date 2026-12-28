import json
import unittest
from pathlib import Path

DIR = Path(__file__).resolve().parents[3] / "public/data/resource_provinces"


def names(iso):
    return {f["properties"]["name"] for f in json.loads((DIR / f"{iso}.json").read_text(encoding="utf-8"))["features"]}


class ProvinceTest(unittest.TestCase):
    def test_index_matches_files(self):
        index = json.loads((DIR / "index.json").read_text(encoding="utf-8"))
        self.assertEqual(index, sorted(p.stem for p in DIR.glob("*.json") if p.stem != "index"))
        self.assertGreater(len(index), 200)

    def test_every_file_has_provinces_with_names(self):
        for path in DIR.glob("???.json"):
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertGreaterEqual(len(data["features"]), 2, path.name)
            self.assertTrue(all(f["properties"]["name"] for f in data["features"]), path.name)
            self.assertLess(path.stat().st_size, 1_000_000, path.name)

    def test_crimea_follows_its_iso_code(self):
        self.assertIn("Crimea", names("UKR"))
        self.assertNotIn("Crimea", names("RUS"))
        self.assertNotIn("Sevastopol", names("RUS"))


if __name__ == "__main__":
    unittest.main()
