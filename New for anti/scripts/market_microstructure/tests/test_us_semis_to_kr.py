#!/usr/bin/env python3
"""US semiconductors -> Samsung / SK hynix: no look-ahead, issue, settle."""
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

import publish_us_semis_to_kr as pub  # noqa: E402
import us_semis_to_kr as e  # noqa: E402


def write(folder: Path, end: str) -> None:
    rng = np.random.default_rng(3)
    days = pd.bdate_range("2023-01-02", end)
    for key, sym in e.SYMBOLS.items():
        tz = "Asia/Seoul" if key in e.KR_SYMBOLS else "America/New_York"
        c = 100 * np.exp(np.cumsum(rng.normal(0, 0.015, len(days))))
        o = c * np.exp(rng.normal(0, 0.005, len(days)))
        ts = [int(pd.Timestamp(d).tz_localize(tz).replace(hour=9).tz_convert("UTC").timestamp()) for d in days]
        doc = {"chart": {"result": [{"meta": {"symbol": sym, "dataGranularity": "1d", "exchangeTimezoneName": tz},
                                     "timestamp": ts, "indicators": {"quote": [{"open": o.tolist(), "close": c.tolist()}]}}]}}
        (folder / f"{key}.json").write_text(json.dumps(doc))


class TestUsSemisToKr(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.td = tempfile.TemporaryDirectory()
        cls.px = Path(cls.td.name)
        write(cls.px, "2026-12-09")
        cls.pan = e.panel(cls.px, pd.Timestamp("2026-12-10"))

    @classmethod
    def tearDownClass(cls):
        cls.td.cleanup()

    def test_korean_row_uses_the_previous_us_session(self):
        f = self.pan["hynix"]
        sox = np.log(e.prices(self.px, "sox").close)
        # Korean Tue 2026-12-08 reads the US session of Mon 2026-12-07.
        want = sox.loc["2026-12-07"] - sox.loc["2026-12-04"]
        self.assertAlmostEqual(f.at[pd.Timestamp("2026-12-08"), "us_sox"], want)

    def test_issue_before_the_open_settle_after_the_close(self):
        # 07:30 KST on Wed 2026-12-09.
        doc = pub.run(self.px, pd.Timestamp("2026-12-08T22:30:00Z"), None)
        row = doc["rows"][-1]
        self.assertEqual((row["date"], row["kind"], row["us_session"]), ("2026-12-09", "live", "2026-12-08"))
        self.assertNotIn("actual", row)
        self.assertEqual(row["p"]["hynix"]["group"], doc["best_group"]["hynix"])
        later = pub.run(self.px, pd.Timestamp("2026-12-09T08:00:00Z"), doc, with_validation=False)
        self.assertEqual(later["rows"][-1]["p"], row["p"])  # the issue stands
        self.assertIn("open_pct", later["rows"][-1]["actual"]["hynix"])

    def test_no_issue_after_the_korean_open(self):
        doc = pub.run(self.px, pd.Timestamp("2026-12-09T01:00:00Z"), None, with_validation=False)
        self.assertEqual(doc["rows"], [])


if __name__ == "__main__":
    unittest.main()
