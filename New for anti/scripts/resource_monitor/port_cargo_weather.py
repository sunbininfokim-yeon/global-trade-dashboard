"""Forecast values at the loading ports of 자원 모니터 › 항만 that no other file covers.

The lane model (bulk_lanes_v1.json) names one representative port per loading area, mostly
oil, gas and bauxite terminals. The place asked for is that representative point, not a
berth. Values only, as for the container ports: the bands of port_weather.py are for dry bulk
terminals and no official limit has been confirmed for these. Same source, checks and
columns as port_container_weather.py, in a file of its own.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

import port_container_weather as C
import port_weather as W

OUTPUT = W.DATA / "cargo_weather_v1.json"
SEGMENTS = {"crude", "products", "lng", "lpg", "coal", "iron_ore", "bauxite"}
ALL_AGAIN = 6  # Sunday (UTC): ask both wave models everywhere, in case a cell has come back


def ports():
    """Loading ports of the lane model without a site in port_weather_v1.json."""
    read = lambda name: json.loads((W.DATA / name).read_text())
    lanes, mix, bulk = read("bulk_lanes_v1.json"), read("bulk_trade_mix_v1.json"), read("port_weather_v1.json")["ports"]
    loads = {
        leg.get("from_port")
        for pair in mix["pairs"] if pair["segment"] in SEGMENTS and (pair.get("sea_t") or 0) > 0
        for leg in pair.get("mix") or [pair]
    }
    register = {(c["iso3"], p["name"]): p["portid"] for c in read("resource_ports_v1.json")["countries"] for p in c["ports"]}
    covered = {site.get("lane") for site in bulk.values()}
    out = {}
    for port in lanes["ports"]:
        members = [register.get((port["iso3"], name)) for names in (port.get("portwatch") or {}).values() for name in names]
        key = f"lane:{port['id']}"
        if port["id"] in loads and key not in covered and not any(m in bulk for m in members):
            out[key] = port["coordinates"]
    return out


def collect(now, previous, fetch=C.patient):
    """The container collector on this module's places.

    Each call counts against the free daily allowance. Which wave model covers a place is
    therefore kept from the previous file: only a place not yet known, or known to have no
    sea cell on a Sunday, is asked in both.
    """
    places = ports()
    known = {k: p for k, p in previous.get("ports", {}).items() if p["point"] == places.get(k)}
    second = {k for k, p in known.items() if p.get("waveModel")}
    dry = {k for k, p in known.items() if not p["sea_grid"] and not p.get("wavesFailed")} if now.weekday() != ALL_AGAIN else set()
    switched, failed = [], []

    def waves_only(points, **kw):
        """Wind alone is worth keeping. After one failure no more wave calls are made."""
        if not failed:
            try:
                return fetch(points, True, **kw)
            except (RuntimeError, ValueError) as exc:
                print(f"::warning::waves: {exc}")
        failed.extend(points)
        return [{} for _ in points]

    def both_models(points, marine, **kw):
        if not marine:
            return fetch(points, False, **kw)
        rows = waves_only(points, **kw)
        if kw.get("model") or failed:
            return rows
        masked = [n for n, (point, row) in enumerate(zip(points, rows)) if not C.waves(point, row)]
        if masked:
            for n, row in zip(masked, waves_only([points[n] for n in masked], model=W.MFWAM)):
                if C.waves(points[n], row):
                    rows[n] = row
                    switched.append(points[n])
        return rows

    saved = C.ports, C.RIVER, C.MFWAM_PORTS
    C.ports, C.RIVER, C.MFWAM_PORTS = (lambda: places), dry - second, second
    try:
        result = C.collect(now, previous, both_models)
    finally:
        C.ports, C.RIVER, C.MFWAM_PORTS = saved
    for site in result["ports"].values():
        if site["point"] in switched and not site.get("fallback"):
            site["waveModel"] = W.MFWAM
        if site["point"] in failed and not site["sea_grid"]:
            site["wavesFailed"] = True  # Not known to be without sea: asked again tomorrow.
    return dict(result, schema="cargo_weather_v1")


if __name__ == "__main__":
    prev = json.loads(OUTPUT.read_text()) if OUTPUT.exists() else {}
    now = datetime.now(timezone.utc)
    if prev and (now - datetime.fromisoformat(prev["collected_at"])).total_seconds() < C.REST_HOURS * 3600:
        print("collected within the last hours: no request made")
        raise SystemExit(0)
    result = collect(now, prev)
    tmp = OUTPUT.with_suffix(".tmp")
    tmp.write_text(json.dumps(result, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n")
    tmp.replace(OUTPUT)
    dry = [pid for pid, p in result["ports"].items() if not p["sea_grid"]]
    print(f"{result['fresh']}/{len(result['ports'])} fresh; no waves: {dry}")
