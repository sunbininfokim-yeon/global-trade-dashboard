#!/usr/bin/env python3
"""KOSPI listing: FDR first, Naver market-value fallback (ETFs dropped)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import market_microstructure.kospi_listing as kl  # noqa: E402
import market_microstructure.investor_price_levels as ipl  # noqa: E402


def stock(code, name, cap, kind="stock", close=1000):
    return {"itemCode": code, "stockName": name, "stockEndType": kind, "marketValueRaw": str(cap),
            "closePriceRaw": str(close), "accumulatedTradingValueRaw": "5,000"}


def pages(n_stocks, n_etf=5):
    rows = [stock(f"{i:06d}", f"종목{i}", 10_000 - i) for i in range(1, n_stocks + 1)]
    rows += [stock(f"9{i:05d}", f"ETF{i}", 50_000, "etf") for i in range(n_etf)]
    rows.sort(key=lambda r: -int(r["marketValueRaw"]))
    return [{"stocks": rows[i:i + 100]} for i in range(0, len(rows), 100)] + [{"stocks": []}]


class TestKospiListing(unittest.TestCase):
    def test_naver_drops_etfs_and_parses(self):
        df = kl.naver_rows(pages(150))
        self.assertEqual(len(df), 150)
        self.assertFalse(df["Name"].str.startswith("ETF").any())
        self.assertEqual(df.iloc[0]["Code"], "000001")
        self.assertEqual(df.iloc[0]["Stocks"], 9999 / 1000 * 1)  # Marcap / Close

    def test_naver_stops_early_once_enough_or_short_page(self):
        p = pages(450)
        calls = []
        fetch = lambda i: (calls.append(i), p[i - 1])[1]  # noqa: E731
        df = kl.naver_kospi_listing(min_rows=120, fetch=fetch)
        self.assertGreaterEqual(len(df), 120)
        self.assertEqual(calls, [1, 2])
        calls.clear()
        df = kl.naver_kospi_listing(min_rows=0, fetch=fetch)
        self.assertEqual(len(df), 450)
        self.assertEqual(df.attrs["source"], kl.NAVER_SOURCE)

    def test_fdr_failure_falls_back_and_source_reaches_the_universe(self):
        fake = kl.naver_rows(pages(150))
        fake.attrs["source"] = kl.NAVER_SOURCE
        fdr = mock.MagicMock()
        fdr.StockListing.side_effect = UnboundLocalError("cannot access local variable 'r'")
        with mock.patch.dict(sys.modules, {"FinanceDataReader": fdr}), \
                mock.patch.object(kl, "naver_kospi_listing", return_value=fake) as nv:
            df = kl.kospi_listing(min_rows=100)
            nv.assert_called_once()
            out = ipl._kospi_common_listing(minimum_n=100)
        self.assertEqual(len(df), 150)
        self.assertEqual(out.attrs["source"], kl.NAVER_SOURCE)

    def test_fdr_used_when_it_works(self):
        good = pd.DataFrame({"Code": [f"{i:06d}" for i in range(120)], "Name": ["a"] * 120, "Marcap": [1.0] * 120})
        fdr = mock.MagicMock()
        fdr.StockListing.return_value = good
        with mock.patch.dict(sys.modules, {"FinanceDataReader": fdr}), \
                mock.patch.object(kl, "naver_kospi_listing") as nv:
            df = kl.kospi_listing(min_rows=100)
        nv.assert_not_called()
        self.assertEqual(df.attrs["source"], kl.FDR_SOURCE)


if __name__ == "__main__":
    unittest.main()
