import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import port_container_weather as C
import port_weather as W

NOW = datetime(2026, 12, 31, 0, 10, tzinfo=timezone.utc)  # 09:10 KST
START = int(NOW.timestamp()) // 3600 * 3600
SPOTS = {"a": [129.0, 35.0], "river": [88.0, 22.0]}


def rows(points, marine, *, extra=None, model=None):
    times = [START + (h - 1) * 3600 for h in range(W.HOURS + 2)]
    out = []
    for lon, lat in points:
        fields = W.SEA if marine else C.AIR
        far = marine and lon == 88.0
        hourly = {k: [1.0] * len(times) for k in fields}
        out.append({"longitude": lon, "latitude": lat + (2 if far else 0), "utc_offset_seconds": 0,
                    "hourly": {"time": times, **hourly}, "hourly_units": {k: u for k, (u, _) in fields.items()}})
    return out


class ContainerWeather(unittest.TestCase):
    def collect(self, fetch=rows, previous=None):
        with mock.patch.object(C, "ports", return_value=SPOTS), mock.patch("builtins.print"):
            return C.collect(NOW, previous or {}, fetch)

    def test_days_are_whole_kst_days_and_rain_is_summed(self):
        site = self.collect()["ports"]["a"]
        self.assertEqual(len(site["hours"]), C.HOURS)
        self.assertEqual(len(site["days"]), 8)
        self.assertEqual(datetime.fromtimestamp(site["days"][0][0], timezone.utc).isoformat(), "2026-12-31T15:00:00+00:00")
        self.assertEqual(site["days"][0][1:], [1.0, 1.0, 1.0, 24.0, 1.0, 1.0])

    def test_the_last_day_is_complete_at_the_latest_hour_of_a_run(self):
        late = [h for h in range(24) if (24 - (h + 9) % 24) + C.DAYS * 24 > W.HOURS + 1]
        self.assertNotIn(22, late, "the daily run starts at 22:17 UTC")

    def test_worst_values_and_gaps(self):
        def fetch(points, marine, **kw):
            out = rows(points, marine, **kw)
            t = out[0]["hourly"]["time"]
            first = START + 15 * 3600
            if marine:
                out[0]["hourly"]["wave_height"][t.index(first + 86400)] = None
            else:
                out[0]["hourly"]["wind_speed_10m"][t.index(first + 3600)] = 21.0
                out[0]["hourly"]["visibility"][t.index(first + 7200)] = 0.5
            return out
        days = self.collect(fetch)["ports"]["a"]["days"]
        self.assertEqual((days[0][1], days[0][3]), (21.0, 0.5))
        self.assertEqual(days[1][5:], [None, None], "a gap may hide the worst wave")
        self.assertEqual(days[1][1], 1.0)

    def test_no_sea_cell_near_means_no_waves(self):
        site = self.collect()["ports"]["river"]
        self.assertIsNone(site["sea_grid"])
        self.assertEqual(site["hours"][0], [1.0, 1.0, 1.0, 1.0, None, None])

    def test_each_location_is_asked_once_and_river_ports_not_for_waves(self):
        calls = []
        def fetch(points, marine, **kw):
            calls.append((marine, kw.get("model"), len(points)))
            return rows(points, marine, **kw)
        with mock.patch.object(C, "RIVER", {"river"}), mock.patch.object(C, "MFWAM_PORTS", {"a"}):
            ports = self.collect(fetch)["ports"]
        self.assertEqual(calls, [(False, None, 2), (True, W.MFWAM, 1)])
        self.assertEqual(ports["a"]["waveModel"], W.MFWAM)
        self.assertIsNone(ports["river"]["sea_grid"])

    def test_masked_waves_are_missing_not_calm(self):
        def fetch(points, marine, **kw):
            out = rows(points, marine, **kw)
            if marine:
                out[0]["hourly"]["wave_period"] = [0] * len(out[0]["hourly"]["time"])
            return out
        self.assertEqual(self.collect(fetch)["ports"]["a"]["hours"][0][4:], [None, None])

    def test_only_new_ports_are_asked_when_told_so(self):
        calls = []
        def fetch(points, marine, **kw):
            calls.append((marine, kw.get("model"), points))
            return rows(points, marine, **kw)
        old = {"schema": "container_weather_v1", "collected_at": "x", "fresh": 1, "ports": {"a": {"kept": True}}}
        with mock.patch.object(C, "ports", return_value=SPOTS), mock.patch("builtins.print"):
            new = C.collect(NOW, old, fetch, only_new=True)
            self.assertEqual(new["ports"]["a"], {"kept": True})
            self.assertEqual((new["fresh"], new["collected_at"], sorted(new["ports"])), (2, "x", ["a", "river"]))
            self.assertEqual([c[:2] for c in calls], [(False, None), (True, None), (True, W.MFWAM)])
            self.assertTrue(all(c[2] == [SPOTS["river"]] for c in calls))
            self.assertIs(C.collect(NOW, new, fetch, only_new=True), new)
            self.assertEqual(len(calls), 3, "nothing new, no request")

    def test_failed_port_keeps_a_recent_forecast_only(self):
        def fetch(points, marine, **kw):
            out = rows(points, marine, **kw)
            if not marine:
                out[0]["hourly"]["wind_speed_10m"] = [None] * len(out[0]["hourly"]["time"])
            return out
        old = {"point": SPOTS["a"], "start": START - 24 * 3600, "hours": [], "days": []}
        self.assertTrue(self.collect(fetch, {"ports": {"a": old}})["ports"]["a"]["fallback"])
        self.assertNotIn("a", self.collect(fetch, {"ports": {"a": {**old, "start": START - 30 * 3600}}})["ports"])

    def test_http_errors_stop_and_dropped_connections_are_retried(self):
        with mock.patch.object(C.time, "sleep"):
            with mock.patch.object(W, "request", side_effect=RuntimeError("forecast request failed (22)")) as r:
                self.assertRaises(RuntimeError, C.patient, [], False)
                self.assertEqual(r.call_count, 1)
            with mock.patch.object(W, "request", side_effect=[RuntimeError("forecast request failed (35)"), ["ok"]]):
                self.assertEqual(C.patient([], False), ["ok"])


if __name__ == "__main__":
    unittest.main()
