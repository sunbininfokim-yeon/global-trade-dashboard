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


def per_port_checks() -> None:
    q = lambda svc, params: get(f"{ROOT}/{svc}/FeatureServer/0/query", {"returnGeometry": "false", **params})
    facts = q("portsfacts", {"where": "portid IN ('port1065','port1114','port1123')", "outFields": "*"})
    print("FACTS:", json.dumps([f["attributes"] for f in facts.get("features", [])], ensure_ascii=False)[:4000])
    stats = [{"statisticType": "sum", "onStatisticField": f, "outStatisticFieldName": f"s_{f}"} for f in
             ("portcalls_container", "portcalls_dry_bulk", "portcalls_tanker", "import_container", "export_container", "import_dry_bulk", "export_dry_bulk", "import_tanker", "export_tanker")]
    agg = q("Daily_Ports_Data", {"where": "ISO3='KOR' AND date >= DATE '2025-12-01'", "groupByFieldsForStatistics": "portid,portname",
                                 "outStatistics": json.dumps(stats), "orderByFields": "s_portcalls_container DESC", "resultRecordCount": "5"})
    print("AGG:", json.dumps([f["attributes"] for f in agg.get("features", [])], ensure_ascii=False)[:3000], agg.get("error"))
    db = q("PortWatch_ports_database", {"where": "ISO3='SGP' OR ISO3='AUS'", "outFields": "portname,ISO3,vessel_count_total,vessel_count_container,vessel_count_dry_bulk,vessel_count_tanker,industry_top1,industry_top2,industry_top3,share_country_maritime_import,share_country_maritime_export",
                                       "orderByFields": "vessel_count_total DESC", "resultRecordCount": "8"})
    print("DB:", json.dumps([f["attributes"] for f in db.get("features", [])], ensure_ascii=False)[:3000])
    meta = get(f"{ROOT}/PortWatch_ports_database/FeatureServer/0")
    print("DB META:", json.dumps({k: meta.get(k) for k in ("description", "copyrightText", "editingInfo")}, ensure_ascii=False)[:1500])


def main() -> None:
    per_port_checks()
    return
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
