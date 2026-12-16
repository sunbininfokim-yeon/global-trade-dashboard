#!/usr/bin/env python3
"""Print what IMF PortWatch's ArcGIS services offer for per-port views.

Claude Code sessions cannot reach PortWatch; this runs on an Actions runner
(.github/workflows/portwatch_probe.yml) and only prints. GETs, writes nothing.
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request

ROOT = "https://services9.arcgis.com/weJ1QsnbMYJlCHdG/ArcGIS/rest/services"


def get(url: str, params: dict | None = None) -> dict:
    full = url + ("?" + urllib.parse.urlencode({**(params or {}), "f": "json"}))
    with urllib.request.urlopen(urllib.request.Request(full, headers={"User-Agent": "global-trade-dashboard/1.0"}), timeout=60) as r:
        return json.load(r)


def fields(service: str) -> list[str]:
    meta = get(f"{ROOT}/{service}/FeatureServer/0")
    return [f"{f['name']}:{f['type'].replace('esriFieldType', '')}" for f in meta.get("fields", [])]


def main() -> None:
    services = [s["name"] for s in get(ROOT).get("services", [])]
    print("SERVICES:", json.dumps(services, ensure_ascii=False))
    for name in services:
        if "port" in name.lower():
            try:
                print(f"\nFIELDS {name}:", ", ".join(fields(name)))
                rows = get(f"{ROOT}/{name}/FeatureServer/0/query",
                           {"where": "portname LIKE '%Busan%'", "outFields": "*", "resultRecordCount": "1", "returnGeometry": "false"})
                print(f"SAMPLE {name}:", json.dumps((rows.get("features") or [{}])[0].get("attributes"), ensure_ascii=False)[:3000])
            except Exception as exc:  # report and go on
                print(f"ERROR {name}: {exc}")


if __name__ == "__main__":
    main()
