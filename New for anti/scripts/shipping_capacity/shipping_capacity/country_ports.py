"""Representative ports per economy, by cargo type, from IMF PortWatch.

For each economy on the global container flow page: the top ports by the last
year's estimated tonnes (import + export) for container ships, dry bulk
carriers and tankers, so a country's container gateway and its ore, coal or
grain terminals show apart (Busan vs Gwangyang vs Ulsan; Port Hedland). Each
port carries PortWatch's register data: its top three trade sectors, its share
of the country's seaborne imports and exports, and PortWatch's one-line fact.

Tonnes are PortWatch's draught-based estimates. A box unloaded and loaded
again at a hub counts as both import and export, so transshipment cannot be
told apart from the country's own trade; this file does not try.

Weekly (``country_ports.yml``); writes only ``country_ports_v1.json``. A
country that cannot be fetched keeps its previous entry; if nothing at all was
fetched, nothing is written.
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

ROOT = Path(__file__).resolve().parents[1]
COUNTRIES_PATH = ROOT / "config" / "global_trade_mix.json"
OUTPUT_PATH = ROOT.parents[1] / "public" / "data" / "country_ports_v1.json"
SCHEMA_VERSION = "country_ports_v1"
SERVICES = "https://services9.arcgis.com/weJ1QsnbMYJlCHdG/ArcGIS/rest/services"
DAILY = f"{SERVICES}/Daily_Ports_Data/FeatureServer/0/query"
REGISTER = f"{SERVICES}/PortWatch_ports_database/FeatureServer/0/query"
FACTS = f"{SERVICES}/portsfacts/FeatureServer/0/query"

TYPES = ("container", "dry_bulk", "tanker")
TOP_PER_TYPE = 3
# A port joins a type's list only with a real part of the country's tonnes, so
# a container port's few tanker calls don't make it a "tanker port".
MIN_TYPE_SHARE = 0.03
WINDOW_DAYS = 365
SAFE_ISO3 = re.compile(r"^[A-Z]{3}$")
SAFE_PORT_ID = re.compile(r"^port[0-9]+$")
REGISTER_FIELDS = ("portid", "portname", "lat", "lon", "industry_top1", "industry_top2", "industry_top3",
                   "share_country_maritime_import", "share_country_maritime_export", "LOCODE")


class PortWatchPortsClient:
    def __init__(self, timeout_seconds: int = 60) -> None:
        self.timeout_seconds = timeout_seconds

    def _query(self, url: str, params: dict[str, str]) -> list[dict[str, Any]]:
        request = urllib.request.Request(
            url + "?" + urllib.parse.urlencode({**params, "returnGeometry": "false", "f": "json"}),
            headers={"User-Agent": "global-trade-dashboard/1.0"},
        )
        with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
            payload = json.load(response)
        if "error" in payload:
            raise RuntimeError(f"PortWatch error: {payload['error']}")
        return [f["attributes"] for f in payload.get("features", []) if isinstance(f.get("attributes"), dict)]

    def yearly_sums(self, iso3: str, since: date) -> list[dict[str, Any]]:
        if not SAFE_ISO3.match(iso3):
            raise ValueError(f"unsafe ISO3 {iso3!r}")
        fields = [f"{kind}_{t}" for t in TYPES for kind in ("portcalls", "import", "export")]
        stats = [{"statisticType": "sum", "onStatisticField": f, "outStatisticFieldName": f"s_{f}"} for f in fields]
        stats.append({"statisticType": "max", "onStatisticField": "date", "outStatisticFieldName": "latest"})
        return self._query(DAILY, {
            "where": f"ISO3='{iso3}' AND date >= DATE '{since.isoformat()}'",
            "groupByFieldsForStatistics": "portid,portname",
            "outStatistics": json.dumps(stats),
        })

    def register(self, port_ids: list[str]) -> list[dict[str, Any]]:
        return self._query(REGISTER, {"where": _in_ports(port_ids), "outFields": ",".join(REGISTER_FIELDS)})

    def facts(self, port_ids: list[str]) -> list[dict[str, Any]]:
        return self._query(FACTS, {"where": _in_ports(port_ids), "outFields": "portid,portfact"})


def _in_ports(port_ids: list[str]) -> str:
    if not port_ids or not all(SAFE_PORT_ID.match(p) for p in port_ids):
        raise ValueError(f"unexpected port ids {port_ids!r}")
    return "portid IN (" + ",".join(f"'{p}'" for p in port_ids) + ")"


def _num(value: Any) -> float:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else 0.0


def pick_ports(rows: list[dict[str, Any]]) -> tuple[dict[str, float], dict[str, list[str]]]:
    """Each type's country total and its top ports by import + export tonnes."""

    totals, picks = {}, {}
    for t in TYPES:
        tonnes = {r["portid"]: _num(r.get(f"s_import_{t}")) + _num(r.get(f"s_export_{t}")) for r in rows if SAFE_PORT_ID.match(str(r.get("portid", "")))}
        total = sum(tonnes.values())
        totals[t] = round(total)
        ranked = sorted((p for p, v in tonnes.items() if total and v / total >= MIN_TYPE_SHARE), key=lambda p: -tonnes[p])
        picks[t] = ranked[:TOP_PER_TYPE]
    return totals, picks


def build_country(iso3: str, client: Any, since: date) -> dict[str, Any]:
    rows = client.yearly_sums(iso3, since)
    if not rows:
        raise RuntimeError(f"no PortWatch port rows for {iso3}")
    totals, picks = pick_ports(rows)
    chosen = sorted({p for ids in picks.values() for p in ids})
    if not chosen:
        raise RuntimeError(f"no port with container, dry bulk or tanker tonnes in {iso3}")
    register = {r["portid"]: r for r in client.register(chosen)}
    facts: dict[str, list[str]] = {}
    for r in client.facts(chosen):
        if r.get("portfact"):
            facts.setdefault(r["portid"], []).append(str(r["portfact"]))
    by_id = {r["portid"]: r for r in rows}
    ports = []
    for pid in chosen:
        row, reg = by_id[pid], register.get(pid, {})
        ports.append({
            "portid": pid,
            "name": reg.get("portname") or row.get("portname"),
            "locode": reg.get("LOCODE"),
            "coordinates": [reg["lon"], reg["lat"]] if isinstance(reg.get("lon"), (int, float)) and isinstance(reg.get("lat"), (int, float)) else None,
            "roles": [t for t in TYPES if pid in picks[t]],
            "rank": {t: picks[t].index(pid) + 1 for t in TYPES if pid in picks[t]},
            "year": {t: {"calls": round(_num(row.get(f"s_portcalls_{t}"))), "import_t": round(_num(row.get(f"s_import_{t}"))),
                         "export_t": round(_num(row.get(f"s_export_{t}"))),
                         "share_of_country": round((_num(row.get(f"s_import_{t}")) + _num(row.get(f"s_export_{t}"))) / totals[t], 4) if totals[t] else None}
                     for t in TYPES},
            "industries": [reg[k] for k in ("industry_top1", "industry_top2", "industry_top3") if reg.get(k)],
            "share_country_maritime_import_pct": reg.get("share_country_maritime_import"),
            "share_country_maritime_export_pct": reg.get("share_country_maritime_export"),
            "facts": facts.get(pid, []),
        })
    latest = max((r.get("latest") for r in rows if r.get("latest")), default=None)
    return {"iso3": iso3, "status": "fresh", "type_totals_t": totals, "ports": ports,
            "latest_date": _as_date(latest)}


def _as_date(value: Any) -> str | None:
    if isinstance(value, (int, float)):  # ArcGIS epoch milliseconds
        return datetime.fromtimestamp(value / 1000, tz=timezone.utc).date().isoformat()
    return str(value)[:10] if value else None


def collect(countries: list[dict[str, Any]], previous: dict[str, Any] | None, *, client: Any,
            today: date | None = None, sleep: Callable[[float], None] = time.sleep) -> dict[str, Any] | None:
    today = today or datetime.now(timezone.utc).date()
    since = today - timedelta(days=WINDOW_DAYS + 7)  # PortWatch runs about a week behind
    old = {c["iso3"]: c for c in (previous or {}).get("countries", [])}
    out, errors, fresh = [], [], 0
    for country in countries:
        iso3 = country["iso3"]
        for attempt in range(3):
            try:
                entry = build_country(iso3, client, since)
                out.append({**entry, "name_ko": country.get("name_ko")})
                fresh += 1
                break
            except Exception as exc:  # one country's failure keeps its previous entry
                if attempt < 2 and not isinstance(exc, ValueError):
                    sleep(10 * (attempt + 1))
                    continue
                errors.append({"id": iso3, "error": str(exc)[:200]})
                if iso3 in old:
                    out.append({**old[iso3], "status": "stale_fallback"})
        sleep(0.5)
    if not fresh:
        return None
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "status": "fetched" if not errors else "partial_with_fallback",
        "window": {"days": WINDOW_DAYS, "since": since.isoformat()},
        "source": "IMF PortWatch: Daily_Ports_Data (yearly sums), PortWatch_ports_database, portsfacts",
        "countries": out,
        "errors": errors,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--countries", type=Path, default=COUNTRIES_PATH)
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    args = parser.parse_args(argv)
    countries = json.loads(args.countries.read_text(encoding="utf-8"))["countries"]
    try:
        previous = json.loads(args.output.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        previous = None
    payload = collect(countries, previous, client=PortWatchPortsClient())
    if payload is None:
        print("::error::no country fetched; previous file kept", file=sys.stderr)
        return 1
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"wrote {args.output} ({payload['status']}; {len(payload['countries'])} countries)")
    for error in payload["errors"]:
        print(f"::warning::{error['id']}: {error['error']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
