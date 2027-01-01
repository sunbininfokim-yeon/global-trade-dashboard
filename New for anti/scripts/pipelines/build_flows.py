#!/usr/bin/env python3
"""Actual flow per pipeline -> public/data/pipelines/flows_v1.json.

    python3 build_flows.py            # after gas_storage/collect.py, daily

Published annual figures come from flows_src.py. Daily ENTSOG values come from
gas_storage_v1.json, which keeps only its latest day, so each run adds that day
to the history already in flows_v1.json. Makes no network request.
"""
import argparse
import json
from datetime import date, timedelta
from pathlib import Path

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


def summarise(days):
    """Latest day and trailing means, in million m3/day."""
    if not days:
        return None
    last = max(days)
    mcm = lambda gwh: round(gwh / KWH_PER_M3, 1)  # noqa: E731
    out = {"period": last, "gwh": days[last], "mcm_d": mcm(days[last])}
    for name, (span, least) in WINDOWS.items():
        first = (date.fromisoformat(last) - timedelta(days=span - 1)).isoformat()
        got = [v for d, v in days.items() if first <= d <= last]
        if len(got) >= least:
            out[name] = {"mcm_d": mcm(sum(got) / len(got)), "days": len(got), "span": span}
    return out


def build(previous, storage):
    history = add_days(previous.get("history_gwh", {}), (storage.get("europe_supply") or {}).get("markets", {}))
    daily = {k: {**s, "point": DAILY[k][2]} for k in DAILY if (s := summarise(history.get(k, {})))}
    return {
        "schema_version": "pipeline_flows_v1", "as_of": AS_OF, "kwh_per_m3": KWH_PER_M3,
        "daily_source": {"name": "ENTSOG Transparency Platform", "url": "https://transparency.entsog.eu/"},
        "published": {**ROUTES, **ROWS}, "borders": BORDERS, "daily": daily, "history_gwh": history,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--storage", type=Path, default=DATA / "gas_storage_v1.json")
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args()
    previous = json.loads(a.out.read_text(encoding="utf-8")) if a.out.exists() else {}
    top = build(previous, json.loads(a.storage.read_text(encoding="utf-8")))
    a.out.write_text(json.dumps(top, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print({k: (v["period"], v["mcm_d"]) for k, v in top["daily"].items()}, len(top["published"]), "published")


if __name__ == "__main__":
    main()
