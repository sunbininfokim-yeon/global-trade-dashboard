import json
import unittest
from datetime import date
from pathlib import Path


HERE = Path(__file__).resolve().parent
POINTS = HERE.parents[2] / "public/data/resource_monitor/points"


class AsiaProjectsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows = json.loads((HERE / "asia.json").read_text(encoding="utf-8"))
        cls.projects = {row["id"]: row for row in rows}
        if len(cls.projects) != len(rows):
            raise AssertionError("Duplicate Asia project ID")

    def test_project_sources(self):
        self.assertEqual({p["iso"] for p in self.projects.values()}, {"IDN", "MYS", "JPN", "KOR"})
        for key, row in self.projects.items():
            with self.subTest(key=key):
                self.assertRegex(key, r"^asia-[a-z0-9-]+$")
                self.assertTrue(row["url"].startswith("https://"))
                self.assertEqual(date.fromisoformat(row["date"]).isoformat(), row["date"])
                for field in ("reason", "name", "operator", "agency", "area"):
                    self.assertTrue(row[field].strip())

    def test_field_and_power_station_identities(self):
        expected = {
            "asia-tangguh-vorwata": "Vorwata Oil and Gas Field (Indonesia)",
            "asia-merakes": "Merakes Gas Field (Indonesia)",
            "asia-kasawari": "Kasawari Oil and Gas Field (Malaysia)",
            "asia-jerun": "Jerun Gas Field (Malaysia)",
            "asia-minami-nagaoka": "Minami-Nagaoka Gas Field (Japan)",
            "asia-boryeong": "Boryeong power station",
            "asia-hadong": "Hadong power station",
        }
        linked = {p["facility"]: p for p in self.projects.values() if p["facility"]}
        self.assertEqual({p["id"] for p in linked.values()}, set(expected))
        matched = set()
        for filename in ("oil_gas.json", "power.json", "steel.json"):
            for facility, name, iso, lon, lat, kind, *_ in json.loads((POINTS / filename).read_text()):
                if facility in linked:
                    row = linked[facility]
                    self.assertEqual((name, iso), (expected[row["id"]], row["iso"]))
                    if filename == "power.json":
                        self.assertEqual(kind, "coal")
                    self.assertNotIn("pos", row)
                    self.assertNotIn("coord_url", row)
                    matched.add(facility)
        self.assertEqual(matched, set(linked))

    def test_project_positions_and_reported_injection(self):
        self.assertNotIn("pos", self.projects["asia-donghae"])
        project = self.projects["asia-tomakomai"]
        self.assertIsNone(project["facility"])
        self.assertIn("env.go.jp", project["coord_url"])
        # Japanese Ministry of the Environment, table 4.1-2, Moebetsu wellhead.
        self.assertAlmostEqual(project["pos"][0], 141 + 38 / 60 + 47.55 / 3600, places=6)
        self.assertAlmostEqual(project["pos"][1], 42 + 37 / 60 + 53.09 / 3600, places=6)
        self.assertEqual(project["status"], "stopped")
        self.assertEqual(project["metric"]["kind"], "injected")
        self.assertEqual(project["metric"]["value"], 300000)
        for row in self.projects.values():
            if row["status"] in {"review", "permit", "develop"}:
                self.assertNotIn("metric", row)


if __name__ == "__main__":
    unittest.main()
