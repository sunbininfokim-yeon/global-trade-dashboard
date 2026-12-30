"""World map points: built from the current country files, never forgotten."""
import json
import unittest

import world_points as W


class WorldPointsTest(unittest.TestCase):
    def test_files_match_the_country_files(self):
        made = W.build()
        self.assertEqual(sorted(made), sorted(p.stem for p in W.OUT.glob("*.json")))
        for key, rows in made.items():
            saved = json.loads((W.OUT / f"{key}.json").read_text(encoding="utf-8"))
            self.assertTrue(saved == rows, f"{key}: run scripts/resource_monitor/world_points.py again")

    def test_same_geo_rule_as_the_map(self):
        js = (W.DATA.parents[1] / "resource-monitor.js").read_text(encoding="utf-8")
        for state in W.MAPPABLE:
            self.assertIn(f"'{state}'", js.split("const MAPPABLE = new Set([", 1)[1].split("]", 1)[0])


if __name__ == "__main__":
    unittest.main()
