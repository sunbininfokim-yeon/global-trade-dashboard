import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import wasde_cmo_outlook as wc  # noqa: E402

CALENDAR = "In 2027 the WASDE report will be released on Jan 12, Feb 10, Mar 10, \nApr 9, May 12, Jun 11, Jul 9, Aug 12, Sep 10, Oct 8, Nov 10, and Dec 10. \n"
PDF = "WASDE - 678 Approved by the World Agricultural Outlook Board  December 10, 2026 \n" + CALENDAR
LEVEL = {"wheat": 800, "corn": 1300, "soybeans": 440, "soybean_meal": 300, "rice": 530}
# Lines as pypdf gives them for the October and April 2026 issues.
OCTOBER = """Commodity Unit 2024 2025 2026f 2027f 2028f 2026f 2027f 2028f 2026f 2027f
Crude oil, Brent 6 $/bbl 80.7 69.0 91.0 79.0 70.0 31.9 -13.2 -11.4 86.0 70.0
Natural gas, Europe $/mmbtu 11. 0 12.0 19.0 1 7. 5 12.5 58.3 -7.9 -28.6 15.0 12.0
      Soybean meal $/mt 442 366 430 471 474 1 7. 5 9.5 0.6 359 363
      Barley $/mt \u2026 \u2026 164 172 170 ... 4.9 -1.2 172 174
      Wheat, United States, HRW $/mt 269 243 311 353 315 28.0 13.5 -10.8 253 260
      Sugar, World $/kg 0.45 0.37 0.37 0.38 0.35 0.0 2.7 -7.9 0.35 0.34"""
APRIL = """Commodity Unit 2024 2025 2026f 2027f 2026f 2027f 2026f 2027f
Crude oil, Brent $/bbl  80.7  69.0  86.0  70.0 24.6 -18.6 26.0 5.0
      Wheat, U.S., HRW $/mt 269 243 253 260 4.0 2.8 -5 -7
   Tin $/mt  30,066  34,059  41,000  37,000 20.4 -9.8 7000 2500"""


def cells(n, values):
    return "".join(f'<g attribute{n}="{k}"><Cell cell_value{n}="{v}" /></g>' for k, v in values.items())


def wasde(stamp="December 2026", months=("Nov", "Dec"), unit="(Million Metric Tons)"):
    sheets = ""
    for title, key, _, _ in wc.CROPS:
        def row(extra):
            return cells(1, {"Beginning&#xD;&#xA;Stocks": 1, "Production": LEVEL[key] + extra, "Ending&#xD;&#xA;Stocks": 100 + extra})
        decoy = f'<r region1="    World Less China">{row(-50)}</r>'
        sheets += f"""<Report Report_Month="{stamp}" sub_report_title="{title}  1/" sub_report_subtitle="{unit}">
            <matrix1 region_header1="2024/25"><r region1="World  3/">{row(0)}</r>{decoy}</matrix1>
            <matrix2 region_header1="2025/26 Est."><r region1="World  3/">{row(1)}</r>{decoy}</matrix2></Report>
            <Report Report_Month="{stamp}" sub_report_title="{title}  1/  (Cont'd.)" sub_report_subtitle="{unit}">
            <matrix1 region_header1="2026/27 Proj."><r region1="World  3/">{"".join(f'<m forecast_month1="{m}">{row(10 + i)}</m>' for i, m in enumerate(months))}</r></matrix1></Report>"""
    return f"<Report>{sheets}</Report>".encode()


def issue(name, issued, uuid):
    return {"_embedded": {"indexableObject": {"uuid": uuid, "name": name, "metadata": {"dc.date.issued": [{"value": issued}]}}}}


class Wasde(unittest.TestCase):
    def test_world_row_of_this_month(self):
        part = wc.build_wasde(wasde(), PDF, date(2026, 12, 1))
        rows = {f["metric_ko"]: f["values"] for f in part["forecasts"]}
        self.assertEqual(len(rows), 10)
        self.assertEqual(rows["세계 밀 생산"], [{"period": "2025/26", "value": 801}, {"period": "2026/27", "value": 811}])
        self.assertEqual(rows["세계 쌀 기말재고"], [{"period": "2025/26", "value": 101}, {"period": "2026/27", "value": 111}])
        self.assertEqual(part["report"]["latest"]["published"], "2026-12-10")
        self.assertEqual(part["report"]["next_release"], "2027-01-12")

    def test_refuses_another_month_unit_or_missing_column(self):
        for bad in (dict(stamp="November 2026"), dict(unit="(Million Bushels)"), dict(months=("Oct", "Nov"))):
            with self.assertRaises(ValueError):
                wc.build_wasde(wasde(**bad), PDF, date(2026, 12, 1))

    def test_calendar(self):
        days = wc.release_calendar(CALENDAR)
        self.assertEqual((len(days), days[0], days[3], days[-1]), (12, "2027-01-12", "2027-04-09", "2027-12-10"))
        self.assertEqual(wc.release_calendar("nothing"), [])

    def test_waits_for_the_date_and_for_the_file(self):
        kept = {"report": {"issue": "2026-12", "next_release": "2027-01-12"}}
        with mock.patch.object(wc, "fetch", side_effect=AssertionError("fetched early")):
            self.assertIsNone(wc.refresh_wasde(kept, date(2027, 1, 11), False))
        with mock.patch.object(wc, "fetch", return_value=b"<html>This file is not yet available.</html>") as fetch:
            self.assertIsNone(wc.refresh_wasde(kept, date(2027, 1, 12), False))
            fetch.assert_called_once_with("https://www.usda.gov/oce/commodity/wasde/wasde0127.xml")


class Cmo(unittest.TestCase):
    def test_rows_of_both_layouts(self):
        october, april = wc.price_table(OCTOBER), wc.price_table(APRIL)
        self.assertEqual(october["Crude oil, Brent"], ("$/bbl", [("2026", 91.0), ("2027", 79.0)]))
        self.assertEqual(october["Natural gas, Europe"][1], [("2026", 19.0), ("2027", 17.5)])
        self.assertEqual(october["Soybean meal"][1], [("2026", 430.0), ("2027", 471.0)])
        self.assertEqual(april["Tin"][1], [("2026", 41000.0), ("2027", 37000.0)])
        self.assertEqual(april["Wheat, United States, HRW"][1], [("2026", 253.0), ("2027", 260.0)])

    def test_a_row_that_contradicts_its_percent_is_dropped(self):
        self.assertNotIn("Tin", wc.price_table(APRIL.replace("37,000", "31,000")))
        with self.assertRaises(ValueError):
            wc.build_cmo(wc.price_table(APRIL), date(2026, 4, 1), "2026-04-28", "https://example.org")

    def test_newest_issue_and_full_report(self):
        hits = [issue("Commodity Markets Outlook, April 2026", "2026-04-28", "a"), issue("Commodity Markets Outlook, October 2026", "2026-10-28", "b"),
                issue("Commodity Markets Outlook Special Focus", "2027-01-01", "c")]
        self.assertEqual(wc.newest_issue({"_embedded": {"searchResult": {"_embedded": {"objects": hits}}}}), (date(2026, 10, 1), "2026-10-28", "b"))

        def pdf(name, size):
            return {"name": name, "sizeBytes": size, "_links": {"content": {"href": name}}}
        files = [pdf("Summary.pdf", 2), pdf("Report.pdf", 9), pdf("Data.zip", 99)]
        self.assertEqual(wc.report_url({"_embedded": {"bundles": [{"name": "ORIGINAL", "_embedded": {"bitstreams": {"_embedded": {"bitstreams": files}}}}]}}), "Report.pdf")


class Main(unittest.TestCase):
    def test_one_failure_keeps_its_figures(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "o.json"
            out.write_text(json.dumps({"reports": {"wb-cmo": {"issue": "2026-10"}}, "forecasts": [{"report": "wb-cmo", "metric_ko": "old"}]}))
            new = {"report": {"issue": "2026-12", "latest": {"edition": "x"}}, "forecasts": [{"report": "usda-wasde", "metric_ko": "new", "values": []}]}
            sources = {"wb-cmo": mock.Mock(side_effect=RuntimeError("down")), "usda-wasde": mock.Mock(return_value=new)}
            with mock.patch.object(wc, "SOURCES", sources), mock.patch.object(sys, "argv", ["x", "--out", str(out)]):
                self.assertEqual(wc.main(), 1)
            self.assertEqual([f["metric_ko"] for f in json.loads(out.read_text())["forecasts"]], ["old", "new"])


if __name__ == "__main__":
    unittest.main()
