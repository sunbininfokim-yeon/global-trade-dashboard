"""Intra-Asia container trade mix from Comtrade HS-2: pairing, mirror, fallback."""

from __future__ import annotations

import json
import unittest
from datetime import date, datetime, timezone
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

import urllib.error

from shipping_capacity.intra_asia_trade_mix import (
    trade_lanes,
    observed_check,
    china_split, collect, compact_chapters, corridor_closures, corridor_exposure, expand_chapters, fetch_with_retry, node_shares, pair_legs, pooled_density, tidy, value_density,
)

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


def run(client=None, previous=None, config=SMALL, lanes=LANES, monitor=None, tonnes_per_teu=None):
    return collect(config, previous, client=client or FakeComtrade(), lanes=lanes, monitor=monitor, tonnes_per_teu=tonnes_per_teu, today=TODAY,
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
        # Vietnam's declarations reach no further than Korea's last ones: Korea's stay.
        kor_vnm = pair(out, "KOR", "VNM")
        self.assertEqual((kor_vnm["status"], kor_vnm["basis"]), ("stale_fallback", "origin_exports_fob"))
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

    def test_teu_estimate_from_declared_weight(self):
        out = run(tonnes_per_teu=10)
        kor_vnm = pair(out, "KOR", "VNM")
        # 85 and 39 carry 1,000 kg each a month: 2 t x 12 months = 24 t -> 2.4 TEU, rounded.
        self.assertEqual(kor_vnm["weight_coverage"], 1.0)
        self.assertEqual(kor_vnm["container_core_t_est_annualized"], 24)
        self.assertEqual(kor_vnm["container_core_teu_est_annualized"], 2)

    def test_no_weight_anywhere_gives_no_teu_total(self):
        class NoWeight(FakeComtrade):
            def fetch(self, **kwargs):
                return [{**r, "netWgt": 0} for r in super().fetch(**kwargs)]
        totals = run(client=NoWeight(), tonnes_per_teu=10)["totals"]
        self.assertIsNone(totals["teu_est"])
        self.assertEqual(totals["teu_value_coverage"], 0)

    def test_zero_weight_means_not_reported(self):
        cells = tidy([row("410", "704", "X", "202601", "85", 5.0, kg=0)], reporter="410", flow="X")
        self.assertIsNone(cells[("704", "202601")]["85"]["kg"])

    def test_calls_stay_within_twelve_periods(self):
        client = FakeComtrade()
        run(client=client)
        self.assertTrue(all(n <= 12 for _, _, n in client.calls))
        # 2 reporters x 2 flows x 2 chunks, plus two further years for Vietnam's missing exports.
        self.assertEqual(len(client.calls), 2 * 2 * 2 + 2)


def hub(hub_id, calls, import_t=1.0):
    return {"id": hub_id, "metrics": {"container_port_calls": {"trailing_365d_mean": calls}, "container_import_t": {"trailing_365d_mean": import_t}}}


def hs6(reporter, code, usd, kg):
    return {"reporterCode": int(reporter), "cmdCode": code, "primaryValue": usd, "netWgt": kg}


class DensityTests(unittest.TestCase):
    def test_density_per_chapter_from_weighed_hs6_rows(self):
        rows = [hs6("410", "854231", 900.0, 1.0), hs6("410", "850440", 100.0, 9.0),  # 85: $1000 / 10 kg
                hs6("410", "390110", 50.0, 0), hs6("410", "390120", 50.0, 25.0),        # 39: half weighed -> 50 / 25
                hs6("410", "610910", 90.0, 0), hs6("410", "610990", 10.0, 1.0),        # 61: 10% weighed -> dropped
                hs6("156", "854231", 1.0, 1.0)]                                       # other reporter ignored
        self.assertEqual(value_density(rows, "410"), {"39": 2.0, "85": 100.0})

    def test_pooled_is_the_median_across_reporters(self):
        pooled = pooled_density({"KOR": {"usd_per_kg": {"85": 100.0}}, "JPN": {"usd_per_kg": {"85": 50.0, "39": 2.0}}, "CHN": {"usd_per_kg": {"85": 10.0}}})
        self.assertEqual(pooled, {"39": 2.0, "85": 50.0})

    def test_teu_from_density_when_aggregates_carry_no_weight(self):
        class Densities(FakeComtrade):
            def fetch(self, **kwargs):
                return [{**r, "netWgt": 0} for r in super().fetch(**kwargs)]

            def fetch_annual_hs6_exports(self, *, reporter, year):
                return [hs6(reporter, "850000", 3e9, 3e7), hs6(reporter, "390000", 5e8, 5e8)]  # $100/kg, $1/kg

        out = run(client=Densities(), tonnes_per_teu=10)
        kor_vnm = pair(out, "KOR", "VNM")
        # Monthly 85 $3e9 / 100 = 3e7 kg, 39 $5e8 / 1 = 5e8 kg -> 530,000 t a month, 6.36 Mt a year.
        self.assertEqual(kor_vnm["container_core_t_est_annualized"], 6_360_000)
        self.assertEqual(kor_vnm["container_core_teu_est_annualized"], 636_000)
        self.assertEqual(out["value_density"]["by_reporter"]["KOR"]["year"], TODAY.year - 1)
        # Taiwan never reports: its pairs use the pooled (median) densities.
        self.assertIsNotNone(pair(out, "TWN", "KOR")["container_core_teu_est_annualized"])

    def test_countries_without_own_weights_get_a_mirror_density(self):
        class Mirror(FakeComtrade):
            mirror_calls = []
            def fetch(self, **kwargs):
                return [{**r, "netWgt": 0} for r in super().fetch(**kwargs)]

            def fetch_annual_hs6_exports(self, *, reporter, year):
                return [] if reporter == "704" else [hs6(reporter, "850000", 3e9, 3e7)]  # Vietnam files no HS-6

            def fetch_annual_hs6_imports_from(self, *, reporters, partner, year):
                Mirror.mirror_calls.append((partner, tuple(reporters)))
                # Two partners' imports from it: $40/kg overall; Vietnam itself is not asked.
                return [{"reporterCode": int(r), "partnerCode": int(partner), "cmdCode": "850000", "primaryValue": 2e9, "netWgt": 5e7}
                        for r in reporters[:2]]

        out = run(client=Mirror(), tonnes_per_teu=10)
        by = out["value_density"]["by_reporter"]
        self.assertEqual((by["VNM"]["basis"], by["VNM"]["usd_per_kg"]), ("mirror_partner_imports", {"85": 40.0}))
        self.assertEqual(by["KOR"]["basis"], "reporter_exports")
        self.assertIn("TWN", by)  # never reports: mirrored too
        self.assertNotIn("704", dict(Mirror.mirror_calls)["704"])
        # Mirrored densities don't move the median of reporters' own.
        self.assertEqual(out["value_density"]["pooled_usd_per_kg"]["85"], 100.0)
        self.assertEqual(out["value_density"]["errors"], [])

    def test_a_unit_error_density_is_replaced_by_the_median(self):
        class Skewed(FakeComtrade):
            def fetch(self, **kwargs):
                return [{**r, "netWgt": 0} for r in super().fetch(**kwargs)]

            def fetch_annual_hs6_exports(self, *, reporter, year):
                per_kg = 0.001 if reporter == "410" else 100.0  # Korea's 85 is a unit error
                return [hs6(reporter, "850000", 1e6 * per_kg, 1e6)]

        out = run(client=Skewed(), tonnes_per_teu=10)
        self.assertEqual(out["value_density"]["outliers_replaced"][0]["reporter"], "KOR")
        kor_vnm = pair(out, "KOR", "VNM")
        # 85 at the median $100/kg: $3e9 / 100 = 30,000 t a month (plastics has no density -> scaled up by value).
        self.assertLess(kor_vnm["container_core_t_est_annualized"], 1_000_000)

    def test_densities_younger_than_a_year_are_reused_without_a_call(self):
        class Counting(FakeComtrade):
            annual_calls = 0
            def fetch_annual_hs6_exports(self, *, reporter, year):
                Counting.annual_calls += 1
                return [hs6(reporter, "850000", 1.0, 1.0)]
        first = run(client=Counting())
        calls = Counting.annual_calls
        run(client=Counting(), previous=first)
        self.assertEqual(Counting.annual_calls, calls)


class ObservedCheckTests(unittest.TestCase):
    @staticmethod
    def live(tonnes_per_day, days=365):
        return {"metric_histories": {"container": {"history": [{"date": f"d{i}", "value": tonnes_per_day} for i in range(days)]}}}

    def test_ratio_is_read_against_undisturbed_corridors(self):
        corridors = [{"id": "malacca", "container_core_teu_est": 1000}, {"id": "panama", "container_core_teu_est": 1000},
                     {"id": "gibraltar", "container_core_teu_est": 1000}, {"id": "bab_el_mandeb", "container_core_teu_est": 1000},
                     {"id": "hormuz", "container_core_teu_est": 1000}]
        # Model: 1000 TEU x 10 t = 10,000 t a year. Baselines observe 1.5x, 2x, 2.5x; Bab el-Mandeb 0.2x.
        live = {"malacca": self.live(15000 / 365), "panama": self.live(20000 / 365), "gibraltar": self.live(25000 / 365),
                "bab_el_mandeb": self.live(2000 / 365), "hormuz": self.live(1.0, days=100)}
        check = observed_check(corridors, live, 10, {"baseline_corridors": ["malacca", "panama", "gibraltar"]})
        self.assertEqual(check["baseline_ratio"], 2.0)
        rows = {r["id"]: r for r in check["corridors"]}
        self.assertEqual((rows["bab_el_mandeb"]["ratio"], rows["bab_el_mandeb"]["vs_baseline"]), (0.2, 0.1))
        self.assertNotIn("hormuz", rows)  # 100 days is not a year

    def test_nothing_without_observations_or_config(self):
        corridors = [{"id": "malacca", "container_core_teu_est": 1000}]
        self.assertIsNone(observed_check(corridors, None, 10, {"baseline_corridors": ["malacca"]}))
        self.assertIsNone(observed_check(corridors, {"malacca": self.live(1.0)}, 10, None))


class OutageTests(unittest.TestCase):
    """2026-12-23: Germany timed out and China->Germany vanished from the map."""

    class Flaky(FakeComtrade):
        """Fails a reporter's first ``times`` calls with a read timeout."""

        def __init__(self, reporter, times, silent=()):
            super().__init__()
            self.reporter, self.times, self.silent = reporter, times, set(silent)

        def fetch(self, *, reporter, partners, flow, periods):
            if reporter == self.reporter and self.times > 0:
                self.times -= 1
                raise TimeoutError("The read operation timed out")
            rows = super().fetch(reporter=reporter, partners=partners, flow=flow, periods=periods)
            return [r for r in rows if (reporter, flow) not in self.silent]

    def test_pair_survives_when_only_its_supplier_failed(self):
        # Vietnam's imports supply KOR->VNM (Korea reports no exports), then Vietnam fails.
        silent = {("410", "X")}
        good = run(client=self.Flaky("704", 0, silent))
        self.assertEqual(pair(good, "KOR", "VNM")["basis"], "mirror_destination_imports_cif")
        out = run(client=self.Flaky("704", 99, silent), previous=good)
        kept = pair(out, "KOR", "VNM")
        self.assertEqual(kept["status"], "stale_fallback")
        self.assertEqual(kept["container_core_usd"], pair(good, "KOR", "VNM")["container_core_usd"])
        self.assertEqual([e["id"] for e in out["errors"]], ["VNM"])

    def test_partner_data_that_reaches_further_still_wins(self):
        good = run()
        for p in good["pairs"]:
            p["period_to"] = "202601"
        out = run(client=self.Flaky("410", 99), previous=good)
        self.assertEqual((pair(out, "KOR", "VNM")["status"], pair(out, "KOR", "VNM")["basis"]), ("fresh", "mirror_destination_imports_cif"))

    def test_a_slow_spell_gets_a_second_go(self):
        out = run(client=self.Flaky("410", 3))  # all three tries of the first call
        self.assertEqual((out["status"], out["errors"]), ("fetched", []))
        self.assertEqual(pair(out, "KOR", "VNM")["basis"], "origin_exports_fob")


class BehindReporterTests(unittest.TestCase):
    """2026-12-23: Korea and France last reported December 2025; Morocco answered with nothing."""

    SHORT = {**SMALL, "lookback_months": 12}

    class Until(FakeComtrade):
        """Korea's declarations stop at ``last``; Vietnam declares nothing."""

        def __init__(self, last):
            super().__init__()
            self.last = last

        def fetch(self, *, reporter, partners, flow, periods):
            rows = super().fetch(reporter=reporter, partners=partners, flow=flow, periods=periods)
            return [r for r in rows if reporter == "410" and str(r["period"]) <= self.last]

    def test_a_lagging_reporter_is_read_a_year_further_back(self):
        out = pair(run(client=self.Until("202512"), config=self.SHORT), "KOR", "VNM")
        self.assertEqual((out["period_from"], out["period_to"], out["months_reported"]), ("202501", "202512", 12))

    def test_a_reporter_wholly_behind_the_lookback_stays(self):
        out = pair(run(client=self.Until("202511"), config=self.SHORT), "KOR", "VNM")
        self.assertEqual((out["status"], out["period_to"]), ("fresh", "202511"))

    def test_a_reporter_two_years_behind_gets_a_full_year_on_both_screens(self):
        # China: one month (202412) was left in the 24-month lookback and was multiplied by 12.
        for config in (self.SHORT, {**SMALL, "lookback_months": 24}):
            out = pair(run(client=self.Until("202412"), config=config), "KOR", "VNM")
            self.assertEqual((out["period_from"], out["period_to"], out["months_reported"]), ("202401", "202412", 12))

    def test_a_reporter_three_years_behind_gets_a_full_year(self):
        # Vietnam and Kenya: December 2023 was the last month within 36, and was multiplied by 12.
        for config in (self.SHORT, {**SMALL, "lookback_months": 24}):
            out = pair(run(client=self.Until("202312"), config=config), "KOR", "VNM")
            self.assertEqual((out["period_from"], out["period_to"], out["months_reported"]), ("202301", "202312", 12))

    def test_a_current_reporter_costs_no_extra_call(self):
        client = FakeComtrade()
        run(client=client, config=self.SHORT)
        self.assertEqual([c for c in client.calls if c[0] == "410"], [("410", "X", 12), ("410", "M", 12)])

    def test_an_empty_answer_keeps_last_figures_and_is_named(self):
        silent = OutageTests.Flaky("704", 0, silent={("410", "X"), ("410", "M")})
        good = run(config=self.SHORT)
        out = run(client=silent, config=self.SHORT, previous=good)
        self.assertEqual(pair(out, "KOR", "VNM")["container_core_usd"], pair(good, "KOR", "VNM")["container_core_usd"])
        self.assertEqual(pair(out, "KOR", "VNM")["status"], "stale_fallback")
        self.assertEqual([e["id"] for e in out["errors"]], ["KOR"])
        self.assertEqual(out["status"], "partial_with_fallback")


class SteadySideTests(unittest.TestCase):
    """2026-12-25: US October declarations moved Hong Kong->US from $57B to $0.7B in one run."""

    CONFIG = {**SMALL, "lookback_months": 12}

    class Sides(FakeComtrade):
        """Korea's exports and Vietnam's imports each stop at their own month."""

        def __init__(self, origin_to, dest_to, fail=()):
            super().__init__(fail)
            self.last = {"410": origin_to, "704": dest_to}

        def fetch(self, *, reporter, partners, flow, periods):
            rows = super().fetch(reporter=reporter, partners=partners, flow=flow, periods=periods)
            return [r for r in rows if str(r["period"]) <= self.last[reporter]]

    def side(self, client, previous=None, config=None):
        return pair(run(client=client, previous=previous, config=config or self.CONFIG), "KOR", "VNM")

    def test_a_month_newer_on_the_other_side_does_not_swap(self):
        good = run(client=self.Sides("202607", "202606"), config=self.CONFIG)
        self.assertEqual(pair(good, "KOR", "VNM")["basis"], "origin_exports_fob")
        newer = self.Sides("202607", "202608")
        self.assertEqual(self.side(newer)["basis"], "mirror_destination_imports_cif")  # no history: freshest
        kept = self.side(newer, good)
        self.assertEqual((kept["status"], kept["basis"], kept["period_to"]), ("fresh", "origin_exports_fob", "202607"))

    def test_the_mirror_side_is_kept_as_well(self):
        good = run(client=self.Sides("202606", "202607"), config=self.CONFIG)
        self.assertEqual(self.side(self.Sides("202608", "202607"), good)["basis"], "mirror_destination_imports_cif")

    def test_a_side_more_than_three_months_behind_is_dropped(self):
        good = run(client=self.Sides("202604", "202604"), config=self.CONFIG)
        for dest_to, basis in (("202607", "origin_exports_fob"), ("202608", "mirror_destination_imports_cif")):
            self.assertEqual(self.side(self.Sides("202604", dest_to), good)["basis"], basis, dest_to)

    def test_a_thin_side_is_not_kept(self):
        # One month against the partner's twelve: annualizing it is worse than a change of side.
        good = run(client=self.Sides("202608", "202607"), config=self.CONFIG)

        class Thin(self.Sides):
            def fetch(self, **kwargs):
                return [r for r in super().fetch(**kwargs) if kwargs["reporter"] != "410" or str(r["period"]) == "202608"]

        self.assertEqual(self.side(Thin("202608", "202608"), good)["basis"], "mirror_destination_imports_cif")

    def test_one_outage_does_not_swap_the_side(self):
        good = run(client=self.Sides("202607", "202606"), config=self.CONFIG)
        out = self.side(self.Sides("202607", "202608", fail=("410",)), good)
        self.assertEqual((out["status"], out["basis"]), ("stale_fallback", "origin_exports_fob"))

    def test_a_mirror_only_pair_never_uses_the_origin(self):
        config = {**self.CONFIG, "mirror_only_pairs": [{"origin": "KOR", "destination": "VNM"}]}
        client = self.Sides("202608", "202604")
        good = run(client=client, config=config)
        self.assertEqual(pair(good, "KOR", "VNM")["basis"], "mirror_destination_imports_cif")
        # A previous file on the other side does not hold it back; an outage keeps last figures.
        self.assertEqual(self.side(client, run(client=client, config=self.CONFIG), config)["basis"], "mirror_destination_imports_cif")
        out = self.side(self.Sides("202608", "202604", fail=("704",)), good, config)
        self.assertEqual((out["status"], out["basis"]), ("stale_fallback", "mirror_destination_imports_cif"))

    def test_hong_kong_to_the_us_is_read_from_the_us(self):
        config = json.loads((ROOT / "config" / "global_trade_mix.json").read_text(encoding="utf-8"))
        self.assertIn(("HKG", "USA"), {(p["origin"], p["destination"]) for p in config["mirror_only_pairs"]})


class ChapterClassTests(unittest.TestCase):
    def test_coffee_counts_as_container_cargo_on_both_screens(self):
        root = Path(__file__).resolve().parents[1] / "config"
        for name in ("global_trade_mix.json", "intra_asia_trade_mix.json"):
            classes = json.loads((root / name).read_text(encoding="utf-8"))["chapter_classes"]
            self.assertIn("09", classes["container_core"], name)
            chapters = [c for group in classes.values() for c in group]
            self.assertEqual(len(chapters), len(set(chapters)), name)


class TradeLaneTests(unittest.TestCase):
    GROUPS = [{"id": "east_asia", "name_ko": "동아시아", "members": ["CHN"]}, {"id": "europe", "name_ko": "유럽", "members": ["DEU"]},
              {"id": "north_america", "name_ko": "북미", "members": ["USA", "MEX"]}]
    LANES = {"lanes": [{"a": "CHN", "b": "DEU", "corridors": ["suez"]}, {"a": "MEX", "b": "USA", "corridors": [], "overland": True}]}

    def test_each_direction_separately_and_sea_only(self):
        pairs = [{"origin": "CHN", "destination": "DEU", "container_core_usd": 300, "container_core_teu_est_annualized": 30,
                  "legs": [{"a": "CHN", "b": "DEU", "share": 1.0}]},
                 {"origin": "DEU", "destination": "CHN", "container_core_usd": 100, "container_core_teu_est_annualized": 10,
                  "legs": [{"a": "CHN", "b": "DEU", "share": 1.0}]},
                 {"origin": "MEX", "destination": "USA", "container_core_usd": 500, "container_core_teu_est_annualized": 50,
                  "legs": [{"a": "MEX", "b": "USA", "share": 1.0}]}]
        out = trade_lanes(pairs, self.LANES, self.GROUPS)
        flows = {(f["from"], f["to"]): f for f in out["flows"]}
        self.assertEqual((flows[("east_asia", "europe")]["sea_usd"], flows[("europe", "east_asia")]["sea_usd"]), (300, 100))
        self.assertEqual(flows[("east_asia", "europe")]["sea_teu"], 30)
        # Mexico -> US is overland: in the total, not on the sea lane.
        na = flows[("north_america", "north_america")]
        self.assertEqual((na["usd"], na["sea_usd"]), (500, 0))
        self.assertEqual(flows[("east_asia", "europe")]["top_pairs"], [{"origin": "CHN", "destination": "DEU", "sea_usd": 300}])

    def test_no_groups_no_lanes(self):
        self.assertIsNone(trade_lanes([], self.LANES, None))


class ClosureTests(unittest.TestCase):
    LANES = {"corridors": [{"id": "taiwan_strait", "name_ko": "대만해협", "closure_detour": {"via_ko": "대만 동쪽", "waypoint": [122.6, 22.8]}},
                           {"id": "malacca", "name_ko": "말라카"}],
             "lanes": [{"a": "CHN_N", "b": "VNM", "corridors": ["taiwan_strait"], "closure_detours": {"taiwan_strait": {"no_alternative": False, "extra_nm": 384}}},
                       {"a": "CHN_S", "b": "VNM", "corridors": [], "closure_detours": {}},
                       {"a": "KOR", "b": "TWN", "corridors": ["taiwan_strait"], "closure_detours": {"taiwan_strait": {"no_alternative": True}}}]}

    def test_far_end_only_closure_lets_inside_ports_out_the_open_end(self):
        lanes = {"corridors": [{"id": "malacca", "name_ko": "말라카", "closure_detour": {
                     "via_ko": "순다", "restrictions": ["malacca"],
                     "inside_exit": {"waypoint": [95.0, 6.5], "via_ko": "북쪽 출구", "scenario_ko": "남쪽만"}}}],
                 "lanes": [{"a": "CHN_N", "b": "MYS_W", "corridors": ["malacca"],
                            "closure_detours": {"malacca": {"no_alternative": True, "inside_exit": {"distance_nm": 4138, "extra_nm": 1684}}}},
                           {"a": "MYS_W", "b": "NLD", "corridors": ["malacca"], "closure_detours": {"malacca": {"no_alternative": True}}}]}
        pairs = [{"origin": "CHN", "destination": "MYS", "container_core_usd": 300, "container_core_teu_est_annualized": 365_000,
                  "legs": [{"a": "CHN_N", "b": "MYS_W", "share": 1.0}]},
                 {"origin": "MYS", "destination": "NLD", "container_core_usd": 100, "container_core_teu_est_annualized": 0,
                  "legs": [{"a": "MYS_W", "b": "NLD", "share": 1.0}]}]
        malacca = corridor_closures(pairs, lanes, None)[0]
        self.assertEqual(malacca["stranded_usd"], 400)  # full closure: both inside
        part = malacca["far_end_only"]
        self.assertEqual((part["rerouted_usd"], part["avg_extra_nm"], part["still_stranded_usd"]), (300, 1684, 100))
        # 365,000 TEU x 1684 nm / (16 kn x 24) days / 365 / 0.8
        self.assertEqual(part["extra_capacity_teu"], round(365_000 * 1684 / 384 / 365 / 0.8))

    def test_detoured_legs_need_extra_slots_and_inside_ports_are_stranded(self):
        pairs = [
            {"origin": "CHN", "destination": "VNM", "container_core_usd": 100, "container_core_teu_est_annualized": 365_000,
             "legs": [{"a": "CHN_N", "b": "VNM", "share": 0.8}, {"a": "CHN_S", "b": "VNM", "share": 0.2}]},
            {"origin": "KOR", "destination": "TWN", "container_core_usd": 50, "container_core_teu_est_annualized": 1000,
             "legs": [{"a": "KOR", "b": "TWN", "share": 1.0}]},
        ]
        [closure] = corridor_closures(pairs, self.LANES, deployed_teu=5_000_000)
        # 292,000 TEU a year x 1 extra day (384 nm at 16 kn) / 365 / 0.8 = 1,000 TEU of slots.
        self.assertEqual((closure["affected_usd"], closure["affected_teu"], closure["stranded_usd"]), (80, 292_000, 50))
        self.assertEqual((closure["avg_extra_days"], closure["extra_capacity_teu"]), (1.0, 1000))
        self.assertEqual(closure["share_of_intra_asia_deployed_pct"], 0.02)

    def test_only_corridors_with_a_detour_get_a_closure(self):
        self.assertEqual([c["id"] for c in corridor_closures([], self.LANES, None)], ["taiwan_strait"])


class CompactTests(unittest.TestCase):
    def test_compact_chapters_round_trip(self):
        pair = {"origin": "KOR", "destination": "VNM", "top_container_chapters": [
            {"hs2": "85", "name_ko": "전기·전자기기", "usd": 10, "share_of_container_core": 0.5, "kg": None}]}
        compact = compact_chapters([pair])[0]
        self.assertEqual(compact["top_container_chapters"], [["85", 10, 0.5, None]])
        self.assertEqual(expand_chapters(compact, {"85": "전기·전자기기"}), pair)

    def test_compact_config_keeps_corridors_computed_and_names_once(self):
        out = run(config={**SMALL, "compact_chapters": True})
        Draft202012Validator(SCHEMA, format_checker=FormatChecker()).validate(out)
        self.assertIsInstance(pair(out, "KOR", "VNM")["top_container_chapters"][0], list)
        self.assertEqual(out["chapter_names_ko"]["85"], "전기·전자기기")
        taiwan = next(c for c in out["corridors"] if c["id"] == "taiwan_strait")
        self.assertEqual(taiwan["top_chapters"][0]["hs2"], "85")
        # A compact previous file still serves as fallback.
        again = run(config={**SMALL, "compact_chapters": True}, client=FakeComtrade(fail={"410"}), previous=out)
        Draft202012Validator(SCHEMA, format_checker=FormatChecker()).validate(again)


class RetryTests(unittest.TestCase):
    def _client(self, errors):
        class Flaky:
            calls = 0
            def fetch(self, **kwargs):
                Flaky.calls += 1
                if errors:
                    raise errors.pop(0)
                return ["ok"]
        return Flaky()

    def test_rate_limit_is_retried(self):
        waits = []
        client = self._client([urllib.error.HTTPError("u", 429, "Too Many", {}, None), TimeoutError()])
        self.assertEqual(fetch_with_retry(client, waits.append, reporter="410"), ["ok"])
        self.assertEqual(waits, [10, 30])

    def test_bad_request_fails_at_once(self):
        waits = []
        client = self._client([urllib.error.HTTPError("u", 400, "Bad", {}, None)])
        with self.assertRaises(urllib.error.HTTPError):
            fetch_with_retry(client, waits.append, reporter="410")
        self.assertEqual(waits, [])


class ChinaSplitTests(unittest.TestCase):
    # Shenzhen's tonnes are skewed (tiny imports); calls are what the split reads.
    MONITOR = {"hub_ports": [hub("shanghai", 40, 700), hub("ningbo", 30, 600), hub("qingdao", 10, 200), hub("shenzhen", 15, 30), hub("guangzhou", 5, 10)]}

    def test_share_comes_from_hub_port_calls(self):
        split = china_split(CONFIG, self.MONITOR)
        self.assertEqual(split["north_share"], {"exports": 0.8, "imports": 0.8})
        self.assertEqual(split["basis"]["exports"], "portwatch_hub_port_calls_365d")

    def test_missing_hubs_fall_back_to_the_configured_default(self):
        split = china_split(CONFIG, None)
        self.assertEqual(split["north_share"]["exports"], CONFIG["china_split"]["default_north_share"])
        self.assertEqual(split["basis"]["imports"], "config_default")

    def test_legs_fan_out_china_and_send_hong_kong_south(self):
        shares = node_shares(CONFIG, self.MONITOR)
        self.assertEqual(pair_legs("CHN", "VNM", shares), [{"a": "CHN_N", "b": "VNM", "share": 0.8}, {"a": "CHN_S", "b": "VNM", "share": 0.2}])
        self.assertEqual(pair_legs("KOR", "CHN", shares), [{"a": "KOR", "b": "CHN_N", "share": 0.8}, {"a": "KOR", "b": "CHN_S", "share": 0.2}])
        self.assertEqual(pair_legs("HKG", "CHN", shares), [{"a": "HKG", "b": "CHN_S", "share": 1.0}])

    def test_region_overrides_pick_the_coast_by_partner_region(self):
        config = {"node_splits": {"USA": {"nodes": {"USA_W": [], "USA_E": []}, "default": {"USA_W": 0.45, "USA_E": 0.55},
                                          "region_overrides": {"europe": {"USA_E": 1.0}, "asia": {"USA_W": 0.65, "USA_E": 0.35}}}}}
        shares = node_shares(config, None)
        self.assertEqual(shares["USA"]["basis"], "config_default")
        regions = {"DEU": "europe", "KOR": "asia", "BRA": "americas"}
        self.assertEqual(pair_legs("DEU", "USA", shares, regions), [{"a": "DEU", "b": "USA_E", "share": 1.0}])
        self.assertEqual([leg["b"] for leg in pair_legs("KOR", "USA", shares, regions)], ["USA_W", "USA_E"])
        self.assertEqual(pair_legs("BRA", "USA", shares, regions)[0], {"a": "BRA", "b": "USA_W", "share": 0.45})

    US_SPLIT = {"node_splits": {"USA": {"nodes": {"USA_W": ["la", "oak"], "USA_E": ["nyc"]}, "default": {"USA_W": 0.45, "USA_E": 0.55},
                                        "region_overrides": {"europe": {"USA_E": 1.0}, "asia": {"USA_W": 0.65, "USA_E": 0.35}}}}}

    def test_observed_split_tilts_region_overrides(self):
        shares = node_shares(self.US_SPLIT, {"hub_ports": [hub("la", 30), hub("oak", 10), hub("nyc", 60)]})
        usa = shares["USA"]
        self.assertEqual((usa["shares"], usa["basis"]), ({"USA_W": 0.4, "USA_E": 0.6}, "portwatch_hub_port_calls_365d"))
        # Asia leans West on top of the observation (0.4 * 0.65/0.45 vs 0.6 * 0.35/0.55), Europe stays all East.
        self.assertEqual(usa["region_overrides"]["asia"], {"USA_W": 0.6021, "USA_E": 0.3979})
        self.assertEqual(usa["region_overrides"]["europe"], {"USA_W": 0.0, "USA_E": 1.0})
        regions = {"DEU": "europe", "KOR": "asia", "BRA": "americas"}
        self.assertEqual(pair_legs("DEU", "USA", shares, regions), [{"a": "DEU", "b": "USA_E", "share": 1.0}])
        self.assertEqual(pair_legs("BRA", "USA", shares, regions)[0], {"a": "BRA", "b": "USA_W", "share": 0.4})

    def test_tonnes_metric_sums_imports_and_exports(self):
        config = {"node_splits": {"USA": {**self.US_SPLIT["node_splits"]["USA"], "metric": "container_tonnes"}}}
        tonnes = lambda i, imp, exp: {"id": i, "metrics": {"container_port_calls": {"trailing_365d_mean": 1.0},
                                                          "container_import_t": {"trailing_365d_mean": imp},
                                                          "container_export_t": {"trailing_365d_mean": exp}}}
        usa = node_shares(config, {"hub_ports": [tonnes("la", 300, 100), tonnes("oak", 50, 50), tonnes("nyc", 300, 200)]})["USA"]
        self.assertEqual((usa["shares"], usa["basis"]), ({"USA_W": 0.5, "USA_E": 0.5}, "portwatch_hub_container_tonnes_365d"))
        with self.assertRaises(ValueError):
            node_shares({"node_splits": {"USA": {**config["node_splits"]["USA"], "metric": "teu"}}}, {"hub_ports": []})

    def test_a_missing_hub_falls_back_to_the_default_split(self):
        # Oakland missing would shrink the West Coast: the default is used instead of a biased observation.
        shares = node_shares(self.US_SPLIT, {"hub_ports": [hub("la", 30), hub("nyc", 60)]})
        self.assertEqual(shares["USA"]["basis"], "config_default")
        self.assertEqual(shares["USA"]["region_overrides"]["asia"], {"USA_W": 0.65, "USA_E": 0.35})

    def test_corridor_counts_only_legs_that_cross_it(self):
        lanes = {"corridors": [{"id": "taiwan_strait", "name_ko": "대만해협"}],
                 "lanes": [{"a": "CHN_N", "b": "VNM", "corridors": ["taiwan_strait"]}, {"a": "CHN_S", "b": "VNM", "corridors": []},
                           {"a": "HKG", "b": "CHN_S", "corridors": [], "overland": True}]}
        pairs = [
            {"origin": "CHN", "destination": "VNM", "container_core_usd": 100, "container_core_teu_est_annualized": 50,
             "legs": [{"a": "CHN_N", "b": "VNM", "share": 0.8}, {"a": "CHN_S", "b": "VNM", "share": 0.2}], "top_container_chapters": []},
            {"origin": "HKG", "destination": "CHN", "container_core_usd": 500, "container_core_teu_est_annualized": 10,
             "legs": [{"a": "HKG", "b": "CHN_S", "share": 1.0}], "top_container_chapters": []},
        ]
        taiwan = corridor_exposure(pairs, lanes)[0]
        self.assertEqual((taiwan["container_core_usd"], taiwan["container_core_teu_est"], taiwan["pairs"]), (80, 40, 1))
        # Hong Kong <-> south China is overland: out of the denominator too.
        self.assertAlmostEqual(taiwan["share_of_intra_asia"], 80 / 100, places=4)


if __name__ == "__main__":
    unittest.main()
