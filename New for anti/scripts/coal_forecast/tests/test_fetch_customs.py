import io
import json
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import fetch_customs as fx


def answer(req, timeout):
    row = {"period": 201001, "cmdCode": "270112", "reporterCode": 792, "partnerCode": 643, "flowCode": "M",
           "netWgt": 2e9, "primaryValue": 2e8}
    return io.BytesIO(json.dumps({"data": [row, dict(row, netWgt=10, primaryValue=5)]}).encode())


class FetchCustoms(unittest.TestCase):
    def test_plan_is_small_and_covers_every_month_once(self):
        jobs = fx.plan("202611")
        self.assertLessEqual(len(jobs), 32)
        self.assertTrue(all(len(j["period"].split(",")) <= 12 for j in jobs))
        a = [m for j in jobs if j["flowCode"] == "M" for m in j["period"].split(",")]
        self.assertEqual(a, fx.months("201001", "202408"))

    def test_one_at_a_time_with_a_pause_and_small_rows_dropped(self):
        naps = []
        with tempfile.TemporaryDirectory() as d:
            meta = fx.collect(fx.plan("202611")[:3], "k", Path(d), naps.append, answer)
            text = (Path(d) / "coal_customs_history.csv").read_text()
        self.assertEqual(naps, [fx.PAUSE] * 2)
        self.assertEqual((meta["requests_answered"], meta["rows"], meta["stopped"]), (3, 3, None))
        self.assertIn("201001,270112,792,643,M,2000000000,200000000", text)

    def test_refused_twice_stops_and_keeps_what_it_has(self):
        naps, calls = [], []

        def refuse(req, timeout):
            calls.append(1)
            if len(calls) == 1:
                return answer(req, timeout)
            raise urllib.error.HTTPError("u", 429, "slow down", {}, None)

        with tempfile.TemporaryDirectory() as d:
            meta = fx.collect(fx.plan("202611"), "k", Path(d), naps.append, refuse)
        self.assertEqual(len(calls), 3)                       # one answer, one refusal, one retry
        self.assertEqual(naps, [fx.PAUSE, fx.REST])
        self.assertEqual((meta["requests_answered"], meta["rows"], meta["stopped"]), (1, 1, "http_429"))


if __name__ == "__main__":
    unittest.main()
