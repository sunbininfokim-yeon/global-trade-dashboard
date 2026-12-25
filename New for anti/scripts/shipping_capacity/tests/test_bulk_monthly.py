import json
import unittest
from datetime import date, datetime, timezone

from shipping_capacity import bulk_monthly as m
from shipping_capacity import bulk_trade_mix as bulk

CONFIG = json.loads(bulk.CONFIG_PATH.read_text(encoding="utf-8"))


def row(period, reporter, partner, flow, t, hs="1201", usd=1e6):
    return {"period": period, "hs": hs, "reporter": reporter, "partner": partner, "flow": flow, "net_wgt_kg": t * 1000, "value_usd": usd}


class MonthlyTests(unittest.TestCase):
    def test_window_is_full_months_across_a_year(self):
        self.assertEqual(m.window(date(2026, 2, 3), 3), ["202511", "202512", "202601"])

    def test_one_side_alone_counts_only_when_it_sees_the_pair(self):
        self.assertEqual(m.month_tonnes(5, 7, 100, 100), 7)
        self.assertEqual(m.month_tonnes(5, None, 100, 90), 5)
        self.assertIsNone(m.month_tonnes(0, None, 10, 100))   # the exporter hides this partner
        self.assertIsNone(m.month_tonnes(None, None, 100, 100))

    def test_unfiled_month_is_null_and_filed_month_without_trade_is_zero(self):
        annual = {"pairs": [{"segment": "soybean", "origin": "BRA", "destination": "CHN", "t": 300, "year": "2025", "mix": [{}]}]}
        year = [{**row("", "76", "156", "X", 300), "year": "2025"}, {**row("", "156", "76", "M", 290), "year": "2025"}]
        rows = [row("202504", "76", "156", "X", 100), row("202504", "156", "76", "M", 120), row("202505", "76", "156", "X", 0)]
        meta = {"periods": ["202504", "202505", "202506", "202507"], "filed": {"202504": ["76", "156"], "202505": ["76"], "202506": ["76"]}}
        out = m.build(CONFIG, annual, year, rows, meta, None, None, datetime(2026, 1, 1, tzinfo=timezone.utc))
        # both filed: the larger; a value without a weight: unknown; filed, nothing shipped: zero; nobody filed: unknown
        self.assertEqual(out["pairs"]["soybean|BRA|CHN"], [120, None, 0, None])
        self.assertEqual(out["coverage"]["soybean"], [1.0, 0.0, 1.0, 0.0])

    def test_fetch_keeps_who_filed_and_uses_kg_quantities(self):
        class Client:
            def monthly(self, *, hs, periods, reporters):
                return [{"period": periods[0], "reporterCode": 76, "partnerCode": 0, "flowCode": "X", "netWgt": 9e9},
                        {"period": periods[0], "reporterCode": 76, "partnerCode": 156, "flowCode": "X", "netWgt": None, "qty": 2e6, "qtyUnitCode": 8, "primaryValue": 1}]
        rows, filed = m.fetch(CONFIG, Client(), ["202504"], lambda s: None)
        self.assertEqual(filed, {"202504": ["76"]})
        self.assertEqual({r["net_wgt_kg"] for r in rows}, {2_000_000})
        self.assertEqual(len(rows), len(m.hs_codes(CONFIG)))

    def test_port_months_drop_the_unfinished_month(self):
        class Client:
            def _query(self, url, params):
                return [{"portid": "port1", "s_import_dry_bulk": 5e6, "latest": "2025-05-09"}] if "'CHN'" in params["where"] else []
        got = m.fetch_ports(["CHN"], ["202504", "202505"], Client(), lambda s: None)
        self.assertEqual(got["ports"]["port1"]["202504"], [5_000_000, 0, 0, 0])
        ports_year = {"countries": [{"iso3": "CHN", "ports": [{"portid": "port1", "name": "Qingdao Port", "coordinates": [120.2, 36.0]}]}]}
        meta = {"periods": ["202504", "202505"], "filed": {}}
        out = m.build(CONFIG, {"pairs": []}, [], [], meta, got, ports_year, datetime(2025, 6, 1, tzinfo=timezone.utc))
        self.assertEqual(out["ports"]["CHN_QD"], {"dry_bulk_import": [5.0, None]})


if __name__ == "__main__":
    unittest.main()
