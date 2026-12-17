#!/usr/bin/env python3
"""Feasibility probe for a pipeline (oil/gas) flow screen. Prints only.

Claude Code sessions cannot reach these hosts; this runs on an Actions
runner (.github/workflows/pipelines_probe.yml). GETs only, writes nothing.

Sections:
  comtrade   HS 271121 (gaseous natural gas = pipeline gas) country pairs,
             max(exporter report, importer mirror) like bulk_trade_mix.py,
             plus the mode-of-transport (motCode) split for 271121 / 2709.
  entsog     ENTSOG Transparency Platform API (points, physical flows).
  gassco     Gassco UMM / flow pages.
  eia        EIA pipeline pages, state-to-state capacity, GIS layer.
  cer        Canada Energy Regulator throughput open data (CKAN search).
  gem        Global Energy Monitor tracker pages and map data.
  china      China customs statistics site reachability.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict

UA = {"User-Agent": "global-trade-dashboard/1.0 (feasibility probe)", "Accept": "*/*"}
ANNUAL_URL = "https://comtradeapi.un.org/data/v1/get/C/A/HS"


def get(url: str, params: dict | None = None, headers: dict | None = None, timeout: int = 90, limit: int | None = None):
    full = url + ("?" + urllib.parse.urlencode(params) if params else "")
    req = urllib.request.Request(full, headers={**UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read(limit) if limit else r.read()
        return r.status, r.headers, body


def head(title: str) -> None:
    print("\n" + "=" * 78 + f"\n{title}\n" + "=" * 78, flush=True)


def show(url: str, params: dict | None = None, grep: str | None = None, n: int = 400, limit: int | None = 3_000_000) -> bytes | None:
    try:
        status, hdrs, body = get(url, params, limit=limit)
        print(f"[{status}] {url} {hdrs.get('Content-Type')} {len(body)} bytes")
        text = body.decode("utf-8", "replace")
        if grep:
            hits = sorted(set(re.findall(grep, text, flags=re.I)))
            print(f"  matches ({len(hits)}):")
            for h in hits[:60]:
                print("   ", h[:220])
        else:
            print("  ", text[:n].replace("\n", " "))
        return body
    except urllib.error.HTTPError as e:
        print(f"[HTTP {e.code}] {url} :: {e.read(300)!r}")
    except Exception as e:  # noqa: BLE001
        print(f"[ERR] {url} :: {type(e).__name__}: {e}")
    return None


# ------------------------------------------------------------------ comtrade

def comtrade(params: dict) -> list[dict]:
    key = os.environ.get("COMTRADE_API_KEY", "")
    if not key:
        raise RuntimeError("COMTRADE_API_KEY missing")
    for attempt in range(4):
        time.sleep(2.5)
        try:
            _, _, body = get(ANNUAL_URL, params, headers={"Ocp-Apim-Subscription-Key": key, "Accept": "application/json"}, timeout=240)
            data = json.loads(body)
            if data.get("error"):
                raise RuntimeError(str(data["error"])[:300])
            if data.get("mayBeTruncated"):
                print("  !! mayBeTruncated")
            return data.get("data") or []
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or attempt == 3:
                raise
            time.sleep(15 * (attempt + 1))
    return []


def pairs_max(rows: list[dict]) -> dict:
    """(exporter, importer) -> {own_t, mirror_t, usd}."""
    own: dict = defaultdict(lambda: [0.0, 0.0])
    mir: dict = defaultdict(lambda: [0.0, 0.0])
    names = {}
    for r in rows:
        rep, par = r.get("reporterISO"), r.get("partnerISO")
        names[rep] = r.get("reporterDesc")
        names[par] = r.get("partnerDesc")
        kg = r.get("netWgt") or 0
        usd = r.get("primaryValue") or 0
        if not rep or not par or par in ("W00",) or str(r.get("partnerCode")) == "0":
            continue
        if r.get("flowCode") == "X":
            own[(rep, par)][0] += kg / 1000
            own[(rep, par)][1] += usd
        elif r.get("flowCode") == "M":
            mir[(par, rep)][0] += kg / 1000
            mir[(par, rep)][1] += usd
    out = {}
    for k in set(own) | set(mir):
        a, b = own.get(k, [0, 0]), mir.get(k, [0, 0])
        use = a if a[0] >= b[0] else b
        out[k] = {"t": use[0], "usd": use[1], "own_t": a[0], "mirror_t": b[0]}
    return out, names


def probe_comtrade() -> None:
    head("COMTRADE HS 271121 (natural gas, gaseous state = pipeline gas)")
    for year in ("2024", "2025"):
        try:
            rows = comtrade({"period": year, "cmdCode": "271121", "flowCode": "X,M", "partner2Code": "0",
                             "customsCode": "C00", "motCode": "0", "includeDesc": "true"})
        except Exception as e:  # noqa: BLE001
            print(f"{year}: ERR {e}")
            continue
        reporters = sorted({r.get("reporterISO") for r in rows if r.get("reporterISO")})
        print(f"\n--- {year}: {len(rows)} rows, {len(reporters)} reporters")
        pairs, names = pairs_max(rows)
        top = sorted(pairs.items(), key=lambda kv: -kv[1]["t"])
        total = sum(v["t"] for v in pairs.values())
        print(f"pairs={len(pairs)} total={total/1e6:.1f} Mt (~{total/0.73e6:.0f} bcm at 0.73 Mt/bcm)")
        print(f"{'exp':4} {'imp':4} {'Mt':>8} {'bcm':>6} {'$bn':>6} {'own_Mt':>7} {'mir_Mt':>7}")
        for (a, b), v in top[:60]:
            print(f"{a:4} {b:4} {v['t']/1e6:8.2f} {v['t']/0.73e6:6.1f} {v['usd']/1e9:6.2f} {v['own_t']/1e6:7.2f} {v['mirror_t']/1e6:7.2f}")
        hidden = [(r.get("reporterISO"), r.get("partnerISO"), r.get("partnerDesc"), (r.get("netWgt") or 0) / 1e9)
                  for r in rows if r.get("partnerISO") in ("_X", "X1", "XX", "W00", None) or str(r.get("partnerCode")) in ("490", "899", "839", "577", "636", "838", "879")]
        hidden = sorted([h for h in hidden if h[3] > 0.05], key=lambda h: -h[3])
        print("non-country partners (>0.05 Mt):", hidden[:20])
        silent = sorted({a for (a, b) in pairs if pairs[(a, b)]["own_t"] == 0 and pairs[(a, b)]["mirror_t"] > 1e6})
        print("exporters seen only via mirrors (>1 Mt pairs):", silent)

    head("COMTRADE mode of transport split (motCode, all reporters, 2024)")
    for hs in ("271121", "2709", "2710"):
        try:
            rows = comtrade({"period": "2024", "cmdCode": hs, "flowCode": "M", "partnerCode": "0",
                             "partner2Code": "0", "customsCode": "C00", "includeDesc": "true"})
        except Exception as e:  # noqa: BLE001
            print(f"{hs}: ERR {e}")
            continue
        by = defaultdict(float)
        desc = {}
        rep_by = defaultdict(set)
        for r in rows:
            m = str(r.get("motCode"))
            by[m] += (r.get("netWgt") or 0) / 1e9
            desc[m] = r.get("motDesc")
            if m != "0" and (r.get("netWgt") or 0) > 0:
                rep_by[m].add(r.get("reporterISO"))
        print(f"\nHS {hs}: rows={len(rows)}")
        for m, v in sorted(by.items(), key=lambda kv: -kv[1]):
            print(f"  mot {m:>5} {str(desc.get(m))[:40]:40} {v:9.1f} Mt  reporters={len(rep_by[m])} {sorted(x for x in rep_by[m] if x)[:25]}")
    # Partner detail for pipeline-coded imports
    for hs in ("271121", "2709"):
        for mot in ("9110", "9100", "9000"):
            try:
                rows = comtrade({"period": "2024", "cmdCode": hs, "flowCode": "M", "partner2Code": "0", "customsCode": "C00",
                                 "motCode": mot, "includeDesc": "true"})
            except Exception as e:  # noqa: BLE001
                print(f"{hs} mot {mot}: ERR {e}")
                continue
            rows = [r for r in rows if str(r.get("partnerCode")) != "0" and (r.get("netWgt") or 0) > 0]
            if not rows:
                print(f"{hs} mot {mot}: no partner rows")
                continue
            print(f"\n{hs} mot {mot} ({rows[0].get('motDesc')}): {len(rows)} partner rows")
            for r in sorted(rows, key=lambda r: -(r.get("netWgt") or 0))[:30]:
                print(f"   {r.get('partnerISO')} -> {r.get('reporterISO')} {(r.get('netWgt') or 0)/1e9:8.2f} Mt")


# ------------------------------------------------------------------ others

def probe_entsog() -> None:
    head("ENTSOG Transparency Platform API")
    base = "https://transparency.entsog.eu/api/v1"
    for path, params in [
        ("operators", {"limit": 3}),
        ("points", {"limit": 3}),
        ("operationalPoints", {"limit": 3}),
        ("interconnections", {"limit": 3}),
        ("connectionPoints", {"limit": 3}),
        ("aggregateInterconnections", {"limit": 3}),
        ("operationalData", {"limit": 5, "indicator": "Physical Flow", "periodType": "day", "from": "2026-12-10", "to": "2026-12-11"}),
        ("aggregatedData", {"limit": 5, "periodType": "day", "from": "2026-12-10", "to": "2026-12-11"}),
    ]:
        body = show(f"{base}/{path}", params, n=1500)
        if body:
            try:
                d = json.loads(body)
                meta = d.get("meta")
                key = [k for k in d if k != "meta"]
                print("  meta:", meta, "keys:", key)
                for k in key:
                    if isinstance(d[k], list) and d[k]:
                        print("  first item fields:", sorted(d[k][0].keys()))
            except Exception:  # noqa: BLE001
                pass
    # Volume of a full day of cross-border physical flows
    show(f"{base}/operationalData", {"limit": 1, "indicator": "Physical Flow", "periodType": "day",
                                     "from": "2026-12-10", "to": "2026-12-10", "isTransportData": "true"}, n=600)


def probe_gassco() -> None:
    head("Gassco")
    show("https://umm.gassco.no/", grep=r"(?:href|src)=\"[^\"]+\"")
    show("https://flow.gassco.no/", grep=r"(?:href|src)=\"[^\"]+\"")
    show("https://umm.gassco.no/api/", n=600)
    show("https://www.gassco.no/en/our-activities/transport-capacity/", grep=r"(?:href)=\"[^\"]+\"")


def probe_eia() -> None:
    head("EIA")
    show("https://www.eia.gov/naturalgas/data.php", grep=r"href=\"[^\"]*(?:[Ss]tate[^\"]*|pipeline[^\"]*|\.xlsx?)\"")
    show("https://www.eia.gov/naturalgas/pipelines/EIA-StatetoStateCapacity.xlsx", n=80)
    show("https://www.eia.gov/dnav/ng/ng_move_poe1_a_EPG0_IRP_Mmcf_a.htm", grep=r">[A-Z][A-Za-z ,.]+(?:, [A-Z]{2})?<")
    show("https://www.eia.gov/dnav/ng/ng_move_poe2_a_EPG0_ENP_Mmcf_a.htm", grep=r">[A-Z][A-Za-z ,.]+(?:, [A-Z]{2})?<")
    show("https://api.eia.gov/v2/natural-gas/move/", {"api_key": "DEMO_KEY"}, n=600)
    show("https://services7.arcgis.com/FGr1D95XCGALKXqM/arcgis/rest/services/Natural_Gas_Interstate_and_Intrastate_Pipelines_1/FeatureServer/0", {"f": "json"}, n=600)
    show("https://services7.arcgis.com/FGr1D95XCGALKXqM/arcgis/rest/services/Crude_Oil_Pipelines_1/FeatureServer/0", {"f": "json"}, n=600)
    show("https://atlas.eia.gov/search", {"q": "pipeline"}, n=300)


def probe_cer() -> None:
    head("Canada Energy Regulator (open.canada.ca CKAN)")
    body = show("https://open.canada.ca/data/api/action/package_search", {"q": "pipeline throughput capacity", "rows": 15}, n=0)
    if body:
        d = json.loads(body)
        for p in d.get("result", {}).get("results", []):
            print(" *", p.get("title"), "|", p.get("organization", {}).get("name"), "| licence:", p.get("license_id"))
            for res in p.get("resources", [])[:6]:
                print("     -", res.get("format"), res.get("url"))
    show("https://www.cer-rec.gc.ca/open/energy/throughput-capacity/", grep=r"href=\"[^\"]+\.csv\"")


def probe_gem() -> None:
    head("Global Energy Monitor")
    for url in ["https://globalenergymonitor.org/projects/global-gas-infrastructure-tracker/",
                "https://globalenergymonitor.org/projects/global-oil-infrastructure-tracker/",
                "https://globalenergymonitor.org/projects/global-gas-infrastructure-tracker/download-data/",
                "https://globalenergymonitor.org/projects/global-oil-infrastructure-tracker/download-data/",
                "https://globalenergymonitor.org/creative-commons/"]:
        show(url, grep=r"(?:href|src)=\"[^\"]*(?:download|xlsx|geojson|csv|creativecommons|licen[sc]e|map|tracker-map|summary|zenodo|\.json)[^\"]*\"|CC BY[^<]{0,80}|Creative Commons[^<]{0,120}")
    for url in ["https://globalenergymonitor.github.io/maps/trackers/ggit/",
                "https://globalenergymonitor.github.io/maps/trackers/goit/",
                "https://globalenergymonitor.github.io/maps/trackers/ggit/config.js",
                "https://globalenergymonitor.github.io/maps/trackers/goit/config.js"]:
        show(url, grep=r"https?://[^\"' )]+|(?:csv|geojson|json)[A-Za-z]*\s*:\s*['\"][^'\"]+['\"]")
    show("https://api.github.com/repos/GlobalEnergyMonitor/maps/contents/trackers", grep=r"\"name\": \"[^\"]+\"")
    show("https://api.github.com/repos/GlobalEnergyMonitor/maps/contents/trackers/ggit", grep=r"\"(?:name|size|download_url)\": [^,]+")
    show("https://api.github.com/repos/GlobalEnergyMonitor/maps/contents/trackers/goit", grep=r"\"(?:name|size|download_url)\": [^,]+")


def probe_china() -> None:
    head("China customs")
    show("http://stats.customs.gov.cn/", n=300)
    show("http://english.customs.gov.cn/statics/report/monthly.html", grep=r"href=\"[^\"]+\"")


def main() -> int:
    which = sys.argv[1:] or ["gem", "entsog", "gassco", "eia", "cer", "china", "comtrade"]
    fns = {"comtrade": probe_comtrade, "entsog": probe_entsog, "gassco": probe_gassco, "eia": probe_eia,
           "cer": probe_cer, "gem": probe_gem, "china": probe_china}
    for w in which:
        try:
            fns[w]()
        except Exception as e:  # noqa: BLE001
            print(f"!! section {w} failed: {type(e).__name__}: {e}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
