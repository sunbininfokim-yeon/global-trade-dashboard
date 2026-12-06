import json
import unittest

from thermal_power import EU_MEMBERS, MARKETS, OUTPUT, TWH_TO_PJ, candidates, forecast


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
        for country in (*monthly.values(), *members.values()):
            self.assertEqual([row["period"] for row in country["months"]], payload["periods"])
        for country in (monthly["EU27"], *members.values()):
            for row in country["months"]:
                for fuel in ("coal", "gas"):
                    self.assertGreaterEqual(row[fuel]["previous_year_twh"], 0)
        for row in [row for country in (*monthly.values(), *members.values()) for row in country["months"]] + list(annual.values()):
            self.assertLessEqual(row["coal"]["generation_twh"] + row["gas"]["generation_twh"], row["generation_twh"] + 1e-8)
            for fuel in ("coal", "gas"):
                generation = row[fuel]["generation_twh"]
                self.assertAlmostEqual(row[fuel]["input_pj"] * payload["efficiency"][fuel], generation * TWH_TO_PJ)
                if "low_twh" in row[fuel]:
                    self.assertLessEqual(row[fuel]["low_twh"], generation)
                    self.assertLessEqual(generation, row[fuel]["high_twh"])


if __name__ == "__main__":
    unittest.main()
