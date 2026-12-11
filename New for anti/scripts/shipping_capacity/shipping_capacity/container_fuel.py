"""Extra bunker fuel a detour costs a container service, from EMSA MRV burn rates.

The FuelEU collector publishes, per reporting year, container ships' fuel per
day at sea as quantiles over ships (fueleu_market_v1.json, supply.<year>.
fuel_per_sea_day). MRV has no size column, so a route's vessel class picks a
quantile as its size proxy. Extra fuel = detour sea days x that burn rate.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

SHIP_TYPE = "Container ship"
WEEKLY_SAILINGS_PER_YEAR = 52
# Ultra-large box ships sit at the top of the per-day distribution.
SIZE_PROXY_QUANTILE = {"ulcv": "p90", "neo_panamax_container": "p75"}
DEFAULT_QUANTILE = "p75"
QUANTILES = ("p25", "p50", "p75", "p90")
# Route-catalog regions whose ports fall under EU ETS / FuelEU. A voyage between
# one of them and a non-EU port is "extra_eu" (half its emissions in scope).
EU_REGIONS = {"North Europe", "Mediterranean"}


def _finite_positive(value: Any) -> bool:
    return type(value) in (int, float) and math.isfinite(value) and value > 0


def load_container_fuel_profile(path: Path) -> dict[str, Any] | None:
    """Latest reporting year with container quantiles, or None if not published yet."""

    try:
        supply = json.loads(path.read_text(encoding="utf-8")).get("supply") or {}
    except (OSError, ValueError, AttributeError):
        return None
    for year in sorted(supply, reverse=True):
        row = ((supply[year] or {}).get("fuel_per_sea_day") or {}).get(SHIP_TYPE)
        if isinstance(row, dict) and all(_finite_positive(row.get(q)) for q in QUANTILES):
            return {
                "status": "emsa_mrv_ship_year_quantiles",
                "source_path": path.name,
                "reporting_year": int(year),
                "ships": row.get("ships"),
                **{q: float(row[q]) for q in QUANTILES},
            }
    return None


def detour_fuel(route: dict[str, Any], option: dict[str, Any], profile: dict[str, Any] | None) -> dict[str, Any] | None:
    days = option.get("additional_cycle_days_round_trip")
    if (
        profile is None
        or route.get("ship_type") != "container"
        or option.get("status") == "no_same_port_sea_detour"
        or not _finite_positive(days)
    ):
        return None
    quantile = SIZE_PROXY_QUANTILE.get(route.get("vessel_class"), DEFAULT_QUANTILE)
    low, high = profile["p50"], profile[quantile]
    eu_ends = sum(route.get(end) in EU_REGIONS for end in ("origin", "destination"))
    eu_scope = {0: None, 1: "extra_eu", 2: "intra_eu"}[eu_ends]
    return {
        "method_id": "mrv_fuel_per_sea_day_x_detour_days_v1",
        "fuel_profile_reporting_year": profile["reporting_year"],
        "size_proxy_quantile": quantile,
        "eu_regulation_scope": eu_scope,
        "extra_sea_days_round_trip": days,
        "fuel_per_sea_day_low": low,
        "fuel_per_sea_day_high": high,
        "extra_fuel_t_round_trip_low": days * low,
        "extra_fuel_t_round_trip_high": days * high,
        "extra_fuel_t_weekly_loop_year_low": days * low * WEEKLY_SAILINGS_PER_YEAR,
        "extra_fuel_t_weekly_loop_year_high": days * high * WEEKLY_SAILINGS_PER_YEAR,
        "warning_ko": (
            "EMSA MRV에 보고된 컨테이너선의 연간 연료 ÷ 해상일수 분포로 추정했습니다. 선박 크기 정보가 없어 "
            "대형선은 상위 분위로 근사합니다. 실제 평균 운항 속도(감속 포함)를 반영하며, 항만 체류 연료가 일부 섞여 "
            "다소 높게 나옵니다. 우회 시 증속하면 연료는 이보다 늘어납니다."
        ),
    }
