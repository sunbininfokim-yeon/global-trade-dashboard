"""Forecast scoring (port_score.py): frozen issues, one reading a day, no filled gaps."""
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import port_score as S

T0 = datetime(2026, 12, 28, 0, tzinfo=timezone.utc)


def site(now, wind=5.0, seen=5.0, level=0, **more):
    start = int(now.timestamp()) // 3600 * 3600
    return dict(name="p", start=start, hours=[[wind, wind, 9000, 1, 5, level, 0, []] for _ in range(222)],
                station=dict(at=now.isoformat(), wind=seen), issues=[], **more)


def run(state, now, **kw):
    return S.build(dict(ports={"p": site(now, **kw)}), state, now)


class Wind(unittest.TestCase):
    def test_a_forecast_meets_the_reading_of_its_own_day(self):
        state = {}
        run(state, T0, wind=12.0, seen=4.0)
        self.assertEqual(run(state, T0 + timedelta(hours=6), seen=9.0)["wind"], [])
        r = run(state, T0 + timedelta(days=1), wind=1.0, seen=11.5)["wind"]
        self.assertEqual([x["lead"] for x in r], [1])
        self.assertEqual((r[0]["error"], r[0]["errorKeep"], r[0]["same"]), (0.5, 7.5, 1))
        self.assertEqual((r[0]["events"], r[0]["hits"], r[0]["false"]), (1, 1, 0))
        r = run(state, T0 + timedelta(days=7), seen=5.0)["wind"]
        self.assertEqual([x["lead"] for x in r], [1, 7])
        self.assertEqual((r[1]["n"], r[1]["false"]), (1, 1))

    def test_one_reading_per_day_and_lead(self):
        state = {}
        run(state, T0)
        for h in (22, 24, 26):
            r = run(state, T0 + timedelta(hours=h + 2))
        self.assertEqual(r["wind"][0]["n"], 1)

    def test_a_failed_collection_is_not_frozen(self):
        state = {}
        S.build(dict(ports={"p": site(T0, fallback=True)}), state, T0)
        self.assertEqual(state["frozen"], {})
        self.assertEqual(run(state, T0 + timedelta(days=1))["wind"], [])

    def test_a_missing_forecast_hour_is_skipped(self):
        state = {}
        S.build(dict(ports={"p": site(T0, wind=None)}), state, T0)
        self.assertEqual(run(state, T0 + timedelta(days=1))["wind"], [])


class Stage(unittest.TestCase):
    def test_windows_pair_with_the_issue_of_the_target_day(self):
        base, day = int(T0.timestamp()), 86400
        issues = [[base, base, [0, 0], [2, 5], [0, 0], [3, 2]],
                  [base + 3 * day, base + 3 * day + 3600, [2, 4], None, None, None],
                  [base + 5 * day, base + 5 * day + 9 * 3600, [0, 0], None, None, None],
                  [base + 7 * day, base + 7 * day, [1, 0], None, None, None]]
        r = {x["lead"]: x for x in S.stage_result([issues])}
        self.assertEqual((r[3]["same"], r[3]["hits"], r[3]["events"], r[3]["keep"]), (1, 1, 1, 0))
        self.assertNotIn(5, r)  # nine hours apart is another window
        self.assertEqual((r[7]["same"], r[7]["false"], r[7]["events"]), (0, 1, 0))


class Calls(unittest.TestCase):
    def test_rough_days_against_the_same_ports_calm_days(self):
        days = [(T0.date() + timedelta(days=i)).isoformat() for i in range(10)]
        rough = dict(zip(days, [0] * 8 + [15, 3]))
        calls = dict(zip(days, [4] * 8 + [1, 4]))
        r = S.calls_result({"a": dict(rough=rough, calls=calls), "thin": dict(rough=dict(list(rough.items())[-3:]), calls=calls)})
        self.assertEqual(r["ports"], 1)
        self.assertEqual(r["rough"], dict(days=1, calls=1, usual=4.0))
        self.assertEqual(r["partly"], dict(days=1, calls=4, usual=4.0))

    def test_a_partly_seen_day_is_left_out(self):
        start = int(T0.timestamp()) + 6 * 3600
        got = S.day_weather(start, [2] * 60, "2026-12-29")
        self.assertEqual(got, {"2026-12-29": 24})  # 28th starts at 06:00, 30th stops at 18:00

    def test_calls_end_on_the_source_date(self):
        log = {}
        S.update_calls(log, {"p": site(T0, activity=dict(end="2026-12-18", daily=[1, 2, 3]))}, T0)
        self.assertEqual(log["p"]["calls"], {"2026-12-16": 1, "2026-12-17": 2, "2026-12-18": 3})


class Files(unittest.TestCase):
    def test_main_writes_results_and_state_apart(self):
        with tempfile.TemporaryDirectory() as tmp:
            w, o, s = (Path(tmp) / n for n in ("w.json", "o.json", "s.json"))
            w.write_text(json.dumps(dict(checked_at=T0.isoformat(), ports={"p": site(T0)})))
            with mock.patch.multiple(S, WEATHER=w, OUTPUT=o, STATE=s):
                self.assertEqual(S.main(), 0)
            self.assertNotIn("state", json.loads(o.read_text()))
            self.assertIn("p", json.loads(s.read_text())["frozen"])


if __name__ == "__main__":
    unittest.main()
