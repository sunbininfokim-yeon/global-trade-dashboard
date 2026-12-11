import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import check  # noqa: E402

NOW = datetime(2026, 12, 15, 6, 30, tzinfo=timezone.utc)
OK = {"remedies": "success", "output": "success", "cn": "success", "ktc": "success", "assoc": "success", "stainless": "success"}
MEASURES = {"notice_count": 1463, "eu_source": {"error": None}, "kr_source": {"case_count": 12}}


class HealthTests(unittest.TestCase):
    def test_all_ok(self):
        f = check.judge(OK, MEASURES, {"errors": []}, {"errors": []}, {"errors": []}, {"errors": []})
        self.assertTrue(all(v is None for v in f.values()), f)
        doc = check.update(None, f, NOW)
        self.assertEqual(doc["stale"], [])

    def test_ktc_carried_over_is_a_failure(self):
        f = check.judge(OK, {**MEASURES, "kr_source": {"carried_over": True}}, {"errors": []}, {"errors": []})
        self.assertIn("previous snapshot", f["kr_ktc"])
        self.assertIsNone(f["us_fr"])

    def test_stale_after_14_days_keeps_last_success(self):
        old = (NOW - timedelta(days=15)).isoformat(timespec="seconds")
        prev = {"sources": {k: {"last_success": old} for k in check.SOURCES}}
        f = check.judge({**OK, "cn": "failure"}, MEASURES, {"errors": []}, {"errors": [{"error": "HTTP 406"}]}, {"errors": []}, {"errors": []})
        doc = check.update(prev, f, NOW)
        self.assertEqual(doc["stale"], ["cisa"])
        self.assertEqual(doc["sources"]["cisa"]["last_success"], old)
        self.assertIn("406", doc["sources"]["cisa"]["last_error"])
        self.assertIn("중국강철공업협회", check.issue_body(doc))

    def test_recent_failure_is_not_yet_stale(self):
        recent = (NOW - timedelta(days=7)).isoformat(timespec="seconds")
        prev = {"sources": {k: {"last_success": recent} for k in check.SOURCES}}
        doc = check.update(prev, check.judge({**OK, "ktc": "failure"}, MEASURES, {"errors": []}, {"errors": []}), NOW)
        self.assertEqual(doc["stale"], [])
        self.assertEqual(doc["sources"]["kr_ktc"]["last_error"], "ktc step failure")

    def test_never_succeeded_is_stale(self):
        doc = check.update(None, check.judge({**OK, "output": "failure"}, MEASURES, None, {"errors": []}), NOW)
        self.assertIn("worldsteel", doc["stale"])


class AssocHealthTests(unittest.TestCase):
    def test_one_association_failing(self):
        f = check.judge({**OK, "assoc": "failure"}, MEASURES, {"errors": []}, {"errors": []},
                        {"errors": [{"source": "aco_brasil", "error": "layout changed"}]})
        self.assertIsNone(f["jisf"])
        self.assertEqual(f["aco_brasil"], "layout changed")

    def test_stainless_error_reported(self):
        f = check.judge({**OK, "stainless": "failure"}, MEASURES, {"errors": []}, {"errors": []}, {"errors": []},
                        {"errors": [{"source": "worldstainless", "error": "ValueError: Asia row not found"}]})
        self.assertIn("Asia row", f["worldstainless"])
        self.assertIsNone(check.judge(OK, MEASURES, {"errors": []}, {"errors": []}, {"errors": []},
                                      {"errors": []})["worldstainless"])


if __name__ == "__main__":
    unittest.main()
