import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pypdf import PdfWriter  # noqa: E402
from us_exec import focus, pdftext, reports  # noqa: E402

AREA = {a["id"]: a for a in focus.AREAS}


def topic(area, title, dept=None, source="", series=""):
    return focus.topic_of(AREA[area], {"title": title, "dept": dept or AREA[area].get("dept") or "interior", "source_id": source, "series": series})


class Topics(unittest.TestCase):
    def test_mining_is_cross_department_and_only_mining(self):
        for title, want in {
            "Copper: Mineral Industry Survey, June 2026": "copper",
            "Rare earths heavy: Mineral Commodity Summary 2026": "rareearth",
            "Lithium: Mineral Commodity Summary 2026": "battery",
            "World minerals outlook—Antimony, copper, graphite": "supply",
            "Regional coal characterization in support of rare earth assessment": "coal",
            "Notice of Intent To Prepare an Environmental Impact Statement for the Proposed DeLamar Mine Project": "permit",
            "Notice of Request for Public Comments on Section 232 National Security Investigation of Anthracite": "trade232",
            "2024 Data Mining Report": None,
            "Summary: Gas Company Failed to Report Federal Mineral Production or Royalties": None,
            "The Gold Card": None,
            "Crop Production, December 2026": None,
        }.items():
            self.assertEqual(topic("mining", title), want, title)
        self.assertEqual(topic("mining", "Salt: Mineral Commodity Summary 2026", source="nmic"), "industrial")

    def test_department_areas_hold_every_report(self):
        self.assertEqual(topic("treasury", "Quarterly Refunding Statement, 2026 Q3", source="ust-qra-statement"), "debt")
        self.assertEqual(topic("treasury", "Six-month periodic report on the national emergency with respect to Iran"), "sanctions")
        self.assertEqual(topic("treasury", "Something nobody foresaw"), "audit")
        self.assertIsNone(topic("treasury", "Quarterly Refunding Statement", dept="labor"))
        self.assertEqual(topic("agriculture", "Cattle on Feed, December 2026", source="nass-cattle-feed"), "livestock")
        self.assertEqual(topic("agriculture", "Agricultural Prices, November 2026", source="nass-agricultural-prices"), "farm")

    def test_ustr_301_is_not_special_301(self):
        self.assertEqual(topic("ustr", "Request for Comments Regarding the 2027 Special 301 Review"), "ip")
        self.assertEqual(topic("ustr", "Notice of Determination in the Section 301 Investigation of Mexico"), "s301")
        self.assertEqual(topic("ustr", "Continuation of Actions: China's Acts, Policies, and Practices Related to Technology Transfer, Intellectual Property"), "s301")

    def test_topic_ids_are_known_once_per_name(self):
        for area in focus.AREAS:
            names = {}
            for t in area["topics"]:
                self.assertEqual(names.setdefault(t["id"], t["name_ko"]), t["name_ko"])


class Sources(unittest.TestCase):
    def test_config_ids_are_unique_after_expansion(self):
        ids = [s["id"] for s in reports.expand(json.loads((ROOT / "config" / "report_sources.json").read_text("utf-8"))["sources"])]
        self.assertEqual(len(ids), len(set(ids)))

    def test_survey_titles_come_from_the_file_name(self):
        for url, want in {
            "https://x/files/mis-202601-alumi_0.pdf": "Copper: Mineral Industry Survey, January 2026",
            "https://x/files/mis-20260709-coppe.pdf": "Copper: Mineral Industry Survey, July–September 2026",
            "https://x/files/mis-2026-10-12-coppe.pdf": "Copper: Mineral Industry Survey, October–December 2026",
            "https://x/mcs2026/mcs2026-rare-earths-heavy.pdf": "Rare earths heavy: Mineral Commodity Summary 2026",
            "https://x/myb1-2021-raree.xlsx": None,
        }.items():
            self.assertEqual(reports.survey_title(url, "Copper"), want, url)

    def test_a_new_edition_replaces_the_one_its_link_no_longer_opens(self):
        source = {"id": "c", "dept": "agriculture", "adapter": "current", "fixed_type": "trade",
                  "items": [{"url": "https://x/grain.pdf", "title": "Grain", "series": "곡물"}]}
        page = lambda day: {"date": day, "abstract": "Prose.", "abstract_source": "pdf"}  # noqa: E731
        with mock.patch.object(reports.web, "get", return_value=b"%PDF-"):
            with mock.patch.object(reports, "edition_of", return_value=page("2026-11-10")):
                first = reports.collect([source], [])["rows"]
            with mock.patch.object(reports, "edition_of", return_value=page("2026-12-10")):
                second = reports.collect([source], first)["rows"]
        self.assertEqual([r["title"] for r in second], ["Grain, December 2026"])
        self.assertNotEqual(first[0]["id"], second[0]["id"])
        with mock.patch.object(reports.web, "get", side_effect=OSError("down")):
            self.assertEqual(len(reports.collect([source], second)["rows"]), 1)  # a failed run keeps the last edition

    def test_a_guessed_address_that_fails_is_not_shown(self):
        source = {"id": "m", "dept": "treasury", "adapter": "monthly", "fixed_type": "fiscal", "url": "https://x/{yyyymm}.pdf",
                  "first": reports.BACKFILL_FROM, "name": "Monthly Treasury Statement"}
        with mock.patch.object(reports.web, "get", side_effect=ValueError("HTTP 403")):
            self.assertEqual(reports.collect([source], [])["rows"], [])

    def test_embedded_list_reads_past_the_first_page(self):
        page = (b'<script>var r=[{"detailURL":"/reports/audit/a/","issuedDate":"May 1, 2026","sortKey":"2026-05-01","title":"IRS \\u0026 Audits of Returns"},'
                b'{"detailURL":"/reports/audit/b/","sortKey":"2019-05-01","title":"An Old Audit of Returns"},{"detailURL":"/reports/other/c/","sortKey":"2026-05-01","title":"Program Plan"}]</script>')
        source = {"id": "tigta", "adapter": "embedded", "url": "https://www.tigta.gov/reports/list", "href": "^/reports/audit/", "fixed_type": "oversight"}
        with mock.patch.object(reports.web, "get", return_value=page):
            rows = reports.from_embedded(source)
        self.assertEqual([(r["title"], r["date"], r["url"]) for r in rows], [("IRS & Audits of Returns", "2026-05-01", "https://www.tigta.gov/reports/audit/a/")])

    def test_a_pdf_that_does_not_finish_is_given_up(self):
        blank = io.BytesIO()
        writer = PdfWriter()
        writer.add_blank_page(72, 72)
        writer.write(blank)
        self.assertEqual(pdftext.read(blank.getvalue(), 6)["text"], "")
        with self.assertRaisesRegex(ValueError, "too slow"):
            pdftext.read(blank.getvalue(), 6, seconds=0.001)
        with self.assertRaisesRegex(ValueError, "unreadable"):
            pdftext.read(b"%PDF-nonsense", 6)

    def test_a_busy_server_is_asked_again_and_a_refusal_is_not(self):
        row = {"id": "x", "url": "https://x/a.pdf", "title": "T", "type": "statistics", "flagship": False, "date": "2026-10-01", "abstract": None}
        with mock.patch.object(reports.web, "get", side_effect=TimeoutError("The read operation timed out")):
            once = reports.enrich(row)
            self.assertEqual((once["again"], reports.enrich(once)["again"], once["tried"]), (1, 2, True))
        with mock.patch.object(reports.web, "get", side_effect=OSError("HTTP Error 403: Forbidden")):
            self.assertFalse(reports.enrich(row)["again"])
        with mock.patch.object(reports.web, "get", return_value=b"<p>x</p>"):
            self.assertNotIn("again", reports.enrich(once))

    def test_a_host_that_keeps_failing_is_left_alone(self):
        web = reports.web
        with mock.patch.object(web.urllib.request, "urlopen", side_effect=TimeoutError("timed out")) as opened, \
                mock.patch.object(web.time, "sleep"), mock.patch.dict(web._strikes, clear=True):
            for _ in range(4):
                with self.assertRaises(OSError):
                    web.get("https://slow.example/a")
            self.assertEqual(opened.call_count, web.HOST_STRIKES)
            row = reports.enrich({"id": "x", "url": "https://slow.example/b.pdf", "title": "T", "type": "statistics", "flagship": False, "date": None, "again": 3})
        self.assertEqual(row["again"], 3)  # not asked, so not counted

    def test_a_deadline_in_the_text_is_not_the_release_date(self):
        row = {"id": "x", "url": "https://x/a", "title": "T", "type": "trade", "flagship": False, "date": None, "abstract": None, "year": "2026-10"}
        with mock.patch.object(reports.web, "get", return_value=b""), \
                mock.patch.object(reports, "page_abstract", return_value={"date": "2027-01-12", "abstract": "A.", "abstract_source": "page"}):
            self.assertEqual(reports.enrich(row)["date"], "2026-10")

    def test_a_late_survey_shows_its_newest_edition(self):
        base = "https://www.usgs.gov/centers/nmic/"
        pages = {base + "i": b'<a href="/centers/nmic/copper-statistics-and-information">c</a>',
                 base + "copper-statistics-and-information": b'<a href="https://x/mis-202506-coppe.pdf">a</a><a href="https://x/mis-2025-10-12-coppe.pdf">b</a><a href="https://x/mis-20250709-coppe.pdf">c</a>'}
        with mock.patch.object(reports.web, "get", side_effect=lambda url, **_: pages[url]):
            rows = reports.from_nmic({"id": "nmic", "adapter": "nmic", "url": base + "i", "fixed_type": "statistics"})
        self.assertEqual([r["title"] for r in rows], ["Copper: Mineral Industry Survey, October\u2013December 2025"])

    def test_figures_count_as_prose_only_where_asked(self):
        raw = ("Cattle and calves on feed for the slaughter market totaled 11.7 million head on December 1, 2026, down 2 percent from 11,982,000 on 12/1/2025. "
               "Placements in feedlots during November totaled 1.59 million head, 11 percent below 1.79 million in 2025, 1.81 in 2024 and 1.93 in 2023. ")
        self.assertIsNone(reports.prose_from(raw))
        self.assertIn("11.7 million head", reports.prose_from(raw, True))


if __name__ == "__main__":
    unittest.main()
