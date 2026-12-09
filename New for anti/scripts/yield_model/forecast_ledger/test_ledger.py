import unittest

import pandas as pd

from forecast_ledger import ledger as L


def doc(point, trend, season=2026, basis="model", actual=None):
    r = {"crop": "soja", "season": season, "point": point, "trend": trend,
         "point_basis": basis, "label_ko": "팜파스 대두"}
    if actual:
        r["last_actual"] = {"year": actual[0], "yield": actual[1]}
    return {"regions": {"pampas_soja": r}}


class Ledger(unittest.TestCase):
    def test_rows_flatten_nested_us_and_crop_from_key(self):
        us = {"season": 2026, "regions": {"corn_belt": {"crops": {
            "corn": {"point": 190, "trend": 200}}}}}
        rows = L.rows_of("yield_forecast.json", us, "2026-09-01")
        self.assertEqual(rows[0]["crop"], "corn")
        self.assertEqual(rows[0]["country"], "United States")
        ru = {"season": 2026, "regions": {"cbe_sunflower": {"point": 2, "trend": 2}}}
        r = L.rows_of("russia_yield_forecast.json", ru, "2026-08-01")[0]
        self.assertEqual(r["crop"], "sunflower")
        self.assertFalse(r["uses_model"])

    def test_scores_last_pub_before_harvest(self):
        store = {"started": "x", "models": {}}
        f = "argentina_yield_forecast.json"
        L.record(store, L.rows_of(f, doc(2900, 3000), "2026-02-01"))
        L.record(store, L.rows_of(f, doc(2700, 3000), "2026-03-20"))
        # after harvest began: ignored, but its label is kept
        L.record(store, L.rows_of(f, doc(3100, 3000, actual=(2026, 2750)), "2026-05-10"))
        m = next(iter(store["models"].values()))
        scored = L.score_model(m, None, "2026-12-01")
        self.assertEqual(len(scored), 1)
        self.assertEqual(scored[0]["published"], "2026-03-20")
        self.assertTrue(scored[0]["final"]["closer"])

    def test_psd_market_year_and_flag(self):
        psd = pd.DataFrame({"country": "Argentina", "commodity": "Oilseed, Soybean",
                            "year": list(range(2014, 2026)),
                            "yield": [3.0] * 11 + [2.4]})
        store = {"started": "x", "models": {}}
        f = "argentina_yield_forecast.json"
        for season, pt in ((2025, 3300), (2026, 3300)):
            L.record(store, L.rows_of(f, doc(pt, 3000, season), f"{season}-03-01"))
        psd = pd.concat([psd, pd.DataFrame({"country": ["Argentina"], "commodity": ["Oilseed, Soybean"],
                                            "year": [2024], "yield": [2.4]})])
        psd = psd.drop_duplicates(["year"], keep="last").sort_values("year")
        models = L.summarize(store, psd, "2026-12-01")
        m = models[0]
        self.assertEqual(m["live_scored"], 2)
        self.assertEqual(m["live_closer"], 0)
        self.assertTrue(m["flag"])


if __name__ == "__main__":
    unittest.main()
