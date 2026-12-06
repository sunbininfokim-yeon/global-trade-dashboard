import json
import unittest

from thermal_power import EU_MEMBERS, MARKETS, OUTPUT, TWH_TO_PJ, candidates, forecast, market_outlook


class ThermalPowerTest(unittest.TestCase):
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
