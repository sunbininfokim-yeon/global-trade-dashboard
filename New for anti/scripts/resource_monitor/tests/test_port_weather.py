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
        row = dict(
            latitude=40,
            longitude=120,
            utc_offset_seconds=0,
            hourly_units={"wave_height": "m", "wave_period": "s"},
            hourly={"time": [0, 3600], "wave_height": [-1, 1], "wave_period": [6, 6]},
        )
        self.assertIsNone(wx.grid(row, [120, 40], wx.SEA)[1][0][0])
        with self.assertRaises(ValueError):
            wx.grid(row, [121, 40], wx.SEA)
        row["hourly_units"]["wave_height"] = "ft"
        with self.assertRaises(ValueError):
            wx.grid(row, [120, 40], wx.SEA)

    def test_registry(self):
        sites = wx.sites()
        self.assertEqual(len(sites), 111)
        self.assertEqual(len({s["lane"] for s in sites.values() if s["lane"]}), 26)
        self.assertEqual(sites["port1374"]["lane"], "lane:RUS_PAC")
        self.assertNotIn("port1369", sites)

    def test_alignment_partial_failure_and_stale_fallback(self):
        now = datetime(2026, 12, 28, tzinfo=timezone.utc)
        start = int(now.timestamp())

        def fake(points, marine):
            units = wx.SEA if marine else wx.AIR
            # Different array offsets for air and sea must still match the UTC hour.
            ts = [start + 3600 * i for i in range(-int(marine), wx.HOURS)]
            return [
                dict(
                    latitude=y,
                    longitude=x + (2 if i == 1 else 0),
                    utc_offset_seconds=0,
                    hourly_units={k: v[0] for k, v in units.items()},
                    hourly=dict(
                        time=ts,
                        **{k: [1 if t == start else 4 for t in ts] for k in units},
                    ),
                )
                for i, (x, y) in enumerate(points)
            ]

        out = wx.collect(now, {}, fake)
        first, second = list(out["ports"])[:2]
        self.assertEqual(out["ports"][first]["hours"][0][:5], [1] * 5)
        self.assertGreaterEqual(len(out["ports"][first]["hours"]), 8 * 24 + wx.MAX_AGE)
        self.assertIsNotNone(out["ports"][first]["hours"][29 + 168 + 23][5])
        old = out["ports"][second]
        old.update(start=start - 86400, hours=[[0]])
        self.assertTrue(wx.collect(now, out, fake)["ports"][second]["fallback"])
        old["start"] = start - 30 * 3600
        self.assertEqual(wx.collect(now, out, fake)["ports"][second]["hours"], [])
        with patch.object(
            wx,
            "sites",
            return_value={
                first: {"point": [120, 40], "lane": "lane:X", "name": "test"}
            },
        ):
            with self.assertRaises(ValueError):
                wx.collect(now, {}, lambda pts, marine: [{}])


class EvidenceTests(unittest.TestCase):
    def test_terminal_rules(self):
        from port_limits_weather import LOCAL, assess

        def values(pid, wind=0, hs=1.7, vis=2500):
            return [assess(rule, [wind, 5, vis, hs, 7]) for _, _, rule in LOCAL[pid][3]]

        self.assertEqual(values("port955"), [3, 1])
        self.assertEqual(values("port955", hs=2), [3, 3])
        self.assertEqual(values("port955", hs=None), [None, None])
        self.assertEqual(values("port1266", vis=1000), [2, 0])
        self.assertEqual(values("port816", wind=16), [2, 0])

    def test_weekday_guard(self):
        from port_evidence import verified_report
        from datetime import timedelta

        now = datetime(2026, 12, 28, tzinfo=timezone.utc)
        ref = lambda d: d.strftime("%y%m%d") + "12/" + "A" * 16
        prior = [now - timedelta(weeks=i) for i in range(1, 5)]
        r = dict(
            day=str(now.date()),
            count=15,
            ref=ref(now),
            previous=[[str(d.date()), 10, ref(d)] for d in prior],
        )
        self.assertEqual(verified_report(r, now)["stats"]["label"], "정박 증가")
        self.assertIsNone(verified_report(dict(r, comparison=ref(now)), now)["stats"])
        r["previous"].pop()
        self.assertIsNone(verified_report(r, now)["stats"])
        r["previous"].append(r["previous"][0])
        with self.assertRaises(ValueError):
            verified_report(r, now)

    def test_issue_retention_and_sparse_calls(self):
        from port_evidence import capture, activity

        now = datetime(2026, 12, 28, tzinfo=timezone.utc)
        s = dict(
            start=int(now.timestamp()),
            point=[1, 1],
            hours=[[0] * 6 for _ in range(222)],
        )
        s["hours"][72][5] = None
        first = capture(s, {}, now)
        self.assertIsNone(first[0][3])
        self.assertEqual(first[0][-1], [0, 0])
        self.assertEqual(capture(s, dict(s, issues=first), now), first)
        self.assertEqual(capture(dict(s, fallback=True), {}, now), [])
        rows = [[3, 5, 5]] * 60 + [[0, 0, 0]]
        _, a = activity(dict(history=rows[:-9], weeks=rows[-9:]))
        self.assertEqual((a["count"], a["span"], a["calls"]["pct"]), (9, 4, -25))

    def test_intervals(self):
        from datetime import timedelta
        from port_evidence import portnet

        now = datetime(2026, 12, 1, tzinfo=timezone.utc)

        def stamp(h):
            return (now + timedelta(hours=h)).isoformat()

        calls = []

        def add(i, berth="01", stamp_h=-1, **times):
            calls.append(
                dict(
                    portToVisit="TEST",
                    portCallId=i,
                    imoLloyds=100 + i,
                    vesselTypeCode=60,
                    portCallTimestamp=stamp(stamp_h),
                    portAreaDetails=[
                        dict(
                            berthCode=berth,
                            berthName="Test",
                            portAreaCode="A",
                            **{k: stamp(t) for k, t in times.items()},
                        )
                    ],
                )
            )

        for i in range(1, 5):
            add(i, ata=-i * 48 - 24, atd=-i * 48)
        add(5, ata=-1, etd=80)
        add(6, eta=70)
        add(6, stamp_h=-2, eta=121)
        add(7, berth="02", eta=75)
        add(8, eta=168)
        add(9, eta=169)
        add(10, eta=-1)
        add(11, ata=-5, atd=-3)
        calls[-1]["portAreaDetails"].append(dict(ata=stamp(-2)))
        payload = dict(dataUpdatedTime=stamp(0), portCalls=calls)
        f = portnet(payload, now, {"TEST": "1"})["port1"]
        self.assertEqual([r["due"] for r in f["windows"]], [1, 2, 3])
        self.assertEqual(f["departures56"], 4)
        self.assertEqual(f["departures7"], 3)
        self.assertEqual(f["windows"][2]["matched"], 2)
        self.assertEqual(f["service"][0]["medianHours"], 24)
        self.assertEqual(len(f["overlaps"]), 1)
        payload["dataUpdatedTime"] = stamp(-40)
        with self.assertRaises(ValueError):
            portnet(payload, now, {"TEST": "1"})
