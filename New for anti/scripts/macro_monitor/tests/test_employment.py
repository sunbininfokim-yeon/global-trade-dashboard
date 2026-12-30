from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from macro_monitor import employment as em  # noqa: E402
import wire_ercot_load as er  # noqa: E402


def months(n, start=100.0, step=1.0):
    return [(f"{2023 + i // 12}-{i % 12 + 1:02d}-01", start + step * i) for i in range(n)]


class Panel(unittest.TestCase):
    def build(self, total):
        a, b = months(30), months(30, 50.0, -1.0)
        return em.panel([("A", a, None), ("그중", months(30, 10.0), 0), ("B", b, None)], total, freq="M", note="", source_url="", source_label="")

    def test_levels_children_and_total(self):
        p = self.build([(d, v + w) for (d, v), (_, w) in zip(months(30), months(30, 50.0, -1.0))])
        self.assertEqual((len(p["dates"]), p["asof"], p["rows"][1]["parent"]), (30, "2025-06", 0))
        self.assertNotIn("parent", p["rows"][0])

    def test_parts_that_miss_the_total_are_refused(self):
        with self.assertRaises(ValueError):
            self.build(months(30, 500.0))

    def test_every_child_points_at_its_parent(self):
        for rows, pairs in ((em.BLS_ROWS, {"내구재": "제조업", "파견(임시직)": "전문·사업 서비스", "의료·사회복지": "교육·의료",
                                           "음식점": "여가·숙박·음식", "연방정부": "정부"}), (em.EU_ROWS, {"제조업": "광공업·에너지"}),
                            (em.OECD_ROWS, {"제조업": "광공업·에너지"})):
            at = {r[0]: r[2] for r in rows}
            for child, parent in pairs.items():
                self.assertEqual(rows[at[child]][0], parent)

    def test_quarters(self):
        self.assertEqual((em._q("2026-Q3"), em._q("2026 Q1")), ("2026-07-01", "2026-01-01"))

    def test_eurostat_order(self):
        doc = {"id": ["nace_r2", "geo", "time"], "size": [2, 1, 2], "value": {"0": 5, "1": 6, "3": 2},
               "dimension": {"nace_r2": {"category": {"index": {"TOTAL": 0, "A": 1}}},
                             "time": {"category": {"index": {"2026-Q1": 0, "2026-Q2": 1}}}}}
        self.assertEqual(em.parse_eurostat(doc), {"TOTAL": [("2026-01-01", 5.0), ("2026-04-01", 6.0)], "A": [("2026-04-01", 2.0)]})


class Tab(unittest.TestCase):
    def test_cards_move_once(self):
        c = {"indicators": [{"id": "gdp", "category": "growth"}, {"id": "unemployment", "category": "growth"}, {"id": "nfp", "category": "growth"}],
             "categories": {"growth": [{"id": "gdp"}, {"id": "unemployment"}, {"id": "nfp"}]},
             "headlines": [{"id": "unemployment", "category": "growth"}], "active_categories": ["growth"]}
        self.assertTrue(em.move_cards(c))
        self.assertEqual(c["categories"], {"growth": [{"id": "gdp"}], "jobs": [{"id": "nfp"}, {"id": "unemployment"}]})
        self.assertEqual((c["active_categories"], c["headlines"][0]["category"]), (["growth", "jobs"], "jobs"))
        again = copy.deepcopy(c)
        self.assertFalse(em.move_cards(c))
        self.assertEqual(c, again)

    def test_a_country_without_jobs_cards_gets_no_tab(self):
        c = {"indicators": [{"id": "gdp", "category": "growth"}], "categories": {"growth": [{"id": "gdp"}]}, "active_categories": ["growth"]}
        self.assertFalse(em.move_cards(c))


class Ercot(unittest.TestCase):
    DOC = json.loads(er.CONFIG.read_text(encoding="utf-8"))

    def test_audited_scope_is_the_headline(self):
        card = er.build(self.DOC)
        self.assertEqual((card["value"], card["panels"][0]["charts"][0]["rows"][0]["value"]), (6.7, 19.6))

    def test_a_mistyped_row_is_refused(self):
        bad = copy.deepcopy(self.DOC)
        bad["groups"][1]["qualified_mw"] += 1
        with self.assertRaises(ValueError):
            er.build(bad)


if __name__ == "__main__":
    unittest.main()
