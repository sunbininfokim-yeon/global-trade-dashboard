"""Suez/Bab el-Mandeb closure: where liner capacity comes from, month by month.

Extra TEU demand = each affected trade's deployed TEU times the engine's own
Cape detour increase (detour_comparison, a unit-free ratio). That demand is
met first by idle ships, then by new deliveries as they arrive; the rest is
pulled from donor trades in proportion to their deployed TEU (optionally
weighted toward intra-Asia). This is a transparent scenario, not a forecast:
deployed-TEU anchors are unverified public-commentary levels.
"""

from __future__ import annotations

import math
from typing import Any

CAPE_OPTION_ID = "cape_good_hope"


def _positive(value: Any, name: str) -> float:
    if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be a positive number")
    return float(value)


def _share(value: Any, name: str) -> float:
    if type(value) not in (int, float) or not 0 <= value <= 1:
        raise ValueError(f"{name} must be between 0 and 1")
    return float(value)


def container_teu_conversion(fleet: dict[str, Any], config: dict[str, Any]) -> dict[str, Any]:
    """World container fleet DWT / TEU, for showing a DWT figure in TEU too."""

    dwt = next(row["dwt"] for row in fleet["fleet_by_type"] if row["ship_type"] == "container")
    teu = _positive(config["container_fleet_teu"], "container_fleet_teu")
    return {
        "method_id": "fleet_dwt_per_teu_ratio_v1",
        "container_fleet_dwt": dwt,
        "container_fleet_dwt_as_of": fleet.get("as_of"),
        "container_fleet_teu": teu,
        "container_fleet_teu_status": config["status"],
        "dwt_per_teu": _positive(dwt, "container fleet dwt") / teu,
        # A different quantity: cargo weight per loaded box, for turning AIS
        # cargo tonnes into boxes. dwt_per_teu is vessel deadweight per slot.
        "cargo_tonnes_per_teu": _positive(config["cargo_tonnes_per_teu"], "cargo_tonnes_per_teu"),
        "cargo_tonnes_per_teu_note_ko": config["cargo_tonnes_per_teu_note_ko"],
        "warning_ko": (
            "세계 컨테이너 선대 DWT ÷ 선대 TEU로 환산한 참고값입니다. 화물 무게로 만든 "
            "DWT-equivalent를 바꾼 것이라 실제 투입 TEU보다 작게 나옵니다(컨테이너선은 무게보다 칸이 먼저 찹니다)."
        ),
    }


def _engine_increase_pct(routes: list[dict[str, Any]], route_id: str) -> float | None:
    route = next((row for row in routes if row["id"] == route_id), None)
    if route is None:
        return None
    options = route.get("operational_profile", {}).get("detour_comparison", {}).get("options", [])
    cape = next((row for row in options if row["id"] == CAPE_OPTION_ID), None)
    return cape.get("additional_required_dwt_pct") if cape else None


def _scenario_path(
    scenario: dict[str, Any], demand_teu: float, config: dict[str, Any], donors: list[dict[str, Any]],
) -> dict[str, Any]:
    factor = _share(scenario["demand_factor"], "demand_factor")
    weight = _positive(scenario["intra_asia_pull_weight"], "intra_asia_pull_weight")
    buffer_share = _share(scenario["delivery_buffer_share"], "delivery_buffer_share")
    idle = float(config["idle_fleet_teu"])
    monthly_delivery = float(config["monthly_delivery_teu"]) * buffer_share
    ramp = _positive(config["demand_ramp_months"], "demand_ramp_months")
    weighted = [(donor, donor["deployed_teu"] * (weight if donor.get("is_local") else 1.0)) for donor in donors]
    weight_total = sum(value for _, value in weighted)
    local = next(donor for donor in donors if donor.get("is_local"))
    local_weight = next(value for donor, value in weighted if donor is local)

    months = []
    for month in range(int(config["horizon_months"]) + 1):
        # Ships already at sea keep the old route; the gap builds over one ramp.
        gap = demand_teu * factor * min(1.0, month / ramp)
        idle_used = min(idle, gap)
        deliveries_used = min(monthly_delivery * month, gap - idle_used)
        pulled = gap - idle_used - deliveries_used
        local_pulled = pulled * local_weight / weight_total
        months.append({
            "month": month,
            "demand_gap_teu": gap,
            "idle_used_teu": idle_used,
            "deliveries_used_teu": deliveries_used,
            "pulled_from_other_trades_teu": pulled,
            "intra_asia_pulled_teu": local_pulled,
            "intra_asia_capacity_change_pct": -local_pulled / local["deployed_teu"] * 100.0,
            # Every donor's share of the pull, for the cascade map (sums to pulled).
            "pulled_by_donor_teu": {donor["id"]: pulled * value / weight_total for donor, value in weighted},
        })
    peak = max(months, key=lambda row: row["pulled_from_other_trades_teu"])
    recovered = next(
        (row["month"] for row in months if row["month"] > peak["month"] and row["pulled_from_other_trades_teu"] <= 1e-6),
        None,
    )
    return {
        "id": scenario["id"],
        "label_ko": scenario["label_ko"],
        "description_ko": scenario["description_ko"],
        "demand_factor": factor,
        "intra_asia_pull_weight": weight,
        "delivery_buffer_share": buffer_share,
        "peak_month": peak["month"],
        "peak_pulled_teu": peak["pulled_from_other_trades_teu"],
        "peak_intra_asia_pulled_teu": peak["intra_asia_pulled_teu"],
        "peak_intra_asia_capacity_change_pct": peak["intra_asia_capacity_change_pct"],
        "recovery_month": recovered,
        "months": months,
    }


def build_container_cascade(routes: list[dict[str, Any]], config: dict[str, Any]) -> dict[str, Any]:
    fleet_teu = _positive(config["container_fleet_teu"], "container_fleet_teu")
    idle = float(config["idle_fleet_teu"])
    trades = []
    for trade in config["affected_trades"]:
        deployed = _positive(trade["deployed_teu"], f"{trade['id']}.deployed_teu")
        if trade.get("engine_route_id"):
            pct = _engine_increase_pct(routes, trade["engine_route_id"])
            basis = "engine_detour_comparison"
        else:
            pct = trade.get("assumed_detour_increase_pct")
            basis = "config_assumption"
        if pct is None:
            raise ValueError(f"no Cape detour increase for {trade['id']}")
        trades.append({
            "id": trade["id"],
            "name_ko": trade["name_ko"],
            "deployed_teu": deployed,
            "detour_increase_pct": float(pct),
            "increase_basis": basis,
            "engine_route_id": trade.get("engine_route_id"),
            "assumption_note_ko": trade.get("assumption_note_ko"),
            "additional_teu": deployed * float(pct) / 100.0,
        })
    demand = sum(row["additional_teu"] for row in trades)

    donors = [dict(row) for row in config["donor_trades"]]
    if sum(1 for row in donors if row.get("is_local")) != 1:
        raise ValueError("exactly one donor trade must be marked is_local")
    residual = (
        fleet_teu - idle
        - sum(row["deployed_teu"] for row in trades)
        - sum(row["deployed_teu"] for row in donors)
    )
    if residual <= 0:
        raise ValueError("deployed TEU anchors exceed the container fleet")
    donors.append({**config["residual_donor"], "deployed_teu": residual, "is_residual": True})

    return {
        "method_id": "cape_detour_capacity_cascade_v1",
        "status": config["status"],
        "status_note_ko": config["status_note_ko"],
        "as_of": config["as_of"],
        "container_fleet_teu": fleet_teu,
        "idle_fleet_teu": idle,
        "monthly_delivery_teu": float(config["monthly_delivery_teu"]),
        "demand_ramp_months": config["demand_ramp_months"],
        "affected_trades": trades,
        "total_additional_teu": demand,
        "total_additional_share_of_fleet_pct": demand / fleet_teu * 100.0,
        "donor_trades": donors,
        "scenarios": [_scenario_path(row, demand, config, donors) for row in config["scenarios"]],
        "warning_ko": (
            "수에즈·바브엘만데브가 모두 막혀 희망봉으로 도는 경우의 시나리오입니다. 항로별 투입 TEU·유휴선·인도량은 "
            "원문 미확인 추정 앵커이고, 차출 배분은 가정입니다. 예측이나 관측값이 아닙니다."
        ),
    }
