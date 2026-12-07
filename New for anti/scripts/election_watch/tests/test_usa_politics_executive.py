from datetime import date, datetime, timezone
import json
import unittest
from urllib.parse import parse_qs, urlsplit

from refresh_usa_politics_news import CONFIG, refresh, with_executive_index, with_major_reports
from usa_politics_executive import executive_matcher, federal_register_entries, load_catalog, register_sources


class ExecutiveInstitutionsTest(unittest.TestCase):
    def setUp(self):
        self.catalog = load_catalog()
        self.date = datetime(2026, 12, 6, 12, tzinfo=timezone.utc)
        self.config = json.loads(CONFIG.read_text(encoding="utf-8"))

    def test_matcher_distinguishes_eop_from_a_cabinet_agency(self):
        match = executive_matcher(self.catalog)
        self.assertEqual(match("Office of Management and Budget releases plans"), ["omb", "white_house"])
        self.assertEqual(match("A report from the cabinet", ["treasury"]), ["treasury", "white_house"])
        self.assertEqual(match("A report from Congress", ["congress"]), ["congress"])

    def test_major_reports_keep_original_dates_outside_news_window(self):
        previous = {"updated_at": "2026-12-05T12:00:00Z", "items": []}
        snapshot = with_major_reports(previous, self.date)
        self.assertEqual(snapshot["updated_at"], previous["updated_at"])
        self.assertEqual(snapshot["items"], [])
        rows = {row["id"]: row for row in snapshot["major_reports"]}
        cbo = rows["cbo-budget-economic-outlook-2026"]
        self.assertEqual(cbo["document_date"], "2026-02-11")
        self.assertIn("house", cbo["institutions"])
        self.assertIn("senate", cbo["institutions"])
        china = rows["dod-china-military-power-2025"]
        self.assertEqual(china["stream"], "reports")
        self.assertEqual(china["countries"], ["CHN"])
        self.assertIn("defense", china["institutions"])
        self.assertEqual(with_major_reports(previous, datetime(2025, 1, 1, tzinfo=timezone.utc))["major_reports"], [])

    def test_federal_register_agency_query_constrains_dates_and_preserves_type(self):
        source = next(s for s in register_sources(self.catalog) if s["fr_slug"] == "labor-department")
        now = date(2026, 12, 6)
        since = date(2026, 11, 6)
        good = "https://www.federalregister.gov/documents/2026/12/04/2026-12345/test"
        bad = "https://example.org/documents/2026/12/04/2026-54321/test"

        def reader(url):
            params = parse_qs(urlsplit(url).query)
            self.assertEqual(params["conditions[agencies][]"], ["labor-department"])
            self.assertEqual(params["conditions[publication_date][gte]"], ["2026-11-06"])
            self.assertEqual(params["conditions[publication_date][lte]"], ["2026-12-06"])
            return json.dumps({"results": [
                {"html_url": url, "title": "Workplace rules", "type": "Proposed Rule", "publication_date": "2026-12-04"}
                for url in (good, bad)
            ]})

        entries = federal_register_entries(source, since, now, reader)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].findtext("category"), "federal_proposed_rule")
        self.assertEqual(entries[0].findtext("link"), good)

    def test_empty_register_result_is_a_successful_check(self):
        config = {**self.config, "sources": []}
        payload = refresh(config, {}, self.date, lambda _url: '{"count":0}', catalog={"labor": self.catalog["labor"]})
        self.assertEqual(payload["sources"][0]["status"], "ok")
        self.assertEqual(payload["items"], [])

    def test_verified_documents_do_not_mark_register_as_live(self):
        sources = {**self.config, "sources": []}
        release = {
            "title": "USTR invites public comment", "kind": "agency_release", "date": "2026-12-03",
            "url": "https://ustr.gov/example/release/", "institutions": ["ustr"],
        }
        payload = {"sources": [], "items": [], "updated_at": "2026-12-03T01:00:00Z"}
        catalog = {"ustr": self.catalog["ustr"]}
        output = with_executive_index(payload, sources, catalog, {}, self.date, [release])
        self.assertEqual(output["updated_at"], payload["updated_at"])
        self.assertEqual([row["status"] for row in output["sources"]], ["not_checked", "verified"])
        self.assertEqual(output["items"][0]["institutions"], ["ustr", "white_house"])
        self.assertEqual(output, with_executive_index(output, sources, catalog, {}, self.date, [release]))
