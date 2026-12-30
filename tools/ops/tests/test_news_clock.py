"""Contract tests for tools/ops/news_clock.py and the news part of data_freshness.py."""
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data_freshness as df  # noqa: E402
import news_clock as nc  # noqa: E402

NOW = datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc)


def run(hour, conclusion="success", status="completed"):
    return {"status": status, "conclusion": conclusion, "created_at": f"2026-12-30T{hour:02d}:00:00Z"}


class TestNewsClock(unittest.TestCase):
    def test_starts_only_after_three_quiet_hours(self):
        self.assertTrue(nc.due([run(9), run(5)], NOW))
        self.assertFalse(nc.due([run(10)], NOW))
        self.assertFalse(nc.due([run(2, None, "queued")], NOW))
        self.assertTrue(nc.due([], NOW))

    def test_a_failed_run_is_retried_after_an_hour_not_at_once(self):
        self.assertTrue(nc.due([run(10, "failure"), run(6)], NOW))
        self.assertFalse(nc.due([{**run(11, "failure"), "created_at": "2026-12-30T11:30:00Z"}], NOW))

    def test_news_trouble_names_what_stopped(self):
        def doc(hour, items, feeds):
            return {"generated_at": f"2026-12-30T{hour:02d}:00:00+00:00", "items": items, "feed_status": feeds}
        feed = {"source_id": "gn_idn_nickel_coal_en", "ok": True, "count": 40}
        item = {"source_id": "gn_idn_nickel_coal_en", "publisher_type": "news", "published_at": "2026-12-29T00:00:00+00:00"}
        self.assertEqual(df.news_trouble(doc(9, [item], [feed]), NOW), [])
        old = {**item, "published_at": "2026-12-20T00:00:00+00:00"}
        self.assertEqual([t["file"] for t in df.news_trouble(doc(0, [old], [feed]), NOW)], ["news:late", "news:none_recent"])
        # Forty headlines received and none shown: the search returns old or unusable news (2026-12-30).
        other = {**item, "source_id": "x"}
        self.assertEqual([t["file"] for t in df.news_trouble(doc(9, [other], [feed]), NOW)], ["news:gn_idn_nickel_coal_en"])
        self.assertEqual(df.news_trouble(doc(9, [other], [{**feed, "count": 7}]), NOW), [])
        # Resting this build, it is still broken; and a build Google refused outright is named.
        resting = {**feed, "count": 0, "mode": "waiting", "asked_count": 40}
        self.assertEqual([t["file"] for t in df.news_trouble(doc(9, [other], [resting]), NOW)], ["news:gn_idn_nickel_coal_en"])
        refused = [{"source_id": f"gn_{i}", "ok": False, "count": 0} for i in range(3)]
        self.assertEqual([t["file"] for t in df.news_trouble(doc(9, [item], refused + [resting]), NOW)], ["news:refused"])


if __name__ == "__main__":
    unittest.main()
