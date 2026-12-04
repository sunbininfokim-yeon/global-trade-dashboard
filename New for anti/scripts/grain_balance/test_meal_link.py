import unittest

import numpy as np
import pandas as pd

import meal_link as M


def frame(meal_of_crop):
    rng = np.random.default_rng(0)
    rows = []
    years = range(2000, 2027)
    for country, link in (("Argentina", True), ("Brazil", False), ("World", None)):
        crop = 40000 * np.exp(rng.normal(0, 0.15, len(years)))
        noise = 20000 * np.exp(rng.normal(0, 0.10, len(years)))
        for i, y in enumerate(years):
            meal = (meal_of_crop * crop[i]) if link else noise[i]
            if country == "World":
                meal = 90000
            rows.append(("Oilseed, Soybean", country, y, "Production", crop[i]))
            rows.append(("Meal, Soybean", country, y, "Exports", meal))
    return pd.DataFrame(rows, columns=["Commodity_Description", "Country_Name",
                                       "Market_Year", "Attribute_Description", "Value"])


class MealLink(unittest.TestCase):
    def test_link_only_where_history_holds(self):
        df = frame(0.6)
        a = M.history(df, "Argentina", 2026)
        b = M.history(df, "Brazil", 2026)
        self.assertEqual(a["n"], M.WINDOW)
        self.assertGreater(a["r"], 0.99)
        self.assertAlmostEqual(a["slope"], 1.0, places=2)
        self.assertLess(b["r"], M.MIN_R)

    def test_block_uses_usda_without_monitor_and_flags_risk(self):
        df = frame(0.6)
        cut = df[(df.Country_Name == "Argentina") & (df.Market_Year == 2026)]
        df.loc[cut.index, "Value"] = df.loc[cut.index, "Value"] * 0.7
        old = M.EXPORTERS
        M.EXPORTERS = [("Argentina", "아르헨티나", None, [], 1), ("Brazil", "브라질", None, [], 1)]
        try:
            b, risks = M.block(df, 2026)
        finally:
            M.EXPORTERS = old
        ar = b["exporters"][0]
        self.assertTrue(ar["linked"])
        self.assertEqual(ar["basis"], "usda")
        self.assertLess(ar["implied_meal_exports_pct"], M.RISK_PCT)
        self.assertIsNone(b["exporters"][1]["implied_meal_exports_pct"])
        self.assertEqual(len(risks), 1)


if __name__ == "__main__":
    unittest.main()
