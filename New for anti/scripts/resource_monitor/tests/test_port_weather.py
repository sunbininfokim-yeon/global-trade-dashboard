import unittest
from datetime import datetime, timezone
from unittest.mock import patch
import port_weather as wx


class PortWeatherTest(unittest.TestCase):
    def test_joint_effect_and_period(self):
        self.assertEqual(wx.levels("other", 8, 9, 8000, 1.25, 5)[:2], (2, 1))
        self.assertEqual(wx.levels("other", 2, 4, 8000, 1.5, 10)[:2], (2, 0))
        self.assertEqual(wx.levels("other", 2, 4, 8000, 4, 8)[:2], (3, 0))
        self.assertEqual(wx.levels("other", 2, 24, 8000, 1, 7)[:2], (3, 3))

    def test_vostochny_general_water_and_shore_loader_only(self):
        self.assertEqual(wx.levels("port1374", 14, 16, 6000, 0.5, 7)[:2], (2, 2))
        self.assertEqual(wx.levels("port1374", 14.1, 16, 6000, 0.5, 7)[:2], (3, 2))
        self.assertEqual(wx.levels("port1374", 15.1, 16, 6000, 0.5, 7)[:2], (3, 3))
        self.assertEqual(wx.levels("port787", 15.1, 16, 6000, 0.5, 7)[:2], (2, 2))
        self.assertIn("berth_visibility", wx.levels("port1374", 5, 7, 925, 1, 6)[2])
        self.assertNotIn("berth_visibility", wx.levels("port1374", 5, 7, 926, 1, 6)[2])

    def test_missing_data_and_masked_grid(self):
        self.assertEqual(wx.levels("x", 3, 4, 8000, 0, 0)[:2], (None, 0))
        self.assertEqual(wx.levels("x", 3, 4, None, 1, 8)[:2], (None, 0))
        self.assertEqual(wx.levels("x", 3, None, 8000, 1, 8)[:2], (None, None))

    def test_units_and_locations(self):
        row = dict(latitude=40, longitude=120, utc_offset_seconds=0,
                   hourly_units={"wave_height":"m", "wave_period":"s"},
                   hourly={"time":[0, 3600], "wave_height":[-1, 1], "wave_period":[6, 6]})
        self.assertIsNone(wx.grid(row, [120, 40], wx.SEA)[1][0][0])
        with self.assertRaises(ValueError):
            wx.grid(row, [121, 40], wx.SEA)
        row["hourly_units"]["wave_height"] = "ft"
        with self.assertRaises(ValueError):
            wx.grid(row, [120, 40], wx.SEA)

    def test_registry(self):
        sites = wx.sites()
        self.assertEqual(len(sites), len({s["lane"] for s in sites.values()}))
        self.assertEqual(sites["port1374"]["lane"], "lane:RUS_PAC")
        self.assertNotIn("port1369", sites)

    def test_alignment_partial_failure_and_stale_fallback(self):
        now = datetime(2026, 12, 28, tzinfo=timezone.utc)
        start = int(now.timestamp())
        def fake(points, marine):
            units = wx.SEA if marine else wx.AIR
            # Different array offsets for air and sea must still match the UTC hour.
            ts = [start + 3600*i for i in range(-int(marine), wx.HOURS)]
            return [dict(latitude=y, longitude=x + (2 if i == 1 else 0), utc_offset_seconds=0,
                         hourly_units={k:v[0] for k,v in units.items()},
                         hourly=dict(time=ts, **{k:[1 if t == start else 4 for t in ts] for k in units}))
                    for i,(x,y) in enumerate(points)]
        out = wx.collect(now, {}, fake)
        first, second = list(out["ports"])[:2]
        self.assertEqual(out["ports"][first]["hours"][0][:5], [1]*5)
        self.assertGreaterEqual(len(out["ports"][first]["hours"]), 8 * 24 + wx.MAX_AGE)
        self.assertIsNotNone(out["ports"][first]["hours"][29 + 168 + 23][5])
        old = out["ports"][second]
        old.update(start=start-86400, hours=[[0]])
        self.assertTrue(wx.collect(now, out, fake)["ports"][second]["fallback"])
        old["start"] = start-30*3600
        self.assertEqual(wx.collect(now, out, fake)["ports"][second]["hours"], [])
        with patch.object(wx, "sites", return_value={first: {"point":[120, 40], "lane":"lane:X","name":"test"}}):
            with self.assertRaises(ValueError):
                wx.collect(now, {}, lambda pts, marine: [{}])
