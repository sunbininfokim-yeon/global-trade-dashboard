import json
import unittest
from datetime import date, datetime, timezone

import numpy as np

from shipping_capacity import sea_state as s

CONFIG = json.loads(s.CONFIG_PATH.read_text(encoding="utf-8"))
LATS = [float(x) for x in np.arange(-60, 75.1, 2.5)]
LONS = [float(x) for x in np.arange(0, 360, 2.5)]


def grids(wave):
    """Five years of months; ``wave(month)`` metres everywhere but a land block."""
    out = {}
    for y in range(2021, 2026):
        for m in range(1, 13):
            g = np.full((10, len(LATS), len(LONS)), float(wave(m)))
            g[:, 20:30, 100:110] = np.nan
            out[(y, m)] = (LATS, LONS, g)
    return out


LANES = {"bulk": {"lanes": [{"key": "A|B", "path": [[170, 0], [190, 10]]}, {"key": "L|M", "path": [[255, -5], [270, 8]]}]},
         "box": {"lanes": [{"a": "A", "b": "B", "path": [[170, 0], [190, 10]]}, {"a": "C", "b": "D", "overland": True, "path": [[1, 1], [2, 2]]}]}}


class SeaStateTest(unittest.TestCase):
    def test_beaufort_follows_the_wmo_wave_table_and_is_capped(self):
        self.assertEqual(s.beaufort(0), 0)
        self.assertEqual(s.beaufort(2), 5)
        self.assertEqual(s.beaufort(2.5), 5.5)
        self.assertEqual(s.beaufort(12), 6)

    def test_bigger_ships_lose_less_speed_and_rougher_seas_cost_more(self):
        ships = s.ship_coefficients(CONFIG["ship_model"])
        calm, rough = [4, 4 ** 6.5 / 1000], [6, 6 ** 6.5 / 1000]
        self.assertLess(s.loss(ships["vlcc"], rough), s.loss(ships["mr"], rough))
        self.assertLess(s.loss(ships["panamax"], calm), s.loss(ships["panamax"], rough))
        # Moderate seas (2 m) sit near the 5-10% allowance used in voyage estimates.
        self.assertTrue(0.02 < s.loss(ships["panamax"], [5, 5 ** 6.5 / 1000]) < 0.10)

    def test_every_bulk_class_has_a_displacement(self):
        classes = {c["id"] for c in json.loads((s.ROOT / "config" / "bulk_trade_mix.json").read_text(encoding="utf-8"))["classes"]}
        self.assertEqual(classes - set(CONFIG["ship_model"]["displacement_m3"]), set())

    def test_months_are_complete_and_in_order(self):
        months = s.month_windows(date(2026, 1, 15), 1)
        self.assertEqual(months[0], (2025, 1))
        self.assertEqual(months[-1], (2025, 12))
        self.assertIn("2025-12-31T23", s.request_url(CONFIG["source"]["endpoints"][0], CONFIG, 2025, 12))

    def test_build_keeps_the_seasons_and_skips_lanes_without_waves(self):
        out = s.build(CONFIG, grids(lambda m: 3 if m in (12, 1, 2) else 1), LANES, datetime(2026, 1, 1, tzinfo=timezone.utc))
        lane = out["lanes"]["bulk"]["A|B"]
        self.assertEqual(lane["hs"][0], 3.0)
        self.assertEqual(lane["hs"][6], 1.0)
        self.assertGreater(lane["t"][0][0], lane["t"][6][0])
        self.assertEqual(lane["c"], 1.0)
        # One factor puts the reference ship's yearly mean at the configured allowance.
        cells = [c for l in out["lanes"]["bulk"].values() for c in l["t"]]
        mean = sum(s.loss(out["ships"]["panamax"], c) for c in cells) / len(cells)
        self.assertAlmostEqual(mean / (1 - mean), 0.05, places=2)
        self.assertNotIn("L|M", out["lanes"]["bulk"])
        self.assertEqual(list(out["lanes"]["box"]), ["A|B"])

    def test_a_failed_month_is_retried_and_the_rest_kept(self):
        calls = []
        def get(url):
            calls.append(url)
            raise OSError("down")
        self.assertEqual(s.fetch_months(CONFIG, [(2025, 1)], get, lambda _: None), {})
        self.assertEqual(len(calls), 2 * len(CONFIG["source"]["endpoints"]))

    def test_too_little_data_is_refused(self):
        few = dict(list(grids(lambda m: 1).items())[:12])
        with self.assertRaises(ValueError):
            s.build(CONFIG, few, LANES, datetime.now(timezone.utc))


if __name__ == "__main__":
    unittest.main()
