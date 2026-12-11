"""Detour extra fuel from the FuelEU collector's MRV container burn rates."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from shipping_capacity.container_fuel import detour_fuel, load_container_fuel_profile

QUANTS = {"ships": 2000, "unit": "t_fuel_per_sea_day", "p25": 30.0, "p50": 55.0, "p75": 90.0, "p90": 140.0}


def market(supply):
    directory = tempfile.mkdtemp()
    path = Path(directory) / "fueleu_market_v1.json"
    path.write_text(json.dumps({"supply": supply}), encoding="utf-8")
    return path


CAPE = {"status": "representative_sea_detour", "additional_cycle_days_round_trip": 17.2}
ULCV = {"ship_type": "container", "vessel_class": "ulcv"}


class ContainerFuelProfileTests(unittest.TestCase):
    def test_latest_year_with_container_quantiles_wins(self) -> None:
        path = market({
            "2024": {"fuel_per_sea_day": {"Container ship": {**QUANTS, "p50": 50.0}}},
            "2025": {"fuel_per_sea_day": {"Container ship": QUANTS}},
            "2026": {"fuel_per_sea_day": None},
        })
        profile = load_container_fuel_profile(path)
        self.assertEqual(profile["reporting_year"], 2025)
        self.assertEqual(profile["p50"], 55.0)

    def test_missing_or_broken_source_is_none_not_a_guess(self) -> None:
        self.assertIsNone(load_container_fuel_profile(market({"2025": {"by_ship_type": {}}})))
        self.assertIsNone(load_container_fuel_profile(market({"2025": {"fuel_per_sea_day": {"Container ship": {**QUANTS, "p90": None}}}})))
        self.assertIsNone(load_container_fuel_profile(Path(tempfile.mkdtemp()) / "absent.json"))


class DetourFuelTests(unittest.TestCase):
    def setUp(self) -> None:
        self.profile = load_container_fuel_profile(market({"2025": {"fuel_per_sea_day": {"Container ship": QUANTS}}}))

    def test_ulcv_uses_p50_to_p90_times_detour_days(self) -> None:
        fuel = detour_fuel(ULCV, CAPE, self.profile)
        self.assertEqual(fuel["size_proxy_quantile"], "p90")
        self.assertAlmostEqual(fuel["extra_fuel_t_round_trip_low"], 17.2 * 55.0)
        self.assertAlmostEqual(fuel["extra_fuel_t_round_trip_high"], 17.2 * 140.0)
        self.assertAlmostEqual(fuel["extra_fuel_t_weekly_loop_year_high"], 17.2 * 140.0 * 52)

    def test_smaller_class_uses_a_lower_quantile(self) -> None:
        fuel = detour_fuel({"ship_type": "container", "vessel_class": "neo_panamax_container"}, CAPE, self.profile)
        self.assertEqual(fuel["size_proxy_quantile"], "p75")
        self.assertAlmostEqual(fuel["fuel_per_sea_day_high"], 90.0)

    def test_no_fuel_figure_without_a_profile_detour_or_container(self) -> None:
        self.assertIsNone(detour_fuel(ULCV, CAPE, None))
        self.assertIsNone(detour_fuel({"ship_type": "tanker", "vessel_class": "vlcc"}, CAPE, self.profile))
        self.assertIsNone(detour_fuel(ULCV, {"status": "no_same_port_sea_detour", "additional_cycle_days_round_trip": None}, self.profile))

    def test_eu_scope_follows_route_ends(self) -> None:
        def scope(origin, destination):
            route = {**ULCV, "origin": origin, "destination": destination}
            return detour_fuel(route, CAPE, self.profile)["eu_regulation_scope"]
        self.assertEqual(scope("East Asia", "North Europe"), "extra_eu")
        self.assertEqual(scope("North Europe", "US East Coast"), "extra_eu")
        self.assertIsNone(scope("East Asia", "US East Coast"))


if __name__ == "__main__":
    unittest.main()
