from __future__ import annotations

import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from macro_monitor import ecos, kr_direct_investment as di  # noqa: E402


def read(stat, cycle, items):
    if cycle == "M":
        return [(f"{2024 + i // 12}-{i % 12 + 1:02d}-01", 1000.0) for i in range(30)]
    vals = {"SUM": 800.0, "US": 1500.0, "CN": -1300.0}
    return [(f"{y}-01-01", vals.get(items[1], 100.0)) for y in range(2019, 2026)]


class DirectInvestment(unittest.TestCase):
    def test_panels_carry_net_flows_with_their_sign(self):
        points, panels, text = di.build(read)
        self.assertEqual((points[0], points[-1]), (("2024-12-01", 12.0), ("2026-06-01", 12.0)))
        self.assertEqual([p["id"] for p in panels], ["us", "region", "flow"])
        self.assertEqual(panels[0]["series"][0]["values"][-1], 1.5)
        self.assertEqual(next(s for s in panels[1]["series"] if s["label"] == "중국")["values"][-1], -1.3)
        self.assertIn("2025년 미국으로 나간 투자는 15억 달러", text)

    def test_regions_that_miss_the_total_are_refused(self):
        with self.assertRaises(ValueError):
            di.build(lambda s, c, i: [(d, v + 50) for d, v in read(s, c, i)] if i[-1] == "SUM" else read(s, c, i))

    def test_a_window_with_a_missing_month_is_left_out(self):
        pts = read("", "M", ())
        del pts[20]
        self.assertNotIn("2025-10-01", dict(di.rolling(pts)))

    def test_annual_periods(self):
        self.assertEqual(ecos.period_to_date("2025", "A"), "2025-01-01")
        self.assertEqual(ecos.window("A", date(2026, 12, 25)), ("2015", "2026"))


if __name__ == "__main__":
    unittest.main()
