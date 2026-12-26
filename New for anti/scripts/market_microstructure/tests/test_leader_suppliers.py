import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_leader_suppliers as b


def company(stock, induty, customers=(), suppliers=()):
    return {"stock": stock, "induty": induty, "receipt": "r" + stock, "date": "20260318",
            "customers": [{"stock_code": c} for c in customers], "suppliers": [{"stock_code": c} for c in suppliers]}


class Relations(unittest.TestCase):
    def test_only_disclosed_small_operating_suppliers(self):
        listed = {"L": {"cap": 1000}, "A": {"cap": 1}, "B": {"cap": 2}, "C": {"cap": 3}, "BIG": {"cap": 500},
                  "H": {"cap": 4}, "BANK": {"cap": 900}}
        doc = {"companies": {i: c for i, c in enumerate([
            company("L", "264", suppliers=["C"]), company("A", "262", ["L", "BANK"]), company("B", "2927", ["L", "BANK"]),
            company("C", "262"), company("BIG", "282", ["L"]), company("H", "64992", ["L"]), company("BANK", "64121")])}}
        links, rank = b.relations(doc, listed)
        self.assertEqual(set(links), {"L"})
        self.assertEqual(set(links["L"]), {"A", "B", "C"})
        self.assertEqual(links["L"]["C"]["by"], "leader")
        self.assertEqual(rank["L"], 1)

    def test_longest_industry_prefix(self):
        self.assertEqual(b.group_of("29271"), ("2927", "반도체·디스플레이 장비"))
        self.assertEqual(b.group_of("99")[1], "기타")


class Stats(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(1)
        self.i = pd.bdate_range("2018-01-01", periods=2200)
        n = lambda s: pd.Series(rng.normal(0, s, len(self.i)), self.i)
        self.lead, self.k, self.q = n(.02), n(.01), n(.01)
        noise = n(.01)
        lagged = .4 * self.lead.shift().fillna(0)
        self.follows = pd.DataFrame({"gap": lagged, "body": noise, "cc": lagged + noise})
        self.none = pd.DataFrame({"gap": n(.005), "body": noise, "cc": n(.012)})

    def test_finds_planted_next_open_lag_and_nothing_else(self):
        s = b.link_stats(self.follows, self.lead, self.k, self.q, b.LAGS)["lags"]
        self.assertGreater(s["open1"]["t"], 10)
        self.assertLess(abs(s["d3"]["t"]), 4)
        t = b.link_stats(self.none, self.lead, self.k, self.q, b.LAGS)["lags"]
        self.assertTrue(all(abs(v["t"]) < 4 for v in t.values()))

    def test_walk_forward_gain_only_with_a_real_lag(self):
        self.assertLess(b.walk_forward(self.follows, self.lead, self.k, self.q)["opening"]["p"], .001)
        self.assertGreater(b.walk_forward(self.none, self.lead, self.k, self.q)["opening"]["p"], .01)

    def test_bh(self):
        self.assertEqual(b.bh([.04, .5, .9]), 0.0)
        self.assertEqual(b.bh([.001, .5, .9]), .001)


class Moves(unittest.TestCase):
    def test_halted_and_unadjusted_days_are_blank(self):
        bar = lambda o, c, v=1: {"open": o, "close": c, "volume": v}
        bars = {"2026-01-05": bar(10, 10), "2026-01-06": bar(10, 11), "2026-01-07": bar(11, 11, 0), "2026-01-08": bar(50, 50)}
        m = b.moves(bars, pd.to_datetime(sorted(bars)))
        self.assertAlmostEqual(m.cc.iloc[1], np.log(1.1))
        self.assertTrue(m.iloc[2:].isna().all().all())

    def test_todays_bar_waits_for_the_close(self):
        self.assertEqual(b.closed_end(pd.Timestamp("2026-12-24T06:00Z")), "20261223")
        self.assertEqual(b.closed_end(pd.Timestamp("2026-12-24T07:00Z")), "20261224")


if __name__ == "__main__":
    unittest.main()
