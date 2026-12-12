"""Intra-Asia (KR/CN/JP/TW/SEA) local shipping monitor from IMF PortWatch.

A separate artifact from the nightly capacity snapshot: this collector writes
only ``intra_asia_shipping_v1.json`` and never touches the engine's files, so
an upstream outage here cannot break the existing dashboard data.

Per port group (country sums): container port calls and estimated container
import/export tonnes. Per regional strait: transits and container-ship
capacity. Both are observations, not TEU capacity or freight rates.

Fail-closed: a group or strait that cannot be fetched keeps its previous entry
(marked ``stale_fallback``); if nothing at all was fetched, nothing is written.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

from shipping_capacity.portwatch import PORTWATCH_PORTS_QUERY_URL, PortWatchClient, PortWatchPortClient, _iso_date

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config" / "intra_asia_monitor.json"
OUTPUT_PATH = ROOT.parents[1] / "public" / "data" / "intra_asia_shipping_v1.json"
SCHEMA_VERSION = "intra_asia_shipping_v1"

PORT_FIELDS = {
    "container_port_calls": "portcalls_container",
    "container_import_t": "import_container",
    "container_export_t": "export_container",
}
STRAIT_FIELDS = {
    "transits": "n_total",
    "container_capacity_dwt": "capacity_container",
}
# The headline metric each entry's weekly year-on-year line is drawn from.
PORT_HEADLINE = "container_port_calls"
STRAIT_HEADLINE = "container_capacity_dwt"
# Lunar New Year: factories and ports in CN/HK/TW/KR/VN/SG slow for weeks, on
# a date that moves by up to a month, so a week near it this year or last year
# compares unlike with unlike.
LUNAR_NEW_YEAR = ("2023-01-22", "2024-02-10", "2025-01-29", "2026-02-17", "2027-02-06", "2028-01-26", "2029-02-13", "2030-02-03")
LNY_WINDOW_DAYS = (-7, 21)
ANOMALY_Z = 2.0
ANOMALY_MIN_WEEKS = 20
WEEKS_KEPT = 52  # what the screen charts; YoY is computed before trimming
SAFE_NAME = re.compile(r"^[A-Za-z][A-Za-z \-]{1,40}$")
SAFE_ISO3 = re.compile(r"^[A-Z]{3}$")
SAFE_PORT_ID = re.compile(r"^port[0-9]+$")


class HubPortClient:
    """Single-port series from the PortWatch ports layer (the country client sums)."""

    def __init__(self, timeout_seconds: int = 30) -> None:
        self.timeout_seconds = timeout_seconds

    def _query(self, params: dict[str, str]) -> dict[str, Any]:
        request = urllib.request.Request(
            PORTWATCH_PORTS_QUERY_URL + "?" + urllib.parse.urlencode({**params, "returnGeometry": "false", "f": "json"}),
            headers={"User-Agent": "global-trade-dashboard/1.0"},
        )
        with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
            payload = json.load(response)
        if "error" in payload:
            raise RuntimeError(f"PortWatch ports API error: {payload['error']}")
        return payload

    def resolve_port(self, iso3: str, needle: str, *, allow_many: bool = False) -> Any:
        if not SAFE_ISO3.match(iso3) or not SAFE_NAME.match(needle):
            raise ValueError(f"unsafe port lookup: {iso3!r} {needle!r}")
        payload = self._query({
            "where": f"ISO3='{iso3}' AND portname LIKE '%{needle}%'",
            "outFields": "portid,portname",
            "returnDistinctValues": "true",
        })
        matches = {
            (row.get("portid"), row.get("portname"))
            for feature in payload.get("features", [])
            if isinstance(row := feature.get("attributes"), dict) and SAFE_PORT_ID.match(str(row.get("portid", "")))
        }
        if allow_many:
            return sorted(matches)
        if len(matches) != 1:
            raise RuntimeError(f"PortWatch port name {needle!r} in {iso3} matched {len(matches)} ports: {sorted(matches)[:5]}")
        return next(iter(matches))

    def fetch_port_series(self, portid: str, record_count: int = 730) -> list[dict[str, Any]]:
        if not SAFE_PORT_ID.match(portid):
            raise ValueError(f"unexpected PortWatch port id {portid!r}")
        payload = self._query({
            "where": f"portid='{portid}'",
            "outFields": "date,portid,portname," + ",".join(PORT_FIELDS.values()),
            "orderByFields": "date DESC",
            "resultRecordCount": str(min(1000, record_count)),
        })
        rows = [feature["attributes"] for feature in payload.get("features", []) if isinstance(feature.get("attributes"), dict)]
        if any(row.get("portid") != portid for row in rows):
            raise RuntimeError("PortWatch returned rows for a different port")
        if not rows:
            raise RuntimeError("PortWatch returned no port observations")
        return rows[::-1]


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    value = float(value)
    return value if value == value and value not in (float("inf"), float("-inf")) else None


def daily_series(rows: list[dict[str, Any]], fields: dict[str, str]) -> dict[str, dict[str, float]]:
    """{iso date: {metric: value}}, one entry per date, metrics renamed."""

    out: dict[str, dict[str, float]] = {}
    for row in rows:
        day = _iso_date(row.get("date"))
        if day is None:
            continue
        values = {metric: _number(row.get(source)) for metric, source in fields.items()}
        out[day] = {metric: value for metric, value in values.items() if value is not None}
    return dict(sorted(out.items()))


def _window_mean(days: dict[str, dict[str, float]], metric: str, end: date, length: int) -> float | None:
    values = [
        days[key][metric]
        for offset in range(length)
        if (key := (end - timedelta(days=offset)).isoformat()) in days and metric in days[key]
    ]
    # A window counts only when most of its days were observed.
    return sum(values) / len(values) if len(values) >= max(1, int(length * 0.7)) else None


def _ratio(current: float | None, base: float | None) -> float | None:
    return current / base if current is not None and base not in (None, 0) else None


def summarize_metric(days: dict[str, dict[str, float]], metric: str) -> dict[str, Any] | None:
    observed = [key for key, values in days.items() if metric in values]
    if not observed:
        return None
    latest = date.fromisoformat(observed[-1])
    current = _window_mean(days, metric, latest, 7)
    prior = _window_mean(days, metric, latest - timedelta(days=7), 28)
    # 364 days back lands on the same weekday, so weekly patterns line up.
    last_year = _window_mean(days, metric, latest - timedelta(days=364), 7)
    if current is None:
        return None
    return {
        # A year's average: steadier than 7 days for shares between hubs.
        "trailing_365d_mean": _window_mean(days, metric, latest, 364),
        "latest_date": latest.isoformat(),
        "current_7d_mean": current,
        "prior_28d_mean": prior,
        "ratio_vs_prior_28d": _ratio(current, prior),
        "year_ago_7d_mean": last_year,
        "ratio_yoy": _ratio(current, last_year),
    }


def near_lunar_new_year(day: date) -> bool:
    before, after = LNY_WINDOW_DAYS
    return any(before <= (day - date.fromisoformat(lny)).days <= after for lny in LUNAR_NEW_YEAR)


def holiday_affected(week_start: str) -> bool:
    """The week, or the week 52 weeks earlier it is compared with, touches LNY."""

    start = date.fromisoformat(week_start)
    return any(near_lunar_new_year(start + timedelta(days=d) - timedelta(weeks=lag)) for lag in (0, 52) for d in range(7))


def _median(values: list[float]) -> float:
    ordered = sorted(values)
    mid = len(ordered) // 2
    return ordered[mid] if len(ordered) % 2 else (ordered[mid - 1] + ordered[mid]) / 2


def anomaly(weekly: list[dict[str, Any]], latest_ratio_yoy: float | None, latest_date: str) -> dict[str, Any]:
    """Is the latest 7-day YoY outside the past year's normal weekly YoY range?

    Robust z: (latest - median) / (1.4826 x MAD) over the weekly YoYs, holiday
    weeks and the latest four weeks left out of the baseline. Near Lunar New
    Year the flag says so instead of judging.
    """

    latest = (latest_ratio_yoy - 1) * 100 if latest_ratio_yoy is not None else None
    cutoff = (date.fromisoformat(latest_date) - timedelta(weeks=4)).isoformat()
    base = [w["headline_yoy_pct"] for w in weekly if w.get("headline_yoy_pct") is not None and not w.get("lny") and w["week_start"] < cutoff]
    out = {"latest_yoy_pct": round(latest, 2) if latest is not None else None, "baseline_weeks": len(base),
           "median_yoy_pct": None, "robust_sd_pct": None, "z": None, "flag": "insufficient"}
    if latest is None or len(base) < ANOMALY_MIN_WEEKS:
        return out
    median = _median(base)
    sd = 1.4826 * _median([abs(v - median) for v in base])
    z = (latest - median) / sd if sd > 0 else None
    latest_start = date.fromisoformat(latest_date) - timedelta(days=6)
    if any(near_lunar_new_year(latest_start + timedelta(days=d) - timedelta(weeks=lag)) for lag in (0, 52) for d in range(7)):
        flag = "holiday_affected"
    elif z is None:
        flag = "insufficient"
    else:
        flag = "unusual_low" if z <= -ANOMALY_Z else "unusual_high" if z >= ANOMALY_Z else "normal"
    out.update({"median_yoy_pct": round(median, 2), "robust_sd_pct": round(sd, 2), "z": round(z, 2) if z is not None else None, "flag": flag})
    return out


def weekly_series(days: dict[str, dict[str, float]], metrics: list[str], headline: str) -> list[dict[str, Any]]:
    """Monday-start weekly sums over complete (7-day) weeks, with headline YoY."""

    weeks: dict[str, dict[str, Any]] = {}
    for key, values in days.items():
        day = date.fromisoformat(key)
        start = (day - timedelta(days=day.weekday())).isoformat()
        week = weeks.setdefault(start, {"week_start": start, "days": 0, **{m: 0.0 for m in metrics}})
        week["days"] += 1
        for metric in metrics:
            week[metric] += values.get(metric, 0.0)
    complete = {key: week for key, week in sorted(weeks.items()) if week["days"] == 7}
    for key, week in complete.items():
        year_ago = complete.get((date.fromisoformat(key) - timedelta(weeks=52)).isoformat())
        base = year_ago[headline] if year_ago else None
        week["headline_yoy_pct"] = round((week[headline] / base - 1) * 100, 2) if base else None
        week["lny"] = holiday_affected(key)
        del week["days"]
        for metric in metrics:
            week[metric] = round(week[metric], 1)
    return list(complete.values())[-WEEKS_KEPT:]


def build_entry(base: dict[str, Any], rows: list[dict[str, Any]], fields: dict[str, str], headline: str, fetched_at: str) -> dict[str, Any]:
    days = daily_series(rows, fields)
    metrics = {metric: summarize_metric(days, metric) for metric in fields}
    if metrics.get(headline) is None:
        raise RuntimeError("insufficient recent observations for the headline metric")
    weekly = weekly_series(days, [headline], headline)
    return {
        **base,
        "status": "fresh",
        "fetched_at": fetched_at,
        "latest_date": metrics[headline]["latest_date"],
        "headline_metric": headline,
        "metrics": metrics,
        "anomaly": anomaly(weekly, metrics[headline]["ratio_yoy"], metrics[headline]["latest_date"]),
        "weekly": weekly,
    }


def sum_port_series(series: list[list[dict[str, Any]]]) -> list[dict[str, Any]]:
    """Per-date sums over several ports, on dates every port reported (no false dips)."""

    by_port = [{day: row for row in rows if (day := _iso_date(row.get("date")))} for rows in series]
    common = set.intersection(*(set(days) for days in by_port)) if by_port else set()
    return [
        {"date": day, **{field: sum(_number(port[day].get(field)) or 0.0 for port in by_port) for field in PORT_FIELDS.values()}}
        for day in sorted(common)
    ]


def resolve_strait_id(client: PortWatchClient, strait: dict[str, Any]) -> tuple[str, str | None]:
    if strait.get("portwatch_id"):
        return strait["portwatch_id"], None
    needle = str(strait.get("portname_contains") or "")
    if not SAFE_NAME.match(needle):
        raise ValueError(f"unsafe portname pattern: {needle!r}")
    payload = client._fetch_page({
        "where": f"portname LIKE '%{needle}%'",
        "outFields": "portid,portname",
        "returnDistinctValues": "true",
        "returnGeometry": "false",
    })
    matches = {
        (row.get("portid"), row.get("portname"))
        for feature in payload.get("features", [])
        if isinstance(row := feature.get("attributes"), dict) and str(row.get("portid", "")).startswith("chokepoint")
    }
    if len(matches) != 1:
        raise RuntimeError(f"PortWatch strait name {needle!r} matched {len(matches)} chokepoints: {sorted(matches)}")
    return next(iter(matches))


def _retry(call: Callable[[], Any], attempts: int = 3, sleep: Callable[[float], None] = time.sleep) -> Any:
    for attempt in range(attempts):
        try:
            return call()
        except Exception:
            if attempt == attempts - 1:
                raise
            sleep(2 ** attempt)
    raise AssertionError("unreachable")


def collect(
    config: dict[str, Any],
    previous: dict[str, Any] | None,
    *,
    port_client: Any,
    strait_client: Any,
    hub_client: Any = None,
    now: datetime | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> dict[str, Any]:
    fetched_at = (now or datetime.now(timezone.utc)).isoformat()
    history = int(config.get("history_days", 730))
    old = {
        (kind, entry.get("id")): entry
        for kind in ("port_groups", "hub_ports", "straits")
        for entry in (previous or {}).get(kind, [])
        if isinstance(entry, dict)
    }
    errors: list[dict[str, str]] = []
    fresh = 0

    def fallback(kind: str, base: dict[str, Any], exc: Exception) -> dict[str, Any] | None:
        errors.append({"id": base["id"], "error": str(exc)[:300]})
        prior = old.get((kind, base["id"]))
        return {**prior, "status": "stale_fallback"} if prior else None

    port_groups = []
    for group in config.get("port_groups", []):
        base = {"id": group["id"], "name_ko": group["name_ko"], "iso3_codes": list(group["iso3_codes"])}
        try:
            rows = _retry(lambda: port_client.fetch_country_group_series(base["iso3_codes"], record_count=min(1000, history)), sleep=sleep)
            port_groups.append(build_entry(base, rows, PORT_FIELDS, PORT_HEADLINE, fetched_at))
            fresh += 1
        except Exception as exc:  # one country's outage must not erase the rest
            entry = fallback("port_groups", base, exc)
            if entry:
                port_groups.append(entry)

    hub_ports = []
    for hub in config.get("hub_ports", []) if hub_client is not None else []:
        base = {"id": hub["id"], "name_ko": hub["name_ko"], "iso3": hub["iso3"]}
        if hub.get("scope"):  # "node_split": collected for the global split only, not listed on the screen
            base["scope"] = hub["scope"]
        try:
            if hub.get("combine"):
                # One hub, several PortWatch ports (Shanghai + Yangshan; Shenzhen's
                # Yantian/Shekou/Chiwan): every match of every pattern, summed.
                found: dict[str, str] = {}
                for needle in hub["portname_contains"]:
                    for pid, pname in _retry(lambda: hub_client.resolve_port(hub["iso3"], needle, allow_many=True), sleep=sleep):
                        # Non-container terminals that share a hub's name (e.g. "Guangzhou Nansha LNG Terminal").
                        if not any(word.lower() in str(pname).lower() for word in hub.get("portname_excludes", [])):
                            found[pid] = pname
                if not found:
                    raise RuntimeError(f"no PortWatch port matched {hub['portname_contains']} in {hub['iso3']}")
                ports = sorted(found.items())
                rows = sum_port_series([
                    _retry(lambda: hub_client.fetch_port_series(pid, record_count=history), sleep=sleep) for pid, _ in ports
                ])
            else:
                ports = [_retry(lambda: hub_client.resolve_port(hub["iso3"], hub["portname_contains"]), sleep=sleep)]
                rows = _retry(lambda: hub_client.fetch_port_series(ports[0][0], record_count=history), sleep=sleep)
            hub_ports.append(build_entry(
                {**base, "portwatch_id": "+".join(pid for pid, _ in ports), "portname": " + ".join(name for _, name in ports)},
                rows, PORT_FIELDS, PORT_HEADLINE, fetched_at,
            ))
            fresh += 1
        except Exception as exc:
            entry = fallback("hub_ports", base, exc)
            if entry:
                hub_ports.append(entry)

    straits = []
    for strait in config.get("straits", []):
        base = {"id": strait["id"], "name_ko": strait["name_ko"]}
        try:
            portwatch_id, portname = resolve_strait_id(strait_client, strait)
            rows = strait_client.fetch_series(portwatch_id, record_count=history)
            straits.append(build_entry(
                {**base, "portwatch_id": portwatch_id, "portname": portname or (rows[-1].get("portname") if rows else None)},
                rows, STRAIT_FIELDS, STRAIT_HEADLINE, fetched_at,
            ))
            fresh += 1
        except Exception as exc:
            entry = fallback("straits", base, exc)
            if entry:
                straits.append(entry)

    if fresh == 0:
        raise RuntimeError(f"no intra-Asia series could be fetched; previous file kept: {errors}")
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": fetched_at,
        "status": "fetched" if not errors else "partial_with_fallback",
        "source": config.get("source", {}),
        "boundary_ko": config.get("boundary_ko"),
        "port_groups": port_groups,
        "hub_ports": hub_ports,
        "straits": straits,
        "errors": errors,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    args = parser.parse_args(argv)
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    try:
        previous = json.loads(args.output.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        previous = None
    try:
        payload = collect(config, previous, port_client=PortWatchPortClient(), strait_client=PortWatchClient(),
                          hub_client=HubPortClient())
    except RuntimeError as exc:
        print(f"::error::{exc}", file=sys.stderr)
        return 1
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"wrote {args.output} ({payload['status']}; {len(payload['port_groups'])} port groups, {len(payload['hub_ports'])} hub ports, {len(payload['straits'])} straits)")
    for error in payload["errors"]:
        print(f"::warning::{error['id']}: {error['error']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
