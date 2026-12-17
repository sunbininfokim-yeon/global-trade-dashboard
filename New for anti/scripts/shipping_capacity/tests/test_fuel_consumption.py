"""National fuel consumption for the exposure views."""

from __future__ import annotations

import unittest
from datetime import datetime, timezone

from shipping_capacity import fuel_consumption as f

CSV = """country,year,iso_code,coal_consumption,gas_consumption
Korea,2023,KOR,800,600
Korea,2024,KOR,792.5,
Korea,2025,KOR,,610
Japan,2024,JPN,1258.6,900
Guinea,2015,GIN,1.0,
World,2024,,45000,
"""


class FuelConsumptionTest(unittest.TestCase):
    def test_latest_non_empty_year_per_fuel(self):
        latest = f.parse(CSV, ["KOR", "JPN", "GIN"])
        self.assertEqual(latest["KOR"]["coal"], {"year": 2024, "twh": 792.5})
        self.assertNotIn("gas", latest["KOR"])          # only configured fuels

    def test_build_converts_to_pj_and_drops_stale(self):
        now = datetime(2026, 12, 17, tzinfo=timezone.utc)
        payload = f.build(f.parse(CSV, ["KOR", "JPN", "GIN", "MNG"]), ["KOR", "JPN", "GIN", "MNG"], now)
        self.assertEqual(payload["countries"]["KOR"]["coal"], {"year": "2024", "pj": 2853.0})
        self.assertEqual(payload["countries"]["JPN"]["coal"]["pj"], round(1258.6 * 3.6, 1))
        self.assertNotIn("GIN", payload["countries"])     # 2015 is more than 4 years behind 2024
        self.assertEqual(payload["missing"], ["GIN", "MNG"])
        self.assertEqual(payload["latest_year"], "2024")

    def test_failed_fetch_keeps_previous_file(self):
        original = f.fetch
        f.fetch = lambda *a, **k: (_ for _ in ()).throw(OSError("offline"))
        try:
            self.assertEqual(f.main(["--output", "/nonexistent/dir/x.json"]), 0)
        finally:
            f.fetch = original


if __name__ == "__main__":
    unittest.main()
