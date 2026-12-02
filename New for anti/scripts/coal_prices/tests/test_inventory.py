import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import inventory


class InventoryTests(unittest.TestCase):
    def test_us_uses_monthly_sector_coal_in_short_tons(self):
        rows = [
            ["Finishes at September 2026"],
            ["", "Electric Power Sector"],
            ["Period", "Coal\n(Thousand Tons)", "Petroleum"],
            ["End of Year Stocks"],
            [2025, 109733],
            ["Year 2026, End of Month Stocks"],
            ["Sept", 97112, 40000],
            ["October", 120000, 30000],
        ]
        self.assertEqual(inventory.parse_eia(rows, date(2026, 10, 1)), [
            {"period": "2026-09-30", "tonnes": 88098524},
        ])
        rows[2][1] = "Petroleum (Thousand Tons)"
        with self.assertRaisesRegex(inventory.InventoryError, "eia_header"):
            inventory.parse_eia(rows, date(2026, 10, 1))

    def test_india_uses_actual_total_and_checks_the_report_date(self):
        text = (
            "DAILY COAL STOCK REPORT (AS ON 30-11-2026)\n"
            "Actual Stock (In ‘000 Tonnes)\n"
            "Grand Total = A+B+C+D 225068 64% 21 3132.7 64255.1 "
            "22348.9 3397.6 25746.5 40% 74 2769.7 2379.0"
        )
        day = date(2026, 11, 30)
        point = inventory.parse_cea_layout(text, day)
        self.assertEqual(point["tonnes"], 25746500)
        self.assertEqual(point["norm_pct"], 40)
        self.assertIn("dailyCoal1-2026-11-30.pdf", point["source_url"])
        with self.assertRaisesRegex(inventory.InventoryError, "date_mismatch"):
            inventory.parse_cea_layout(text, date(2026, 11, 29))
        with self.assertRaisesRegex(inventory.InventoryError, "total_inconsistent"):
            inventory.parse_cea_layout(text.replace("25746.5", "3132.7"), day)

    def test_korea_reads_only_end_of_month_stock_and_retains_leap_day(self):
        blob = "기간,월초 재고량(톤),월말 재고량(톤)\n2024-02,300000,350000\n".encode("cp949")
        self.assertEqual(inventory.parse_comipo(blob, date(2024, 3, 1)), [
            {"period": "2024-02-29", "tonnes": 350000},
        ])

    def test_fetch_failure_keeps_previous_observations_with_error_status(self):
        class Offline(Exception):
            pass

        def offline(_):
            raise Offline("unreachable")

        old = {"series": [{"country": "USA", "observations": [{"period": "2026-09-30", "tonnes": 88}]}]}
        result = inventory.collect_inventory(old, date(2026, 12, 1), offline, None, Offline)
        series = {entry["country"]: entry for entry in result["series"]}
        self.assertEqual(series["USA"]["observations"], old["series"][0]["observations"])
        self.assertEqual(series["USA"]["status"], "error")
        self.assertEqual(series["IND"]["observations"], [])
        self.assertEqual(series["CHN"]["status"], "reference")


if __name__ == "__main__":
    unittest.main()
