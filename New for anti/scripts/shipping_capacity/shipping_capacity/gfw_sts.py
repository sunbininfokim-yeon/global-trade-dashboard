"""Ship-to-ship transfer activity proxy from Global Fishing Watch (해운 › 그림자 선대).

GFW's public events API has two event types that cover all vessel classes and
mark what an STS transfer looks like from AIS: loitering (a vessel drifting at
low speed for hours offshore) and AIS-off gaps (a vessel going dark). Counting
them inside the reported STS areas, month by month, gives an activity index for
those areas. GFW labels every event "apparent" -- an estimate, not a confirmed
transfer -- and the API is for non-commercial use only.

Needs the GFW_API_TOKEN environment variable (a GitHub Actions secret). Without
it the run is skipped and the previous file kept.

    GFW_API_TOKEN=... python -m shipping_capacity.gfw_sts --months 12
"""

from __future__ import annotations

import argparse
import calendar
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config" / "bulk_trade_mix.json"
OUTPUT_PATH = ROOT.parents[1] / "public" / "data" / "sts_activity_v1.json"
SCHEMA_VERSION = "sts_activity_v1"
API = "https://gateway.api.globalfishingwatch.org/v3"
DATASETS = {"loitering": "public-global-loitering-events:latest", "gaps": "public-global-gaps-events:latest"}
# 정확한 지점이 보도된 해역은 반경 약 50km, '해역 일반'은 넓게.
HALF_DEG = {"default": 0.5, "east_med": 2.0, "west_africa": 2.0, "east_malaysia": 1.0}


def box(lon: float, lat: float, half: float) -> dict:
    ring = [[lon - half, lat - half], [lon + half, lat - half], [lon + half, lat + half], [lon - half, lat + half], [lon - half, lat - half]]
    return {"type": "Polygon", "coordinates": [ring]}


def month_span(months: int, today: date) -> tuple[str, str]:
    y, m = today.year, today.month - months
    while m <= 0:
        y, m = y - 1, m + 12
    end_y, end_m = (today.year, today.month - 1) if today.month > 1 else (today.year - 1, 12)
    return f"{y}-{m:02d}-01", f"{end_y}-{end_m:02d}-{calendar.monthrange(end_y, end_m)[1]:02d}"


def call(path: str, token: str, body: dict | None = None, timeout: int = 120) -> tuple[int, Any]:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(f"{API}{path}", data=data, method="POST" if body is not None else "GET",
                                 headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json",
                                          "User-Agent": "Chokemonitor/1.0 public-reference-collector"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        return e.code, e.read(2000).decode("utf-8", "replace")
    except Exception as e:  # noqa: BLE001
        return 0, repr(e)


def monthly_from_stats(resp: Any) -> dict[str, int]:
    """Stats response -> {YYYY-MM: count}. Tolerates 'timeseries' as [{date, value}] buckets."""
    out: dict[str, int] = {}
    series = resp.get("timeseries") if isinstance(resp, dict) else None
    for b in series or []:
        d = str(b.get("date") or b.get("timestamp") or "")[:7]
        v = b.get("value", b.get("count", b.get("numEvents")))
        if d and isinstance(v, (int, float)):
            out[d] = out.get(d, 0) + int(v)
    return out


def monthly_from_entries(entries: list[dict], tanker_only: bool) -> dict[str, int]:
    out: dict[str, int] = {}
    for e in entries:
        vtype = str((e.get("vessel") or {}).get("type") or "").lower()
        if tanker_only and vtype and "tanker" not in vtype:
            continue
        d = str(e.get("start") or "")[:7]
        if d:
            out[d] = out.get(d, 0) + 1
    return out


def count_area(token: str, dataset: str, geometry: dict, start: str, end: str, debug: list) -> dict[str, Any]:
    """Monthly counts for one area and event type; tanker-only when the API accepts it."""
    for tanker in (True, False):
        body = {"datasets": [dataset], "startDate": start, "endDate": end, "timeseriesInterval": "MONTH", "geometry": geometry}
        if tanker:
            body["vesselTypes"] = ["TANKER"]
        status, resp = call("/events/stats", token, body)
        if len(debug) < 6:
            debug.append({"path": "/events/stats", "tanker": tanker, "status": status, "sample": str(resp)[:600]})
        if status == 200 and isinstance(resp, dict):
            months = monthly_from_stats(resp)
            if months or resp.get("numEvents") == 0:
                return {"monthly": months, "total": resp.get("numEvents"), "vessels": resp.get("numVessels"), "tanker_only": tanker, "method": "stats"}
    # fall back to paging the events themselves
    entries, offset = [], 0
    while offset is not None and offset < 5000:
        body = {"datasets": [dataset], "startDate": start, "endDate": end, "geometry": geometry}
        status, resp = call(f"/events?limit=500&offset={offset}", token, body)
        if len(debug) < 10:
            debug.append({"path": "/events", "status": status, "sample": str(resp)[:600]})
        if status != 200 or not isinstance(resp, dict):
            return {"error": f"{status}"}
        entries += resp.get("entries") or []
        offset = resp.get("nextOffset")
    return {"monthly": monthly_from_entries(entries, True), "total": len(entries), "tanker_only": True, "method": "events"}


def build(config: dict, token: str, months: int, today: date) -> dict:
    start, end = month_span(months, today)
    hubs, debug, errors = [], [], []
    for h in config.get("sts_hubs", []):
        lon, lat = h["coordinates"]
        geometry = box(lon, lat, HALF_DEG.get(h["id"], HALF_DEG["default"]))
        row = {"id": h["id"], "name_ko": h["name_ko"], "half_deg": HALF_DEG.get(h["id"], HALF_DEG["default"])}
        for kind, dataset in DATASETS.items():
            res = count_area(token, dataset, geometry, start, end, debug)
            if "error" in res:
                errors.append(f"{h['id']} {kind}: {res['error']}")
            row[kind] = res
        hubs.append(row)
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "window": [start, end],
        "source": {"name": "Global Fishing Watch API v3 — loitering · AIS-off gap events", "url": "https://globalfishingwatch.org/our-apis/"},
        "note_ko": "보도된 환적(STS) 해역 안에서 GFW가 잡은 배회(저속 장시간 체류)와 AIS 신호 끄기 건수. 환적 자체가 아니라 환적과 같은 모양의 행동을 센 대리 지표이고, GFW는 모든 이벤트를 '추정'으로 표시합니다. 비상업 이용 조건.",
        "hubs": hubs,
        "errors": errors,
        "debug": debug,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--months", type=int, default=12)
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    args = parser.parse_args(argv)
    token = os.environ.get("GFW_API_TOKEN", "").strip()
    if not token:
        print("GFW_API_TOKEN not set: skipping, previous file kept", file=sys.stderr)
        return 0
    payload = build(json.loads(CONFIG_PATH.read_text(encoding="utf-8")), token, args.months, datetime.now(timezone.utc).date())
    got = any(h.get(k, {}).get("monthly") for h in payload["hubs"] for k in DATASETS)
    if not got and args.output.exists():
        print("no counts this run, keeping previous file; debug:", json.dumps(payload["debug"])[:2000], file=sys.stderr)
        return 0
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {args.output.name}: {len(payload['hubs'])} areas, errors {len(payload['errors'])}")
    for d in payload["debug"][:4]:
        print("  debug", d["path"], d.get("status"), d.get("sample", "")[:200], file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
