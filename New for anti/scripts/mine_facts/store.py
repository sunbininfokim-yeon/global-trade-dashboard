"""Where the found facts live and which mines still lack something.

public/data/mine_facts/<ISO>.json   {"facilities": {id: {production, reserves, owners, operator, checked, ...}}}
public/data/mine_facts/index.json   {"countries": [...], "generated_at", "totals"}

`checked` keeps the last try for each kind: found, not_found (searched, nothing usable was published)
or unverified (a figure was offered but the original page did not confirm it; the figure is not kept).
"""
from datetime import date, datetime, timezone
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "public/data"
OUT = DATA / "mine_facts"
MINES = ("ore_mine", "metal_mine", "coal_mine")
KINDS = ("reserves", "production", "owners")
RECENT = 2022  # output older than this counts as missing
RETRY = dict(found=330, not_found=120, unverified=60)  # days


def read(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def facilities():
    for path in sorted((DATA / "resource_monitor/countries").glob("*.json")):
        # The largest countries keep the full record in facility_details; the list row is only a stub.
        whole = {}
        for part in (DATA / "resource_monitor/facility_details" / path.stem).glob("*.json"):
            whole.update(read(part, {}))
        for f in read(path, []):
            yield {**f, **whole.get(f["id"], {}), "status": f["status"]}


def updates():
    out = {}
    for path in sorted((DATA / "resource_monitor/updates").glob("*.json")):
        if path.name != "index.json":
            out.update({f["id"]: f for f in read(path, {})["facilities"]})
    return out


def found():
    """id -> record, over all countries."""
    return {k: v for p in OUT.glob("*.json") if p.name != "index.json" for k, v in read(p, {})["facilities"].items()}


def missing(f, update, fact, owned):
    """Kinds no source on the page gives yet."""
    metrics = f.get("metrics") or []
    has = dict(
        reserves=any(m["kind"] == "reserves" and m.get("value") for m in metrics) or bool((update or {}).get("reserves")) or bool(fact.get("reserves")),
        production=any(m["kind"] == "production" and (m.get("year") or 0) >= RECENT for m in metrics)
        or bool((update or {}).get("production")) or bool(fact.get("production")),
        owners=bool(f.get("owners") or f.get("operator") or fact.get("owners") or f["id"] in owned))
    return [k for k in KINDS if not has[k]]


def due(fact, kinds, today):
    out = []
    for k in kinds:
        c = (fact.get("checked") or {}).get(k)
        if not c or (today - date.fromisoformat(c["date"])).days >= RETRY[c["state"]]:
            out.append(k)
    return out


def save(records, iso_of, now=None):
    """Write every record back by country. `records` is the full set, not a delta."""
    OUT.mkdir(parents=True, exist_ok=True)
    by = {}
    for i, r in records.items():
        if not r:
            continue
        by.setdefault(iso_of[i], {})[i] = r
    for p in OUT.glob("*.json"):
        if p.name != "index.json" and p.stem not in by:
            p.unlink()
    for iso, rows in by.items():
        (OUT / f"{iso}.json").write_text(json.dumps(dict(schema_version="mine_facts_v1", facilities={k: rows[k] for k in sorted(rows)}),
                                                    ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    totals = {k: sum(bool(r.get(k)) for r in records.values()) for k in KINDS}
    totals["searched_without_result"] = sum(any(c["state"] != "found" for c in (r.get("checked") or {}).values()) for r in records.values())
    index = dict(schema_version="mine_facts_v1", generated_at=(now or datetime.now(timezone.utc)).isoformat(timespec="seconds"), countries=sorted(by), totals=totals)
    (OUT / "index.json").write_text(json.dumps(index, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    return index
