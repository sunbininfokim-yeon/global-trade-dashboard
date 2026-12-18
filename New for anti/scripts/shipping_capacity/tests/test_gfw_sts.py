"""GFW STS activity proxy helpers (no network)."""

from __future__ import annotations

import os
import unittest
from datetime import date
from unittest import mock

from shipping_capacity import gfw_sts as g


class GfwTest(unittest.TestCase):
    def test_box_and_window(self):
        poly = g.box(56.9, 24.6, 0.5)
        self.assertEqual(poly["coordinates"][0][0], [56.4, 24.1])
        self.assertEqual(poly["coordinates"][0][0], poly["coordinates"][0][-1])
        self.assertEqual(g.month_span(12, date(2026, 12, 18)), ("2025-12-01", "2026-11-30"))
        self.assertEqual(g.month_span(3, date(2026, 1, 5)), ("2025-10-01", "2025-12-31"))

    def test_stats_and_entries(self):
        self.assertEqual(g.monthly_from_stats({"timeseries": [{"date": "2026-01-01", "value": 3}, {"date": "2026-01-15", "value": 2}, {"date": "2026-02-01", "value": 1}]}),
                         {"2026-01": 5, "2026-02": 1})
        entries = [{"start": "2026-03-02T00:00:00Z", "vessel": {"type": "tanker"}}, {"start": "2026-03-05T00:00:00Z", "vessel": {"type": "carrier"}},
                   {"start": "2026-04-01T00:00:00Z", "vessel": {}}]
        self.assertEqual(g.monthly_from_entries(entries, True), {"2026-03": 1, "2026-04": 1})

    def test_no_token_skips(self):
        with mock.patch.dict(os.environ, {"GFW_API_TOKEN": ""}):
            self.assertEqual(g.main(["--output", "/nonexistent/x.json"]), 0)

    def test_falls_back_to_all_vessels_then_events(self):
        calls = []
        def fake(path, token, body=None, timeout=120):
            calls.append((path, (body or {}).get("vesselTypes")))
            if path == "/events/stats" and body.get("vesselTypes"):
                return 422, "vesselTypes not allowed"
            if path == "/events/stats":
                return 200, {"numEvents": 4, "timeseries": [{"date": "2026-05-01", "value": 4}]}
            return 500, "x"
        with mock.patch.object(g, "call", fake):
            res = g.count_area("t", "ds", g.box(0, 0, 1), "2026-01-01", "2026-06-30", [])
        self.assertEqual(res["monthly"], {"2026-05": 4})
        self.assertFalse(res["tanker_only"])
        self.assertEqual(calls[0], ("/events/stats", ["TANKER"]))


if __name__ == "__main__":
    unittest.main()
