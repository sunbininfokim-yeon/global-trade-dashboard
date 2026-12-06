import io
import json
import unittest

from fuel_burn import OUTPUT, comparison, egat_historical_daily, recent_regime_point, trained, usa_consumption


class FuelBurnTest(unittest.TestCase):
    def test_reporting_lag_excludes_data_not_published_at_historical_origin(self):
        monthly = {"2025-08": 20, "2025-09": 30, "2025-10": 40}
        self.assertEqual(trained(monthly, "2025-12"), {"2025-08": 20, "2025-09": 30})

    def test_air_correction_must_improve_both_validation_blocks(self):
        rows = [(str(i), {"air": 3 if i < 9 else 8, "seasonal": 8}) for i in range(18)]
        result = comparison(rows, "air", "seasonal", stable=True)
        self.assertLess(result["candidate_mae"], result["reference_mae"])
        self.assertFalse(result["win"])

    def test_usa_applies_ncv_while_preserving_reported_zero_and_ignoring_annual_rows(self):
        sample = io.StringIO("MSN,YYYYMM,Value,Unit\nCLEIBUS,202601,10,Trillion Btu\n"
                             "CLEIBUS,202613,21,Trillion Btu\nNNEIBUS,202602,0,Trillion Btu\n")
        result = usa_consumption(sample)
        self.assertAlmostEqual(result["coal"]["2026-01"], 10 * 1.05505585262 * 0.95)
        self.assertEqual(result["gas"], {"2026-02": 0})

    def test_thai_gas_identifies_historical_daily_rate_from_official_annual_total(self):
        constant = {f"2024-{month:02}": 900 for month in range(1, 13)}
        self.assertTrue(egat_historical_daily(constant, 900))
        self.assertFalse(egat_historical_daily(constant, 10800))
        with self.assertRaises(ValueError):
            egat_historical_daily(constant, 5000)

    def test_mae_moh_forecast_uses_post_change_volume_only(self):
        fuel = {"2025-12": 30000, "2026-01": 310, "2026-02": 280, "2026-03": 310}
        self.assertEqual(recent_regime_point(fuel, "2027-02", "2026-01"), 280)

    def test_published_snapshot_preserves_source_scope_units_and_month_alignment(self):
        data = json.loads(OUTPUT.read_text(encoding="utf-8"))
        self.assertEqual(list(data["markets"]), ["KOR", "JPN", "USA", "TWN", "THA", "EU27"])
        self.assertNotIn("CHN", data["markets"])
        china = data["annual_references"]["CHN"]["years"]
        self.assertEqual([row["year"] for row in china], ["2022", "2023"])
        self.assertTrue(all(row["primary_coal_pj"] > row["natural_gas_pj"] > 0 for row in china))
        for market, scope in data["markets"].items():
            for fuel_id, fuel in scope["fuels"].items():
                expected = {"USA": ("PJ", "PJ"), "EU27": ("tonne", "PJ"),
                            "TWN": ("tonne", "million_m3"), "THA": ("tonne", "million_m3")}
                self.assertEqual(fuel["unit"], expected.get(market, ("tonne", "tonne"))[fuel_id == "gas"])
                self.assertEqual([row["period"] for row in fuel["months"]], data["periods"])
                self.assertLess(fuel["actual_through"], data["periods"][0])
                for row in fuel["months"]:
                    if row["method"] == "short_last_year":
                        self.assertEqual(row["validation_months"], 0)
                        self.assertNotIn("lo", row)
                    elif row["method"] == "recent_regime":
                        self.assertEqual(market, "THA")
                        self.assertNotIn("lo", row)
                    else:
                        self.assertLessEqual(row["lo"], row["point"])
                        self.assertLessEqual(row["point"], row["hi"])
                    if row["method"] == "air":
                        self.assertTrue(row["weather_validation"]["win"])


if __name__ == "__main__":
    unittest.main()
