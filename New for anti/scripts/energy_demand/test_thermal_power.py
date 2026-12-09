import json
import unittest

from mix_transition import mix_history, observed_switches
from supply_stress import supply_limits
from thermal_power import (EU_MEMBERS, MARKETS, OUTPUT, TWH_TO_PJ, candidates,
                           china_annual_input_checks, china_generation_checks, china_source_scenarios,
                           forecast, market_outlook, shift)


class ThermalPowerTest(unittest.TestCase):
    def test_china_sensitivity_keeps_baseline_and_rejects_an_old_reference(self):
        baseline = {"period": "2027-01", "gas": {"generation_twh": 25, "input_pj": 180}}
        reference = {"gas": {"period": "2025", "through": "2025-12", "official_twh": 360, "ember_twh": 300}}
        result = china_source_scenarios(reference, baseline)
        self.assertEqual(result["gas"]["generation_twh"], 30)
        self.assertEqual(result["gas"]["input_pj"], 216)
        self.assertEqual(baseline["gas"]["input_pj"], 180)
        self.assertEqual(china_source_scenarios(reference, {**baseline, "period": "2027-07"}), {})

    def test_china_annual_input_requires_twelve_months_per_fuel(self):
        months = [f"2023-{month:02d}" for month in range(1, 13)]
        data = {"coal": dict.fromkeys(months, 36), "gas": dict.fromkeys(months[:-1], 50)}
        self.assertEqual(china_annual_input_checks(data)["2023"], {"coal": 1200})

    def test_china_benchmark_requires_complete_window_and_release(self):
        months = [f"2026-{month:02d}" for month in range(1, 7)]
        data = {"coal": dict.fromkeys(months, 400 * TWH_TO_PJ), "total": dict.fromkeys(months, 800 * TWH_TO_PJ)}
        self.assertIsNone(china_generation_checks(data, "2026-07-29"))
        result = china_generation_checks(data, "2026-07-30")
        self.assertEqual([row["ember"] for row in result["rows"]], [2400, 50])
        del data["total"][months[-1]]
        self.assertIsNone(china_generation_checks(data, "2026-11-02"))

    def test_training_cutoff_excludes_recent_same_month(self):
        history = {
            "2023-01": (100, 40, 20), "2024-01": (100, 40, 20), "2025-01": (200, 100, 50),
        }
        available = candidates(history, "2026-01", "2024-12")
        self.assertNotIn("last_year", available)
        self.assertEqual(available["seasonal"], (100, 40, 20))

    def test_coal_and_gas_shares_respect_total_generation(self):
        self.assertEqual(forecast(100, 1.1, 0.9)[0], 100)
        total, coal, gas = forecast(100, 1.1, 0.9)
        self.assertAlmostEqual(coal + gas, total)
        self.assertEqual(forecast(100, -0.1, 0.3), (100, 0, 30))

    def test_single_fuel_model_emits_no_missing_fuel_equivalent(self):
        total = {f"{year}-{month:02}": 100 for year in range(2019, 2027) for month in range(1, 13)}
        market, _ = market_outlook({"total": total, "gas": dict.fromkeys(total, 30)},
                                   "2026-12", ["2026-12", "2027-01", "2027-02"], ("gas",))
        self.assertTrue(all("gas" in row and "coal" not in row for row in market["months"]))
        self.assertAlmostEqual(market["months"][0]["gas"]["generation_twh"], 30 / TWH_TO_PJ)

    def test_observed_switch_uses_mix_change_after_scaling_total(self):
        history = {}
        for month in range(1, 13):
            history[f"2024-{month:02}"] = (40, 20, 20, 10, 10)
            history[f"2025-{month:02}"] = (60, 45, 55, 20, 20)
        result = observed_switches(history, shift)
        self.assertEqual(result["coal"]["samples"], 12)
        self.assertEqual(result["coal"]["weights"], {"coal": 0, "gas": 60, "renewables": 180, "nuclear": 0, "other": 0})

    def test_mix_keeps_missing_nuclear_distinct_from_confirmed_non_operation(self):
        period = "2025-01"
        source = {fuel: {period: value} for fuel, value in (("total", 100), ("coal", 30),
                                                           ("gas", 20), ("renewables", 30))}
        self.assertEqual(mix_history(source, "2025-02", "FRA", 1), {})
        self.assertEqual(mix_history(source, "2025-02", "POL", 1)[period], (30, 20, 30, 0, 20))

    def test_supply_ranges_skip_fuels_with_no_recent_generation(self):
        data = {f"{year}-01": (100, 30, year - 2000) for year in range(2022, 2027)}
        data.update({"2026-09": (100, 0, 20), "2026-10": (100, 0, 20), "2026-11": (100, 0, 20)})
        result = supply_limits(data, "2027-01", shift)
        self.assertEqual(result["limits_twh"], {"coal": 0, "gas": 26})
        self.assertEqual(len(result["comparison_months"]), 3)
        self.assertEqual(len(result["extended"]["comparison_months"]), 5)
        self.assertIsNone(supply_limits({}, "2027-01", shift))

    def test_published_markets_have_matching_periods_and_units(self):
        payload = json.loads(OUTPUT.read_text(encoding="utf-8"))
        monthly, annual, unavailable = (payload[key] for key in ("markets", "annual_markets", "unavailable"))
        self.assertEqual(set(monthly) | set(annual) | set(unavailable), set(MARKETS))
        self.assertFalse(set(monthly) & set(annual))
        self.assertIn("KOR", monthly)
        self.assertIn("BGD", monthly)
        self.assertTrue({"IDN", "PAK"} <= (set(monthly) | set(annual)))
        members = payload["eu_members"]
        self.assertEqual(set(members), set(EU_MEMBERS))
        self.assertTrue(set(members).isdisjoint(monthly))
        modeled = [country for country in members.values() if "months" in country]
        for country in (*monthly.values(), *modeled):
            self.assertEqual([row["period"] for row in country["months"]], payload["periods"])
        for country in (monthly["EU27"], *modeled):
            fuels = country.get("forecast_fuels", ["coal", "gas"])
            for row in country["months"]:
                self.assertEqual({fuel for fuel in ("coal", "gas") if fuel in row}, set(fuels))
                for fuel in fuels:
                    if "previous_year_twh" in row[fuel]:
                        self.assertGreaterEqual(row[fuel]["previous_year_twh"], 0)
        for code in ("EU27", "KOR", "DEU", "POL", "FRA", "NLD"):
            market = (monthly | members)[code]
            self.assertTrue(market["transition"]["policies"])
            for mix, baseline in zip(market["transition"]["months"], market["months"]):
                self.assertEqual(mix["period"], baseline["period"])
                self.assertAlmostEqual(sum(mix["twh"].values()), baseline["generation_twh"])
                for fuel in ("coal", "gas"):
                    self.assertEqual(mix["twh"][fuel], baseline[fuel]["generation_twh"])
        for code in ("EU27", "DEU", "POL", "FRA", "NLD"):
            supply = (monthly | members)[code]["next_month_supply"]
            for fuel in ("coal", "gas"):
                self.assertGreaterEqual(supply["extended"]["limits_twh"][fuel], supply["limits_twh"][fuel])
        for row in [row for country in (*monthly.values(), *modeled) for row in country["months"]] + list(annual.values()):
            fuels = [fuel for fuel in ("coal", "gas") if fuel in row]
            self.assertLessEqual(sum(row[fuel]["generation_twh"] for fuel in fuels), row["generation_twh"] + 1e-8)
            for fuel in fuels:
                generation = row[fuel]["generation_twh"]
                self.assertAlmostEqual(row[fuel]["input_pj"] * payload["efficiency"][fuel], generation * TWH_TO_PJ)
                if "low_twh" in row[fuel]:
                    self.assertLessEqual(row[fuel]["low_twh"], generation)
                    self.assertLessEqual(generation, row[fuel]["high_twh"])


if __name__ == "__main__":
    unittest.main()
