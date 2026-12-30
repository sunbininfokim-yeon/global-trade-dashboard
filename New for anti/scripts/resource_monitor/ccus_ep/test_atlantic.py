import json
import unittest
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent


class AtlanticProjectsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = json.loads((HERE / "atlantic.json").read_text(encoding="utf-8"))

    def test_facility_identity(self):
        points = HERE.parents[2] / "public/data/resource_monitor/points/oil_gas.json"
        fields = {row[0]: row[1:3] for row in json.loads(points.read_text())}
        names = {
            "atl-buzios": "Buzios", "atl-tupi": "Tupi", "atl-mero": "Mero",
            "atl-hamilton": "Hamilton", "atl-lennox": "Lennox", "atl-clair-ridge": "Clair Ridge",
            "atl-hebron": "Hebron", "atl-terra-nova": "Terra Nova", "atl-clive": "Clive",
        }
        self.assertEqual(set(names), {row["id"] for row in self.rows})
        self.assertEqual(len(names), len(self.rows))
        for row in self.rows:
            with self.subTest(project=row["id"]):
                field, iso = fields[row["facility"]]
                self.assertEqual(field.split(" Oil and Gas Field (")[0], names[row["id"]])
                self.assertEqual(iso, row["iso"])
                self.assertNotIn("pos", row)
                self.assertTrue(row["url"].startswith("https://"))
                self.assertEqual(date.fromisoformat(row["date"]).isoformat(), row["date"])

    def test_storage_permits_and_reinjection(self):
        statuses = {"GBR": "permit", "BRA": "inject", "CAN": "inject"}
        for iso, status in statuses.items():
            rows = [row for row in self.rows if row["iso"] == iso]
            self.assertEqual({row["theme"] for row in rows}, {"ep", "ccus"})
            for row in rows:
                if row["theme"] == "ccus":
                    self.assertEqual(row["status"], status)
                    # Neither UK permits nor Petrobras portfolio totals are site volumes.
                    self.assertNotIn("metric", row)
                else:
                    self.assertEqual(row["status"], "production")
