"""Observed traffic under real disruptions, by ship type (봉쇄 시뮬레이터 ⑤ 시나리오 근거).

The simulator's scenarios come in three kinds -- full stop, operating limits,
war risk -- and each needs an intensity. Rather than guess, this measures what
PortWatch saw during past events: estimated trade tonnes per day through the
chokepoint in the event window over the same metric in a calm baseline window,
for container, dry bulk and tanker ships separately.

War risk is paired with the insurance market's Joint War Committee listing
(shipping_insurance_v1.json): "after the area was listed, traffic ran at x%".

    python -m shipping_capacity.chokepoint_regimes           # PortWatch -> JSON
    python -m shipping_capacity.chokepoint_regimes --rows f  # from saved rows
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUTPUT_PATH = ROOT.parents[1] / "public" / "data" / "chokepoint_regimes_v1.json"
SCHEMA_VERSION = "chokepoint_regimes_v1"
PORTWATCH_IDS = {
    "suez": "chokepoint1", "panama": "chokepoint2", "bosporus": "chokepoint3",
    "bab_el_mandeb": "chokepoint4", "malacca": "chokepoint5", "hormuz": "chokepoint6",
    "gibraltar": "chokepoint8",
}
SHIP_FIELDS = {"container": "capacity_container", "dry_bulk": "capacity_dry_bulk", "tanker": "capacity_tanker"}
MIN_DAYS = 0.6   # share of calendar days a window must have observations for

# Each event: which corridors, the event window, a calm baseline window before it.
# "recent" windows are filled in at run time (last 365 days to the latest date).
EVENTS = [
    {
        "id": "ever_given", "kind": "closure", "name_ko": "에버기븐 좌초 (수에즈 전면 중단)",
        "corridors": ["suez"], "event": ["2021-03-24", "2021-03-28"], "baseline": ["2021-02-01", "2021-03-15"],
        "days_typical": 6,
        "note_ko": "2021-03-23 좌초, 03-29 부양. 운하가 물리적으로 막힌 기간.",
    },
    {
        "id": "panama_drought", "kind": "restriction", "name_ko": "파나마 가뭄 (통항·흘수 제한)",
        "corridors": ["panama"], "event": ["2023-11-01", "2024-02-29"], "baseline": ["2022-01-01", "2022-12-31"],
        "days_typical": 300,
        "note_ko": "가툰호 수위 저하로 하루 통항 슬롯과 흘수를 줄인 기간(가장 심했던 2023-11~2024-02).",
    },
    {
        "id": "red_sea", "kind": "war", "name_ko": "홍해 위기 (후티 공격, 전쟁위험 지정)",
        "corridors": ["bab_el_mandeb", "suez"], "event": "recent", "baseline": ["2023-01-01", "2023-10-31"],
        "days_typical": 365, "jwc_area": "red_sea",
        "note_ko": "2023-11 이후 상선 공격. 보험시장 전쟁위험 지정 해역(홍해·아덴만).",
    },
    {
        "id": "hormuz_listed", "kind": "war", "name_ko": "호르무즈 (최근 1년 관측)",
        "corridors": ["hormuz"], "event": "recent", "baseline": ["2023-01-01", "2023-10-31"],
        "days_typical": 90, "jwc_area": "gulf_hormuz",
        "note_ko": "보험시장 전쟁위험 지정 해역(2019년부터). 최근 1년 통항을 2023년 평온기와 비교한 값.",
    },
    {
        "id": "black_sea_war", "kind": "war", "name_ko": "흑해 전쟁 (보스포루스)",
        "corridors": ["bosporus"], "event": ["2022-03-01", "2022-07-31"], "baseline": ["2021-01-01", "2021-12-31"],
        "days_typical": 150, "jwc_area": "black_sea",
        "note_ko": "2022-02 개전부터 곡물 협정(2022-08) 전까지.",
    },
]


def _day(value: Any) -> date | None:
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value / 1000.0, tz=timezone.utc).date()
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).date()
        except ValueError:
            return None
    return None


def window_mean(rows: list[dict], start: date, end: date, field: str) -> float | None:
    values = [float(r[field]) for r in rows
              if (d := _day(r.get("date"))) and start <= d <= end and isinstance(r.get(field), (int, float))]
    span = (end - start).days + 1
    if not values or len(values) < MIN_DAYS * span:
        return None
    return statistics.fmean(values)


def _window(spec, latest: date) -> tuple[date, date]:
    if spec == "recent":
        return latest - timedelta(days=364), latest
    return date.fromisoformat(spec[0]), date.fromisoformat(spec[1])


def measure(event: dict, series: dict[str, list[dict]]) -> dict:
    corridors = []
    for corridor in event["corridors"]:
        rows = series.get(corridor) or []
        latest = max((d for r in rows if (d := _day(r.get("date")))), default=None)
        if latest is None:
            corridors.append({"id": corridor, "status": "no_data"})
            continue
        ev, base = _window(event["event"], latest), _window(event["baseline"], latest)
        ratios = {}
        for ship, field in SHIP_FIELDS.items():
            b, e = window_mean(rows, *base, field), window_mean(rows, *ev, field)
            ratios[ship] = round(e / b, 3) if b and e is not None and b > 0 else None
        corridors.append({
            "id": corridor, "status": "ok",
            "event_window": [ev[0].isoformat(), ev[1].isoformat()],
            "baseline_window": [base[0].isoformat(), base[1].isoformat()],
            "ratio": ratios,
        })
    out = {k: v for k, v in event.items() if k not in ("event", "baseline")}
    out["corridors"] = corridors
    return out


def build(series: dict[str, list[dict]], now: datetime) -> dict:
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": now.isoformat(timespec="seconds"),
        "source": {"name": "IMF PortWatch Daily Chokepoints Data (capacity_* = estimated trade tonnes/day)",
                   "url": "https://portwatch.imf.org/"},
        "method_ko": "사건 기간 하루 평균 추정 교역톤 ÷ 직전 평온기 하루 평균, 선종별(컨테이너·건화물·탱커). 1.0이면 평소와 같음.",
        "events": [measure(e, series) for e in EVENTS],
    }


def fetch_all() -> dict[str, list[dict]]:
    from shipping_capacity.portwatch import PortWatchClient

    client = PortWatchClient(timeout_seconds=60)
    series = {}
    needed = sorted({c for e in EVENTS for c in e["corridors"]})
    for corridor in needed:
        series[corridor] = client.fetch_series(PORTWATCH_IDS[corridor], record_count=2800)
        print(f"{corridor}: {len(series[corridor])} days", file=sys.stderr)
    return series


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rows", type=Path, help="saved {corridor: rows} JSON instead of PortWatch")
    parser.add_argument("--save-rows", type=Path, help="also save the fetched rows here")
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    args = parser.parse_args(argv)
    try:
        series = json.loads(args.rows.read_text()) if args.rows else fetch_all()
    except Exception as error:
        print(f"PortWatch fetch failed, keeping previous file: {error}", file=sys.stderr)
        return 0
    if args.save_rows:
        args.save_rows.write_text(json.dumps(series))
    payload = build(series, datetime.now(timezone.utc))
    if not any(c.get("status") == "ok" for e in payload["events"] for c in e["corridors"]):
        print("no event could be measured, keeping previous file", file=sys.stderr)
        return 0
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for e in payload["events"]:
        for c in e["corridors"]:
            print(f"{e['id']:<15} {c['id']:<14} {c.get('ratio')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
