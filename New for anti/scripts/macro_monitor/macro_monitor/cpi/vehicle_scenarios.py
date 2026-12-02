"""Rules for following CPI vehicle-price patterns, not forecasting them."""
from collections import Counter

from .monthly import shift

NEW, USED, PARTS, REPAIR, INS = AUTO = (
    "new_vehicles", "used_cars_and_trucks", "motor_vehicle_parts",
    "motor_vehicle_maintenance", "motor_vehicle_insurance",
)
PEERS = (USED, PARTS, REPAIR)
HORIZON = 3
RULES = {
    "vehicle_broadening_watch": {
        "label_ko": "신차 급등 · 상승 확산 주의",
        "trigger_ko": "신차가 자체 급등 기준을 넘었고 비교 3품목 중 동시 가속은 2개 미만.",
        "check_next": [USED, PARTS, REPAIR, NEW],
        "check_ko": "중고차·부품·수리비 중 2개 이상이 양수이면서 시작월까지의 3개월 평균을 웃도는지 확인.",
        "release_ko": "신차가 비상승이고 비교 3품목도 가속하지 않는 달이 두 달 연속이면 해제.",
    },
    "insurance_residual_watch": {
        "label_ko": "보험료에 남은 압력 후보",
        "trigger_ko": "자동차보험료가 급등했지만 차량가의 3개월 평균은 비상승이고 부품·수리비는 가속하지 않음.",
        "check_next": [INS, NEW, USED, REPAIR],
        "check_ko": "차량가가 비상승인 가운데 보험료가 시작월까지의 3개월 평균 아래로 2개월 연속 둔화하는지 확인.",
        "release_ko": "신차·수리비가 다시 급등하거나 신차·중고차가 함께 상승하면 잔류 해석을 해제.",
    },
    "ownership_cost_watch": {
        "label_ko": "보험료·수리비 동반 상승 · 말기 판단 보류",
        "trigger_ko": "보험료·수리비가 직전 3개월 평균을 넘어 함께 상승했고 둘 중 하나 이상이 자체 급등 기준 통과.",
        "check_next": [INS, REPAIR],
        "check_ko": "한 차례 더 두 품목 모두 양수이면서 시작월 직전의 3개월 평균을 웃도는지 확인.",
        "release_ko": "두 품목의 동반 가속이 두 달 연속 깨지면 해제.",
    },
}
STATES_KO = {
    "opened": "관찰 시작", "monitoring": "다음 발표 확인", "awaiting_data": "자료 결측 · 판단 보류",
    "observed": "확인 조합 관측", "invalidated": "관찰 해제", "expired_unconfirmed": "3개월 내 조합 미확인",
    "expired_insufficient_data": "3개월 내 관측 부족",
}
OBSERVED_KO = {
    "vehicle_broadening_watch": "중고차·부품·수리비 중 두 품목 이상에서 상승세 확산 조건 관측",
    "insurance_residual_watch": "차량가가 비상승인 가운데 보험료 둔화가 두 달 이어짐",
    "ownership_cost_watch": "보험료·수리비 동반 가속 재관측",
}


def complete(f):
    return all(all(f.get(k, {}).get(metric) is not None for metric in (
        "mom_pct", "positive_spike", "avg_3m_mom_pct", "prior_3m_mom_pct",
    )) for k in AUTO)


def starts(f, vehicle_state):
    """Use only the release and calendar months before it."""
    if not complete(f):
        return set()
    rising = lambda k: f[k]["mom_pct"] > max(0, f[k]["prior_3m_mom_pct"])
    signals = set()
    if f[NEW]["positive_spike"] and sum(rising(k) for k in PEERS) < 2:
        signals.add("vehicle_broadening_watch")
    if vehicle_state == "possible_residual_insurance_pressure":
        signals.add("insurance_residual_watch")
    if all(rising(k) for k in (INS, REPAIR)) and any(f[k]["positive_spike"] for k in (INS, REPAIR)):
        signals.add("ownership_cost_watch")
    return signals


def update(case, f, month):
    key = case["scenario_id"]
    mom = lambda k: f[k]["mom_pct"]
    values = case["baseline_mom_pct"]
    rising = lambda k: mom(k) > max(0, values[k])
    case["months_checked"] += 1
    case["last_checked_month"] = month
    if key == "vehicle_broadening_watch":
        breadth = sum(rising(k) for k in PEERS)
        met, clear = breadth >= 2, mom(NEW) <= 0 and breadth == 0
    elif key == "insurance_residual_watch":
        rebound = (f[NEW]["positive_spike"] or f[REPAIR]["positive_spike"]
                   or (mom(NEW) > 0 and mom(USED) > 0))
        if rebound:
            return "invalidated"
        clear = False
        cooling = mom(INS) < values[INS] and mom(NEW) <= 0 and mom(USED) <= 0
        case["cooling_streak"] = case["cooling_streak"] + 1 if cooling else 0
        met = case["cooling_streak"] >= 2
    else:
        met = all(rising(k) for k in (INS, REPAIR))
        clear = not met
    case["clear_streak"] = case["clear_streak"] + 1 if clear else 0
    if met:
        return "observed"
    if case["clear_streak"] >= 2:
        return "invalidated"
    return "monitoring"


def scan(timeline, ref):
    """Reconstruct one event per trigger episode from bounded release history."""
    active, finished = {}, []
    last_trigger = set()
    current_valid = False
    for month, f, vehicle_state in timeline:
        if month > ref:
            break
        valid = complete(f)
        if month == ref:
            current_valid = valid
        trigger = starts(f, vehicle_state)
        # Handle existing cases first, and don't reopen one on the same print.
        active_start = set(active)
        for key, case in list(active.items()):
            if valid:
                state = update(case, f, month)
            else:
                case["clear_streak"] = case["cooling_streak"] = 0
                case["missing_months"].append(month)
                state = "awaiting_data"
            if month == case["horizon_end_month"] and state in {"monitoring", "awaiting_data"}:
                state = "expired_insufficient_data" if case["missing_months"] else "expired_unconfirmed"
            case["status"] = state
            if state not in {"monitoring", "awaiting_data"}:
                finished.append({**active.pop(key), "ended_month": month})
        if not valid:  # A missing observation cannot re-arm a trigger.
            continue
        for key in RULES:
            if key not in trigger - last_trigger - active_start:
                continue
            metric = "prior_3m_mom_pct" if key == "ownership_cost_watch" else "avg_3m_mom_pct"
            active[key] = {"id": f"{key}:{month}", "scenario_id": key, "origin_month": month,
                           "status": "opened", "horizon_end_month": shift(month, HORIZON),
                           "baseline_mom_pct": {k: f[k][metric] for k in AUTO},
                           "origin_mom_pct": {k: f[k]["mom_pct"] for k in AUTO},
                           "months_checked": 0, "last_checked_month": None, "missing_months": [],
                           "clear_streak": 0, "cooling_streak": 0}
        last_trigger = trigger

    counts = {key: dict(sorted(Counter(c["status"] for c in finished if c["scenario_id"] == key).items()))
              for key in RULES}
    rows = list(active.values()) + [case for case in finished if case["ended_month"] == ref]
    return {"reference_period": ref, "basis": "BLS_seasonally_adjusted_MoM",
            "status": "evaluated" if current_valid else "insufficient_data",
            "horizon_months": HORIZON, "forecast_active": False,
            "cases": [{**{k: v for k, v in c.items() if k not in {"clear_streak", "cooling_streak"}},
                       **RULES[c["scenario_id"]],
                       "status_ko": OBSERVED_KO[c["scenario_id"]] if c["status"] == "observed"
                       else STATES_KO[c["status"]]} for c in rows],
            "closed_episode_counts": counts,
            "counts_basis": "latest_vintage_descriptive_no_control_group_not_forecast"}
