"""Ship-to-ship transfer activity proxy from Global Fishing Watch (해운 › 그림자 선대).

GFW's loitering events (a vessel drifting at low speed for hours) cover all
vessel classes and are what an STS transfer looks like from AIS. Inside each
reported STS area (public/data/shadow_hotspots_v1.json, entries with 'gfw'), month by month, this counts loitering that is offshore
(over 15 km from a port, so port anchorages drop out), 2-240 hours long (moored
storage units drop out) and by non-fishing ships (GFW has no 'tanker' class --
tankers sit in other_non_fishing/cargo/bunker). Where an OpenSanctions maritime
list can be fetched, events by sanctioned vessels (matched on MMSI) are counted
too. GFW's AIS-off gaps dataset returned no events for these areas (it is built
for fishing vessels), so it is not used. GFW labels every event "apparent" -- an
estimate, not a confirmed transfer -- and the API is for non-commercial use only.

Needs the GFW_API_TOKEN environment variable (a GitHub Actions secret). Without
it the run is skipped and the previous file kept.

    GFW_API_TOKEN=... python -m shipping_capacity.gfw_sts --months 12
"""

from __future__ import annotations

import argparse
import calendar
import csv
import io
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
HOTSPOTS_PATH = ROOT.parents[1] / "public" / "data" / "shadow_hotspots_v1.json"
OUTPUT_PATH = ROOT.parents[1] / "public" / "data" / "sts_activity_v1.json"
SCHEMA_VERSION = "sts_activity_v1"
API = "https://gateway.api.globalfishingwatch.org/v3"
DATASET = "public-global-loitering-events:latest"
NON_FISHING = {"other_non_fishing", "cargo", "bunker", "carrier", "non_fishing"}
API_VESSEL_TYPES = ["OTHER_NON_FISHING", "CARGO", "BUNKER", "CARRIER", "NON_FISHING"]   # server-side filter, drops fishing fleets
MIN_PORT_KM, MIN_HOURS, MAX_HOURS = 15, 2, 240
TOP_VESSELS = 40          # identity look-ups per area: frequent visitors only
MIN_VISITS = 5            # ...that loitered at least this often in the window
MIN_LOOKUPS = 10          # quiet areas: still look up the top 10, however few visits
IDENTITY_TTL_DAYS = 180   # reuse an earlier look-up this long (only new ships cost API calls)
IDENTITY_DATASET = "public-global-vessel-identity:latest"
# Flags the shadow-fleet trackers (KSE, Lloyd's List) keep finding on sanctions-evading tankers.
SHADOW_FLAGS = {"COM", "CMR", "GAB", "SLE", "GMB", "COK", "BRB", "PLW", "TGO", "BEN", "DJI", "MWI", "GIN", "GNB", "TZA", "SWZ", "STP"}
OS_MARITIME_INDEX = "https://data.opensanctions.org/datasets/latest/maritime/index.json"
UA = {"User-Agent": "Chokemonitor/1.0 public-reference-collector"}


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
                                 headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json", **UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        return e.code, e.read(2000).decode("utf-8", "replace")
    except Exception as e:  # noqa: BLE001
        return 0, repr(e)


def hours(e: dict) -> float:
    try:
        a = datetime.fromisoformat(str(e["start"])[:19])
        b = datetime.fromisoformat(str(e["end"])[:19])
        return (b - a).total_seconds() / 3600
    except (KeyError, ValueError):
        return 0.0


def sts_like(e: dict) -> bool:
    """Offshore, hours-to-days long, by a non-fishing ship."""
    v = e.get("vessel") or {}
    port_km = (e.get("distances") or {}).get("startDistanceFromPortKm")
    return (str(v.get("type") or "").lower() in NON_FISHING and isinstance(port_km, (int, float)) and port_km > MIN_PORT_KM
            and MIN_HOURS <= hours(e) <= MAX_HOURS)


def summarize(entries: list[dict], sanctioned_mmsi: set[str]) -> dict[str, Any]:
    monthly: dict[str, dict[str, Any]] = {}
    flags: dict[str, int] = {}
    ships: dict[str, dict[str, Any]] = {}
    for e in entries:
        if not sts_like(e):
            continue
        m = str(e.get("start"))[:7]
        v = e.get("vessel") or {}
        row = monthly.setdefault(m, {"events": 0, "vessels": set(), "sanctioned_events": 0, "sanctioned_vessels": set()})
        row["events"] += 1
        row["vessels"].add(v.get("ssvid"))
        if str(v.get("ssvid") or "") in sanctioned_mmsi:
            row["sanctioned_events"] += 1
            row["sanctioned_vessels"].add(v.get("ssvid"))
        flags[v.get("flag") or "?"] = flags.get(v.get("flag") or "?", 0) + 1
        ssvid = str(v.get("ssvid") or "")
        if ssvid:
            sh = ships.setdefault(ssvid, {"ssvid": ssvid, "name": v.get("name"), "flag": v.get("flag"), "events": 0, "last": ""})
            sh["events"] += 1
            sh["last"] = max(sh["last"], str(e.get("start"))[:10])
    out = {m: {"events": r["events"], "vessels": len(r["vessels"]), "sanctioned_events": r["sanctioned_events"],
               "sanctioned_vessels": len(r["sanctioned_vessels"])} for m, r in sorted(monthly.items())}
    ranked = sorted(ships.values(), key=lambda x: (-x["events"], x["ssvid"]))
    frequent = [x for x in ranked if x["events"] >= MIN_VISITS][:TOP_VESSELS]
    if len(frequent) < MIN_LOOKUPS:
        frequent = ranked[:MIN_LOOKUPS]
    total = sum(x["events"] for x in ranked)
    sanctioned_ships = [x for x in ranked if x["ssvid"] in sanctioned_mmsi]
    coverage = {"vessels": len(ranked), "frequent_vessels": len(frequent), "events": total,
                "frequent_events": sum(x["events"] for x in frequent),
                "sanctioned_vessels": len(sanctioned_ships), "sanctioned_events": sum(x["events"] for x in sanctioned_ships)}
    # sanctioned ships are always looked up, however rarely they came
    looked = frequent + [x for x in sanctioned_ships if x not in frequent][:TOP_VESSELS]
    return {"monthly": out, "top_flags": sorted(flags.items(), key=lambda kv: -kv[1])[:8], "top_vessels": looked, "coverage": coverage}


def month_windows(start: str, end: str) -> list[tuple[str, str]]:
    out = []
    y, m = int(start[:4]), int(start[5:7])
    while f"{y}-{m:02d}" <= end[:7]:
        out.append((f"{y}-{m:02d}-01", f"{y}-{m:02d}-{calendar.monthrange(y, m)[1]:02d}"))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def fetch_area(token: str, geometry: dict, start: str, end: str, debug: list, max_per_month: int = 20000) -> list[dict] | str:
    """Month by month (busy areas like the East China Sea exceed any single-query cap), non-fishing types only."""
    entries: list[dict] = []
    for a, b in month_windows(start, end):
        offset: int | None = 0
        while offset is not None and offset < max_per_month:
            status, resp = call(f"/events?limit=1000&offset={offset}", token, {"datasets": [DATASET], "startDate": a, "endDate": b,
                                                                              "geometry": geometry, "vesselTypes": API_VESSEL_TYPES})
            if status not in (200, 201) or not isinstance(resp, dict):
                if len(debug) < 6:
                    debug.append({"status": status, "sample": str(resp)[:400]})
                return f"HTTP {status}"
            entries += resp.get("entries") or []
            offset = resp.get("nextOffset")
    return entries


def imo_valid(imo: str) -> bool:
    """IMO check digit: first six digits weighted 7..2, sum mod 10 = last digit."""
    if not (imo.isdigit() and len(imo) == 7):
        return False
    return sum(int(d) * w for d, w in zip(imo[:6], range(7, 1, -1))) % 10 == int(imo[6])


def _vals(info: dict, key: str) -> list[str]:
    return [str(x.get("name") or x.get("value") or "") for x in (info.get(key) or [])]


def vessel_identity(token: str, ssvid: str, window_end: str, sanctioned: set[str]) -> dict[str, Any]:
    """Reverse-look a vessel up by MMSI in GFW's identity dataset (AIS + 40-odd public registries)."""
    q = urllib.parse.urlencode([("query", ssvid), ("datasets[0]", IDENTITY_DATASET), ("includes[0]", "OWNERSHIP"), ("limit", "3")])
    status, resp = call(f"/vessels/search?{q}", token)
    if status != 200 or not isinstance(resp, dict):
        return {"lookup_error": f"HTTP {status}"}
    entries = [e for e in resp.get("entries") or [] if any(str(r.get("ssvid")) == ssvid for r in e.get("selfReportedInfo") or [])]
    if not entries:
        return {"lookup_error": "not found"}
    e = entries[0]
    reports = sorted([r for r in e.get("selfReportedInfo") or []], key=lambda r: str(r.get("transmissionDateFrom") or ""))
    cur = [r for r in reports if str(r.get("ssvid")) == ssvid][-1]
    combined = (e.get("combinedSourcesInfo") or [{}])[0]
    registry = e.get("registryInfo") or []
    classes = {c.upper() for c in _vals(combined, "vesselClassSc") + _vals(combined, "geartypes") + _vals(combined, "shiptypes")}
    classes |= {str(st).upper() for r in registry for st in (r.get("shiptypes") or [])}
    imo = str(cur.get("imo") or next((r.get("imo") for r in registry if r.get("imo")), "") or "")
    names = list(dict.fromkeys(str(r.get("shipname") or "") for r in reports if r.get("shipname")))
    flags = list(dict.fromkeys(str(r.get("flag") or "") for r in reports if r.get("flag")))
    first = str(cur.get("transmissionDateFrom") or "")[:10]
    gt = next((x.get("value") for x in combined.get("bestTonnageGt") or []), None)
    out = {
        "imo": imo or None,
        "callsign": cur.get("callsign"),
        "vessel_class": "tanker" if any("TANKER" in c for c in classes) else (sorted(classes)[0].lower() if classes else None),
        "gt": round(gt) if isinstance(gt, (int, float)) else None,
        "names": names[-4:],
        "flags": flags[-4:],
        "identity_since": first or None,
        "registry_records": len(registry),
        "owners": list(dict.fromkeys(str(o.get("name")) for o in e.get("registryOwners") or [] if o.get("name")))[:2],
    }
    signals = []
    if ssvid in sanctioned or (imo and f"IMO{imo}" in sanctioned):
        signals.append("sanctioned")
    if (cur.get("flag") or "") in SHADOW_FLAGS:
        signals.append("shadow_flag")
    if first and first >= f"{int(window_end[:4]) - 2}{window_end[4:10]}":
        signals.append("new_identity")
    if len(names) > 1 or len(flags) > 1:
        signals.append("renamed_or_reflagged")
    if imo and not imo_valid(imo):
        signals.append("invalid_imo")
    if not registry:
        signals.append("no_registry")
    out["signals"] = signals
    return out


def sanctioned_mmsi(errors: list[str]) -> set[str]:
    """MMSI numbers (and 'IMO<n>' keys) of sanctioned vessels from the OpenSanctions maritime export (non-commercial use)."""
    try:
        with urllib.request.urlopen(urllib.request.Request(OS_MARITIME_INDEX, headers=UA), timeout=60) as r:
            index = json.loads(r.read())
        url = next(x["url"] for x in index.get("resources", []) if str(x.get("name", "")).endswith(".csv"))
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r:
            text = r.read().decode("utf-8", "replace")
    except Exception as e:  # noqa: BLE001
        errors.append(f"opensanctions maritime: {e!r}")
        return set()
    out = set()
    for row in csv.DictReader(io.StringIO(text)):
        if (row.get("type") or "").upper() == "VESSEL" and (row.get("risk") or "").lower().startswith("sanction"):
            for mmsi in (row.get("mmsi") or "").replace(";", " ").split():
                if mmsi.isdigit():
                    out.add(mmsi)
            for imo in (row.get("imo") or "").replace(";", " ").split():
                imo = imo.upper().removeprefix("IMO")
                if imo.isdigit():
                    out.add(f"IMO{imo}")
    return out


def build(config: dict, token: str, months: int, today: date, previous: dict | None = None) -> dict:
    start, end = month_span(months, today)
    debug: list = []
    errors: list[str] = []
    sanctioned = sanctioned_mmsi(errors)
    cutoff = date.fromordinal(today.toordinal() - IDENTITY_TTL_DAYS).isoformat()
    cache = {v["ssvid"]: v for h in (previous or {}).get("hubs", []) for v in h.get("top_vessels", [])
             if v.get("looked_up", "") >= cutoff and not v.get("lookup_error")}
    lookups = 0
    hubs = []
    for h in config.get("hotspots", []):
        if not h.get("gfw"):   # arms routes etc.: loitering says nothing there
            continue
        lon, lat = h["coordinates"]
        half = float(h["gfw"].get("half_deg", 0.5))
        entries = fetch_area(token, box(lon, lat, half), start, end, debug)
        row = {"id": h["id"], "name_ko": h["name_ko"], "half_deg": half}
        if isinstance(entries, str):
            errors.append(f"{h['id']}: {entries}")
            row["error"] = entries
        else:
            summary = summarize(entries, sanctioned)
            # events that started before the window but overlap it are dropped from the months
            summary["monthly"] = {m: v for m, v in summary["monthly"].items() if start[:7] <= m <= end[:7]}
            for v in summary["top_vessels"]:
                hit = cache.get(v["ssvid"])
                if hit:
                    v.update({k: hit[k] for k in hit if k not in ("events", "last", "name", "flag", "ssvid")})
                    # sanctions lists change between runs; the identity does not
                    sig = [x for x in v.get("signals", []) if x != "sanctioned"]
                    if v["ssvid"] in sanctioned or (v.get("imo") and f"IMO{v['imo']}" in sanctioned):
                        sig.insert(0, "sanctioned")
                    v["signals"] = sig
                else:
                    v.update(vessel_identity(token, v["ssvid"], end, sanctioned), looked_up=today.isoformat())
                    lookups += 1
            row.update(summary, raw_events=len(entries))
        hubs.append(row)
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "window": [start, end],
        "source": {"name": "Global Fishing Watch API v3 — loitering events", "url": "https://globalfishingwatch.org/our-apis/"},
        "filters": {"min_port_km": MIN_PORT_KM, "hours": [MIN_HOURS, MAX_HOURS], "vessel_types": sorted(NON_FISHING)},
        "sanctions_match": {"vessels_with_mmsi": len(sanctioned), "source": "OpenSanctions maritime (sanctioned vessels, MMSI)"} if sanctioned else None,
        "vessel_note_ko": f"해역별로 12개월에 {MIN_VISITS}번 이상 환적형 배회를 한 선박(최대 {TOP_VESSELS}척)과 제재 선박을 MMSI로 GFW 선박 신원 자료(AIS + 공개 선박 등록부)에서 역조회한 결과. 선종은 GFW 분류 모델·등록부 기준. 신호: 제재(OpenSanctions MMSI·IMO 일치), IMO 검증 숫자 불일치(가짜 번호 의심), 그림자 선대에 자주 쓰이는 국적, 최근 2년 안에 새 신원(AIS)으로 등장, 이름·국적 변경 이력. 신호는 의심 정황이지 위반 판정이 아니다.",
        "note_ko": "보도된 환적(STS) 해역 안에서 항구에서 15km 넘게 떨어져 2~240시간 배회한 비어선(유조선 포함, GFW에는 유조선 분류가 따로 없음)의 이벤트 수. 환적 자체가 아니라 환적처럼 보이는 행동을 센 대리 지표이고, GFW는 모든 이벤트를 '추정'으로 표시합니다. 비상업 이용 조건.",
        "hubs": hubs,
        "identity_lookups": {"new": lookups, "cached": sum(len(h.get("top_vessels", [])) for h in hubs) - lookups,
                             "rule_ko": f"12개월에 {MIN_VISITS}번 이상 머문 선박(해역당 최대 {TOP_VESSELS}척, 최소 상위 {MIN_LOOKUPS}척)과 제재 선박만 신원 조회, {IDENTITY_TTL_DAYS}일 안에 조회한 배는 재사용"},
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
    previous = json.loads(args.output.read_text(encoding="utf-8")) if args.output.exists() else None
    payload = build(json.loads(HOTSPOTS_PATH.read_text(encoding="utf-8")), token, args.months, datetime.now(timezone.utc).date(), previous)
    got = any(h.get("monthly") for h in payload["hubs"])
    if not got and args.output.exists():
        print("no counts this run, keeping previous file; debug:", json.dumps(payload["debug"])[:2000], file=sys.stderr)
        return 0
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {args.output.name}: {len(payload['hubs'])} areas, identity look-ups {payload['identity_lookups']}, errors {len(payload['errors'])}")
    for d in payload["debug"][:4]:
        print("  debug", d.get("status"), d.get("sample", "")[:200], file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
