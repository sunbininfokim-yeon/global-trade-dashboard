#!/usr/bin/env python3
"""Actual flow per pipeline -> public/data/pipelines/flows_v1.json.

    python3 build_flows.py            # after gas_storage/collect.py, daily

Published annual figures come from flows_src.py. Daily ENTSOG values come from
gas_storage_v1.json, which keeps only its latest day, so each run adds that day
to the history already in flows_v1.json. --aemo also reads Australian pipelines
from AEMO (one request); if that fails the last good values stay, with their date.
"""
import argparse
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import aemo_flows as aemo
from flows_src import AS_OF, BORDERS, DAILY, ROUTES, ROWS

DATA = Path(__file__).resolve().parents[2] / "public/data"
OUT = DATA / "pipelines/flows_v1.json"
KEEP = 400              # days of history
KWH_PER_M3 = 11.0       # ENTSOG reports energy; a typical gross value, hence 약
# A mean is shown only when most of its days were measured.
WINDOWS = {"week": (7, 5), "month": (30, 20)}


def add_days(history, market_rows):
    """One more day per point; a later reading of the same day replaces it."""
    out = {k: dict(v) for k, v in history.items()}
    for key, (geo, label, _) in DAILY.items():
        pipe = (market_rows.get(geo) or {}).get("pipe") or {}
        value = (pipe.get("gwh_day") or {}).get("physical")
        if pipe.get("label") == label and value is not None:
            out.setdefault(key, {})[pipe["period"]] = round(value, 1)
        days = sorted(out.get(key, {}))[-KEEP:]
        out[key] = {d: out[key][d] for d in days}
    return out


def summarise(days, energy="GWh", per_m3=KWH_PER_M3):
    """Latest day and trailing means, in million m3/day (GWh/kWh and TJ/MJ both divide out)."""
    if not days:
        return None
    last = max(days)
    mcm = lambda v: round(v / per_m3, 1)  # noqa: E731
    out = {"period": last, "raw": days[last], "raw_unit": energy, "per_m3": per_m3, "mcm_d": mcm(days[last])}
    for name, (span, least) in WINDOWS.items():
        first = (date.fromisoformat(last) - timedelta(days=span - 1)).isoformat()
        got = [v for d, v in days.items() if first <= d <= last]
        if len(got) >= least:
            out[name] = {"mcm_d": mcm(sum(got) / len(got)), "days": len(got), "span": span}
    return out


def australia(body, capacity_bcm):
    days, skipped = aemo.parse(body)
    found, held = aemo.match(days, capacity_bcm)
    daily = {k: {**summarise(d, "TJ", aemo.MJ_PER_M3), "point": "관에서 나간 양 합계", "source": "AEMO Gas Bulletin Board", "url": aemo.PAGE} for k, d in found.items()}
    return daily, {"held": dict(sorted(held.items())), "unbalanced_days": dict(sorted(skipped.items()))}


def build(previous, storage, au=None):
    history = add_days(previous.get("history_gwh", {}), (storage.get("europe_supply") or {}).get("markets", {}))
    daily = {k: {**s, "point": DAILY[k][2]} for k in DAILY if (s := summarise(history.get(k, {})))}
    for v in daily.values():
        v.update(source="ENTSOG Transparency Platform", url="https://transparency.entsog.eu/")
    au_daily, au_review = au or ({k: v for k, v in previous.get("daily", {}).items() if v.get("raw_unit") == "TJ"}, previous.get("aemo_review", {}))
    return {
        "schema_version": "pipeline_flows_v1", "as_of": AS_OF, "aemo_review": au_review,
        "published": {**ROUTES, **ROWS}, "borders": BORDERS, "daily": {**daily, **au_daily}, "history_gwh": history,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--storage", type=Path, default=DATA / "gas_storage_v1.json")
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--aemo", action="store_true", help="fetch AEMO pipeline flows")
    a = ap.parse_args()
    previous = json.loads(a.out.read_text(encoding="utf-8")) if a.out.exists() else {}
    au, failed = None, None
    if a.aemo:
        rows = json.loads((DATA / "pipelines/countries/AUS.json").read_text(encoding="utf-8"))
        try:
            au = australia(aemo.fetch(), {r["id"]: r["bcm"] for r in rows if r.get("bcm")})
        except (OSError, ValueError, KeyError) as e:
            failed = f"AEMO: {type(e).__name__}: {e}"
    top = build(previous, json.loads(a.storage.read_text(encoding="utf-8")), au)
    a.out.write_text(json.dumps(top, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print({k: (v["period"], v["mcm_d"]) for k, v in top["daily"].items()}, len(top["published"]), "published", top["aemo_review"])
    if failed:
        sys.exit(failed)


if __name__ == "__main__":
    main()
