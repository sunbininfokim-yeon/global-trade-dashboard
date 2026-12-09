#!/usr/bin/env python3
"""data.go.kr KOFIA series -> the same deposit_credit payload FreeSIS gave."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import fetch_freesis_credit as f  # noqa: E402

# Real 2026-11-24 rows from apis.data.go.kr (원), probed 2026-12-10.
FUND = {"basDt": "20261124", "invrDpsgAmt": "82049699709349", "onbdDrvPrdTrRcAdvAmt": "29934349696095",
        "toCstRpchCndBndSlgBal": "107390258766940", "brkTrdUcolMny": "966031161512",
        "brkTrdUcolMnyVsOppsTrdAmt": "13675221318", "ucolMnyVsOppsTrdRlImpt": "1.6"}
CREDIT = {"basDt": "20261124", "crdTrFingWhl": "25877746338551", "crdTrFingScrs": "20020227205731",
          "crdTrFingKosdaq": "5857519132820", "crdTrLndrWhl": "24340672325", "sbscCapLn": "0",
          "dpsgScrtMogFing": "25064613535147"}


def fake_get(pages):
    calls = []

    def get(url, params):
        op = url.rsplit("/", 1)[1]
        calls.append((op, params["pageNo"], params["endBasDt"]))
        return pages[op][params["pageNo"] - 1]
    return get, calls


def ok(items, total):
    return {"response": {"header": {"resultCode": "00", "resultMsg": "NORMAL SERVICE."},
                         "body": {"totalCount": total, "items": {"item": items}}}}


class TestDataGoKr(unittest.TestCase):
    def test_matches_the_last_freesis_values(self):
        get, calls = fake_get({"getSecuritiesMarketTotalCapitalInfo": [ok([FUND], 1)],
                               "getGrantingOfCreditBalanceInfo": [ok(CREDIT, 1)]})  # single dict item
        p = f.fetch_datagokr_funding_credit("k", start="20261124", end="20261124", get=get)
        self.assertEqual(p["quality"], "observed")
        self.assertEqual(p["as_of"], "2026-11-24")
        # FreeSIS (백만원 -> 억원) published exactly these on 2026-11-24.
        self.assertAlmostEqual(p["investor_deposit_eok"], 820497.0, delta=0.01)
        self.assertAlmostEqual(p["credit_loan_eok"], 258777.46, delta=0.01)
        self.assertAlmostEqual(p["credit_loan_kospi_eok"], 200202.27, delta=0.01)
        self.assertAlmostEqual(p["uncollected_eok"], 9660.31, delta=0.01)
        self.assertAlmostEqual(p["forced_sale_eok"], 136.75, delta=0.01)
        self.assertEqual(p["forced_sale_over_uncollected_pct"], 1.6)
        self.assertAlmostEqual(p["collateral_loan_eok"], 250646.14, delta=0.01)
        self.assertIn("공공데이터포털", p["source"][0])
        self.assertTrue(all(c[2] == "20261125" for c in calls))  # endBasDt is exclusive

    def test_pages_until_total_count(self):
        rows = [dict(FUND, basDt=f"202611{d:02d}") for d in (2, 3, 4)]
        get, calls = fake_get({"getSecuritiesMarketTotalCapitalInfo": [ok(rows[:2], 3), ok(rows[2:], 3)],
                               "getGrantingOfCreditBalanceInfo": [ok([], 0)]})
        p = f.fetch_datagokr_funding_credit("k", start="20261101", end="20261130", get=get)
        self.assertEqual(p["history_n"], 3)
        self.assertEqual([c[1] for c in calls if c[0].startswith("getSecurities")], [1, 2])

    def test_error_code_raises(self):
        bad = {"response": {"header": {"resultCode": "30", "resultMsg": "SERVICE KEY IS NOT REGISTERED ERROR."}}}
        get, _ = fake_get({"getSecuritiesMarketTotalCapitalInfo": [bad]})
        with self.assertRaises(RuntimeError):
            f.fetch_datagokr_funding_credit("k", start="20261101", end="20261130", get=get)


if __name__ == "__main__":
    unittest.main()
