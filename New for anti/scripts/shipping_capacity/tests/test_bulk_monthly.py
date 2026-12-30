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

    def test_the_other_side_stands_in_only_when_it_sees_the_pair(self):
        self.assertTrue(m.sees_enough({"2024": (27, 22), "2025": (8, 17)}, False))  # sails in one year, lands in the next
        self.assertFalse(m.sees_enough({"2024": (15, 9)}, True))
        self.assertFalse(m.sees_enough({"2024": (0, 26)}, False))  # the exporter hides this partner

    def test_unfiled_month_is_null_and_filed_month_without_trade_is_zero(self):
        annual = {"pairs": [{"segment": "soybean", "origin": "BRA", "destination": "CHN", "t": 300, "year": "2025", "basis": "origin_exports", "mix": [{}]}]}
        year = [{**row("", "76", "156", "X", 300), "year": "2025"}, {**row("", "156", "76", "M", 290), "year": "2025"}]
        rows = [row("202504", "76", "156", "X", 100), row("202504", "156", "76", "M", 120), row("202505", "76", "156", "X", 0)]
        meta = {"periods": ["202504", "202505", "202506", "202507"], "filed": {"202504": ["76", "156"], "202505": ["76"], "202506": ["76"]}}
        out = m.build(CONFIG, annual, year, rows, meta, None, None, datetime(2026, 1, 1, tzinfo=timezone.utc))
        # both filed: the exporter, as in the year; a value without a weight: unknown; filed, nothing shipped: zero; nobody filed: unknown
        self.assertEqual(out["pairs"]["soybean|BRA|CHN"], [100, None, 0, None])
        self.assertEqual(out["other_side"], {})
        self.assertEqual(out["coverage"]["soybean"], [1.0, 0.0, 1.0, 0.0])

    def test_fetch_keeps_who_filed_and_uses_kg_quantities(self):
        class Client:
            def monthly(self, *, hs, periods, reporters):
                return [{"period": periods[0], "reporterCode": 76, "partnerCode": 0, "flowCode": "X", "netWgt": 9e9},
                        {"period": periods[0], "reporterCode": 76, "partnerCode": 156, "flowCode": "X", "netWgt": None, "qty": 2e6, "qtyUnitCode": 8, "primaryValue": 1}]
        rows, filed = m.fetch(CONFIG, Client(), ["202504"], lambda s: None)
        self.assertEqual(filed, {"202504": ["76"]})
        self.assertEqual({r["net_wgt_kg"] for r in rows}, {2_000_000})
        self.assertEqual(len(rows), len(m.hs_codes(CONFIG)) + len(m.COAL_KINDS))

    def test_coal_kinds_follow_the_same_report_and_name_a_disagreement(self):
        annual = {"pairs": [{"segment": "coal", "origin": "IDN", "destination": "CHN", "t": 100, "year": "2025", "basis": "mirror_imports", "mix": [{}]}]}
        coal = lambda period, who, other, flow, t, hs: row(period, who, other, flow, t, hs)
        year = [{**coal("", "156", "360", "M", 100, "2701"), "year": "2025"}, {**coal("", "360", "156", "X", 95, "2701"), "year": "2025"}]
        kinds = [coal("2025", "156", "360", "M", 90, "270119"), coal("2025", "360", "156", "X", 95, "270112")]
        rows = [coal("202504", "156", "360", "M", 10, "2701"), coal("202504", "156", "360", "M", 9, "270119"),
                coal("202505", "360", "156", "X", 8, "2701"), coal("202505", "360", "156", "X", 8, "270112")]
        meta = {"periods": ["202504", "202505"], "filed": {"202504": ["156"], "202505": ["360"]}}
        out = m.build(CONFIG, annual, year, rows, meta, None, None, datetime(2026, 1, 1, tzinfo=timezone.utc), kinds)
        k, key = out["coal_kinds"], "coal|IDN|CHN"
        self.assertEqual(out["pairs"][key], [10, 8])
        self.assertEqual(k["annual"][key], [0, 0, 90])            # 10 left unspecified
        self.assertEqual(k["other_report"][key], [0, 1, 0])       # Indonesia calls it bituminous
        self.assertEqual(k["months"][key], [[0, None], [0, None], [9, None]])  # May rests on Indonesia: no kind

    def test_a_kind_only_one_country_files_is_unknown_not_zero(self):
        pair = {"segment": "coal", "origin": "AUS", "destination": "KOR", "t": 100, "year": "2025", "basis": "mirror_imports"}
        kinds = [row("2025", "410", "36", "M", 5, "270111"), row("2025", "410", "36", "M", 95, "270112"), row("2025", "36", "410", "X", 100, "270112")]
        rows = [row("202601", "36", "410", "X", 9, "270112")]
        key = "coal|AUS|KOR"
        k = m.coal_kinds(CONFIG, [pair], kinds, rows, ["202601"], {key: ["X"]}, {key: [9]})
        self.assertEqual(k["months"][key], [[None], [9], [0]])

    def test_coal_into_india_takes_the_exporters_split(self):
        pair = {"segment": "coal", "origin": "AUS", "destination": "IND", "t": 100, "year": "2025", "basis": "mirror_imports"}
        kinds = [row("2025", "699", "36", "M", 100, "270119"), row("2025", "36", "699", "X", 90, "270112")]
        rows = [row("202504", "36", "699", "X", 7, "270112"), row("202504", "699", "36", "M", 8, "270119")]
        key = "coal|AUS|IND"
        k = m.coal_kinds(CONFIG, [pair], kinds, rows, ["202504"], {key: ["M"]}, {key: [8]})
        self.assertEqual((k["annual"][key], k["months"][key], k["other_report"][key]), ([0, 100, 0], [[0], [8], [0]], [0, 0, 1]))
        self.assertEqual(k["exporter_split"], [key])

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
