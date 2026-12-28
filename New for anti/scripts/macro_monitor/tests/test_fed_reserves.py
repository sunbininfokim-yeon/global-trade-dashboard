from __future__ import annotations

import json
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import wire_fed_qeqt as qeqt  # noqa: E402
from macro_monitor import card_news as cn  # noqa: E402
from macro_monitor import fed_reserves as fr  # noqa: E402

ROW = "<tr><td>{a} - {b}</td><td>The Desk plans to {s} over the noted monthly period.</td></tr>"
PAGE = "".join([
    ROW.format(a="12/14/2026", b="1/14/2027", s="conduct approximately $12.4 billion in reinvestment purchases and an additional approximately $10 billion in reserve management purchases"),
    ROW.format(a="11/16/2026", b="12/11/2026", s="conduct approximately $14.0 billion in reinvestment purchases and no reserve management purchases"),
    ROW.format(a="3/13/2020", b="4/13/2020", s="purchase approximately $20.0 billion in reinvestment purchases and $60.0 billion in reserve management purchases"),
    ROW.format(a="9/16/2019", b="10/11/2019", s="purchase approximately $20.0 billion in Treasury securities"),
])


class Rmp(unittest.TestCase):
    def test_schedule(self):
        got = [(p["start"], p["rmp_bn"], p["reinvest_bn"]) for p in fr.parse_schedule(PAGE)]
        self.assertEqual(got, [("2020-03-13", 60.0, 20.0), ("2026-11-16", 0.0, 14.0), ("2026-12-14", 10.0, 12.4)])

    def test_changed_wording_is_an_error_not_a_zero(self):
        with self.assertRaises(ValueError):
            fr.parse_schedule(ROW.format(a="1/15/2027", b="2/11/2027", s="conduct some reserve management purchases"))

    def test_only_finished_periods_have_an_actual(self):
        ops = [("2026-11-17", 7.0, 40.0), ("2026-12-07", 7.05, 40.0), ("2026-12-15", 11.2, 40.0)]
        p = fr.rmp_panel(fr.parse_schedule(PAGE), ops, "2026-12-24")
        self.assertEqual(p["line"]["values"], [None, 14.05, None])
        self.assertIn("12/15까지 112억 달러 낙찰(50%)", p["note_ko"])


class Ample(unittest.TestCase):
    def test_ratio_and_spread(self):
        ratio = fr.reserves_ratio([("2026-12-02", 2905422.0), ("2026-12-09", 2992295.0)], [("2026-12-02", 26283.1398)])
        self.assertEqual(ratio, [("2026-12-02", 11.054)])
        s = fr.weekly_spread([("2026-12-01", 3.89), ("2026-12-02", 3.91), ("2026-11-20", 1.0)],
                             [("2026-12-01", 3.90), ("2026-12-02", 3.90), ("2026-11-20", 3.9)], ["2026-12-02"])
        self.assertEqual(s, {"2026-12-02": 0.0})

    def test_survey_shares_match_their_counts(self):
        d = json.loads((ROOT / "config" / "sfos_v1.json").read_text(encoding="utf-8"))
        s = d["sensitivity"]
        for k in ("domestic", "foreign"):
            self.assertEqual([round(n / d[f"n_{k}"] * 100, 1) for n in s[f"{k}_banks"]], s[f"{k}_pct"])
        for w in d["lclor"]["waves"]:
            self.assertAlmostEqual(sum(w["pct"]), 100, delta=0.3)


class HeadlineDate(unittest.TestCase):
    def test_never_a_future_date(self):
        self.assertEqual(qeqt.headline_date("2026-12", "2026-12-16"), ("2026-12-16", False))
        self.assertEqual(qeqt.headline_date("2026-12", "2026-12-30"), ("2026-12-30", True))


class KeyDocs(unittest.TestCase):
    def test_newest_of_each_type_first(self):
        t = "Report to the Secretary of the Treasury from the Treasury Borrowing Advisory Committee"
        items = [{"title": "Debt to the Penny", "url": "a", "source": "공식", "published_at": None},
                 {"title": "Something else", "url": "b", "source": "미 재무부", "published_at": "2026-12-01"},
                 {"title": t, "url": "c", "source": "미 재무부", "published_at": "2026-11-04"},
                 {"title": t, "url": "d", "source": "미 재무부", "published_at": "2026-08-05"},
                 {"title": "Federal Reserve issues FOMC statement", "url": "e", "source": "연합뉴스", "published_at": "2026-12-09"}]
        got = cn.with_key_docs(items, date(2026, 12, 24))
        self.assertEqual([(x["url"], x.get("key_ko")) for x in got],
                         [("c", "TBAC 보고서"), ("a", None), ("b", None), ("d", None), ("e", None)])


if __name__ == "__main__":
    unittest.main()
