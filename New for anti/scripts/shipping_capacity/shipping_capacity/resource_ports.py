"""Every trading port of the countries on the resource monitor, from IMF PortWatch.

``country_ports_v1.json`` keeps three ports per ship type, which hides most
coal, ore and oil terminals (Newcastle, Hay Point and Weipa lose to the Pilbara
iron ore ports). The resource monitor needs all of them to say which port is
near a mine or field, so this writes the full list: position, calls and
estimated import/export tonnes by ship type, and the register's top trade
sectors.

Tonnes are PortWatch's draught-based estimates for the whole port, never one
commodity's exports, and nothing here links a facility to a port.

Runs after ``country_ports`` in ``country_ports.yml``. A country that cannot be
fetched keeps its previous entry; if nothing was fetched, nothing is written.
``country_ports_v1.json`` gets a ``resource_ports`` pointer once the file exists.
"""

from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

from .country_ports import DAILY, OUTPUT_PATH as COUNTRY_PORTS, SAFE_ISO3, SAFE_PORT_ID, WINDOW_DAYS, PortWatchPortsClient, _as_date, _num

DATA = COUNTRY_PORTS.parent
INDEX = DATA / "resource_monitor" / "index.json"
OUTPUT = DATA / "resource_ports_v1.json"
EXTRA_TYPES = ("general_cargo", "roro")
TYPES = ("dry_bulk", "tanker", "container", *EXTRA_TYPES)
MIN_CALLS = 12  # fewer than one call a month and no real tonnage: not listed
MIN_TONNES = 10_000
REGISTER_CHUNK = 50
WORKERS = 4  # keeps the run well inside the job limit
BUDGET_SECONDS = 20 * 60
# PortWatch files these under the neighbouring country; the position is right and
# lies inside the country given here (checked against Natural Earth 10m).
COUNTRY_FIX = {"port931": ("CAN", "USA"), "port1245": ("USA", "CAN"), "port770": ("SWE", "NOR")}  # Port Angeles, Sydney NS, Moss
GIVE_UP = 8  # this many failures and no success: the request itself is wrong


class ResourcePortsClient(PortWatchPortsClient):
    extra_error: str | None = None

    def yearly_sums(self, iso3: str, since: date) -> list[dict[str, Any]]:
        """The query country_ports already makes, plus a second one for the two
        other ship types. Asking for all five at once failed for every country
        (2026-12-23), so the known request stays as it is."""
        rows = super().yearly_sums(iso3, since)
        fields = [f"{kind}_{t}" for t in EXTRA_TYPES for kind in ("portcalls", "import", "export")]
        stats = [{"statisticType": "sum", "onStatisticField": f, "outStatisticFieldName": f"s_{f}"} for f in fields]
        try:
            extra = self._query(DAILY, {
                "where": f"ISO3='{iso3}' AND date >= DATE '{since.isoformat()}'",
                "groupByFieldsForStatistics": "portid",
                "outStatistics": json.dumps(stats),
            })
        except Exception as exc:  # bulk, tanker and container are what the page needs
            self.extra_error = f"{type(exc).__name__}: {exc}"[:200]
            return rows
        by_id = {r["portid"]: r for r in extra}
        return [{**by_id.get(r["portid"], {}), **r} for r in rows]


def covered_countries(index: dict[str, Any]) -> list[str]:
    """Countries with at least one facility on the resource monitor."""
    return sorted(iso for iso, row in index.items() if any(e.get("status") == "ok" for e in row.values()))


def port_year(row: dict[str, Any]) -> dict[str, dict[str, int]]:
    out = {}
    for t in TYPES:
        v = {"calls": round(_num(row.get(f"s_portcalls_{t}"))), "import_t": round(_num(row.get(f"s_import_{t}"))), "export_t": round(_num(row.get(f"s_export_{t}")))}
        if any(v.values()):
            out[t] = v
    return out


def build_country(iso3: str, client: Any, since: date) -> dict[str, Any]:
    rows = [r for r in client.yearly_sums(iso3, since) if SAFE_PORT_ID.match(str(r.get("portid", "")))]
    years = {r["portid"]: port_year(r) for r in rows}
    keep = [r for r in rows if sum(v["calls"] for v in years[r["portid"]].values()) >= MIN_CALLS
            or sum(v["import_t"] + v["export_t"] for v in years[r["portid"]].values()) >= MIN_TONNES]
    ids = sorted(r["portid"] for r in keep)
    register = {}
    for i in range(0, len(ids), REGISTER_CHUNK):
        register.update({r["portid"]: r for r in client.register(ids[i:i + REGISTER_CHUNK])})
    ports = []
    for row in sorted(keep, key=lambda r: r["portid"]):
        reg = register.get(row["portid"], {})
        lon, lat = reg.get("lon"), reg.get("lat")
        ports.append({
            "portid": row["portid"],
            "name": reg.get("portname") or row.get("portname"),
            "locode": reg.get("LOCODE"),
            "coordinates": [round(lon, 5), round(lat, 5)] if isinstance(lon, (int, float)) and isinstance(lat, (int, float)) else None,
            "year": years[row["portid"]],
            "industries": [reg[k] for k in ("industry_top1", "industry_top2", "industry_top3") if reg.get(k)],
        })
    # No rows is a fact about PortWatch (landlocked, or not covered), not zero trade.
    return {"iso3": iso3, "status": "fresh" if ports else "no_ports_in_source", "ports": ports,
            "latest_date": _as_date(max((r["latest"] for r in rows if r.get("latest")), default=None))}


def _fetch(iso3: str, old: dict[str, Any], client: Any, since: date, sleep: Callable[[float], None]) -> dict[str, Any]:
    for attempt in range(3):
        try:
            entry = build_country(iso3, client, since)
            # A country that had ports and now has none is a source fault.
            if not entry["ports"] and old.get(iso3, {}).get("ports"):
                raise RuntimeError("no port rows; previous entry had ports")
            return entry
        except Exception as exc:
            if attempt == 2 or isinstance(exc, ValueError):
                raise
            sleep(5 * (attempt + 1))
    raise AssertionError("unreachable")


def collect(isos: list[str], previous: dict[str, Any] | None, *, client: Any, today: date | None = None,
            sleep: Callable[[float], None] = time.sleep, clock: Callable[[], float] = time.monotonic,
            budget: float = BUDGET_SECONDS) -> dict[str, Any] | None:
    """Fetch a few countries at a time until the budget is spent. A failed or
    unreached country keeps its previous entry, or is listed in ``errors``."""
    since = (today or datetime.now(timezone.utc).date()) - timedelta(days=WINDOW_DAYS + 7)
    old = {c["iso3"]: c for c in (previous or {}).get("countries", [])}
    start = clock()
    got, errors = {}, []

    def work(iso3: str) -> dict[str, Any]:
        if clock() - start > budget:
            raise TimeoutError("time budget spent; fetched first on the next run")
        return _fetch(iso3, old, client, since, sleep)

    # Countries still missing go first, so a cut-off run completes on the next.
    order = sorted(isos, key=lambda i: (old.get(i, {}).get("status") in ("fresh", "no_ports_in_source"), i))
    with ThreadPoolExecutor(WORKERS) as pool:
        jobs = {pool.submit(work, iso3): iso3 for iso3 in order}
        for n, job in enumerate(as_completed(jobs), 1):
            iso3 = jobs[job]
            try:
                got[iso3] = job.result()
            except Exception as exc:  # one country's failure keeps its previous entry
                errors.append({"id": iso3, "error": f"{type(exc).__name__}: {exc}"[:200]})
                if len(errors) <= 3:  # visible even when the whole run fails
                    print(f"::warning::{iso3}: {errors[-1]['error']}", flush=True)
                if len(errors) >= GIVE_UP and not got:
                    pool.shutdown(wait=False, cancel_futures=True)
                    break
            if n % 20 == 0:
                print(f"{n}/{len(isos)} countries, {round(clock() - start)}s", flush=True)
    fresh = len(got)
    out = [got.get(i) or {**old[i], "status": "stale_fallback"} for i in sorted(isos) if i in got or i in old]
    errors.sort(key=lambda e: e["id"])
    if not fresh or not any(c["ports"] for c in out):
        return None
    fix_countries(out)
    return {"schema_version": "resource_ports_v1", "generated_at": datetime.now(timezone.utc).isoformat(),
            "status": "fetched" if not errors else "partial_with_fallback",
            "window": {"days": WINDOW_DAYS, "since": since.isoformat()},
            "source": "IMF PortWatch: Daily_Ports_Data (yearly sums), PortWatch_ports_database",
            "basis": "Draught-based estimates for the whole port by ship type. Not one commodity's exports.",
            "countries": out, "errors": errors}


def fix_countries(countries: list[dict[str, Any]]) -> None:
    """Move the misfiled ports to their country; ``source_iso3`` keeps the original."""
    by = {c["iso3"]: c for c in countries}
    for pid, (wrong, right) in COUNTRY_FIX.items():
        src = by.get(wrong)
        hit = next((p for p in src["ports"] if p["portid"] == pid), None) if src else None
        if hit is None:
            continue
        src["ports"].remove(hit)
        if right in by:
            by[right]["ports"] = sorted([*(p for p in by[right]["ports"] if p["portid"] != pid), {**hit, "source_iso3": wrong}], key=lambda p: p["portid"])


def link(country_ports: Path = COUNTRY_PORTS, output: Path = OUTPUT) -> None:
    """Point country_ports_v1.json at the full list, which the page follows."""
    if not (output.exists() and country_ports.exists()):
        return
    data = json.loads(country_ports.read_text(encoding="utf-8"))
    if data.get("resource_ports") != output.name:
        data["resource_ports"] = output.name
        country_ports.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


def main() -> int:
    isos = covered_countries(json.loads(INDEX.read_text(encoding="utf-8")))
    previous = json.loads(OUTPUT.read_text(encoding="utf-8")) if OUTPUT.exists() else None
    client = ResourcePortsClient()
    payload = collect(isos, previous, client=client)
    if client.extra_error:
        print(f"::warning::general cargo / roro not collected: {client.extra_error}")
    if payload:
        OUTPUT.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        print(f"{payload['status']}: {sum(len(c['ports']) for c in payload['countries'])} ports in {sum(bool(c['ports']) for c in payload['countries'])} of {len(isos)} countries")
        for e in payload["errors"]:
            print(f"::warning::{e['id']}: {e['error']}")
    link()
    if not payload:
        print("::error::no country fetched; previous file kept", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
