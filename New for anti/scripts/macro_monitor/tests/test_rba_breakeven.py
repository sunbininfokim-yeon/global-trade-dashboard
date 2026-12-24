from __future__ import annotations

import json
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import wire_oil_breakeven as ob  # noqa: E402
import wire_rba as wr  # noqa: E402
from macro_monitor.cb_collect.assemble import assemble_rba  # noqa: E402

RBA = json.loads((ROOT / "config" / "rba_mpb_v1.json").read_text(encoding="utf-8"))
OIL = json.loads((ROOT / "config" / "oil_breakeven_v1.json").read_text(encoding="utf-8"))


class Rba(unittest.TestCase):
    def test_hand_kept_file_is_consistent(self):
        ms = RBA["meetings"]
        for a, b in zip(ms, ms[1:]):
            self.assertLess(a["meeting_date"], b["meeting_date"])
            self.assertEqual(a["rate_pct"], b["prior_rate_pct"])

    def test_counts_without_names(self):
        doc = {**RBA, "meetings": [m for m in RBA["meetings"] if m["meeting_date"] <= "2026-11-03"]}
        b = assemble_rba(doc, today=date(2026, 11, 5))
        self.assertEqual((b["decision"]["action"], b["decision"]["change_bp"], b["decision"]["majority"]), ("raise", 25, "6-3"))
        self.assertEqual((b["votes"]["against_count"], b["votes"]["against"], b["votes"]["for"]), (3, [], None))
        self.assertEqual(b["releases"][0]["status"], "expected")

    def test_missed_meeting_is_flagged_not_skipped(self):
        b = assemble_rba(RBA, today=date(2027, 2, 12))
        self.assertEqual((b["schedule"]["next_meeting_date"], b["schedule"]["overdue"]), ("2027-02-09", True))
        self.assertFalse(assemble_rba(RBA, today=date(2026, 12, 24))["schedule"]["overdue"])

    def test_cumulative_moves(self):
        moves = {iso: [] for iso, _ in wr.BANKS}
        moves["AUS"] = [{"meeting_date": "2026-02-03", "change_bp": 25}]
        moves["USA"] = wr.fed_moves([("2026-09-16", 3.75), ("2026-09-17", 4.0)], "2026")
        p = wr.moves_panel(moves, "2026-10-02")
        by = {s["label"]: s["values"] for s in p["series"]}
        self.assertEqual(by["호주"], [0] + [25] * 9)
        self.assertEqual(by["미국"][-3:], [0, 25, 25])
        self.assertIn("호주 2/3 → 미국 9/17", p["note_ko"])


class Breakeven(unittest.TestCase):
    def test_gap_sign_and_order(self):
        versus, peers = ob.panels(OIL, [("2025-12-01", 60.0), ("2026-01-01", 70.0), ("2026-02-01", 80.0)])
        self.assertEqual(versus["dates"][-1], "2026")
        self.assertIn("11.6달러 낮습니다", versus["note_ko"])
        self.assertEqual(peers["rows"][0]["label"], "이란")
        self.assertEqual(len(peers["rows"]), 13)

    def test_year_missing_from_the_table_is_an_error(self):
        with self.assertRaises(ValueError):
            ob.panels(OIL, [("2027-01-01", 70.0)])


if __name__ == "__main__":
    unittest.main()
