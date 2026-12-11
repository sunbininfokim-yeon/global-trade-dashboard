"""Red Sea closure liner-capacity cascade and the container DWT->TEU ratio."""

from __future__ import annotations

import copy
import json
import unittest
from pathlib import Path

from shipping_capacity.container_cascade import build_container_cascade, container_teu_conversion

CONFIG = json.loads(
    (Path(__file__).resolve().parents[1] / "config" / "container_cascade.json").read_text(encoding="utf-8")
)


def route(route_id, pct):
    return {
        "id": route_id,
        "operational_profile": {"detour_comparison": {"options": [
            {"id": "malacca", "additional_required_dwt_pct": 4.0},
            {"id": "cape_good_hope", "additional_required_dwt_pct": pct},
        ]}},
    }


ROUTES = [route("asia_north_europe_container", 26.5), route("asia_mediterranean_container", 32.2)]


class ContainerTeuConversionTests(unittest.TestCase):
    def test_ratio_is_fleet_dwt_over_fleet_teu(self) -> None:
        fleet = {"as_of": "2026-01-01", "fleet_by_type": [{"ship_type": "container", "dwt": 340_000_000}]}
        result = container_teu_conversion(fleet, {
            "container_fleet_teu": 34_000_000, "status": "x",
            "cargo_tonnes_per_teu": 10, "cargo_tonnes_per_teu_note_ko": "n",
        })
        self.assertAlmostEqual(result["dwt_per_teu"], 10.0)
        self.assertEqual(result["cargo_tonnes_per_teu"], 10)
        self.assertIn("작게", result["warning_ko"])


class ContainerCascadeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.cascade = build_container_cascade(ROUTES, CONFIG)
        self.by_id = {row["id"]: row for row in self.cascade["scenarios"]}

    def test_demand_uses_the_engine_cape_ratio_not_other_detours(self) -> None:
        trades = {row["id"]: row for row in self.cascade["affected_trades"]}
        self.assertEqual(trades["asia_north_europe"]["detour_increase_pct"], 26.5)
        self.assertEqual(trades["asia_north_europe"]["increase_basis"], "engine_detour_comparison")
        self.assertEqual(trades["other_suez_dependent"]["increase_basis"], "config_assumption")
        self.assertAlmostEqual(
            self.cascade["total_additional_teu"],
            sum(row["additional_teu"] for row in self.cascade["affected_trades"]),
        )

    def test_residual_donor_closes_the_fleet(self) -> None:
        deployed = sum(row["deployed_teu"] for row in self.cascade["affected_trades"]) + sum(
            row["deployed_teu"] for row in self.cascade["donor_trades"]
        )
        self.assertAlmostEqual(deployed + CONFIG["idle_fleet_teu"], CONFIG["container_fleet_teu"])

    def test_gap_is_met_by_idle_then_deliveries_then_pulled(self) -> None:
        months = self.by_id["base"]["months"]
        self.assertEqual(months[0]["demand_gap_teu"], 0)
        self.assertEqual(months[0]["pulled_from_other_trades_teu"], 0)
        for row in months:
            self.assertAlmostEqual(
                row["idle_used_teu"] + row["deliveries_used_teu"] + row["pulled_from_other_trades_teu"],
                row["demand_gap_teu"],
            )
            self.assertLessEqual(row["idle_used_teu"], CONFIG["idle_fleet_teu"])
        pulled = [row["pulled_from_other_trades_teu"] for row in months]
        peak = pulled.index(max(pulled))
        self.assertEqual(peak, CONFIG["demand_ramp_months"])
        self.assertEqual(pulled[peak:], sorted(pulled[peak:], reverse=True))

    def test_stress_hits_intra_asia_harder_and_recovers_later(self) -> None:
        mild, base, stress = self.by_id["mild"], self.by_id["base"], self.by_id["stress"]
        self.assertGreater(mild["peak_intra_asia_capacity_change_pct"], base["peak_intra_asia_capacity_change_pct"])
        self.assertGreater(base["peak_intra_asia_capacity_change_pct"], stress["peak_intra_asia_capacity_change_pct"])
        self.assertLess(mild["recovery_month"], base["recovery_month"])
        self.assertTrue(stress["recovery_month"] is None or stress["recovery_month"] > base["recovery_month"])

    def test_pro_rata_share_matches_deployed_share(self) -> None:
        base = self.by_id["base"]
        donors = self.cascade["donor_trades"]
        local = next(row for row in donors if row.get("is_local"))
        share = local["deployed_teu"] / sum(row["deployed_teu"] for row in donors)
        self.assertAlmostEqual(base["peak_intra_asia_pulled_teu"], base["peak_pulled_teu"] * share)

    def test_pull_by_donor_adds_up_and_matches_the_local_share(self) -> None:
        for month in self.by_id["stress"]["months"]:
            by_donor = month["pulled_by_donor_teu"]
            self.assertAlmostEqual(sum(by_donor.values()), month["pulled_from_other_trades_teu"])
            self.assertAlmostEqual(by_donor["intra_asia"], month["intra_asia_pulled_teu"])
        self.assertEqual(set(self.by_id["base"]["months"][2]["pulled_by_donor_teu"]), {"transpacific", "intra_asia", "other_trades"})

    def test_bad_anchors_fail_loudly(self) -> None:
        oversized = copy.deepcopy(CONFIG)
        oversized["donor_trades"][0]["deployed_teu"] = CONFIG["container_fleet_teu"]
        with self.assertRaisesRegex(ValueError, "exceed"):
            build_container_cascade(ROUTES, oversized)
        with self.assertRaisesRegex(ValueError, "no Cape detour"):
            build_container_cascade([route("asia_north_europe_container", 26.5)], CONFIG)


if __name__ == "__main__":
    unittest.main()
