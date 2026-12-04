#!/usr/bin/env python3
"""A KOSPI listing outage carries the last published universe forward."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import market_microstructure.investor_price_levels as ipl  # noqa: E402

PREV = {
    "as_of": "2026-11-30", "universe": "kospi_marcap_top2_plus_high_vol_in_top100", "universe_mode": "both",
    "universe_meta": {
        "marcap_top": {"n": 2, "tickers": [{"ticker": "005930", "label_ko": "삼성전자"},
                                           {"ticker": "000660", "label_ko": "SK하이닉스"}], "quality": "observed"},
        "high_vol_in_marcap_top": {"pairs": [["007660", "이수페타시스", 0.05], ["000660", "SK하이닉스", 0.04]],
                                   "quality": "observed"},
    },
}


def fake_ticker(code, *, page_size, n_bins, label_ko):
    return {"ticker": code, "label_ko": label_ko, "quality": "observed", "days": []}


class TestCarryUniverse(unittest.TestCase):
    def run_report(self, prev):
        with mock.patch.object(ipl, "_kospi_common_listing",
                               side_effect=ipl.KospiUniverseError("KOSPI listing has 0 valid ordinary shares; need 100")), \
                mock.patch.object(ipl, "build_ticker_levels", side_effect=fake_ticker), \
                mock.patch.object(ipl, "build_kospi_index_levels", return_value={"quality": "missing"}), \
                mock.patch.object(ipl, "close_day_table", return_value=[]):
            return ipl.build_investor_price_levels_report(kospi_top_n=2, universe_mode="both", previous_universe=prev)

    def test_previous_membership_is_reused_and_labelled(self):
        rep = self.run_report(PREV)
        self.assertEqual(list(rep["tickers"]), ["005930", "000660", "007660"])
        self.assertTrue(rep["tickers"]["005930"]["in_marcap_top"])
        self.assertTrue(rep["tickers"]["007660"]["in_high_vol"])
        self.assertFalse(rep["tickers"]["007660"]["in_marcap_top"])
        cf = rep["universe_meta"]["carried_forward"]
        self.assertEqual(cf["since"], "2026-11-30")
        self.assertEqual(rep["universe_meta"]["marcap_top"]["quality"], "carried_forward")
        self.assertEqual(rep["universe"], PREV["universe"])

    def test_since_stays_at_the_first_missed_day(self):
        first = self.run_report(PREV)
        first["as_of"] = "2026-12-01"
        again = self.run_report(first)
        self.assertEqual(again["universe_meta"]["carried_forward"]["since"], "2026-11-30")

    def test_without_a_previous_report_the_outage_still_raises(self):
        with self.assertRaises(ipl.KospiUniverseError):
            self.run_report(None)


if __name__ == "__main__":
    unittest.main()
