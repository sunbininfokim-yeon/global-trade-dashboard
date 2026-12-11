"""Offline: the two CISA chart payloads as the endpoints answered on 2026-12-11."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import build  # noqa: E402

PRICE = {"thisYear": [91.19, 90.58, 92.3, 93.7, 94.39, 92.57, 91.07, 92.1, 92.16, 90.77, 89.84], "thisY": 2026, "yearMin": 80,
         "lastYear": [96.17, 95.79, 94.86, 93.16, 90.8, 89.51, 95.87, 94.02, 93.63, 92.34, 91.95, 91.87], "yearMax": 100, "lastY": 2025}
CRUDE = {"thisYear": [218.66, 223.08, 226.93, 229.25, 223.53, 227.25, 208.98, 204.05, 205.59, 199.42], "thisY": 2026, "yearMin": 180,
         "lastYear": [225.71, 232.82, 238.18, 235.81, 232.07, 228.31, 215.48, 211.96, 209.53, 205.46, 203.6, 188.12], "yearMax": 240, "lastY": 2025}


class SeriesTests(unittest.TestCase):
    def test_price_index(self):
        s = build.series(PRICE)
        self.assertEqual(len(s["points"]), 23)
        self.assertEqual(s["latest"], {"month": "2026-11", "value": 89.84, "yoy_pct": round((89.84 / 91.95 - 1) * 100, 2)})
        self.assertEqual(s["points"][0], {"month": "2025-01", "value": 96.17})

    def test_crude_yoy(self):
        s = build.series(CRUDE)
        self.assertEqual(s["latest"]["month"], "2026-10")
        self.assertAlmostEqual(s["latest"]["yoy_pct"], -2.94, places=2)

    def test_bad_payload(self):
        with self.assertRaises(ValueError):
            build.series({"thisYear": [], "thisY": 2026, "lastYear": [], "lastY": 2025})


if __name__ == "__main__":
    unittest.main()
