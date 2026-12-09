import unittest
from datetime import date, datetime, timedelta, timezone

from europe_observations import cross_border_power, point_snapshot, retain, sidc_capacity
from europe_supply import national_balance, reconciliation


class EuropeSupplyTests(unittest.TestCase):
    def test_coal_grades_reconcile_to_the_rounded_published_total(self):
        periods = [f"{year}-{month:02d}" for year in range(2010, 2026) for month in range(1, 13)]
        history = {"hard": dict.fromkeys(periods, 20), "brown": dict.fromkeys(periods, 80)}
        audit, points, errors = reconciliation(history, "2026-12", "2027-01", 123.4565)
        self.assertEqual(round(sum(points), 3), audit["total_kt"])
        self.assertEqual(points[0], round(audit["total_kt"] * 0.20, 3))
        self.assertEqual(audit["method"], "previous_mix")
        self.assertGreaterEqual(len(errors), 8)

    def test_coal_balance_does_not_fill_missing_latest_exports_with_previous_month(self):
        categories = {
            "nrg_bal": ["IPRD", "IMP", "EXP", "STKOP_NAT", "STKCL_NAT", "STK_CHG"],
            "siec": ["C0100"], "geo": ["PL"], "time": ["2026-08", "2026-09"],
        }
        dataset = {
            "id": list(categories), "size": [len(codes) for codes in categories.values()],
            "dimension": {name: {"category": {"index": {code: pos for pos, code in enumerate(codes)}}}
                          for name, codes in categories.items()},
            "value": {"1": 0, "3": 123, "4": 56, "9": 500, "11": -42},
        }
        balance = national_balance(dataset, "PL", "2026-12")
        self.assertEqual(balance["period"], "2026-09")
        self.assertEqual(balance["kt"]["production"], 0)
        self.assertEqual(balance["kt"]["closing"], 500)
        self.assertEqual(balance["kt"]["draw"], -42)
        self.assertIsNone(balance["kt"]["exports"])
        self.assertNotIn("net_imports", balance["kt"])

    def test_gas_capacity_covers_the_flow_day_and_keeps_published_zero(self):
        def row(kind, value, first, last, update, direction="entry"):
            return {
                "operatorKey": "operator", "pointKey": "point", "pointLabel": "Terminal",
                "directionKey": direction, "unit": "kWh/d", "indicator": kind, "value": value,
                "periodFrom": first, "periodTo": last, "lastUpdateDateTime": update, "flowStatus": "Provisional",
            }

        raw = {"operationalData": [
            row("Physical Flow", 12000000, "2026-12-06", "2026-12-07", "2026-12-06T08:00"),
            row("Physical Flow", 14000000, "2026-12-06", "2026-12-07", "2026-12-06T09:00"),
            row("Firm Technical", 20000000, "2026-11-01", "2027-01-01", "2026-10-13"),
            row("Firm Available", 8000000, "2026-12-05", "2026-12-06", "2026-12-05"),
            row("Firm Available", 99000000, "2026-12-06", "2026-12-07", "2026-12-06", direction="exit"),
            row("Firm Available", 0, "2026-12-06", "2026-12-07", "2026-12-06"),
        ]}
        point = point_snapshot(raw, "operator", "point", date(2026, 12, 5), date(2026, 12, 6))
        self.assertEqual(point["gwh_day"], {"physical": 14, "technical": 20, "available": 0})
        self.assertEqual(point["period"], "2026-12-06")
        self.assertEqual(point["observed_days"], 1)

    def test_signed_power_integration_excludes_incomplete_border(self):
        payload = {
            "unit": "GW", "interval_minutes": 720, "timezone": "Europe/Berlin",
            "attributes": {"sign_convention": "positive = import, negative = export"},
            "series": [{"id": key, "name": key} for key in ("a", "b", "sum")],
            "data": [
                {"timestamp": "2026-12-06T00:00:00+01:00", "values": {"a": 1, "b": 1, "sum": 2}},
                {"timestamp": "2026-12-06T12:00:00+01:00", "values": {"a": -0.5, "b": None, "sum": -0.5}},
            ],
        }
        day = date(2026, 12, 6)
        result = cross_border_power(payload, day, day)
        self.assertEqual(result["net_twh"], 0.018)
        self.assertEqual(result["neighbors"], [{"label": "a", "net_twh": 0.006}])
        payload["data"].pop()
        self.assertIsNone(cross_border_power(payload, day, day))

    def test_intraday_capacity_keeps_directions_and_rejects_incomplete_day(self):
        start = datetime(2026, 12, 5, 23, tzinfo=timezone.utc)
        raw = {"data": [
            {"dateTimeUtc": (start + timedelta(minutes=15 * i)).isoformat(),
             "border_DE_PL": 0 if i < 48 else 100, "border_PL_DE": 400} for i in range(96)
        ]}
        day = date(2026, 12, 6)
        result = sidc_capacity(raw, day)
        self.assertEqual(result["PL"]["borders"],
                         [{"from": "DE", "average_mw": 50, "minimum_mw": 0, "energy_gwh": 1.2, "positive_slots": 48}])
        self.assertEqual(result["DE"]["borders"][0]["average_mw"], 400)
        raw["data"].pop()
        self.assertEqual(sidc_capacity(raw, day), {})

    def test_latest_final_capacity_only_applies_to_its_delivery_window(self):
        start = datetime(2026, 12, 5, 23, tzinfo=timezone.utc)
        day = date(2026, 12, 6)

        def report(value):
            return {"data": [{"dateTimeUtc": (start + timedelta(minutes=15 * i)).isoformat(),
                              "border_DE_PL": value} for i in range(96)]}

        result = sidc_capacity(report(100), day, [("B", 0, report(200)), ("E", 18, report(-10))])
        border = result["PL"]["borders"][0]
        self.assertEqual(border["stages"], ["B", "E"])
        self.assertEqual(border["minimum_mw"], -10)
        self.assertEqual(border["positive_slots"], 72)
        self.assertEqual(border["energy_gwh"], 3.6)

    def test_failed_source_keeps_older_observation_and_same_day_final_rounds(self):
        observed = {"period": "2026-12-06", "gwh_day": 12}
        complete = {"period": "2026-12-06", "borders": [{"stages": ["B", "C", "D", "E"]}]}
        partial = {"period": "2026-12-06", "borders": [{"stages": ["A", "B"]}]}
        self.assertEqual(retain({"pipe": observed, "atc": complete}, {"pipe": None, "atc": partial}),
                         {"pipe": observed, "atc": complete})
