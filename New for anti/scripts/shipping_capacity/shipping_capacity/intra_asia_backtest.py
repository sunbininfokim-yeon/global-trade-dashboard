"""Backtest the liner-capacity cascade against the 2024 Red Sea diversion.

The cascade model (container_cascade.py) says that when the Cape detour pulls
ships off other trades, intra-Asia capacity dips by a few percent and recovers
within about a year. This checks that against what PortWatch saw from December
2023, when carriers began routing Asia-Europe services around the Cape:

* intra-Asia container port calls (KR, CN+HK, JP, TW, SEA-6; monthly sums), and
* container capacity through the Taiwan, Korea and Malacca straits.

Each month's year-on-year change has the pre-event drift removed (the mean
YoY of Jul-Nov 2023), so what is left is the change around the event, set
against each model scenario's path. Port calls are not TEU capacity and 2024
demand moved too (front-loading, China+1), so this tests direction, depth and
timing, not the exact number.

One-off historical artifact: writes intra_asia_backtest_v1.json.

    python -m shipping_capacity.intra_asia_backtest
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from shipping_capacity.portwatch import PORTWATCH_PORTS_QUERY_URL, PortWatchClient, _iso_date

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT.parents[1] / "public" / "data"
OUTPUT_PATH = DATA / "intra_asia_backtest_v1.json"
SNAPSHOT_PATH = DATA / "shipping_capacity_v1.json"
MONITOR_CONFIG_PATH = ROOT / "config" / "intra_asia_monitor.json"
SCHEMA_VERSION = "intra_asia_backtest_v1"

EVENT = {
    "id": "red_sea_2023",
    "name_ko": "2023~24년 홍해 사태 (희망봉 우회)",
    "start_month": "2023-12",
    "note_ko": "후티 반군 공격 이후 2023년 12월 중순부터 주요 선사가 아시아-유럽 서비스를 희망봉으로 돌렸습니다.",
}
BASELINE_MONTHS = ["2023-07", "2023-08", "2023-09", "2023-10", "2023-11"]
FIRST_MONTH, LAST_MONTH = "2022-07", "2025-06"
# Months after the start compared with the model. Stops at 12: from month 13
# the YoY base is itself inside the event, so the reading rebounds by itself.
HORIZON = 12
STRAITS = [
    {"id": "taiwan_strait", "name_ko": "대만 해협", "portname": "Taiwan Strait"},
    {"id": "korea_strait", "name_ko": "대한 해협", "portname": "Korea Strait"},
    {"id": "malacca", "name_ko": "말라카 해협", "portwatch_id": "chokepoint5"},
]
RECOVERED_WITHIN_PCT = 1.0
# Control: container port calls in the Americas, off the Red Sea detour. The
# drift-only method read the 2023 rebound from China's 2022 lockdowns (+9% YoY
# before the event) as trend; the gap to a control nets that and any
# PortWatch-wide change out (difference in differences).
CONTROL = {"id": "americas", "name_ko": "미주 (대조군)", "iso3_codes": ["USA", "CAN", "MEX", "BRA", "CHL", "COL", "PER", "ARG"]}


def month_index(month: str) -> int:
    year, mon = month.split("-")
    return int(year) * 12 + int(mon) - 1


def month_name(index: int) -> str:
    return f"{index // 12}-{index % 12 + 1:02d}"


def months_between(first: str, last: str) -> list[str]:
    return [month_name(i) for i in range(month_index(first), month_index(last) + 1)]


class PortMonthlyClient:
    """Monthly sums of container port calls for a country group (PortWatch ports layer)."""

    def __init__(self, timeout_seconds: int = 60) -> None:
        self.timeout_seconds = timeout_seconds

    def fetch_monthly(self, iso3_codes: list[str], first_year: int, last_year: int) -> dict[str, float]:
        if not all(code.isalpha() and len(code) == 3 for code in iso3_codes):
            raise ValueError("ISO3 codes only")
        params = {
            "where": "ISO3 IN (" + ",".join(f"'{c}'" for c in iso3_codes) + f") AND year >= {int(first_year)} AND year <= {int(last_year)}",
            "outStatistics": json.dumps([
                {"statisticType": "sum", "onStatisticField": "portcalls_container", "outStatisticFieldName": "calls"},
                {"statisticType": "count", "onStatisticField": "portcalls_container", "outStatisticFieldName": "rows"},
            ]),
            "groupByFieldsForStatistics": "year,month",
            "returnGeometry": "false",
            "f": "json",
        }
        request = urllib.request.Request(PORTWATCH_PORTS_QUERY_URL + "?" + urllib.parse.urlencode(params),
                                         headers={"User-Agent": "global-trade-dashboard/1.0"})
        with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
            payload = json.load(response)
        if "error" in payload:
            raise RuntimeError(f"PortWatch ports API error (year/month grouping): {payload['error']}")
        out = {}
        for feature in payload.get("features", []):
            row = feature.get("attributes") or {}
            if isinstance(row.get("year"), (int, float)) and isinstance(row.get("month"), (int, float)) and isinstance(row.get("calls"), (int, float)):
                out[f"{int(row['year'])}-{int(row['month']):02d}"] = float(row["calls"])
        if not out:
            raise RuntimeError("PortWatch returned no monthly port-call sums")
        return out


def monthly_from_daily(rows: list[dict[str, Any]], field: str) -> dict[str, float]:
    """Monthly sums from daily rows, complete months only (every day present)."""

    sums: dict[str, float] = {}
    days: dict[str, int] = {}
    for row in rows:
        day = _iso_date(row.get("date"))
        value = row.get(field)
        if day is None or isinstance(value, bool) or not isinstance(value, (int, float)):
            continue
        key = day[:7]
        sums[key] = sums.get(key, 0.0) + float(value)
        days[key] = days.get(key, 0) + 1
    out = {}
    for key, total in sums.items():
        year, mon = map(int, key.split("-"))
        length = (date(year + mon // 12, mon % 12 + 1, 1) - date(year, mon, 1)).days
        if days[key] == length:
            out[key] = total
    return out


def yoy_by_month(monthly: dict[str, float]) -> dict[str, float]:
    out = {}
    for month in months_between(month_name(month_index(FIRST_MONTH) + 12), LAST_MONTH):
        prior = monthly.get(month_name(month_index(month) - 12))
        if month in monthly and prior:
            out[month] = (monthly[month] / prior - 1) * 100
    return out


def excess_path(monthly: dict[str, float], control: dict[str, float] | None = None) -> dict[str, Any]:
    """YoY by month, the pre-event drift, and YoY minus drift from the start month.

    With a control, YoY is first taken relative to the control's YoY in the
    same month, so the drift and the excess are of the gap (difference in
    differences).
    """

    yoy = yoy_by_month(monthly)
    if control is not None:
        control_yoy = yoy_by_month(control)
        yoy = {m: v - control_yoy[m] for m, v in yoy.items() if m in control_yoy}
    base = [yoy[m] for m in BASELINE_MONTHS if m in yoy]
    if len(base) < 3:
        raise RuntimeError(f"pre-event baseline has {len(base)} of {len(BASELINE_MONTHS)} months")
    drift = sum(base) / len(base)
    start = month_index(EVENT["start_month"])
    path = []
    for k in range(HORIZON + 1):
        month = month_name(start + k)
        path.append({"month_after": k, "month": month,
                     "yoy_pct": round(yoy[month], 2) if month in yoy else None,
                     "excess_pct": round(yoy[month] - drift, 2) if month in yoy else None})
    return {"baseline_drift_pct": round(drift, 2), "path": path}


def summarize(path: list[dict[str, Any]]) -> dict[str, Any]:
    points = [p for p in path if p["excess_pct"] is not None]
    if not points:
        return {"trough_pct": None, "trough_month_after": None, "recovered_month_after": None}
    trough = min(points, key=lambda p: p["excess_pct"])
    recovered = next((p["month_after"] for p in points
                      if p["month_after"] > trough["month_after"] and p["excess_pct"] >= -RECOVERED_WITHIN_PCT), None)
    return {"trough_pct": trough["excess_pct"], "trough_month_after": trough["month_after"], "recovered_month_after": recovered}


def compare(observed: list[dict[str, Any]], scenarios: list[dict[str, Any]], months: int = 12) -> list[dict[str, Any]]:
    """RMSE between the observed excess path and each scenario, first ``months`` months."""

    out = []
    for scenario in scenarios:
        model = {int(m["month"]): m["intra_asia_capacity_change_pct"] for m in scenario.get("months", [])}
        pairs = [(p["excess_pct"], model[p["month_after"]]) for p in observed
                 if p["excess_pct"] is not None and p["month_after"] in model and 1 <= p["month_after"] <= months]
        rmse = math.sqrt(sum((o - m) ** 2 for o, m in pairs) / len(pairs)) if pairs else None
        out.append({"scenario_id": scenario["id"], "label_ko": scenario.get("label_ko"),
                    "peak_pct": scenario.get("peak_intra_asia_capacity_change_pct"),
                    "peak_month_after": scenario.get("peak_month"), "recovery_month_after": scenario.get("recovery_month"),
                    "rmse_pct_points": round(rmse, 2) if rmse is not None else None, "months_compared": len(pairs)})
    return out


def build(port_client: Any, strait_client: Any, groups: list[dict[str, Any]], scenarios: list[dict[str, Any]],
          now: datetime | None = None) -> dict[str, Any]:
    first_year, last_year = int(FIRST_MONTH[:4]), int(LAST_MONTH[:4])
    series, errors = [], []
    try:
        control = port_client.fetch_monthly(CONTROL["iso3_codes"], first_year, last_year)
    except Exception as exc:
        control = None
        errors.append({"id": CONTROL["id"], "error": str(exc)[:300]})
    total: dict[str, float] = {}
    for group in groups:
        try:
            monthly = port_client.fetch_monthly(group["iso3_codes"], first_year, last_year)
            for month, value in monthly.items():
                total[month] = total.get(month, 0.0) + value
            series.append({"id": group["id"], "name_ko": group["name_ko"], "kind": "port_calls", **excess_path(monthly)})
        except Exception as exc:
            errors.append({"id": group["id"], "error": str(exc)[:300]})
    if len(series) != len(groups):
        # The intra-Asia total needs every group, or it is a different total.
        total = {}
    for strait in STRAITS:
        try:
            portwatch_id = strait.get("portwatch_id")
            if not portwatch_id:
                payload = strait_client._fetch_page({"where": f"portname = '{strait['portname']}'", "outFields": "portid,portname",
                                                     "returnDistinctValues": "true", "returnGeometry": "false"})
                ids = {(f.get("attributes") or {}).get("portid") for f in payload.get("features", [])}
                if len(ids) != 1:
                    raise RuntimeError(f"{strait['portname']!r} matched {len(ids)} chokepoints")
                portwatch_id = ids.pop()
            days_back = (datetime.now(timezone.utc).date() - date(first_year, int(FIRST_MONTH[5:]), 1)).days + 40
            rows = strait_client.fetch_series(portwatch_id, record_count=days_back)
            monthly = monthly_from_daily(rows, "capacity_container")
            series.append({"id": strait["id"], "name_ko": strait["name_ko"], "kind": "strait_container_capacity", **excess_path(monthly)})
        except Exception as exc:
            errors.append({"id": strait["id"], "error": str(exc)[:300]})
    if not series:
        raise RuntimeError(f"no backtest series could be built: {errors}")
    headline = None
    drift_only = None
    if total:
        # Headline: difference in differences against the control when it came
        # in; the drift-only reading stays alongside for transparency.
        drift_only = {"method": "drift_only", **excess_path(total)}
        drift_only["summary"] = summarize(drift_only["path"])
        drift_only["model_comparison"] = compare(drift_only["path"], scenarios)
        if control:
            headline = {"id": "intra_asia_total", "name_ko": "역내 아시아 컨테이너 기항 합계", "kind": "port_calls",
                        "method": "difference_in_differences", "control": CONTROL, **excess_path(total, control)}
            headline["summary"] = summarize(headline["path"])
            headline["model_comparison"] = compare(headline["path"], scenarios)
        else:
            headline = {"id": "intra_asia_total", "name_ko": "역내 아시아 컨테이너 기항 합계", "kind": "port_calls", "control": None, **drift_only}
    for entry in series:
        entry["summary"] = summarize(entry["path"])
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": (now or datetime.now(timezone.utc)).isoformat(),
        "event": EVENT,
        "baseline_months": BASELINE_MONTHS,
        "method_ko": ("역내 아시아의 월별 전년 대비 변화를 같은 달 미주(홍해 우회와 무관한 대조군)의 전년 대비와 비교하고, "
                      "그 차이에서 사건 직전(2023년 7~11월) 평균 차이를 뺀 값을 사건 영향으로 봅니다(이중차분). "
                      "2022년 중국 봉쇄로 낮아진 기준(2023년 전년 대비 +9%)이나 PortWatch 전체의 집계 변화가 상쇄됩니다. "
                      "기항 횟수는 TEU 선복이 아니고 2024년 수요 변화(선적 앞당기기, 중국+1)는 지역마다 다를 수 있어, 방향·깊이·시점을 보는 검증입니다."),
        "headline": headline,
        "drift_only": drift_only,
        "series": series,
        "errors": errors,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    args = parser.parse_args(argv)
    groups = json.loads(MONITOR_CONFIG_PATH.read_text(encoding="utf-8"))["port_groups"]
    scenarios = (json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8")).get("container_cascade") or {}).get("scenarios") or []
    try:
        payload = build(PortMonthlyClient(), PortWatchClient(), groups, scenarios)
    except RuntimeError as exc:
        print(f"::error::{exc}", file=sys.stderr)
        return 1
    args.output.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    head = payload["headline"]
    print(f"wrote {args.output}: {len(payload['series'])} series, headline={'yes' if head else 'no'}")
    if head:
        print("intra-Asia:", head["summary"], [(c["scenario_id"], c["rmse_pct_points"]) for c in head["model_comparison"]])
    for entry in payload["series"]:
        print(entry["id"], "drift", entry["baseline_drift_pct"], entry["summary"])
    for error in payload["errors"]:
        print(f"::warning::{error['id']}: {error['error']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
