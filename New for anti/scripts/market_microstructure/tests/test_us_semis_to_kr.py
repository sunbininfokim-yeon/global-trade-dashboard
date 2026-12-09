#!/usr/bin/env python3
"""Cross-market semiconductor engines: no look-ahead, nested selection,
issue inside the window, settle after the close, internal choices kept out
of the public file."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import asia_semis_to_us_memory as to_us  # noqa: E402
import publish_semis_xmarket as pub  # noqa: E402
import us_semis_to_kr as to_kr  # noqa: E402
import xmarket as x  # noqa: E402

TZ = {".KS": "Asia/Seoul", ".TW": "Asia/Taipei", ".T": "Asia/Tokyo", ".HK": "Asia/Hong_Kong", "^KS11": "Asia/Seoul",
      "^TWII": "Asia/Taipei", "^N225": "Asia/Tokyo", "^HSI": "Asia/Hong_Kong"}


def tz_of(sym):
    for suffix, tz in TZ.items():
        if sym == suffix or sym.endswith(suffix):
            return tz
    return "America/New_York"


def write(folder: Path, symbols: dict, end: str, start: str = "2022-01-03") -> None:
    rng = np.random.default_rng(5)
    days = pd.bdate_range(start, end)
    for key, sym in symbols.items():
        c = 100 * np.exp(np.cumsum(rng.normal(0, 0.015, len(days))))
        o = c * np.exp(rng.normal(0, 0.005, len(days)))
        tz = tz_of(sym)
        ts = [int(pd.Timestamp(d).tz_localize(tz).replace(hour=9).tz_convert("UTC").timestamp()) for d in days]
        doc = {"chart": {"result": [{"meta": {"symbol": sym, "dataGranularity": "1d", "exchangeTimezoneName": tz},
                                     "timestamp": ts, "indicators": {"quote": [{"open": o.tolist(), "close": c.tolist()}]}}]}}
        (folder / f"{key}.json").write_text(json.dumps(doc))


class TestSelection(unittest.TestCase):
    def test_select_picks_the_informative_input_only(self):
        rng = np.random.default_rng(0)
        n = 900
        df = pd.DataFrame({"a": rng.normal(size=n), "noise": rng.normal(size=n), "own": rng.normal(size=n)},
                          index=pd.bdate_range("2020-01-01", periods=n))
        df["y"] = ((df["a"] + 0.3 * rng.normal(size=n)) > 0).astype(float)
        chosen = x.select(df, "y", ["own"], {"a": ["a"], "noise": ["noise"]})
        self.assertEqual(chosen, ["a"])


class TestToKr(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.td = tempfile.TemporaryDirectory()
        cls.px = Path(cls.td.name)
        write(cls.px, to_kr.SYMBOLS, "2026-12-09")

    @classmethod
    def tearDownClass(cls):
        cls.td.cleanup()

    def test_korean_row_uses_the_previous_us_session(self):
        f = to_kr.panel(self.px, pd.Timestamp("2026-12-10"))["hynix"]
        sox = np.log(to_kr.prices(self.px, "sox").close)
        self.assertAlmostEqual(f.at[pd.Timestamp("2026-12-08"), "us_sox"], sox.loc["2026-12-07"] - sox.loc["2026-12-04"])

    def test_issue_settle_and_private_choices(self):
        doc, private = pub.run("to_kr", self.px, pd.Timestamp("2026-12-08T22:30:00Z"), None, None, with_validation=False)
        row = doc["rows"][-1]
        self.assertEqual((row["date"], row["kind"]), ("2026-12-09", "live"))
        self.assertNotIn("selected", json.dumps(row["p"]))          # public file: no input names
        self.assertIn("2026-12-09", private["issued"])              # internal file: choices kept
        later, _ = pub.run("to_kr", self.px, pd.Timestamp("2026-12-09T08:00:00Z"), doc, private, with_validation=False)
        self.assertEqual(later["rows"][-1]["p"], row["p"])
        self.assertIn("open_pct", later["rows"][-1]["actual"]["hynix"])

    def test_no_issue_after_the_korean_open(self):
        doc, _ = pub.run("to_kr", self.px, pd.Timestamp("2026-12-09T01:00:00Z"), None, None, with_validation=False)
        self.assertEqual(doc["rows"], [])


class TestToUs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.td = tempfile.TemporaryDirectory()
        cls.px = Path(cls.td.name)
        write(cls.px, to_us.SYMBOLS, "2026-12-09")

    @classmethod
    def tearDownClass(cls):
        cls.td.cleanup()

    def test_asia_inputs_are_same_date_and_relative_to_the_index(self):
        f = to_us.panel(self.px, pd.Timestamp("2026-12-09"))["mu"]
        d = pd.Timestamp("2026-12-08")
        lq = lambda k: np.log(to_us.prices(self.px, k))  # noqa: E731
        hx, ks = lq("hynix"), lq("kospi")
        want = (hx.open[d] - hx.close.shift()[d]) - (ks.open[d] - ks.close.shift()[d])
        self.assertAlmostEqual(f.at[d, "hynix_gap"], want)
        self.assertAlmostEqual(f.at[d, "prev_asset"], lq("mu").close[pd.Timestamp("2026-12-07")] - lq("mu").close[pd.Timestamp("2026-12-04")])

    def test_issue_after_asian_closes_before_us_open(self):
        early, _ = pub.run("to_us", self.px, pd.Timestamp("2026-12-08T05:00:00Z"), None, None, with_validation=False)
        self.assertEqual(early["rows"], [])  # 14:00 KST: Korea still open
        doc, _ = pub.run("to_us", self.px, pd.Timestamp("2026-12-08T09:00:00Z"), None, None, with_validation=False)
        self.assertEqual(doc["rows"][-1]["date"], "2026-12-08")
        self.assertIn("mu", doc["rows"][-1]["p"])


if __name__ == "__main__":
    unittest.main()
