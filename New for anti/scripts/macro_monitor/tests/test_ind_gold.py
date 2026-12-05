from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from macro_monitor import ind_gold as ig  # noqa: E402


def test_ltv_after_an_18_percent_fall_matches_the_rule_of_thumb():
    assert round(ig.ltv_now(75, 82.0, 100.0), 1) == 91.5          # 75% loan, gold -18%


def test_price_uses_latest_rupee_on_or_before_each_gold_day():
    pts = ig.inr_per_10g({"2026-01-02": 3110.35, "2026-01-05": 3110.35}, {"2026-01-01": 90.0, "2026-01-05": 100.0})
    assert [round(v) for _, v in pts] == [90000, 100000]


def test_build_reports_fall_from_trailing_high():
    gold = {"2026-01-15": 5000.0, "2026-06-15": 4000.0, "2026-12-01": 4000.0}
    fx = {"2026-01-01": 90.0}
    out = ig.build(gold, fx)
    assert round(out["gold_drawdown"][-1][1], 1) == -20.0
    assert round(out["ltv75"][-1][1], 2) == 93.75
    assert [s["label"][:6] for s in out["panel"]["series"]] == ["≤₹2.5 ", "₹2.5~5", "₹5 lak"]
