#!/usr/bin/env python3
"""Contract tests for tools/ops/data_freshness.py (pure parts)."""
import sys
import unittest
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data_freshness as df  # noqa: E402

NOW = datetime(2026, 12, 4, 9, 0, tzinfo=timezone.utc)


class TestFreshness(unittest.TestCase):
    def test_weekdays_skip_weekends(self):
        self.assertEqual(df.weekdays_since(date(2026, 12, 4), date(2026, 12, 4)), 0)
        self.assertEqual(df.weekdays_since(date(2026, 12, 4), date(2026, 12, 7)), 1)  # Fri -> Mon
        self.assertEqual(df.weekdays_since(date(2026, 11, 26), date(2026, 12, 4)), 6)

    def test_no_dispatch_while_running_or_recently_dispatched(self):
        self.assertTrue(df.should_dispatch([{"status": "completed", "event": "schedule", "created_at": "2026-12-04T08:00:00Z"}], NOW))
        self.assertFalse(df.should_dispatch([{"status": "in_progress", "event": "schedule", "created_at": "2026-12-04T08:00:00Z"}], NOW))
        self.assertFalse(df.should_dispatch([{"status": "completed", "event": "workflow_dispatch", "created_at": "2026-12-04T01:00:00Z"}], NOW))
        self.assertTrue(df.should_dispatch([{"status": "completed", "event": "workflow_dispatch", "created_at": "2026-12-03T08:00:00Z"}], NOW))

    def test_marker_round_trip_and_empty_when_fresh(self):
        body = df.render([{"name": "a", "workflow": "x.yml", "last": "12-01 00:00", "age": 3, "action": "재실행함"}],
                         [{"name": "b", "file": "y.json", "value": "2026-11-13", "hint": "h"}], NOW)
        self.assertEqual(df.marker_keys(body), {"x.yml", "y.json"})
        self.assertEqual(df.marker_keys(df.render([], [], NOW)), set())
        self.assertEqual(df.marker_keys("no marker"), set())


if __name__ == "__main__":
    unittest.main()
