import io
import json
import random
import unittest

from sources import month_name

from fuel_burn import OUTPUT, comparison, observed_winter_check, temperature_adjusted, egat_historical_daily, eu_fuel_targets, recent_regime_point, trained, usa_consumption, winter_validation
from thermal_power import EU_MEMBERS


class FuelBurnTest(unittest.TestCase):
    def test_reporting_lag_excludes_data_not_published_at_historical_origin(self):
        monthly = {"2025-08": 20, "2025-09": 30, "2025-10": 40}
        self.assertEqual(trained(monthly, "2025-12"), {"2025-08": 20, "2025-09": 30})

    def test_air_correction_must_improve_both_validation_blocks(self):
        rows = [(str(i), {"air": 3 if i < 9 else 8, "seasonal": 8}) for i in range(18)]
        result = comparison(rows, "air", "seasonal", stable=True)
        self.assertLess(result["candidate_mae"], result["reference_mae"])
        self.assertFalse(result["win"])

    def test_temperature_correction_nets_out_the_baseline_months_weather(self):
        known = {"2024-01": 90, "2025-01": 100}
        observed = {"2025-01": 10, "2026-01": 12}
        self.assertAlmostEqual(temperature_adjusted(known, observed, 2, "2026-01", "last_year", 12), 100 + 2 * 31 * 2)
        self.assertIsNone(temperature_adjusted(known, {}, 2, "2026-01", "last_year", 12))

    def test_observed_winters_adopt_correction_only_with_eight_winters(self):
        rng = random.Random(4)
        actual, observed = {}, {}
        for index in range(24000, 24323):  # 2000-01 .. 2026-11, a declining level plus heating load
            period = month_name(index)
            degree_days = rng.uniform(5, 15) if period[-2:] in ("12", "01", "02") else rng.uniform(0, 4)
            observed[period] = degree_days
            actual[period] = (1000 - 1.5 * (index - 24000) + 40 * degree_days) * 30
        weather = {"hdd": observed, "nino": {period: 0.0 for period in observed}}
        check, errors = observed_winter_check(actual, weather, "2026-12", "last_year")
        self.assertEqual(check["winters"], 15)
        self.assertTrue(check["adopted"])
        self.assertEqual(len(errors), 45)
        short, _ = observed_winter_check(actual, weather, "2026-12", "last_year", count=7)
        self.assertFalse(short["adopted"])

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

    def test_winter_validation_only_scores_complete_past_winters(self):
        actual = {f"{year}-{month:02}": 100 + month for year in range(2010, 2027) for month in range(1, 13)}
        actual.pop("2023-02")
        result = winter_validation(actual, "2026-12")
        self.assertEqual(result["winters"], 5)
        self.assertEqual(result["through"], "2025-12")
        self.assertEqual(winter_validation({**actual, "2026-12": 900, "2027-01": 900}, "2026-12"), result)

    def test_eu_fuel_targets_preserve_missing_months_and_reported_zeros(self):
        actual = {f"{year}-{month:02}": 100 for year in range(2018, 2027) for month in range(1, 13)
                  if f"{year}-{month:02}" <= "2026-09"}
        targets = ["2026-12", "2027-01", "2027-02"]
        for year in range(2023, 2026):
            actual.pop(f"{year}-12")
        self.assertEqual(eu_fuel_targets(actual, "2026-12", targets)[0], targets[1:])
        published_zeros = {period: 0 if period >= "2025-10" else value for period, value in actual.items()}
        published_zeros["2025-12"] = 0
        self.assertEqual(eu_fuel_targets(published_zeros, "2026-12", targets),
                         ([], "최근 12개월 연속 0으로 공표"))

    def test_published_snapshot_preserves_source_scope_units_and_month_alignment(self):
        data = json.loads(OUTPUT.read_text(encoding="utf-8"))
        self.assertEqual(list(data["markets"]), ["KOR", "JPN", "USA", "TWN", "THA", "EU27"])
        self.assertNotIn("CHN", data["markets"])
        china = data["annual_references"]["CHN"]["years"]
        self.assertEqual([row["year"] for row in china], ["2022", "2023"])
        self.assertTrue(all(row["primary_coal_pj"] > row["natural_gas_pj"] > 0 for row in china))
        members = data["eu_members"]
        self.assertEqual(set(members), set(EU_MEMBERS))
        self.assertTrue(set(members).isdisjoint(data["markets"]))
        for market, scope in {**data["markets"], **members}.items():
            for fuel_id, fuel in scope["fuels"].items():
                expected = {"USA": ("PJ", "PJ"), "EU27": ("tonne", "PJ"),
                            "TWN": ("tonne", "million_m3"), "THA": ("tonne", "million_m3"),
                            **dict.fromkeys(members, ("tonne", "PJ"))}
                self.assertEqual(fuel["unit"], expected.get(market, ("tonne", "tonne"))[fuel_id == "gas"])
                published = [row["period"] for row in fuel["months"]]
                self.assertEqual(published, [period for period in data["periods"] if period in published])
                if market not in members or not fuel.get("outlook_note"):
                    self.assertEqual(published, data["periods"])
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
                if market in members and (validation := fuel.get("winter_validation")):
                    self.assertIn(validation["winters"], range(1, 8))
                    if fuel["winter_baseline_adopted"]:
                        for window in ("winter", "january"):
                            self.assertLess(validation[window]["last_year_wape"], validation[window]["model_wape"])
                        self.assertEqual({row["method"] for row in fuel["months"]}, {"last_year"})


if __name__ == "__main__":
    unittest.main()
