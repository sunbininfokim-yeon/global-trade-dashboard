"""Intra-Asia monitor: summaries, weekly YoY, and fail-closed fallback."""

from __future__ import annotations

import json
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

from shipping_capacity.intra_asia_monitor import (
    PORT_FIELDS, anomaly, collect, daily_series, holiday_affected, summarize_metric, weekly_series,
)

SCHEMA = json.loads((Path(__file__).resolve().parents[1] / "schemas" / "intra_asia_shipping_v1.schema.json").read_text())
END = date(2026, 12, 6)  # a Sunday, so the last week is complete
NOW = datetime(2026, 12, 8, tzinfo=timezone.utc)


def port_rows(days=730, level=100.0, recent=None):
    rows = []
    for offset in range(days):
        day = END - timedelta(days=offset)
        calls = recent if recent is not None and offset < 7 else level
        epoch_ms = int(datetime(day.year, day.month, day.day, tzinfo=timezone.utc).timestamp() * 1000)
        rows.append({"date": epoch_ms, "portcalls_container": calls, "import_container": calls * 1000, "export_container": calls * 900})
    return rows[::-1]


def strait_rows(portid, days=730):
    return [{"date": (END - timedelta(days=o)).isoformat(), "portid": portid, "portname": "Taiwan Strait",
             "n_total": 200.0, "capacity_container": 5e6} for o in range(days)][::-1]


class FakePorts:
    def __init__(self, fail=()):
        self.fail = set(fail)

    def fetch_country_group_series(self, codes, record_count=730):
        if set(codes) & self.fail:
            raise RuntimeError("HTTP 503")
        return port_rows(recent=80.0 if codes == ["KOR"] else None)


class FakeStraits:
    def __init__(self, names=None, fail=False):
        self.names = names or {"Taiwan": [("chokepoint11", "Taiwan Strait")]}
        self.fail = fail

    def _fetch_page(self, params):
        needle = params["where"].split("%")[1]
        return {"features": [{"attributes": {"portid": i, "portname": n}} for i, n in self.names.get(needle, [])]}

    def fetch_series(self, portwatch_id, record_count=730):
        if self.fail:
            raise RuntimeError("timeout")
        return strait_rows(portwatch_id)


class FakeHubs:
    PORTS = {("KOR", "Busan"): [("port1188", "Busan")], ("CHN", "Shanghai"): [("port1", "Shanghai"), ("port2", "Shanghai Waigaoqiao")],
             ("CHN", "Nansha"): [("port7", "Guangzhou Nansha LNG Terminal")], ("CHN", "Guangzhou"): [("port8", "Guangzhou (Huangpu)")]}

    def resolve_port(self, iso3, needle, allow_many=False):
        matches = self.PORTS.get((iso3, needle), [])
        if allow_many:
            return matches
        if len(matches) != 1:
            raise RuntimeError(f"matched {len(matches)}")
        return matches[0]

    def fetch_port_series(self, portid, record_count=730):
        rows = port_rows(recent=50.0)
        return rows[:-1] if portid == "port2" else rows  # one port is a day behind


CONFIG = {
    "history_days": 730,
    "source": {"name": "PortWatch"},
    "boundary_ko": "관측",
    "port_groups": [
        {"id": "korea", "name_ko": "한국", "iso3_codes": ["KOR"]},
        {"id": "japan", "name_ko": "일본", "iso3_codes": ["JPN"]},
    ],
    "hub_ports": [
        {"id": "busan", "name_ko": "부산", "iso3": "KOR", "portname_contains": "Busan"},
        {"id": "shanghai", "name_ko": "상하이", "iso3": "CHN", "portname_contains": "Shanghai"},
    ],
    "straits": [
        {"id": "malacca", "name_ko": "말라카", "portwatch_id": "chokepoint5"},
        {"id": "taiwan_strait", "name_ko": "대만", "portname_contains": "Taiwan"},
        {"id": "korea_strait", "name_ko": "대한", "portname_contains": "Korea"},
    ],
}


def run(**kwargs):
    return collect(CONFIG, kwargs.pop("previous", None), port_client=kwargs.pop("ports", FakePorts()),
                   strait_client=kwargs.pop("straits", FakeStraits()), hub_client=kwargs.pop("hubs", FakeHubs()), now=NOW, sleep=lambda s: None)


class SummaryTests(unittest.TestCase):
    def test_recent_drop_shows_against_prior_month_and_last_year(self):
        days = daily_series(port_rows(recent=80.0), PORT_FIELDS)
        summary = summarize_metric(days, "container_port_calls")
        self.assertEqual(summary["latest_date"], END.isoformat())
        self.assertAlmostEqual(summary["ratio_vs_prior_28d"], 0.8)
        self.assertAlmostEqual(summary["ratio_yoy"], 0.8)

    def test_weekly_keeps_complete_weeks_and_yoy(self):
        days = daily_series(port_rows(recent=80.0), PORT_FIELDS)
        weeks = weekly_series(days, list(PORT_FIELDS), "container_port_calls")
        self.assertEqual(len(weeks), 52)
        self.assertEqual(weeks[-1]["week_start"], (END - timedelta(days=6)).isoformat())
        self.assertAlmostEqual(weeks[-1]["container_port_calls"], 560.0)
        self.assertAlmostEqual(weeks[-1]["headline_yoy_pct"], -20.0)
        # Trimmed after YoY: even the oldest kept week has its year-ago base.
        self.assertIsNotNone(weeks[0]["headline_yoy_pct"])


def weeks(values, start=date(2025, 6, 2)):
    return [{"week_start": (start + timedelta(weeks=i)).isoformat(), "headline_yoy_pct": v, "lny": False} for i, v in enumerate(values)]


class HolidayAndAnomalyTests(unittest.TestCase):
    def test_lunar_new_year_marks_this_and_next_years_comparison_week(self):
        self.assertTrue(holiday_affected("2026-02-16"))   # LNY 2026-02-17
        self.assertTrue(holiday_affected("2027-02-15"))   # compared with the LNY week a year earlier
        self.assertFalse(holiday_affected("2026-06-01"))

    def test_normal_week_is_not_flagged(self):
        base = weeks([(-1) ** i * 2.0 for i in range(30)])  # weekly YoY swings +/-2%
        result = anomaly(base, 1.01, "2026-06-28")
        self.assertEqual(result["flag"], "normal")
        self.assertEqual(result["baseline_weeks"], 30)

    def test_drop_beyond_normal_range_is_flagged(self):
        base = weeks([(-1) ** i * 2.0 for i in range(30)])
        result = anomaly(base, 0.85, "2026-06-28")   # -15% against a +/-2% habit
        self.assertEqual(result["flag"], "unusual_low")
        self.assertLess(result["z"], -2)

    def test_holiday_weeks_neither_judge_nor_set_the_baseline(self):
        base = weeks([(-1) ** i * 2.0 for i in range(30)])
        base[0]["lny"], base[0]["headline_yoy_pct"] = True, -60.0
        self.assertEqual(anomaly(base, 0.85, "2026-06-28")["baseline_weeks"], 29)
        self.assertEqual(anomaly(base, 0.85, "2026-02-20")["flag"], "holiday_affected")

    def test_short_history_is_insufficient(self):
        self.assertEqual(anomaly(weeks([1.0] * 5), 0.5, "2026-06-28")["flag"], "insufficient")


class CollectTests(unittest.TestCase):
    def test_full_fetch_is_schema_valid(self):
        out = run()
        Draft202012Validator(SCHEMA, format_checker=FormatChecker()).validate(out)
        # Korea Strait name has no match in the fake: dropped with an error, not guessed.
        self.assertEqual(out["status"], "partial_with_fallback")
        self.assertEqual([s["id"] for s in out["straits"]], ["malacca", "taiwan_strait"])
        self.assertEqual(out["straits"][1]["portwatch_id"], "chokepoint11")
        self.assertIn("korea_strait", [e["id"] for e in out["errors"]])

    def test_hub_port_resolves_to_exactly_one_port(self):
        out = run()
        self.assertEqual([h["id"] for h in out["hub_ports"]], ["busan"])
        self.assertEqual(out["hub_ports"][0]["portwatch_id"], "port1188")
        self.assertAlmostEqual(out["hub_ports"][0]["metrics"]["container_port_calls"]["ratio_yoy"], 0.5)
        # "Shanghai" matched two ports: an error, not a guess.
        self.assertIn("shanghai", [e["id"] for e in out["errors"]])

    def test_combined_hub_sums_every_matching_port_on_common_dates(self):
        config = {**CONFIG, "hub_ports": [{"id": "shanghai", "name_ko": "상하이", "iso3": "CHN", "portname_contains": ["Shanghai"], "combine": True}]}
        out = collect(config, None, port_client=FakePorts(), strait_client=FakeStraits(), hub_client=FakeHubs(), now=NOW, sleep=lambda s: None)
        hub = out["hub_ports"][0]
        self.assertEqual((hub["portwatch_id"], hub["portname"]), ("port1+port2", "Shanghai + Shanghai Waigaoqiao"))
        calls = hub["metrics"]["container_port_calls"]
        # The last day only one port reported: dropped, so the latest date is the day before.
        self.assertEqual(calls["latest_date"], (END - timedelta(days=1)).isoformat())
        self.assertAlmostEqual(calls["year_ago_7d_mean"], 200.0)
        Draft202012Validator(SCHEMA, format_checker=FormatChecker()).validate(out)

    def test_combined_hub_skips_excluded_terminals(self):
        config = {**CONFIG, "hub_ports": [{"id": "guangzhou", "name_ko": "광저우", "iso3": "CHN", "portname_contains": ["Guangzhou", "Nansha"],
                                           "combine": True, "portname_excludes": ["LNG"]}]}
        out = collect(config, None, port_client=FakePorts(), strait_client=FakeStraits(), hub_client=FakeHubs(), now=NOW, sleep=lambda s: None)
        self.assertEqual(out["hub_ports"][0]["portname"], "Guangzhou (Huangpu)")

    def test_split_only_hub_carries_its_scope(self):
        config = {**CONFIG, "hub_ports": [{"id": "shanghai", "name_ko": "상하이", "iso3": "CHN", "portname_contains": ["Shanghai"],
                                           "combine": True, "scope": "node_split"}]}
        out = collect(config, None, port_client=FakePorts(), strait_client=FakeStraits(), hub_client=FakeHubs(), now=NOW, sleep=lambda s: None)
        self.assertEqual(out["hub_ports"][0]["scope"], "node_split")
        Draft202012Validator(SCHEMA, format_checker=FormatChecker()).validate(out)

    def test_ambiguous_strait_name_is_an_error(self):
        out = run(straits=FakeStraits(names={"Taiwan": [("chokepoint11", "Taiwan Strait"), ("chokepoint99", "Taiwan Bank")]}))
        self.assertNotIn("taiwan_strait", [s["id"] for s in out["straits"]])

    def test_failed_group_keeps_previous_entry_as_stale(self):
        previous = run()
        out = run(ports=FakePorts(fail={"JPN"}), previous=previous)
        japan = next(g for g in out["port_groups"] if g["id"] == "japan")
        self.assertEqual(japan["status"], "stale_fallback")
        self.assertEqual(japan["weekly"], next(g for g in previous["port_groups"] if g["id"] == "japan")["weekly"])
        Draft202012Validator(SCHEMA, format_checker=FormatChecker()).validate(out)

    def test_total_outage_writes_nothing(self):
        with self.assertRaises(RuntimeError):
            run(ports=FakePorts(fail={"KOR", "JPN"}), straits=FakeStraits(fail=True), hubs=type("NoHubs", (FakeHubs,), {"PORTS": {}})())


if __name__ == "__main__":
    unittest.main()
