"""Archive walking and the adapters that read a list out of running text."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from us_exec import reports  # noqa: E402

RECORD = """
  EC-5451. A letter from the Assistant Secretary, Bureau of Legislative Affairs, Department of State, transmitting Transmittal
No. DDTC 26-130, certification of proposed issuance of an export license pursuant to section 36(c) of the Arms Export Control
Act; to the Committee on Foreign Affairs.
  EC-5251. A letter from the Assistant Secretary, Bureau of Legislative Affairs, Department of State, transmitting a report on
Protective Services, pursuant to Public Law 117-[[Page H6867]]103, Sec. 7071(k); to the Committee on Foreign Affairs.
  EC-5074. A letter from the Assistant Secretary, Bureau of Legislative Affairs, Department of State, transmitting a report titled
``Expropriation of United States Property'', Department Number: 007551, pursuant to 22 U.S.C. 2370a(f); to the Committee.
  EC-3300. A letter from the Assistant Secretary, Bureau of Legislative Affairs, Department of State, transmitting Department Report
Number: 007195, 007432, Report Title: Resolution of the Cyprus Dispute, Legislation: 22 USC 2373(c); to the Committee on Foreign Affairs.
  EC-5000. A letter from the Secretary, Department of Education, transmitting the Department's final rule; to the Committee.
"""


class Reports(unittest.TestCase):
    def test_congressional_record_letters(self):
        found = reports.record_reports(RECORD, ["state", "education"])
        self.assertEqual([r["title"] for r in found], ["Report on Protective Services", "Expropriation of United States Property", "Resolution of the Cyprus Dispute"])
        self.assertEqual({r["dept"] for r in found}, {"state"})
        self.assertIn('"Expropriation', found[1]["letter"])
        self.assertEqual(reports.record_reports(RECORD, ["housing"]), [])

    def test_dates(self):
        self.assertEqual(reports.parse_date("Dec 10 2026 - pdf"), "2026-12-10")
        self.assertEqual(reports.parse_date("Published: Sep 01, 2026. Publicly Released: Oct 01, 2026."), "2026-09-01")
        self.assertIsNone(reports.parse_date("Feb 31 2026"))
        self.assertEqual(reports.url_date("https://x/archives/empsit_12042026.htm"), "2026-12-04")
        self.assertIsNone(reports.url_date("https://x/report_99992026.htm"))

    def test_quarter_titles_use_the_year_heading(self):
        page = b"""<main><h4>2026</h4><p><a href="/news/press-releases/sb0678">4th Quarter</a> <a href="/news/press-releases/sb0384">1st Quarter</a></p>
                   <h4>2025</h4><p><a href="/news/press-releases/sb0305">4th Quarter</a></p></main>"""
        source = {"id": "q", "adapter": "list", "url": "https://t.gov/a", "href": "press-releases/sb", "quarter": "Refunding Statement"}
        with mock.patch.object(reports.web, "get", return_value=page):
            self.assertEqual([r["title"] for r in reports.list_page(source, source["url"])],
                             ["Refunding Statement, 2026 Q4", "Refunding Statement, 2026 Q1"])

    def test_date_on_the_line_above(self):
        page = b"""<div><p>Dec. 21, 2026</p><p><a href="/a/1">Evaluation of freight contracts</a></p></div>
                   <div><p>Tuesday, December 1, 2026<br><a href="/a/2">Audit of the housing programme</a></p></div>"""
        source = {"id": "d", "adapter": "list", "url": "https://d.gov/r", "href": "/a/", "date_before": True}
        with mock.patch.object(reports.web, "get", return_value=page):
            self.assertEqual([r["date"] for r in reports.list_page(source, source["url"])], ["2026-12-21", "2026-12-01"])

    def test_attached_pdf(self):
        page = b'<header><a href="/menu.pdf">x</a></header><main><a href="/sites/a b.pdf">Report</a></main>'
        self.assertEqual(reports.attached_pdf(page, "https://oig.gov/r"), "https://oig.gov/sites/a%20b.pdf")
        self.assertIsNone(reports.attached_pdf(b"<main>none</main>", "https://oig.gov/r"))

    def _walk(self, known):
        dates = {"0": "December 1, 2026", "1": "March 1, 2026", "2": "December 1, 2025", "3": "March 1, 2025"}
        calls = []

        def get(url, **_):
            number = url[-1]
            calls.append(number)
            return f'<main><ul><li><a href="/reports/n{number}">Audit report number {number}</a> {dates[number]}</li></ul></main>'.encode()
        source = {"id": "ig", "adapter": "list", "url": "https://ig.gov/r", "href": "/reports/n",
                  "pages": {"url": "https://ig.gov/r?page={n}", "from": 0, "count": 4}}
        with mock.patch.object(reports.web, "get", side_effect=get):
            return reports.from_list(source, known), calls

    def test_archive_is_walked_once(self):
        rows, calls = self._walk({})
        self.assertEqual(([r["date"] for r in rows], calls), (["2026-12-01", "2026-03-01"], ["0", "1", "2"]))
        _, calls = self._walk({r["id"]: r for r in rows})
        self.assertEqual(calls, ["0"])
        _, calls = self._walk({r["id"]: {**r, "deep": None} for r in rows})  # rows from before the archive was read
        self.assertEqual(calls, ["0", "1", "2"])


if __name__ == "__main__":
    unittest.main()
