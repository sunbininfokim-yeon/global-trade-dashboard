"""Observed traffic ratios under past disruptions."""

from __future__ import annotations

import unittest
from datetime import date, datetime, timedelta, timezone

from shipping_capacity import chokepoint_regimes as r


def days(start: str, end: str, **values):
    d, stop, rows = date.fromisoformat(start), date.fromisoformat(end), []
    while d <= stop:
        rows.append({"date": d.isoformat(), **values})
        d += timedelta(days=1)
    return rows


class RegimeTest(unittest.TestCase):
    def test_event_over_baseline_by_ship_type(self):
        rows = days("2021-02-01", "2021-03-15", capacity_container=100.0, capacity_dry_bulk=50.0, capacity_tanker=40.0) \
            + days("2021-03-16", "2021-03-28", capacity_container=0.0, capacity_dry_bulk=5.0, capacity_tanker=None)
        event = {"id": "x", "corridors": ["suez"], "event": ["2021-03-24", "2021-03-28"], "baseline": ["2021-02-01", "2021-03-15"]}
        out = r.measure(event, {"suez": rows})
        c = out["corridors"][0]
        self.assertEqual(c["ratio"], {"container": 0.0, "dry_bulk": 0.1, "tanker": None})   # no tanker obs -> None
        self.assertNotIn("event", out)

    def test_recent_window_ends_at_latest_date(self):
        rows = days("2023-01-01", "2023-10-31", capacity_container=100.0, capacity_dry_bulk=10.0, capacity_tanker=10.0) \
            + days("2025-01-01", "2025-12-31", capacity_container=25.0, capacity_dry_bulk=10.0, capacity_tanker=5.0)
        event = {"id": "y", "corridors": ["suez"], "event": "recent", "baseline": ["2023-01-01", "2023-10-31"]}
        c = r.measure(event, {"suez": rows})["corridors"][0]
        self.assertEqual(c["event_window"], ["2025-01-01", "2025-12-31"])
        self.assertEqual(c["ratio"]["container"], 0.25)
        self.assertEqual(c["ratio"]["tanker"], 0.5)

    def test_sparse_window_is_not_measured(self):
        rows = days("2021-02-01", "2021-03-15", capacity_container=100.0) + [{"date": "2021-03-25", "capacity_container": 0.0}]
        event = {"id": "z", "corridors": ["suez"], "event": ["2021-03-24", "2021-03-28"], "baseline": ["2021-02-01", "2021-03-15"]}
        self.assertIsNone(r.measure(event, {"suez": rows})["corridors"][0]["ratio"]["container"])

    def test_missing_corridor(self):
        out = r.build({}, datetime(2026, 12, 17, tzinfo=timezone.utc))
        self.assertTrue(all(c["status"] == "no_data" for e in out["events"] for c in e["corridors"]))


if __name__ == "__main__":
    unittest.main()
