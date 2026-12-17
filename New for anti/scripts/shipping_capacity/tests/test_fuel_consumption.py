"""National consumption for the exposure views (energy from OWID, grain from USDA PSD)."""

from __future__ import annotations

import unittest
from datetime import datetime, timezone

from shipping_capacity import fuel_consumption as f

CSV = """country,year,iso_code,coal_consumption,gas_consumption,oil_consumption
Korea,2023,KOR,800,600,1500
Korea,2024,KOR,792.5,,1540
Korea,2025,KOR,,610,
Japan,2024,JPN,1258.6,900,
Guinea,2015,GIN,1.0,,
Iraq,2024,IRQ,0,700,500
World,2024,,45000,,
"""

PSD = """Commodity_Code,Commodity_Description,Country_Code,Country_Name,Market_Year,Calendar_Year,Month,Attribute_ID,Attribute_Description,Unit_ID,Unit_Description,Value
0410000,Wheat,KS,"Korea, South",2024,2025,12,125,Domestic Consumption,8,(1000 MT),4000
0410000,Wheat,KS,"Korea, South",2025,2026,12,125,Domestic Consumption,8,(1000 MT),4100
0440000,Corn,KS,"Korea, South",2025,2026,12,125,Domestic Consumption,8,(1000 MT),11500
0440000,Corn,KS,"Korea, South",2025,2026,12,57,Imports,8,(1000 MT),11600
2222000,"Oilseed, Soybean",KS,"Korea, South",2025,2026,12,125,Domestic Consumption,8,(1000 MT),1300
0410000,Wheat,E4,European Union,2025,2026,12,125,Domestic Consumption,8,(1000 MT),110000
0410000,Wheat,EG,Egypt,2025,2026,12,125,Domestic Consumption,8,(1000 MT),20500
"""


class EnergyTest(unittest.TestCase):
    def test_latest_non_empty_year_per_fuel(self):
        latest = f.parse(CSV, ["KOR", "JPN", "GIN"])
        self.assertEqual(latest["KOR"]["coal"], {"year": 2024, "twh": 792.5})
        self.assertEqual(latest["KOR"]["gas"], {"year": 2025, "twh": 610.0})
        self.assertEqual(latest["KOR"]["oil"], {"year": 2024, "twh": 1540.0})

    def test_build_converts_to_pj_and_drops_stale_and_zero(self):
        now = datetime(2026, 12, 17, tzinfo=timezone.utc)
        isos = ["KOR", "JPN", "GIN", "IRQ", "MNG"]
        payload = f.build(f.parse(CSV, isos), isos, now)
        self.assertEqual(payload["countries"]["KOR"]["coal"], {"year": "2024", "pj": 2853.0})
        self.assertEqual(payload["countries"]["JPN"]["coal"]["pj"], round(1258.6 * 3.6, 1))
        self.assertNotIn("GIN", payload["countries"])       # 2015 is more than 4 years behind 2025
        self.assertNotIn("coal", payload["countries"]["IRQ"])  # zero use is no denominator
        self.assertIn("MNG", payload["missing"]["coal"])
        self.assertEqual(payload["sources"]["grain"]["status"], "not_collected")

    def test_failed_fetch_keeps_previous_file(self):
        original = f.fetch
        f.fetch = lambda *a, **k: (_ for _ in ()).throw(OSError("offline"))
        try:
            self.assertEqual(f.main(["--output", "/nonexistent/dir/x.json"]), 0)
        finally:
            f.fetch = original


class GrainTest(unittest.TestCase):
    def test_wheat_corn_soybeans_latest_year_in_tonnes(self):
        grain = f.parse_psd([PSD], ["KOR", "EGY", "DEU"])
        self.assertEqual(grain["KOR"]["year"], 2025)
        self.assertEqual(grain["KOR"]["t"], (4100 + 11500 + 1300) * 1000)   # imports row ignored
        self.assertEqual(grain["KOR"]["parts"], ["corn", "soybeans", "wheat"])
        self.assertNotIn("DEU", grain)                                      # PSD has the EU as one block

    def test_build_adds_grain(self):
        now = datetime(2026, 12, 17, tzinfo=timezone.utc)
        isos = ["KOR", "EGY"]
        payload = f.build(f.parse(CSV, isos), isos, now, f.parse_psd([PSD], isos))
        self.assertEqual(payload["countries"]["EGY"]["grain"]["t"], 20500000)
        self.assertEqual(payload["countries"]["KOR"]["grain"]["year"], "2025/26")
        self.assertIn("grain", payload["fuels"])

    def test_bad_header_is_an_error(self):
        with self.assertRaises(ValueError):
            f.parse_psd(["a,b,c\n1,2,3\n"], ["KOR"])


if __name__ == "__main__":
    unittest.main()
