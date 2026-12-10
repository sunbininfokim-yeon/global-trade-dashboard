"""Cape detour impact on a weekly container loop, counted in ships and class TEU."""

from __future__ import annotations

import unittest

from shipping_capacity.engine import route_operational_profile, weekly_service_loop
from shipping_capacity.route_alternatives import service_detour_comparison


def container_route(**overrides):
    route = {
        "id": "test_container",
        "ship_type": "container",
        "reference_size": {"teu_min": 18000, "teu_max": 24000},
        "distance_nm_one_way": 10500,
        "speed_knots": 17.0,
        "port_days_round_trip": 10,
        "chokepoints": [
            {
                "id": "suez",
                "exposure_share": 0.95,
                "reroute_available": True,
                "reroute_extra_nm_one_way": 3500,
                "reroute_receiver_id": "cape_good_hope",
            },
            {
                "id": "bab_el_mandeb",
                "exposure_share": 0.95,
                "reroute_available": True,
                "reroute_extra_nm_one_way": 3500,
                "reroute_receiver_id": "cape_good_hope",
            },
        ],
    }
    route.update(overrides)
    return route


class WeeklyServiceLoopTests(unittest.TestCase):
    def test_cape_detour_adds_whole_ships_and_class_teu(self) -> None:
        suez = route_operational_profile(container_route())["chokepoint_alternatives"][0]
        loop = suez["weekly_service_loop"]
        # 61.47-day loop -> 9 ships; 78.63-day Cape loop -> 12 ships.
        self.assertEqual(loop["baseline_ships"], 9)
        self.assertEqual(loop["rerouted_ships"], 12)
        self.assertEqual(loop["additional_ships"], 3)
        self.assertEqual(loop["additional_nominal_teu_min"], 3 * 18000)
        self.assertEqual(loop["additional_nominal_teu_max"], 3 * 24000)
        # Same 9 ships on the Cape loop sail every 78.63 / 9 days, not 7.
        expected = 7.0 / (suez["rerouted_cycle_days"] / 9)
        self.assertAlmostEqual(loop["fixed_fleet_weekly_capacity_retention"], expected)
        self.assertAlmostEqual(loop["fixed_fleet_weekly_teu_max"], 24000 * expected)
        self.assertLess(loop["fixed_fleet_weekly_capacity_change_pct"], 0)

    def test_exact_multiple_of_a_week_does_not_round_up_a_ship(self) -> None:
        loop = weekly_service_loop(container_route(), 70.0, 84.0)
        self.assertEqual(loop["baseline_ships"], 10)
        self.assertEqual(loop["rerouted_ships"], 12)

    def test_only_container_routes_with_teu_class_and_open_detour(self) -> None:
        self.assertIsNone(weekly_service_loop(container_route(ship_type="tanker"), 60.0, 80.0))
        self.assertIsNone(
            weekly_service_loop(container_route(reference_size={"dwt_min": 1, "dwt_max": 2}), 60.0, 80.0)
        )
        self.assertIsNone(weekly_service_loop(container_route(), 60.0, None))
        closed = container_route()
        closed["chokepoints"][0]["reroute_available"] = False
        alternative = route_operational_profile(closed)["chokepoint_alternatives"][0]
        self.assertIsNone(alternative["weekly_service_loop"])

    def test_shared_cape_option_carries_one_loop_for_both_gates(self) -> None:
        profile = route_operational_profile(container_route())
        comparison = service_detour_comparison(
            profile, {"baseline_required_dwt": 1_000_000.0}, "observed_bilateral_sea_weight"
        )
        cape = [option for option in comparison["options"] if option["id"] == "cape_good_hope"]
        self.assertEqual(len(cape), 1)
        self.assertEqual(cape[0]["bypassed_chokepoint_ids"], ["suez", "bab_el_mandeb"])
        self.assertEqual(cape[0]["weekly_service_loop"]["additional_ships"], 3)


if __name__ == "__main__":
    unittest.main()
