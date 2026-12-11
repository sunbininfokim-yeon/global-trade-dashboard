"""Red Sea 2024 backtest: drift removal, trough/recovery, model comparison."""

from __future__ import annotations

import unittest
from datetime import date, timedelta

from shipping_capacity.intra_asia_backtest import (
    build, compare, excess_path, month_index, month_name, months_between, monthly_from_daily, summarize,
)

# 2% a year underlying growth; after Dec 2023 a dip of -6% at month 2, back by month 6.
DIP = {0: 0.0, 1: -3.0, 2: -6.0, 3: -4.5, 4: -3.0, 5: -1.5, 6: 0.0}


def synthetic(level=1000.0):
    out = {}
    start = month_index("2023-12")
    for month in months_between("2022-07", "2025-06"):
        k = month_index(month) - start
        out[month] = level * (1.02 ** ((month_index(month) - month_index("2022-07")) / 12)) * (1 + DIP.get(k, 0.0) / 100)
    return out


SCENARIOS = [
    {"id": "mild", "label_ko": "완만", "months": [{"month": k, "intra_asia_capacity_change_pct": v / 2} for k, v in DIP.items()]},
    {"id": "base", "label_ko": "기본", "months": [{"month": k, "intra_asia_capacity_change_pct": v} for k, v in DIP.items()]},
]


class PathTests(unittest.TestCase):
    def test_drift_is_removed_and_the_dip_remains(self):
        result = excess_path(synthetic())
        self.assertAlmostEqual(result["baseline_drift_pct"], 2.0, places=1)
        by_k = {p["month_after"]: p["excess_pct"] for p in result["path"]}
        self.assertAlmostEqual(by_k[2], -6.0 * 1.0, delta=0.2)
        self.assertAlmostEqual(by_k[8], 0.0, delta=0.2)

    def test_trough_and_recovery(self):
        summary = summarize(excess_path(synthetic())["path"])
        self.assertEqual(summary["trough_month_after"], 2)
        self.assertEqual(summary["recovered_month_after"], 6)  # back within 1 point

    def test_closest_scenario_has_the_smallest_rmse(self):
        rmse = {c["scenario_id"]: c["rmse_pct_points"] for c in compare(excess_path(synthetic())["path"], SCENARIOS)}
        self.assertLess(rmse["base"], rmse["mild"])
        self.assertLess(rmse["base"], 0.3)

    def test_missing_baseline_is_an_error_not_a_guess(self):
        monthly = {m: v for m, v in synthetic().items() if not m.startswith("2023-0") and not m.startswith("2022")}
        with self.assertRaises(RuntimeError):
            excess_path(monthly)


class ControlTests(unittest.TestCase):
    def test_a_shared_rebound_cancels_against_the_control(self):
        # Both regions rebound +9% in 2023 off a weak 2022 (lockdown base); only Asia has the dip.
        rebound = {m: (1.09 if m.startswith("2023") else 1.0) for m in months_between("2022-07", "2025-06")}
        asia = {m: v * rebound[m] for m, v in synthetic().items()}
        control = {m: 1000.0 * (1.02 ** ((month_index(m) - month_index("2022-07")) / 12)) * rebound[m] for m in rebound}
        drift_only = summarize(excess_path(asia)["path"])
        did = summarize(excess_path(asia, control)["path"])
        self.assertLess(drift_only["trough_pct"], -12)      # the rebound's end reads as a collapse
        self.assertAlmostEqual(did["trough_pct"], -6.0, delta=0.5)  # the dip, netted
        self.assertEqual(did["trough_month_after"], 2)


class DailyTests(unittest.TestCase):
    def test_only_complete_months_count(self):
        rows = [{"date": (date(2024, 1, 1) + timedelta(days=i)).isoformat(), "capacity_container": 1.0} for i in range(31 + 10)]
        self.assertEqual(monthly_from_daily(rows, "capacity_container"), {"2024-01": 31.0})


class FakePorts:
    def __init__(self, fail=()):
        self.fail = set(fail)

    def fetch_monthly(self, codes, first_year, last_year):
        if set(codes) & self.fail:
            raise RuntimeError("HTTP 400")
        if "USA" in codes:  # the control: same 2% growth, no Red Sea dip
            return {m: 1000.0 * (1.02 ** ((month_index(m) - month_index("2022-07")) / 12)) for m in months_between("2022-07", "2025-06")}
        return synthetic(100.0 * len(codes))


class FakeStraits:
    def _fetch_page(self, params):
        name = params["where"].split("'")[1]
        return {"features": [{"attributes": {"portid": {"Taiwan Strait": "chokepoint11"}.get(name, "chokepoint99")}}]}

    def fetch_series(self, portwatch_id, record_count=0):
        monthly = synthetic()
        rows = []
        for month, value in monthly.items():
            year, mon = map(int, month.split("-"))
            first = date(year, mon, 1)
            length = (date(year + mon // 12, mon % 12 + 1, 1) - first).days
            rows += [{"date": (first + timedelta(days=d)).isoformat(), "capacity_container": value / length} for d in range(length)]
        return rows


GROUPS = [{"id": "korea", "name_ko": "한국", "iso3_codes": ["KOR"]}, {"id": "japan", "name_ko": "일본", "iso3_codes": ["JPN"]}]


class BuildTests(unittest.TestCase):
    def test_headline_total_and_strait_series(self):
        out = build(FakePorts(), FakeStraits(), GROUPS, SCENARIOS)
        self.assertEqual(out["headline"]["method"], "difference_in_differences")
        self.assertEqual(out["drift_only"]["method"], "drift_only")
        self.assertEqual(out["headline"]["summary"]["trough_month_after"], 2)
        self.assertEqual(min(out["headline"]["model_comparison"], key=lambda c: c["rmse_pct_points"])["scenario_id"], "base")
        self.assertEqual([s["id"] for s in out["series"]], ["korea", "japan", "taiwan_strait", "korea_strait", "malacca"])

    def test_without_the_control_the_headline_falls_back_to_drift_only(self):
        out = build(FakePorts(fail={"USA"}), FakeStraits(), GROUPS, SCENARIOS)
        self.assertEqual(out["headline"]["method"], "drift_only")
        self.assertIn("americas", [e["id"] for e in out["errors"]])

    def test_a_missing_group_drops_the_total_rather_than_mislabel_it(self):
        out = build(FakePorts(fail={"JPN"}), FakeStraits(), GROUPS, SCENARIOS)
        self.assertIsNone(out["headline"])
        self.assertEqual(out["errors"][0]["id"], "japan")


if __name__ == "__main__":
    unittest.main()
