import json
import unittest
import urllib.error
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

    def test_a_month_with_too_few_files_is_left_out(self):
        def get(url, span=None):
            if "202501" in url and "20250101" not in url:  # one file of January, all of February
                raise urllib.error.HTTPError(url, 404, "no", None, None)
            return b"grib" if span else b"1:0:d:HTSGW:surface:anl:\n"
        got = s.fetch_months(CONFIG, [(2025, 1), (2025, 2)], get, lambda _m, la, lo: np.ones((len(la), len(lo))), lambda _: None)
        self.assertEqual(list(got), [(2025, 2)])
        self.assertEqual(got[(2025, 2)][2].shape, (10, 55, 144))

    def test_weekly_meets_the_forecast_where_the_ship_is(self):
        # Rough water sits only near A (170E) and only for the first two forecast days.
        now = datetime(2026, 1, 5, tzinfo=timezone.utc)
        times = [now.timestamp() + h * 3600 for h in range(-7 * 24, 5 * 24 + 1, 6)]
        g = np.full((len(times), len(LATS), len(LONS)), 1.0)
        west = [j for j, lon in enumerate(LONS) if 165 <= lon <= 180]
        for k, t in enumerate(times):
            if now.timestamp() <= t <= now.timestamp() + 2 * 86400:
                g[k][:, west] = 4.0
        out = s.build_weekly(CONFIG, (LATS, LONS, g, times), LANES, now)
        lane = out["lanes"]["bulk"]["A|B"]
        self.assertGreater(lane["a"][0], lane["b"][0])       # leaving A meets the storm, leaving B misses it
        self.assertEqual(lane["h7"], 1.0)                     # last week was calm
        self.assertTrue(0 < lane["a"][2] <= 1)
        self.assertEqual(out["forecast_days"], 5.0)

    def test_weekly_covers_only_the_part_the_forecast_reaches(self):
        now = datetime(2026, 1, 5, tzinfo=timezone.utc)
        times = [now.timestamp() + h * 3600 for h in range(-7 * 24, 5 * 24 + 1, 6)]
        g = np.full((len(times), len(LATS), len(LONS)), 2.0)
        far = {"bulk": {"lanes": [{"key": "A|Z", "path": [[170, 0], [230, 0]]}]}}  # 3,600 nm = 11.5 days at 13 kn
        lane = s.build_weekly(CONFIG, (LATS, LONS, g, times), far, now)["lanes"]["bulk"]["A|Z"]
        self.assertAlmostEqual(lane["a"][2], 5 / (3600 / 13 / 24), places=1)

    def test_weekly_refuses_a_file_without_forecast(self):
        now = datetime(2026, 1, 5, tzinfo=timezone.utc)
        times = [now.timestamp() - h * 3600 for h in range(0, 48, 6)][::-1]
        with self.assertRaises(ValueError):
            s.build_weekly(CONFIG, (LATS, LONS, np.ones((len(times), len(LATS), len(LONS))), times), LANES, now)

    def test_wave_range_reads_only_the_wave_height_message(self):
        idx = "1:0:d=2026010500:WIND:surface:anl:\n2:900:d=2026010500:HTSGW:surface:anl:\n3:2500:d=2026010500:PERPW:surface:anl:\n"
        self.assertEqual(s.wave_range(idx), (900, 2499))
        with self.assertRaises(ValueError):
            s.wave_range("1:0:d=2026010500:WIND:surface:anl:")

    def test_week_falls_back_to_the_last_complete_cycle(self):
        now = datetime(2026, 1, 5, 7, tzinfo=timezone.utc)
        idx = b"1:0:d:HTSGW:surface:anl:\n"
        def get(url, span=None):
            if "20260105/06" in url:  # still being written
                raise urllib.error.HTTPError(url, 404, "no", None, None)
            return b"grib" if span else idx
        lats, lons, data, times = s.fetch_week(CONFIG, now, get, lambda _m, la, lo: np.ones((len(la), len(lo))))
        self.assertEqual((len(lats), len(lons)), (55, 144))
        cycle = datetime(2026, 1, 5, 0, tzinfo=timezone.utc).timestamp()
        self.assertEqual(times[0], cycle - 7 * 86400)
        self.assertGreaterEqual(times[-1], now.timestamp() + 7 * 86400)
        self.assertEqual(times, sorted(times))

    def test_too_little_data_is_refused(self):
        few = dict(list(grids(lambda m: 1).items())[:12])
        with self.assertRaises(ValueError):
            s.build(CONFIG, few, LANES, datetime.now(timezone.utc))


if __name__ == "__main__":
    unittest.main()
