"""Intra-Asia container trade mix from Comtrade HS-2: pairing, mirror, fallback."""

from __future__ import annotations

import json
import unittest
from datetime import date, datetime, timezone
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

from shipping_capacity.intra_asia_trade_mix import collect, tidy

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "config" / "intra_asia_trade_mix.json").read_text())
SCHEMA = json.loads((ROOT / "schemas" / "intra_asia_trade_mix_v1.schema.json").read_text())
SMALL = {**CONFIG, "countries": [c for c in CONFIG["countries"] if c["iso3"] in ("KOR", "VNM", "TWN")]}
TODAY = date(2026, 12, 11)


def row(reporter, partner, flow, period, chapter, usd, kg=1000.0, **extra):
    return {"reporterCode": int(reporter), "partnerCode": int(partner), "flowCode": flow, "period": int(period),
            "cmdCode": chapter, "primaryValue": usd, "netWgt": kg, "partner2Code": 0, "customsCode": "C00", "motCode": 0, **extra}


class FakeComtrade:
    """Korea reports both flows; Vietnam reports imports only (no exports)."""

    def __init__(self, fail=()):
        self.fail = set(fail)
        self.calls = []

    def fetch(self, *, reporter, partners, flow, periods):
        self.calls.append((reporter, flow, len(periods)))
        if reporter in self.fail:
            raise RuntimeError("HTTP 429")
        rows = []
        for period in periods:
            if period > "202608":  # nothing reported after Aug 2026
                continue
            if reporter == "410" and flow == "X":
                rows += [row("410", "704", "X", period, "85", 3e9), row("410", "704", "X", period, "39", 5e8),
                         row("410", "704", "X", period, "27", 1e9),  # fuels: bulk, outside the box mix
                         row("410", "490", "X", period, "85", 2e9)]
            if reporter == "704" and flow == "M":
                rows += [row("704", "410", "M", period, "85", 1e9), row("704", "490", "M", period, "84", 4e8)]
            if reporter == "410" and flow == "M":
                rows += [row("410", "490", "M", period, "85", 2.5e9, kg=None if period == "202605" else 10.0),
                         row("410", "704", "M", period, "61", 3e8)]
        return rows


LANES = {
    "corridors": [{"id": "south_china_sea", "name_ko": "남중국해", "strait_monitor_id": None}, {"id": "taiwan_strait", "name_ko": "대만해협", "strait_monitor_id": "taiwan_strait"}],
    "lanes": [{"a": "KOR", "b": "VNM", "corridors": ["taiwan_strait", "south_china_sea"]},
              {"a": "KOR", "b": "TWN", "corridors": ["taiwan_strait"]},
              {"a": "TWN", "b": "VNM", "corridors": ["south_china_sea"]}],
}


def run(client=None, previous=None, config=SMALL, lanes=LANES):
    return collect(config, previous, client=client or FakeComtrade(), lanes=lanes, today=TODAY,
                   now=datetime(2026, 12, 11, tzinfo=timezone.utc), sleep=lambda s: None)


def pair(out, origin, dest):
    return next((p for p in out["pairs"] if (p["origin"], p["destination"]) == (origin, dest)), None)


class ConfigTests(unittest.TestCase):
    def test_every_hs_chapter_has_exactly_one_class(self):
        seen = [ch for chapters in CONFIG["chapter_classes"].values() for ch in chapters]
        self.assertEqual(len(seen), len(set(seen)))
        expected = {f"{n:02d}" for n in range(1, 98) if n != 77} | {"99"}
        self.assertEqual(set(seen), expected)


class TidyTests(unittest.TestCase):
    def test_only_total_rows_for_the_requested_reporter_and_flow(self):
        rows = [row("410", "704", "X", "202601", "85", 1.0), row("410", "704", "X", "202601", "85", 9.0, motCode=2100),
                row("156", "704", "X", "202601", "85", 9.0), row("410", "704", "X", "202601", "TOTAL", 9.0)]
        self.assertEqual(tidy(rows, reporter="410", flow="X"), {("704", "202601"): {"85": {"usd": 1.0, "kg": 1000.0}}})


class CollectTests(unittest.TestCase):
    def test_reported_exports_mix_excludes_bulk(self):
        out = run()
        Draft202012Validator(SCHEMA, format_checker=FormatChecker()).validate(out)
        kor_vnm = pair(out, "KOR", "VNM")
        self.assertEqual(kor_vnm["basis"], "origin_exports_fob")
        self.assertEqual((kor_vnm["period_from"], kor_vnm["period_to"], kor_vnm["months_reported"]), ("202509", "202608", 12))
        self.assertAlmostEqual(kor_vnm["class_share"]["bulk_liquid"], 1e9 / 4.5e9, places=4)
        self.assertEqual([c["hs2"] for c in kor_vnm["top_container_chapters"]], ["85", "39"])
        self.assertAlmostEqual(kor_vnm["top_container_chapters"][0]["share_of_container_core"], 3 / 3.5, places=4)

    def test_non_reporting_origin_uses_destination_imports_as_mirror(self):
        out = run()
        self.assertEqual(pair(out, "VNM", "KOR")["basis"], "mirror_destination_imports_cif")
        # Taiwan never reports: Taiwan -> Korea comes from Korea's imports.
        twn_kor = pair(out, "TWN", "KOR")
        self.assertEqual(twn_kor["basis"], "mirror_destination_imports_cif")
        # One month without weight -> no 12-month tonnage claimed.
        self.assertIsNone(twn_kor["top_container_chapters"][0]["kg"])

    def test_failed_reporter_keeps_its_pairs_as_stale_and_total_outage_writes_nothing(self):
        previous = run()
        out = run(client=FakeComtrade(fail={"410"}), previous=previous)
        self.assertEqual(out["status"], "partial_with_fallback")
        self.assertEqual(pair(out, "KOR", "TWN")["status"], "stale_fallback")
        # Korea -> Vietnam is still fresh: Vietnam's import declarations stand in.
        kor_vnm = pair(out, "KOR", "VNM")
        self.assertEqual((kor_vnm["status"], kor_vnm["basis"]), ("fresh", "mirror_destination_imports_cif"))
        with self.assertRaises(RuntimeError):
            run(client=FakeComtrade(fail={"410", "704"}))

    def test_monthly_series_covers_every_reported_month(self):
        kor_vnm = pair(run(), "KOR", "VNM")
        monthly = kor_vnm["monthly_container_core_usd_m"]
        self.assertEqual(monthly[0][0], "202412")  # whole lookback, not just the 12-month window
        self.assertEqual(monthly[-1], ["202608", 3500.0])  # 85 + 39; the fuels chapter is not container

    def test_corridor_exposure_sums_pairs_whose_lane_crosses_it(self):
        out = run()
        taiwan = next(c for c in out["corridors"] if c["id"] == "taiwan_strait")
        crossing = [p for p in out["pairs"] if {p["origin"], p["destination"]} in ({"KOR", "VNM"}, {"KOR", "TWN"})]
        self.assertEqual(taiwan["pairs"], len(crossing))
        self.assertEqual(taiwan["container_core_usd"], sum(p["container_core_usd_annualized"] for p in crossing))
        self.assertEqual(taiwan["top_chapters"][0]["hs2"], "85")
        self.assertEqual(taiwan["strait_monitor_id"], "taiwan_strait")
        self.assertEqual(run(lanes=None)["corridors"], [])

    def test_fresher_mirror_beats_a_stale_origin_declaration(self):
        class StaleOrigin(FakeComtrade):
            def fetch(self, *, reporter, partners, flow, periods):
                rows = super().fetch(reporter=reporter, partners=partners, flow=flow, periods=periods)
                if reporter == "704" and flow == "X":  # Vietnam's own exports stop in Dec 2024
                    rows += [row("704", "410", "X", "202412", "85", 9e9)]
                return rows
        out = run(client=StaleOrigin())
        vnm_kor = pair(out, "VNM", "KOR")
        self.assertEqual((vnm_kor["basis"], vnm_kor["period_to"]), ("mirror_destination_imports_cif", "202608"))

    def test_short_coverage_is_annualized_for_corridors(self):
        class OneMonth(FakeComtrade):
            def fetch(self, *, reporter, partners, flow, periods):
                rows = super().fetch(reporter=reporter, partners=partners, flow=flow, periods=periods)
                return [r for r in rows if not (r["reporterCode"] == 410 and r["partnerCode"] == 490 and r["flowCode"] == "X") or r["period"] == 202608]
        out = run(client=OneMonth())
        kor_twn = pair(out, "KOR", "TWN")
        self.assertEqual(kor_twn["months_reported"], 1)
        self.assertEqual(kor_twn["container_core_usd_annualized"], kor_twn["container_core_usd"] * 12)
        taiwan = next(c for c in out["corridors"] if c["id"] == "taiwan_strait")
        self.assertIn(kor_twn["container_core_usd_annualized"], [p["container_core_usd"] for p in taiwan["top_pairs"]])

    def test_calls_stay_within_twelve_periods(self):
        client = FakeComtrade()
        run(client=client)
        self.assertTrue(all(n <= 12 for _, _, n in client.calls))
        self.assertEqual(len(client.calls), 2 * 2 * 2)  # 2 reporters x 2 flows x 2 chunks


if __name__ == "__main__":
    unittest.main()
