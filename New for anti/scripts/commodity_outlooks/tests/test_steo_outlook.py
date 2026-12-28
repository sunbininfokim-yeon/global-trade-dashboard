import io
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import steo_outlook as so  # noqa: E402

PRICES = {"brent": (91.4, 91.9), "henry_hub": (4.0, 5.0), "gasoline": (3.0, 4.0), "diesel": (4.0, 5.0)}
NOW = datetime(2027, 1, 12, 18, tzinfo=timezone.utc)
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
LEVELS = {"BREPUUS": 90, "PATC_WORLD": 100, "NGHHUUS": 3, "NGEXPUS_LNG": 18, "COPRPUS": 14, "CLPRPUS_TON": 40,
          "MGWHUUS_$": 2, "DSWHUUS_$": 3, "WWTCBUS": 0.1}


def workbook(title="January 2027", drop=None, levels=None):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "1tab"
    ws.append([None, "Table 1"])
    ws.append([None, f"U.S. Energy Information Administration  |  Short-Term Energy Outlook  - {title}"])
    ws.append(["Forecast date:", None] + [y if m == 0 else None for y in (2026, 2027, 2028) for m in range(12)])
    ws.append([None, None] + MONTHS * 3)
    for code, level in {**LEVELS, **(levels or {})}.items():
        if code != drop:
            # one more each year (a tenth for wood), so a change is exactly 1
            ws.append([code, "x"] + [level + y * (1 if level >= 1 else 0.1) for y in range(3) for _ in range(12)])
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


class SteoOutlook(unittest.TestCase):
    def test_january_issue_moves_to_the_new_pair_of_years(self):
        doc = so.build(workbook(), PRICES, "2027-01-12", "2027-02-09", NOW)
        rows = {f["metric_ko"]: f for f in doc["forecasts"]}
        self.assertEqual([v["period"] for v in rows["브렌트유 가격"]["values"]], ["2027", "2028"])
        self.assertEqual([v["value"] for v in rows["브렌트유 가격"]["values"]], [91.4, 91.9])
        self.assertEqual([v["value"] for v in rows["세계 석유 수요 증감"]["values"]], [1, 1])
        self.assertEqual([v["value"] for v in rows["미국 석탄 생산"]["values"]], [492, 504])
        self.assertEqual(doc["reports"]["eia-steo"]["latest"]["edition"], "2027년 1월호")

    def test_refuses_missing_series_bad_values_and_mixed_issues(self):
        for bad in (dict(drop="NGHHUUS"), dict(levels={"BREPUUS": 9000})):
            with self.assertRaises(ValueError):
                so.build(workbook(**bad), PRICES, "2027-01-12", None, NOW)
        with self.assertRaises(ValueError):
            so.build(workbook(), PRICES, "2026-12-08", None, NOW)

    def test_days_weight_daily_volumes(self):
        series = {f"2027-{m:02d}": (1.0 if m == 2 else 0.0) for m in range(1, 13)}
        self.assertAlmostEqual(so.annual(series, 2027, "daily"), 28 / 365)

    def test_printed_prices(self):
        row = " ".join(f"{n}.00" for n in range(1, 16))
        text = f"Brent Spot Average ........ {row}\nHenry Hub Spot (dollars per million Btu) .... {row}\n"
        text += f"Gasoline .... {row}\nDiesel Fuel .... {row}\nGasoline Regular Grade (b) .... {row.replace('14.00', '99.00')}\n"
        self.assertEqual(so.printed_prices(text), dict.fromkeys(("brent", "henry_hub", "gasoline", "diesel"), (14.0, 15.0)))
        with self.assertRaises(ValueError):
            so.printed_prices(text.replace(" 15.00", ""))

    def test_refuses_a_price_from_another_issue(self):
        with self.assertRaises(ValueError):
            so.build(workbook(), {**PRICES, "brent": (70.0, 92.0)}, "2027-01-12", None, NOW)

    def test_page_dates(self):
        page = "<strong>Release Date:</strong> December 8, 2026 &nbsp;|&nbsp; <strong>Next Release Date:</strong> January 12, 2027 <span>"
        self.assertEqual(so.release_dates(page), ("2026-12-08", "2027-01-12"))
        self.assertEqual(so.release_dates("<p>moved</p>"), (None, None))

    def test_waits_for_the_announced_date(self):
        old = {"reports": {"eia-steo": {"next_release": "2027-01-12"}}}
        self.assertFalse(so.due(old, "2027-01-11"))
        self.assertTrue(so.due(old, "2027-01-12"))
        self.assertTrue(so.due(None, "2027-01-01"))


if __name__ == "__main__":
    unittest.main()
