import subprocess
import sys
import unittest
from datetime import date
from pathlib import Path

from macro_monitor.cpi.monthly import shift
from macro_monitor.cpi.release_evidence import build, unusual_items

REF = "2026-10"
RELEASE = date(2026, 11, 10)


def series(key, mom, missing=None):
    return {"id": key, "series_id": "CUSR0000" + key, "label_ko": key,
            "observations": [
                {"date": month, "data_status": "observed", "index": 100 if i < 0 else 100 + mom}
                for i in range(-37, 1) if (month := shift(REF, i)) != missing
            ]}


def gas(ref=REF, observed="2026-10-26", value=-5):
    return {"id": "eia_gasoline", "source_url": "https://www.eia.gov/",
            "observation": {"status": "observed", "reference_period": ref, "observed_on": observed,
                            "matched_weeks": 4, "prior_month_matched_weeks_pct": value}}


def compare(series_, watch=None, eia=lambda _: {}, food=None, previous=None):
    return build({"series": series_}, REF, release_date=RELEASE, watch=watch or {}, food=food or {},
                 eia=eia, rates=lambda _: [], previous=previous)


class ReleaseEvidenceTests(unittest.TestCase):
    def test_monthly_job_can_import_without_optional_research_dependencies(self):
        cli = Path(__file__).resolve().parents[1] / "build_us_cpi_release_evidence.py"
        completed = subprocess.run([sys.executable, "-S", "-B", str(cli), "--help"],
                                   capture_output=True, text=True, check=False)
        self.assertEqual(completed.returncode, 0, completed.stderr)

    def test_detects_both_directions_without_mover_rank_or_bridging_gap(self):
        s = [series("gasoline", -2), series("eggs", 2), series("airline_fares", 10, "2026-09")]
        self.assertEqual([r["direction"] for r in unusual_items({"series": s}, REF)], ["down", "up"])
        self.assertEqual(compare([series("motor_fuel", -2)])["unmapped_spike_ids"], ["motor_fuel"])

    def test_archive_reuses_existing_alert_id_and_survives_rotation(self):
        watch = {"briefing": {"target_reference_period": REF, "as_of_eastern": "2026-11-07",
                              "release_date": RELEASE.isoformat(), "alerts": [
                                  {"id": "gas-alert", "source_id": "eia_gasoline", "target_reference_period": REF}
                              ]}, "external_prices": [gas()]}
        output = compare([series("gasoline", -2)], watch)
        evidence = output["rows"][0]["external_evidence"]
        self.assertEqual(evidence["pre_release_alert_id"], "gas-alert")
        self.assertEqual(evidence["direction_check"], "same_direction")
        self.assertEqual(evidence["status"], "captured_before_release")
        self.assertEqual(compare([series("gasoline", -2)], previous=output), output)
        watch["briefing"]["as_of_eastern"] = "2026-11-10"  # unknown intraday timestamp
        evidence = compare([series("gasoline", 2)], watch, eia=lambda _: gas())["rows"][0]["external_evidence"]
        self.assertEqual(evidence["status"], "retrospective_latest_vintage")
        self.assertEqual(evidence["direction_check"], "opposite_direction")
        self.assertNotIn("pre_release_alert_id", evidence)

    def test_archive_can_be_read_after_briefing_moves_to_next_month(self):
        watch = {"briefing": {"target_reference_period": "2026-11"}, "pre_release_archive": {
            REF: {"eia_gasoline": {"first_alert": {"as_of_eastern": "2026-11-07",
                "release_date": RELEASE.isoformat(), "external_price": gas(), "alert_id": "original"}}}}}
        evidence = compare([series("gasoline", -2)], watch)["rows"][0]["external_evidence"]
        self.assertEqual(evidence["pre_release_alert_id"], "original")
        self.assertEqual(evidence["captured_on_eastern"], "2026-11-07")
        self.assertEqual(compare([series("gasoline", 0)], watch)["rows"], [])
        self.assertEqual(watch["pre_release_archive"][REF]["eia_gasoline"]["first_alert"]["alert_id"], "original")

    def test_ignores_later_month_and_labels_egg_quote_as_point_observation(self):
        out = compare([series("gasoline", -5)], eia=lambda _: gas(observed="2026-11-02"))
        self.assertEqual(out["rows"][0]["external_evidence"]["status"], "no_verified_external_evidence")
        food = {"external_prices": [{"id": "usda_shell_eggs", "source_url": "https://www.ams.usda.gov/",
                                     "observation": {"reference_date": "2026-10-18", "prior_reference_date": "2026-10-16",
                                                     "change_pct": 5}}]}
        evidence = compare([series("eggs", 4)], food=food)["rows"][0]["external_evidence"]
        self.assertEqual(evidence["status"], "individual_wholesale_quote_only")
        self.assertIsNone(evidence["direction_check"])
