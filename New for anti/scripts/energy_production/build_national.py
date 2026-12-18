#!/usr/bin/env python3
"""National oil / gas / coal production from EIA International (API v2).

Output: New for anti/public/data/energy_production/national_v1.json, read by the
자원 모니터 (resource-monitor.js) next to the USGS metal series in
resource_monitor/country_summary.json. Kept OUT of public/data/resource_monitor/
on purpose: that folder belongs to the Codex build, whose refresh.py refuses JSON
it did not generate.

Same entry shape as country_summary.json so the UI treats both alike:
    countries[ISO3][commodity] = {production: [{value, unit, year, basis, source, estimated}]}

Nothing is converted, summed or filled: EIA's own value, unit and year. Product,
activity and unit codes are looked up by their EIA names at run time (and logged),
not hard-coded. Needs network access to api.eia.gov and an EIA API key.

    EIA_API_KEY=... python3 build_national.py --countries SAU
"""
import argparse
import datetime as dt
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://api.eia.gov/v2/international"
OUT = Path(__file__).resolve().parents[2] / "public/data/energy_production/national_v1.json"

# commodity key -> (EIA product name, preferred units in order)
WANT = {
    "oil": ("Crude oil including lease condensate", ["TBPD", "Mb/d"]),
    "gas": ("Dry natural gas", ["BCM", "BCF"]),
    "coal": ("Coal", ["MT", "MST"]),
}
ACTIVITY = "Production"


def get(path, **params):
    params["api_key"] = os.environ["EIA_API_KEY"]
    url = f"{API}{path}?" + urllib.parse.urlencode(params, doseq=True)
    with urllib.request.urlopen(url, timeout=90) as r:
        return json.load(r)["response"]


def facet(name):
    return {f["name"].strip(): f["id"] for f in get(f"/facet/{name}")["facets"]}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--countries", default="SAU", help="comma-separated ISO3")
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args()
    if not os.environ.get("EIA_API_KEY"):
        sys.exit("EIA_API_KEY is not set")

    products = facet("productId")
    activities = facet("activityId")
    if ACTIVITY not in activities:
        sys.exit(f"activity '{ACTIVITY}' not in EIA facets: {sorted(activities)[:40]}")

    countries = {}
    for iso in [c.strip().upper() for c in a.countries.split(",") if c.strip()]:
        entry = {}
        for key, (pname, units) in WANT.items():
            if pname not in products:
                print(f"WARN product '{pname}' not found; candidates:",
                      [n for n in products if pname.split()[0].lower() in n.lower()][:15])
                continue
            rows = get("/data/", frequency="annual", **{
                "data[]": "value",
                "facets[countryRegionId][]": iso,
                "facets[productId][]": products[pname],
                "facets[activityId][]": activities[ACTIVITY],
                "sort[0][column]": "period", "sort[0][direction]": "asc",
                "length": 5000,
            })["data"]
            have = sorted({r.get("unit") for r in rows})
            unit = next((u for u in units if u in have), None)
            print(f"{iso} {key}: {len(rows)} rows, units {have} -> {unit}")
            if not unit:
                continue
            series = []
            for r in rows:
                if r.get("unit") != unit:
                    continue
                try:
                    value = float(r["value"])
                except (TypeError, ValueError):
                    continue          # '--', 'NA', 'w' etc. stay missing, never 0
                series.append({
                    "value": round(value, 4), "unit": unit, "year": int(r["period"]),
                    "basis": f"{pname} / {ACTIVITY} ({r.get('unitName') or unit})",
                    "source": "eia_intl", "estimated": False, "kind": "production",
                })
            if series:
                entry[key] = {"production": series, "status": "ok"}
        countries[iso] = entry

    doc = {
        "schema": "energy-production-national-v1",
        "generated_at": dt.date.today().isoformat(),
        "sources": {"eia_intl": {
            "dataset": "EIA International Energy Statistics (API v2)",
            "url": "https://www.eia.gov/international/data/world",
            "license": "U.S. Government work (public domain)",
            "citation": "U.S. Energy Information Administration, International Energy Statistics.",
        }},
        "note_ko": "EIA 연간 국가 생산량. 원값·단위·연도 그대로이며 환산·합산·보간하지 않았다. 원유는 리스 콘덴세이트 포함(NGL 제외).",
        "countries": countries,
    }
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("wrote", a.out)


if __name__ == "__main__":
    main()
