"""The weekly result table: deadlines, links, notices as catalogue candidates."""

from __future__ import annotations

import unittest
from datetime import date

from export_controls import report
from export_controls.catalogue import load as load_catalogue
from export_controls.universe import load as load_universe

TODAY = date(2026, 10, 2)

# Deadline cases as fixtures, not the live catalogue: rows there change every week.
DEADLINE_DOC = {"controls": [
    {"id": "ind-sugar", "country_ko": "인도", "level": "prohibited", "until": "2026-09-30", "url": "https://a"},
    {"id": "rus-fuel-products", "country_ko": "러시아", "level": "prohibited", "until": "2027-01-31",
     "review_valid_until": "2026-10-08", "url": "https://b"},
    {"id": "ind-wheat", "level": "lifted", "until": "2026-09-01", "url": "https://c"},
]}


def notice(iso, measure, en, items=(), day="2026-09-30", ko=None):
    return {
        "id": en[:12], "url": f"https://example.gov/{iso}", "commodities": [],
        "published_at": f"{day}T00:00:00+00:00",
        "title": {"original": en, "en": en, "ko": ko or en},
        "control": {"issuer": iso, "measure": measure, "items": list(items), "targets": []},
    }


class DeadlineTest(unittest.TestCase):
    def test_passed_and_near_deadlines(self):
        flags = {f["id"]: f for f in report.deadline_flags(DEADLINE_DOC, TODAY)}
        self.assertEqual(flags["ind-sugar"]["state"], "지남")      # until 2026-09-30
        self.assertEqual(flags["ind-sugar"]["days"], -2)
        self.assertEqual(flags["rus-fuel-products"]["field"], "review_valid_until")
        self.assertEqual(flags["rus-fuel-products"]["state"], "임박")
        self.assertNotIn("ind-wheat", flags)                     # lifted rows are not deadlines


class LinkTest(unittest.TestCase):
    def test_only_gone_pages_count_as_broken(self):
        codes = iter([200, 404, 403, None] * 20)
        links = report.link_checks(load_catalogue(), fetch=lambda url: next(codes))
        states = {x["state"] for x in links}
        self.assertEqual(states, {"ok", "깨짐", "자동 확인 불가"})

    def test_scope_reuses_a_shared_source(self):
        source = {"url": "https://a"}
        scope = {"imports": [{"id": "i01", "sources": [source]}],
                 "processing": [{"id": "m01", "sources": [source]}],
                 "production": [{"id": "p01", "sources": [source]}]}
        calls = []

        def fetch(url):
            calls.append(url)
            return 200

        checks = report.link_checks({"controls": [DEADLINE_DOC["controls"][0]]}, fetch, trade_scope=scope)
        self.assertEqual(calls, ["https://a"])
        self.assertEqual([check["id"] for check in checks], ["ind-sugar", "i01", "m01", "p01"])


class TradeScopeTest(unittest.TestCase):
    def test_weekly_output_covers_import_and_processing_dates(self):
        source = {"url": "https://a"}
        doc = {"controls": [
            {"id": "cod-cobalt", "review_valid_until": "2026-12-13"},
            {"id": "gab-manganese", "effective_from": "2029-01-01"},
        ]}
        scope = {
            "countries": {"EU": "유럽연합", "COD": "콩고민주공화국", "GAB": "가봉"},
            "imports": [
                {"id": "i22", "iso": "EU", "commodity_ko": "LNG", "status_ko": "시행 중",
                 "review_valid_until": "2027-01-01", "review_note_ko": "기존 계약 유예 종료",
                 "sources": [source]},
            ],
            "processing": [
                {"id": "m09", "iso": "COD", "commodity_ko": "코발트", "status_ko": "시행 중",
                 "export_control_id": "cod-cobalt", "sources": [source]},
                {"id": "m04", "iso": "GAB", "commodity_ko": "망간", "status_ko": "시행 예정",
                 "export_control_id": "gab-manganese", "sources": [source]},
            ],
        }
        entry = {"week": "2026-W50", "pairs": {"live": 2, "lifted": 0, "unchecked": 0},
                 "priority_reviews": [
                     {"topic_ko": "코발트", "date": None, "kind_ko": "재개일 공고 미확인",
                      "point_ko": "재개를 확인한다.", "url": "https://a", "checked_on": "2026-12-06"},
                     {"topic_ko": "희토류", "date": "2027-01-10", "kind_ko": "유예 기한",
                      "point_ko": "후속 공고를 확인한다.", "url": "https://b", "checked_on": "2026-12-06"},
                 ]}
        rep = report.build(doc, {}, today=date(2026, 12, 12), entry=entry, notices=[], trade_scope=scope)
        flags = {(flag["id"], flag["field"]): flag for flag in rep["trade_scope"]["dates"]}
        self.assertEqual(flags["i22", "review_valid_until"]["date"], "2027-01-01")
        self.assertEqual(flags["m09", "review_valid_until"]["date"], "2026-12-13")
        self.assertNotIn(("m04", "effective_from"), flags)
        self.assertEqual(report.summary_counts(rep)["import_controls"], len(scope["imports"]))
        self.assertEqual(report.summary_counts(rep)["mineral_processing"], len(scope["processing"]))
        result = report.render(rep)
        for part in ("## 5. 수입통제·광물 가공조건", "기존 계약 유예 종료",
                     "## 6. 우선 후속 확인", "2027-01-10", "재개일 공고 미확인"):
            self.assertIn(part, result)

    def test_past_scheduled_date_requires_confirmation(self):
        scope = {"countries": {"EU": "유럽연합"}, "processing": [], "imports": [
            {"id": "i01", "iso": "EU", "commodity_ko": "커피", "status_ko": "시행 예정",
             "effective_from": "2026-12-30", "sources": [{"url": "https://a"}]},
        ]}
        flags = report.scope_dates({"controls": []}, scope, date(2027, 1, 8))
        self.assertEqual(flags[0]["state"], "시행 확인 필요")

    def test_production_dates_do_not_inherit_export_restrictions(self):
        doc = {"controls": [{"id": "idn-coal", "until": "2026-12-10"}]}
        scope = {
            "countries": {"IDN": "인도네시아"}, "processing": [], "imports": [],
            "production": [
                {"id": "p01", "iso": "IDN", "commodity_ko": "석탄", "status_ko": "시행 중",
                 "measure_type_ko": "RKAB", "quota_ko": "확정 물량 미확인", "follow_up_ko": "공고 확인",
                 "review_valid_until": "2026-12-20", "export_control_id": "idn-coal",
                 "sources": [{"url": "https://a"}]},
            ],
        }
        entry = {"week": "2026-W50", "pairs": {"live": 1, "lifted": 0, "unchecked": 0}}
        rep = report.build(doc, {}, today=date(2026, 12, 7), entry=entry, notices=[], trade_scope=scope)
        self.assertEqual([flag["field"] for flag in rep["trade_scope"]["dates"]], ["review_valid_until"])
        self.assertEqual(report.summary_counts(rep)["production_controls"], 1)
        self.assertIn("인도네시아 · 석탄 | RKAB | 확정 물량 미확인", report.render(rep))


class CandidateTest(unittest.TestCase):
    def setUp(self):
        self.doc, self.universe = load_catalogue(), load_universe()

    def test_notices_match_existing_rows_or_draft_new_ones(self):
        notices = [
            notice("RUS", "export_ban", "Government extends temporary ban on export of certain fuels", ["fuel"]),
            notice("IND", "suspension", "DGFT Notification 35/2026-27: Amendment in the Export Policy of Wheat"),
            notice("IND", "export_restriction", "Amendment in the Export Policy of Onions", ["onions"]),
            notice("USA", "export_restriction", "Commerce revises license review policy for semiconductors"),
            notice("CHN", "sanctions", "Countermeasures against a defence firm"),            # not a candidate measure
            notice("IND", "export_ban", "Export of wheat prohibited", day="2026-09-01"),        # older than a week
        ]
        cands, skipped = report.candidates(self.doc, notices, self.universe, TODAY)
        by_iso = {(c["issuer"], tuple(c["commodities"])): c for c in cands}
        self.assertEqual(by_iso[("RUS", ("petroleum_products",))]["matches"], ["rus-fuel-products"])
        self.assertEqual(by_iso[("IND", ("wheat",))]["matches"], ["ind-wheat"])
        onion = by_iso[("IND", ("onions",))]
        self.assertEqual(onion["matches"], [])
        self.assertEqual(onion["draft"]["level"], "restricted")
        self.assertEqual(onion["draft"]["confidence"], "low")
        self.assertTrue(onion["draft"]["needs_reconfirm"])
        self.assertEqual(skipped, 1)   # the semiconductor notice names no commodity
        self.assertEqual(len(cands), 3)

    def test_rendered_table_has_every_section(self):
        entry = {"week": "2026-W40", "control_count": 20, "needs_reconfirm": ["a"],
                 "pairs": {"live": 28, "lifted": 1, "unchecked": 196}, "open_questions": ["q1"]}
        rep = report.build(DEADLINE_DOC, self.universe, today=TODAY, entry=entry,
                           notices=[notice("IND", "export_restriction", "Amendment in the Export Policy of Onions", ["onions"])],
                           links=[{"id": "x", "url": "https://a", "status": 404, "state": "깨짐"}])
        text = report.render(rep)
        for part in ("## 1. 기한", "`ind-sugar`", "## 2. 원문 링크", "| `x` | 깨짐 | 404 |",
                     "## 3.", "**신규 후보**", "\"id\": \"ind-onions\"", "## 4. 열린 질문", "- q1"):
            self.assertIn(part, text)
        self.assertEqual(report.summary_counts(rep)["new_candidates"], 1)


if __name__ == "__main__":
    unittest.main()
