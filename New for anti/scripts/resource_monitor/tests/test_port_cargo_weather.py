import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import port_cargo_weather as P
import port_container_weather as C
import port_weather as W

NOW = datetime(2027, 1, 1, 22, 20, tzinfo=timezone.utc)  # Friday
SPOTS = {"lane:SAU": [50.2, 26.65], "lane:BRN": [114.2, 5.0], "lane:INLAND": [88.0, 22.0]}


class CargoWeather(unittest.TestCase):
    def setUp(self):
        self.calls = []

    def fetch(self, points, marine, *, extra=None, model=None):
        """SAU has waves in both models, BRN only in MFWAM, INLAND in neither."""
        self.calls.append((marine, model, [tuple(p) for p in points]))
        start = int(self.now.timestamp()) // 3600 * 3600
        times = [start + (h - 1) * 3600 for h in range(W.HOURS + 2)]
        fields = W.SEA if marine else C.AIR
        out = []
        for lon, lat in points:
            masked = marine and (lon == 88.0 or (lon == 114.2 and not model))
            out.append({"longitude": lon, "latitude": lat, "utc_offset_seconds": 0,
                        "hourly": {"time": times, **{k: [None if masked else 1.5] * len(times) for k in fields}},
                        "hourly_units": {k: u for k, (u, _) in fields.items()}})
        return out

    def run_at(self, now, previous=None):
        self.now = now
        self.calls.clear()
        with mock.patch.object(P, "ports", return_value=SPOTS), mock.patch("builtins.print"):
            return P.collect(now, previous or {}, self.fetch)

    def test_each_place_settles_on_the_model_that_covers_it(self):
        result = self.run_at(NOW)
        ports = result["ports"]
        self.assertEqual(result["schema"], "cargo_weather_v1")
        self.assertEqual(ports["lane:SAU"]["hours"][0][4], 1.5)
        self.assertNotIn("waveModel", ports["lane:SAU"])
        self.assertEqual((ports["lane:BRN"]["waveModel"], ports["lane:BRN"]["hours"][0][4]), (W.MFWAM, 1.5))
        self.assertEqual((ports["lane:INLAND"]["sea_grid"], ports["lane:INLAND"]["hours"][0][4]), (None, None))
        self.assertEqual(sum(len(c[2]) for c in self.calls), 3 + 3 + 2)

        # The next day each known place costs one air and at most one wave call.
        later = self.run_at(NOW + timedelta(days=3), result)
        self.assertEqual(sum(len(c[2]) for c in self.calls), 3 + 2)
        self.assertEqual(later["ports"]["lane:BRN"]["waveModel"], W.MFWAM)
        # A place without a sea cell is tried again on Sunday.
        self.run_at(NOW + timedelta(days=2), result)
        self.assertIn((88.0, 22.0), [p for c in self.calls if c[0] for p in c[2]])

    def test_failed_wave_request_keeps_the_wind_and_asks_again(self):
        def fetch(points, marine, **kw):
            if marine:
                self.calls.append((True, None, []))
                raise RuntimeError("marine request failed (22)")
            return self.fetch(points, False, **kw)

        self.now = NOW
        with mock.patch.object(P, "ports", return_value=SPOTS), mock.patch("builtins.print"):
            result = P.collect(NOW, {}, fetch)
        site = result["ports"]["lane:SAU"]
        self.assertEqual((site["hours"][0][0], site["hours"][0][4], site["wavesFailed"]), (1.5, None, True))
        self.assertEqual(sum(c[0] for c in self.calls), 1)
        later = self.run_at(NOW + timedelta(days=3), result)
        self.assertEqual(later["ports"]["lane:SAU"]["hours"][0][4], 1.5)
        self.assertNotIn("wavesFailed", later["ports"]["lane:SAU"])

    def test_container_settings_are_put_back(self):
        before = C.ports, C.RIVER, C.MFWAM_PORTS
        self.run_at(NOW)
        self.assertEqual((C.ports, C.RIVER, C.MFWAM_PORTS), before)
        with mock.patch.object(P, "ports", return_value=SPOTS), self.assertRaises(RuntimeError):
            P.collect(NOW, {}, mock.Mock(side_effect=RuntimeError("forecast request failed (22)")))
        self.assertEqual((C.ports, C.RIVER, C.MFWAM_PORTS), before)

    def test_places_are_loading_ports_without_a_bulk_site(self):
        places = P.ports()
        self.assertTrue({"lane:SAU", "lane:QAT", "lane:GIN", "lane:USA_SAB"} <= places.keys())
        # Vostochny and Port Hedland have bulk sites; an unloading-only port is no place here.
        self.assertFalse({"lane:RUS_PAC", "lane:RUS_BAL", "lane:AUS_PHE", "lane:KOR_POH"} & places.keys())
        self.assertLess(len(places), 200)


if __name__ == "__main__":
    unittest.main()
