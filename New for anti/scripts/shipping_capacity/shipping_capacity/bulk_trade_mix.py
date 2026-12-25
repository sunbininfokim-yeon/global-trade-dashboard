"""Bulk cargo flows (dry bulk, tankers, LNG) between economies, on sea lanes.

The container view (global_trade_mix) works in money: HS-2 chapters, value
turned into tonnes and TEU. Bulk is reported in tonnes, per commodity, so this
collector reads UN Comtrade annual net weight for a handful of HS 4/6 codes
(iron ore, coal, grain, bauxite, crude, clean products, LNG) and puts each
country pair on the shortest sea route between that commodity's
representative ports.

What it does to the numbers, in order (each step is visible in the output):

1. A pair's tonnage is the larger of the exporter's report and the
   importer's (mirror) report, per HS code. Where both report, the two agree
   to within a few percent (feasibility probe, 2026-12), so mirrors fill the
   countries that report nothing (Russia, Guinea, UAE, Iraq, Qatar...).
2. Exports booked to a hidden partner ("areas n.e.s.", and Saudi Arabia's
   ``490``) are not a destination; they are counted aside and the importers'
   mirrors carry those flows instead. Counting both doubles crude and LNG.
3. Pipelines, rail and rivers are not in the mode-of-transport field for most
   reporters, so a small rule table takes them out (``sea_share``).
4. Annual data only: 13 of the bulk economies publish no monthly figures.
   "Now" comes from PortWatch's observed chokepoint transits.

Run:
    python -m shipping_capacity.bulk_trade_mix --fetch-if-stale   # Comtrade key
    python -m shipping_capacity.bulk_trade_mix --lanes             # needs searoute
    python -m shipping_capacity.bulk_trade_mix                     # build only
"""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT.parents[1] / "public" / "data"
CONFIG_PATH = ROOT / "config" / "bulk_trade_mix.json"
GLOBAL_LANES_CONFIG = ROOT / "config" / "global_lanes.json"
RAW_PATH = ROOT / "generated" / "bulk_trade_raw.csv.gz"
RAW_META_PATH = ROOT / "generated" / "bulk_trade_raw_meta.json"
PORT_SIZES_PATH = ROOT / "generated" / "bulk_port_sizes.json"
PORTWATCH_PORTS_URL = "https://services9.arcgis.com/weJ1QsnbMYJlCHdG/ArcGIS/rest/services/Daily_Ports_Data/FeatureServer/0/query"
PORT_FIELDS = ("portcalls_dry_bulk", "portcalls_tanker", "import_dry_bulk", "export_dry_bulk", "import_tanker", "export_tanker")
LANES_PATH = DATA / "bulk_lanes_v1.json"
OUTPUT_PATH = DATA / "bulk_trade_mix_v1.json"
PORTS_YEAR_PATH = DATA / "resource_ports_v1.json"
TERMINALS_PATH = DATA / "port_terminals_v1.json"
CROP_STAGES_PATH = DATA / "crop_stages_v1.json"
CAPACITY_PATH = DATA / "shipping_capacity_v1.json"
ANNUAL_URL = "https://comtradeapi.un.org/data/v1/get/C/A/HS"
RAW_FIELDS = ["year", "hs", "reporter", "partner", "flow", "net_wgt_kg", "value_usd", "wgt_estimated"]
RAW_MAX_AGE_DAYS = 30
SPLIT_MIN_T = 3_000_000  # a pair below this a year stays on each country's main port
OBSERVED_MAX_KM = 280  # the Zhanjiang node also stands for Fangcheng (about 260 km); 290+ would pull Nanjing to Lianyungang
TERMINAL_MAX_KM = 160  # a terminal further than this from the port we route to is another port's
TERMINAL_MAX_MT = {"coal": 200, "lng": 60}
UNIT_CHECK_MIN_KG = 200_000_000  # below this a year an odd price is not worth repairing
MIN_LANE_T = 200_000  # a pair below this a year is counted, not drawn or routed
OBSERVED_MIN_DAYS = 300


# --------------------------------------------------------------------- config

def segments(config: dict[str, Any]) -> list[dict[str, Any]]:
    return config["segments"]


def hs_to_segment(config: dict[str, Any]) -> dict[str, str]:
    return {hs: seg["id"] for seg in segments(config) for hs in seg["hs"]}


def reporter_codes(config: dict[str, Any]) -> dict[str, str]:
    """iso3 -> Comtrade reporter code, for every economy asked about."""

    out = {c["iso3"]: c["m49"] for c in config["countries"] if c.get("reports", True)}
    out.update(config.get("extra_reporters", {}))
    return out


def code_to_iso(config: dict[str, Any]) -> dict[str, str]:
    out = {v: k for k, v in reporter_codes(config).items()}
    out.update({c["m49"]: c["iso3"] for c in config["countries"]})
    out.update(config.get("partner_code_alias", {}))
    return out


def years(config: dict[str, Any], today: date) -> list[str]:
    return [str(today.year - k) for k in range(1, int(config.get("years_back", 2)) + 1)]


def fetch_spec(config: dict[str, Any], today: date) -> dict[str, Any]:
    return {"hs": sorted(hs_to_segment(config)), "reporters": sorted(reporter_codes(config).values(), key=int),
            "years": years(config, today)}


# ---------------------------------------------------------------------- fetch

class ComtradeClient:
    def __init__(self, api_key: str, timeout_seconds: int = 180) -> None:
        self.api_key = api_key
        self.timeout_seconds = timeout_seconds
        self.calls = 0

    def annual(self, *, hs: str, year: str, reporters: Iterable[str]) -> list[dict[str, Any]]:
        params = {"reporterCode": ",".join(reporters), "period": year, "cmdCode": hs, "flowCode": "X,M",
                  "partner2Code": "0", "customsCode": "C00", "motCode": "0", "includeDesc": "false"}
        request = urllib.request.Request(ANNUAL_URL + "?" + urllib.parse.urlencode(params), headers={
            "Ocp-Apim-Subscription-Key": self.api_key, "User-Agent": "global-trade-dashboard/1.0", "Accept": "application/json"})
        self.calls += 1
        with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
            body = json.load(response)
        if not isinstance(body, dict) or body.get("error") or not isinstance(body.get("data"), list):
            raise RuntimeError(f"Comtrade error: {str(body.get('error') if isinstance(body, dict) else body)[:200]}")
        if body.get("mayBeTruncated"):
            raise RuntimeError(f"Comtrade response may be truncated ({hs} {year})")
        return body["data"]


def _num(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value or value < 0:
        return None
    return float(value)


def fetch(config: dict[str, Any], client: Any, today: date, sleep: Callable[[float], None] = time.sleep) -> list[dict[str, Any]]:
    spec = fetch_spec(config, today)
    rows: list[dict[str, Any]] = []
    for year in spec["years"]:
        for hs in spec["hs"]:
            for attempt in range(4):
                sleep(2.5)
                try:
                    data = client.annual(hs=hs, year=year, reporters=spec["reporters"])
                    break
                except urllib.error.HTTPError as exc:
                    if exc.code not in (429, 500, 502, 503, 504) or attempt == 3:
                        raise
                    sleep(15 * (attempt + 1))
            for r in data:
                kg = _num(r.get("netWgt"))
                if str(r.get("partnerCode")) == "0" or not kg:
                    continue
                rows.append({"year": year, "hs": hs, "reporter": str(r.get("reporterCode")), "partner": str(r.get("partnerCode")),
                             "flow": r.get("flowCode"), "net_wgt_kg": round(kg), "value_usd": round(_num(r.get("primaryValue")) or 0),
                             "wgt_estimated": int(bool(r.get("isNetWgtEstimated")))})
    return rows


def write_raw(rows: list[dict[str, Any]], spec: dict[str, Any], calls: int, now: datetime) -> None:
    RAW_PATH.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(RAW_PATH, "wt", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=RAW_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    RAW_META_PATH.write_text(json.dumps({**spec, "fetched_at": now.isoformat(timespec="seconds"), "rows": len(rows), "calls": calls},
                                        ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def read_raw(path: Path = RAW_PATH) -> list[dict[str, Any]]:
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return [{**r, "net_wgt_kg": float(r["net_wgt_kg"]), "value_usd": float(r["value_usd"] or 0),
                 "wgt_estimated": int(r["wgt_estimated"])} for r in csv.DictReader(f)]


def raw_stale(meta: dict[str, Any] | None, config: dict[str, Any], today: date) -> bool:
    if not meta:
        return True
    spec = fetch_spec(config, today)
    if any(meta.get(k) != v for k, v in spec.items()):
        return True
    fetched = datetime.fromisoformat(meta["fetched_at"]).date()
    return (today - fetched).days > RAW_MAX_AGE_DAYS


def fetch_port_sizes(config: dict[str, Any], today: date, sleep: Callable[[float], None] = time.sleep) -> dict[str, Any]:
    """PortWatch Daily_Ports_Data summed per port over the last 365 days.

    Cargo per call (import + export tonnes / calls, by ship type) is the size
    of the ships that actually use a port: PortWatch estimates tonnes from each
    call's AIS DWT and draught. One statistics query per batch of countries."""

    iso3 = sorted({c["iso3"] for c in config["countries"]})
    since = date.fromordinal(today.toordinal() - 365).isoformat()
    ports: list[dict[str, Any]] = []
    for i in range(0, len(iso3), 6):
        batch = iso3[i:i + 6]
        params = {
            "where": "ISO3 IN (" + ",".join(f"'{c}'" for c in batch) + f") AND date >= DATE '{since}'",
            "outStatistics": json.dumps([{"statisticType": "sum", "onStatisticField": f, "outStatisticFieldName": f} for f in PORT_FIELDS]),
            "groupByFieldsForStatistics": "portid,portname,ISO3",
            "returnGeometry": "false", "resultRecordCount": "2000", "f": "json"}
        request = urllib.request.Request(PORTWATCH_PORTS_URL + "?" + urllib.parse.urlencode(params),
                                         headers={"User-Agent": "global-trade-dashboard/1.0"})
        sleep(1.0)
        with urllib.request.urlopen(request, timeout=120) as response:
            payload = json.load(response)
        if "error" in payload:
            raise RuntimeError(f"PortWatch ports API error: {payload['error']}")
        for feature in payload.get("features", []):
            a = feature["attributes"]
            if (a.get("portcalls_dry_bulk") or 0) + (a.get("portcalls_tanker") or 0) < 50:
                continue
            ports.append({"portid": a.get("portid"), "portname": a.get("portname"), "iso3": a.get("ISO3"),
                          **{f: round(a.get(f) or 0) for f in PORT_FIELDS}})
    ports.sort(key=lambda p: (p["iso3"], -(p["export_dry_bulk"] + p["export_tanker"])))
    return {"source": "IMF PortWatch Daily_Ports_Data (sum of daily values)", "since": since,
            "fetched_on": today.isoformat(), "ports": ports}


# --------------------------------------------------------------------- matrix

def repair_weights(config: dict[str, Any], rows: list[dict[str, Any]], min_kg: float = UNIT_CHECK_MIN_KG) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Rows whose weight cannot be right, re-weighed from their value.

    Oil and gas have one world price, so a big flow declared at a fifth of the year's median
    USD/t is a unit error in the declaration (Thailand 2025: Indonesian crude at 33 USD/t). Its
    tonnes become value / median. Bulk solids are left alone: border prices really differ."""

    seg_of, check = hs_to_segment(config), set(config.get("unit_value_check", []))
    price: dict[tuple[str, str], list[float]] = defaultdict(list)
    usable = lambda r: seg_of.get(r["hs"]) in check and r["net_wgt_kg"] >= min_kg and r["value_usd"] > 0
    for r in rows:
        if usable(r):
            price[(r["hs"], r["year"])].append(r["value_usd"] / r["net_wgt_kg"])
    median = {k: sorted(v)[len(v) // 2] for k, v in price.items() if len(v) >= 10}
    out, fixed = [], []
    for r in rows:
        mid = median.get((r["hs"], r["year"]))
        if mid and usable(r) and r["value_usd"] / r["net_wgt_kg"] < mid / 5:
            kg = r["value_usd"] / mid
            fixed.append({"segment": seg_of[r["hs"]], "hs": r["hs"], "year": r["year"], "reporter": r["reporter"], "partner": r["partner"], "flow": r["flow"],
                          "declared_t": round(r["net_wgt_kg"] / 1000), "used_t": round(kg / 1000)})
            r = {**r, "net_wgt_kg": kg}
        out.append(r)
    return out, fixed


def matrix(config: dict[str, Any], rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Country-pair tonnes per segment: max(exporter report, importer mirror) per HS code.

    Returns {"pairs": {(seg, origin, dest): {...}}, "hidden": {(seg, reporter): t}}.
    Origins/destinations are ISO3 for configured economies, ``m:<code>`` otherwise.
    """

    rows, repaired = repair_weights(config, rows)
    seg_of = hs_to_segment(config)
    iso = code_to_iso(config)
    repaired = [{**r, "reporter": iso.get(r["reporter"], r["reporter"]), "partner": iso.get(r["partner"], r["partner"])} for r in repaired]
    hidden_codes = set(config.get("hidden_partner_codes", []))
    hidden_by = {r: set(v) for r, v in config.get("hidden_by_reporter", {}).items()}
    excluded = {(e["reporter"], e["segment"]) for e in config.get("excluded", [])}
    name = lambda code: iso.get(code, f"m:{code}")

    # Latest year each (reporter, hs, flow) reported.
    latest: dict[tuple[str, str, str], str] = {}
    for r in rows:
        key = (r["reporter"], r["hs"], r["flow"])
        latest[key] = max(latest.get(key, ""), r["year"])

    x: dict[tuple[str, str, str], list] = defaultdict(lambda: [0.0, 0.0, ""])  # (hs, o, d) -> [t, usd, year]
    m: dict[tuple[str, str, str], list] = defaultdict(lambda: [0.0, 0.0, ""])
    hidden: dict[tuple[str, str], float] = defaultdict(float)
    for r in rows:
        if r["year"] != latest[(r["reporter"], r["hs"], r["flow"])]:
            continue
        seg = seg_of.get(r["hs"])
        if not seg:
            continue
        reporter, partner = name(r["reporter"]), r["partner"]
        t = r["net_wgt_kg"] / 1000.0
        if r["flow"] == "X":
            if (reporter, seg) in excluded:
                continue
            if partner in hidden_codes or partner in hidden_by.get(reporter, set()):
                hidden[(seg, reporter)] += t
                continue
            cell = x[(r["hs"], reporter, name(partner))]
        elif r["flow"] == "M":
            if partner in hidden_codes:
                continue
            if (name(partner), seg) in excluded:
                continue
            cell = m[(r["hs"], name(partner), reporter)]
        else:
            continue
        cell[0] += t
        cell[1] += r["value_usd"]
        cell[2] = r["year"]

    # An exporter whose own figures cannot be right: the importer's report wins where there is one.
    prefer_mirror = {(e["reporter"], e["segment"]) for e in config.get("prefer_importer", [])}
    pairs: dict[tuple[str, str, str], dict[str, Any]] = {}
    for key in set(x) | set(m):
        hs, origin, dest = key
        if origin == dest:
            continue
        own, mirror = x.get(key, [0.0, 0.0, ""]), m.get(key, [0.0, 0.0, ""])
        use = own if own[0] >= mirror[0] else mirror
        if mirror[0] > 0 and (origin, seg_of[hs]) in prefer_mirror:
            use = mirror
        if use[0] <= 0:
            continue
        cell = pairs.setdefault((seg_of[hs], origin, dest), {"t": 0.0, "usd": 0.0, "own_t": 0.0, "mirror_t": 0.0, "years": set()})
        cell["t"] += use[0]
        cell["usd"] += use[1]
        cell["own_t" if use is own else "mirror_t"] += use[0]
        cell["years"].add(use[2])
    return {"pairs": pairs, "hidden": dict(hidden), "repaired": repaired}


def sea_share(config: dict[str, Any], seg: str, origin: str, dest: str) -> tuple[float, str | None]:
    for rule in config.get("sea_share", []):
        if rule.get("segments") and seg not in rule["segments"]:
            continue
        if (rule["a"], rule["b"]) == (origin, dest) or (rule.get("both_ways") and (rule["b"], rule["a"]) == (origin, dest)):
            return float(rule["share"]), rule.get("note_ko")
    return 1.0, None


def port_for(country: dict[str, Any] | None, seg: str, partner_group: str | None,
             partner: str | None = None, role: str | None = None) -> str | None:
    """Port a country uses for a cargo. ``port_overrides`` come first: they can depend on the
    partner country and on the direction (role "export" or "import")."""

    if not country:
        return None
    for rule in country.get("port_overrides") or []:
        if (seg in rule["segments"] and partner in rule["partners"]
                and rule.get("role") in (None, role)):
            return rule["port"]
    if partner_group and partner_group in (country.get("ports_by_dest_group") or {}):
        return country["ports_by_dest_group"][partner_group]
    return (country.get("ports") or {}).get(seg, country.get("port"))


def node(countries: dict[str, dict[str, Any]], iso3: str, seg: str) -> dict[str, Any] | None:
    """The country as an economy on the map for this cargo; one with ``segments`` counts only for those."""

    c = countries.get(iso3)
    return c if c and ("segments" not in c or seg in c["segments"]) else None


def min_lane_t(config: dict[str, Any], seg: str) -> float:
    """Pairs below this a year are counted, not drawn; a segment can set its own floor."""

    return next((s["min_lane_t"] for s in config["segments"] if s["id"] == seg and "min_lane_t" in s), MIN_LANE_T)


def harvests(config: dict[str, Any], stages: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Harvest windows of the exporters named in config, from the crop-stage calendar."""

    out = []
    for row in config.get("harvest_regions", []):
        windows = []
        for ref in row["regions"]:
            region, crop = ref.split(":")
            for entry in ((stages or {}).get("regions") or {}).get(region, []):
                if entry["crop"] == crop:
                    windows += [{"area_ko": entry["area_ko"], "start": s["start"], "end": s["end"]} for s in entry["stages"] if s["kind"] == "harvest"]
        if windows:
            out.append({"segment": row["segment"], "country": row["country"], "windows": windows})
    return out


def port_km(a: list[float], b: list[float]) -> float:
    dy, dx = a[1] - b[1], (a[0] - b[0]) * math.cos(math.radians((a[1] + b[1]) / 2))
    return math.hypot(dx, dy) * 111.2


def observed_ports(config: dict[str, Any], data: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    """port id -> PortWatch tonnes over the last year, whole port by ship type (Mt).

    Every PortWatch port counts once, for the nearest port of its country we route to, within
    ``OBSERVED_MAX_KM``. It covers all cargo and coastal trade: a ceiling to hold the estimated
    split against, not a commodity figure."""

    by_iso: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for p in config["ports"]:
        by_iso[p["iso3"]].append(p)
    out: dict[str, dict[str, Any]] = {}
    for country in (data or {}).get("countries", []):
        for row in country.get("ports", []):
            near = min(by_iso.get(country["iso3"], []), key=lambda p: port_km(p["coordinates"], row["coordinates"]), default=None)
            if not near or not row.get("coordinates") or port_km(near["coordinates"], row["coordinates"]) > OBSERVED_MAX_KM:
                continue
            cell = out.setdefault(near["id"], {"names": []})
            total = 0.0
            for kind in ("dry_bulk", "tanker"):
                year = (row.get("year") or {}).get(kind) or {}
                for flow in ("import", "export"):
                    t = year.get(f"{flow}_t") or 0
                    cell[f"{kind}_{flow}"] = cell.get(f"{kind}_{flow}", 0) + t
                    total += t
            cell["names"].append((total, row["name"]))
    return {pid: {**{k: round(v / 1e6, 1) for k, v in cell.items() if k != "names" and v >= 5e4},
                  "names": [n for t, n in sorted(cell["names"], reverse=True) if t >= 1e6][:4]} for pid, cell in sorted(out.items())}


def terminals_by_port(config: dict[str, Any], data: dict[str, Any] | None, used: dict[str, dict[str, set[str]]]) -> dict[str, dict[str, list[dict[str, Any]]]]:
    """segment -> port id -> the operating terminals behind it, with design capacity (Mt a year).

    From GEM's coal and LNG terminal trackers (port_terminals_v1.json). A terminal belongs to the
    nearest port of its country that the cargo uses, within ``TERMINAL_MAX_KM``. Capacities no
    single terminal can have (unit slips in the source) are shown without a number."""

    ports = {p["id"]: p for p in config["ports"]}
    seen = {t["id"]: t for rows in ((data or {}).get("ports") or {}).values() for t in rows}
    out: dict[str, dict[str, list[dict[str, Any]]]] = {s: defaultdict(list) for s in config.get("terminal_segments", [])}

    for t in seen.values():
        seg = t["cargo"]
        running = [u for u in t.get("units", []) if u.get("status") == "operating"]
        forced = next((p for word, p in (config.get("terminals_assign") or {}).items() if word in t["name"] and p in used.get(seg, ())), None)
        near = sorted((0 if p == forced else port_km(t["coordinates"], ports[p]["coordinates"]), p) for p in used.get(seg, ()) if ports[p]["iso3"] == t["iso3"])
        if seg not in out or not near or near[0][0] > TERMINAL_MAX_KM:
            continue
        # Only the side the port works for this cargo: Sabine Pass exports, its old import tanks do not count.
        units = [u for u in running if set(u.get("direction") or []) & used[seg][near[0][1]]]
        if not units:
            continue
        cap = {u["id"]: u["capacity"]["value"] for u in units if (u.get("capacity") or {}).get("value")}
        total = round(sum(cap.values()), 1)
        name = re.sub(r"\s*(LNG|Coal)?\s*(Terminal|Port)?\s*(\([^)]*\))?$", r"", t["name"]).strip() or t["name"]
        out[seg][near[0][1]].append({"name": name, **({"mt": total} if 0 < total <= TERMINAL_MAX_MT[seg] else {})})
    for x in config.get("terminals_extra", []):
        if x["port"] in used.get(x["segment"], ()):
            out[x["segment"]][x["port"]] += [n if isinstance(n, dict) else {"name": n} for n in x["names"]]
    return {seg: {p: sorted(rows, key=lambda r: -r.get("mt", 0)) for p, rows in sorted(by.items())} for seg, by in out.items()}


def port_options(country: dict[str, Any] | None, seg: str, partner_group: str | None,
                 partner: str | None, role: str, sea_t: float) -> list[tuple[str, float]]:
    """Ports a pair's cargo goes through, with each one's share (sums to 1).

    ``port_splits`` divides a country's cargo over several ports; the shares are national
    estimates (no public source gives port-to-port tonnes). A small pair, or one with a
    partner-specific port, stays on one port."""

    single = port_for(country, seg, partner_group, partner, role)
    if not country or not single:
        return []
    fixed = any(seg in r["segments"] and partner in r["partners"] and r.get("role") in (None, role)
                for r in country.get("port_overrides") or [])
    # The first split that fits: one with ``partners`` (countries or groups) serves only them.
    split = next((s for s in country.get("port_splits") or [] if s["segment"] == seg and s["role"] == role
                  and ("partners" not in s or partner in s["partners"] or partner_group in s["partners"])), None)
    if fixed or not split:
        return [(single, 1.0)]
    if sea_t < split.get("min_t", SPLIT_MIN_T):
        return [(max(split["ports"], key=lambda p: p["share"])["port"], 1.0)]
    total = sum(p["share"] for p in split["ports"])
    return [(p["port"], p["share"] / total) for p in split["ports"]]


def port_pairs(o: dict[str, Any], d: dict[str, Any], seg: str, sea_t: float) -> list[tuple[str, str, float]]:
    """(loading port, discharge port, share) for a country pair: the two splits multiplied."""

    return [(a, b, sa * sb)
            for a, sa in port_options(o, seg, d["group"], d["iso3"], "export", sea_t)
            for b, sb in port_options(d, seg, o["group"], o["iso3"], "import", sea_t) if a != b]


def lane_key(a: str, b: str, restrictions: Iterable[str] = ()) -> str:
    """``A|B`` (sorted ports), plus ``#panama+suez`` for a variant that avoids passages."""

    base = "|".join(sorted((a, b)))
    extra = sorted(set(restrictions))
    return base + ("#" + "+".join(extra) if extra else "")


def classes(config: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {c["id"]: c for c in config["classes"]}


def _members(config: dict[str, Any], items: Iterable[str]) -> set[str]:
    """Country codes and group ids -> country codes."""

    groups = {c["iso3"]: c["group"] for c in config["countries"]}
    out = set()
    for item in items:
        out |= {iso for iso, g in groups.items() if g == item} if item not in groups else {item}
    return out


def route_for(config: dict[str, Any], seg: str, origin: str, dest: str) -> dict[str, Any] | None:
    for route in config.get("routes", []):
        if seg in route["segments"] and origin in _members(config, route["from"]) and dest in _members(config, route["to"]):
            return route
    return None


def class_for(config: dict[str, Any], seg: str, origin: str, dest: str, a_port: str, b_port: str,
              distance_nm: float | None) -> tuple[str, str | None]:
    """Representative size class for a pair, and the Baltic-style route that set it.

    Order: a named route's class, else the segment's distance rule; then
    capped by either end's port limit (Baltic, Black Sea, Kalimantan...)."""

    cls_by_id = classes(config)
    segment = next(s for s in segments(config) if s["id"] == seg)
    route = route_for(config, seg, origin, dest)
    if route:
        cls = route["class"]
    else:
        cls = next(c for floor, c in segment["class_rules"] if (distance_nm or 0) >= floor)
    ports = {p["id"]: p for p in config["ports"]}
    for port in (a_port, b_port):
        cap = (ports.get(port, {}).get("class_caps") or {}).get(seg)
        if cap and cls_by_id[cap]["rank"] < cls_by_id[cls]["rank"]:
            cls = cap
    return cls, route["id"] if route else None


def apply_class_mix(config: dict[str, Any], items: list[dict[str, Any]]) -> None:
    """A named route can split its cargo over several sizes (Qatar LNG on Q-Max, Q-Flex and
    conventional ships). A route mix is a sourced, route-specific split, so it overrides the
    PortWatch per-port calibration (a port's average call mixes every cargo it handles);
    a port cap still wins -- if the cap moved the route's class, the mix is not applied."""

    routes = {r["id"]: r for r in config.get("routes", [])}
    for it in items:
        route = routes.get(it.get("route") or "")
        mix = (route or {}).get("class_mix")
        if not mix or it["cls"] != route["class"]:
            continue
        total = sum(mix.values())
        it["parts"] = [(cls, share / total) for cls, share in mix.items() if share > 0]


def port_class_mix(config: dict[str, Any], seg: str, cls: str, a: str, b: str) -> dict[str, float] | None:
    """Ship sizes a loading port is known to use for a cargo (ore ports loading Valemaxes).

    A size flagged ``explicit_only`` sails only to ports that list it in ``accepts``; elsewhere
    its share goes to the pair's ordinary class."""

    ports, cls_by_id = {p["id"]: p for p in config["ports"]}, classes(config)
    mix = (ports.get(a, {}).get("class_mix") or {}).get(seg)
    if not mix:
        return None
    out: dict[str, float] = defaultdict(float)
    for c, share in mix.items():
        ok = not cls_by_id[c].get("explicit_only") or c in ports.get(b, {}).get("accepts", [])
        out[c if ok else cls] += share
    total = sum(out.values())
    return {c: share / total for c, share in out.items()}


def apply_port_mix(config: dict[str, Any], items: list[dict[str, Any]]) -> None:
    for it in items:
        mix = port_class_mix(config, it["seg"], it["cls"], it["a"], it["b"])
        if mix:
            it["parts"] = list(mix.items())


def tc_for(config: dict[str, Any], cls: str, origin: str, dest: str, a_port: str, b_port: str) -> str | None:
    """The Baltic timecharter basket route (C14, P6_82, S8...) a pair's class-part belongs to.

    Within the class's basket, named routes (by country/group) match first;
    the rest go by Atlantic/Pacific basin direction (round voyage, fronthaul, backhaul)."""

    baskets = {b["id"]: b for b in config.get("tc_baskets", [])}
    basin = {p["id"]: p.get("basin") for p in config["ports"]}
    for r in config.get("tc_routes", []):
        if baskets.get(r["basket"], {}).get("class") != cls:
            continue
        if "from" in r:
            if origin in _members(config, r["from"]) and dest in _members(config, r["to"]):
                return r["id"]
        elif basin.get(a_port) == r["from_basin"] and basin.get(b_port) == r["to_basin"]:
            return r["id"]
    return None


def class_lane(get: Callable[[list[str]], dict[str, Any] | None], vessel: dict[str, Any], config: dict[str, Any] | None) -> dict[str, Any] | None:
    """The lane a class takes, asking ``get(restrictions)`` for each variant needed.

    Start from the shortest; close passages the ship cannot use laden and canals not worth
    their toll, and look again: closing Panama may send the lane through Suez."""

    from shipping_capacity.intra_asia_lanes import toll_restrictions

    rule = (config or {}).get("lanes", {}).get("toll_avoid")
    shut: set[str] = set()
    lane = get([])
    while lane:
        more = toll_restrictions(lane, rule)
        if any(r in lane["corridors"] for r in vessel.get("restrictions", [])):
            more |= set(vessel["restrictions"])
        if more <= shut:
            return lane
        shut |= more
        lane = get(sorted(shut))
    return None


def lane_for(lanes_by_key: dict[str, dict[str, Any]], a: str, b: str, vessel: dict[str, Any], config: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """The lane this class actually takes: the shortest, or the variant that avoids a passage
    it cannot use laden (VLCC at Suez, Capesize at Panama) or a canal not worth its toll."""

    return class_lane(lambda shut: lanes_by_key.get(lane_key(a, b, shut)), vessel, config)


def round_trip_days(distance_nm: float, speed_kn: float, port_days: float) -> float:
    """Laden out, ballast back: bulk ships return empty, so a voyage is a round trip."""

    return 2 * distance_nm / (speed_kn * 24) + port_days


# ---------------------------------------------------------------------- lanes

def corridors_config(config: dict[str, Any]) -> list[dict[str, Any]]:
    base = json.loads(GLOBAL_LANES_CONFIG.read_text(encoding="utf-8"))["corridors"]
    return base + config.get("lanes", {}).get("extra_corridors", [])


def needed_lanes(config: dict[str, Any], mat: dict[str, Any]) -> set[tuple[str, str, str, str, str]]:
    """(port a, port b, segment, origin, destination) for every pair worth drawing."""

    countries = {c["iso3"]: c for c in config["countries"]}
    out = set()
    for (seg, origin, dest), cell in mat["pairs"].items():
        o, d = node(countries, origin, seg), node(countries, dest, seg)
        share, _ = sea_share(config, seg, origin, dest)
        if not o or not d or share <= 0 or cell["t"] * share < min_lane_t(config, seg):
            continue
        out |= {(a, b, seg, origin, dest) for a, b, _ in port_pairs(o, d, seg, cell["t"] * share)}
    return out


def build_lanes(config: dict[str, Any], needed: set[tuple[str, str, str, str, str]], existing: dict[str, Any] | None, route: Any) -> dict[str, Any]:
    """Route the port pairs (and passage-avoiding variants) not yet in ``existing``.

    Geography only: a kept lane is reused while its ends still match the
    configured port coordinates."""

    from shipping_capacity.intra_asia_lanes import closure_detours, corridors_crossed, simplify, toll_free_extra, unwrap

    ports = {p["id"]: p for p in config["ports"]}
    corridors = corridors_config(config)
    cls_by_id = classes(config)
    lane_cfg = config.get("lanes", {})
    base_restrictions = list(lane_cfg.get("searoute_restrictions", []))
    digits = lane_cfg.get("coordinate_digits", 1)
    snap = lambda pt: [round(pt[0], digits), round(pt[1], digits)]

    def fresh(lane: dict[str, Any]) -> bool:
        ends = {tuple(snap(lane["path"][0])), tuple(snap(lane["path"][-1]))}
        return ends == {tuple(snap(ports[lane["a"]]["coordinates"])), tuple(snap(ports[lane["b"]]["coordinates"]))} if lane["a"] in ports and lane["b"] in ports else False

    have = {l["key"]: l for l in (existing or {}).get("lanes", []) if l.get("key") and fresh(l)}
    out: dict[str, dict[str, Any]] = {}

    def get(a_id: str, b_id: str, extra_r: list[str]) -> dict[str, Any]:
        key = lane_key(a_id, b_id, extra_r)
        if key in out:
            return out[key]
        if key in have:
            out[key] = have[key]
            return out[key]
        a, b = sorted((ports[a_id], ports[b_id]), key=lambda p: p["id"])
        extra = {"restrictions": sorted(set(base_restrictions) | set(extra_r))}
        feature = route(a["coordinates"], b["coordinates"], units="naut", **extra)
        raw = unwrap([list(a["coordinates"])] + [[float(x), float(y)] for x, y in feature["geometry"]["coordinates"]] + [list(b["coordinates"])])
        path = [[round(x, digits), round(y, digits)] for x, y in simplify(raw, lane_cfg.get("simplify_deg", 0.6))]
        crossed = corridors_crossed(raw, corridors)
        distance = round(float(feature["properties"]["length"]))
        lane = {"key": key, "a": a["id"], "b": b["id"], "distance_nm": distance, "corridors": crossed,
                "closure_detours": closure_detours(a, b, distance, crossed, corridors, route, extra), "path": path}
        spare = toll_free_extra(a, b, lane, route, extra, lane_cfg.get("toll_avoid"))
        if spare is not None:
            lane["toll_free_extra_nm"] = spare
        if extra_r:
            lane["avoids"] = sorted(set(extra_r))
        out[key] = lane
        print(f"routed {key}: {distance}nm {crossed}", file=sys.stderr)
        return lane

    for a_id, b_id, seg, origin, dest in sorted(needed):
        base = get(a_id, b_id, [])
        cls = class_for(config, seg, origin, dest, a_id, b_id, base["distance_nm"])[0]
        # The size mix can move part of a pair one size up or down: route those too.
        for c in {cls, neighbour_class(config, cls, 1, seg, (a_id, b_id)), neighbour_class(config, cls, -1, seg, (a_id, b_id)),
                  *(port_class_mix(config, seg, cls, a_id, b_id) or {})} - {None}:
            class_lane(lambda shut: get(a_id, b_id, shut), cls_by_id[c], config)
    return {"schema_version": "bulk_lanes_v1",
            "method": "searoute shortest sea path between commodity ports; Douglas-Peucker simplified; "
                      "'#...' variants avoid passages a ship class cannot use laden, or canals not worth their toll",
            "ports": config["ports"], "corridors": corridors,
            "lanes": [out[k] for k in sorted(out)]}


# ------------------------------------------------------------- size mix

SIZE_GROUP = {"dry": "dry_bulk", "dirty": "tanker", "clean": "tanker"}  # PortWatch ship types; LNG has none
MIN_PORT_COVERAGE = 0.5  # model tonnes / PortWatch tonnes at the port: below this, other cargo sets the average
MAX_PORT_COVERAGE = 1.5  # above this PortWatch sees only part of the port's exports: too thin a sample


def neighbour_class(config: dict[str, Any], cls: str, step: int, seg: str, ports: Iterable[str]) -> str | None:
    """The next size up (+1) or down (-1) in the same family, within both ports' limits."""

    cls_by_id = classes(config)
    me = cls_by_id[cls]
    cand = next((c for c in config["classes"] if c["family"] == me["family"] and c["rank"] == me["rank"] + step), None)
    if not cand:
        return None
    if cand.get("explicit_only"):  # used only where a port's class_mix names it
        return None
    port_cfg = {p["id"]: p for p in config["ports"]}
    for port in ports:
        cap = (port_cfg.get(port, {}).get("class_caps") or {}).get(seg)
        if cap and cls_by_id[cap]["rank"] < cand["rank"]:
            return None
    return cand["id"]


def observed_cargo_per_call(config: dict[str, Any], sizes: dict[str, Any] | None) -> dict[tuple[str, str], dict[str, Any]]:
    """(our port id, PortWatch ship type) -> tonnes per call, from the PortWatch ports mapped in config."""

    by_name = {(p["iso3"], p["portname"]): p for p in (sizes or {}).get("ports", [])}
    out = {}
    for port in config["ports"]:
        spec = port.get("portwatch") or {}
        for kind in ("dry_bulk", "tanker"):
            names = spec.get(kind, []) if isinstance(spec, dict) else spec
            rows = [by_name[(port["iso3"], n)] for n in names if (port["iso3"], n) in by_name]
            if not rows:
                continue
            calls = sum(r[f"portcalls_{kind}"] for r in rows)
            tonnes = sum(r[f"import_{kind}"] + r[f"export_{kind}"] for r in rows)
            if calls >= 100 and tonnes > 0:
                out[(port["id"], kind)] = {"t_per_call": tonnes / calls, "calls": calls, "tonnes": tonnes, "portwatch": [r["portname"] for r in rows]}
    return out


def calibrate_sizes(config: dict[str, Any], items: list[dict[str, Any]], observed: dict[tuple[str, str], dict[str, Any]]) -> list[dict[str, Any]]:
    """Split each pair's tonnage between its class and the next size, per loading port.

    For each (loading port, PortWatch ship type) with an observation, a share
    s of every pair's tonnage moves one size toward the observed cargo per
    call, s chosen so that the port's modelled voyages match tonnes / observed
    cargo per call. Sets item["parts"] = [(class, share), ...]; returns a
    row per calibrated port for the screen."""

    cls_by_id = classes(config)
    for it in items:
        it["parts"] = [(it["cls"], 1.0)]
    groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for it in items:
        kind = SIZE_GROUP.get(cls_by_id[it["cls"]]["family"])
        if kind:
            groups[(it["a"], kind)].append(it)
    def model_avg(group: list[dict[str, Any]]) -> float:
        return sum(it["sea_t"] for it in group) / sum(it["sea_t"] / cls_by_id[it["cls"]]["cargo_t"] for it in group)

    # PortWatch's tonnes-per-call bias, measured at a reference port whose ships the model knows.
    bias = {}
    for kind, ref in (config.get("size_reference") or {}).items():
        # Only the cargo the reference terminal loads: Juaymah is crude, not Saudi products.
        family = (config.get("size_reference_family") or {}).get(kind)
        group = [it for it in groups.get((ref, kind), []) if not family or cls_by_id[it["cls"]]["family"] == family]
        if group and observed.get((ref, kind)):
            bias[kind] = model_avg(group) / observed[(ref, kind)]["t_per_call"]
    report = []
    fixed_mix = {p["id"]: p["class_mix"] for p in config["ports"] if p.get("class_mix")}
    for (port, kind), group in sorted(groups.items()):
        obs = observed.get((port, kind))
        if not obs:
            continue
        T = sum(it["sea_t"] for it in group)
        v0 = sum(it["sea_t"] / cls_by_id[it["cls"]]["cargo_t"] for it in group)
        model = T / v0
        target = obs["t_per_call"] * bias.get(kind, 1.0)
        coverage = T / obs["tonnes"] if obs.get("tonnes") else None
        row = {"port": port, "kind": kind, "observed_t_per_call": round(obs["t_per_call"]), "target_t_per_call": round(target),
               "bias": round(bias.get(kind, 1.0), 3), "reference": (config.get("size_reference") or {}).get(kind) == port,
               "model_t_per_call_before": round(model),
               "calls": obs["calls"], "portwatch": obs["portwatch"], "tonnes": round(T),
               "coverage": round(coverage, 2) if coverage is not None else None}
        if row["reference"]:
            report.append({**row, "shift": 0, "share": 0.0, "model_t_per_call_after": round(model), "skipped": "reference"})
            continue
        if port in fixed_mix and kind == "dry_bulk":
            # The config names this port's ship sizes: other cargo (soy, salt) blurs the observation,
            # and that cargo keeps its own representative class.
            report.append({**row, "shift": 0, "share": 0.0, "model_t_per_call_after": round(model), "skipped": "port_mix"})
            continue
        if coverage is not None and coverage < MIN_PORT_COVERAGE:
            # The port's average is set mostly by other cargo (imports, products, lakers): not our ships.
            report.append({**row, "shift": 0, "share": 0.0, "model_t_per_call_after": round(model), "skipped": "mixed_port"})
            continue
        if coverage is not None and coverage > MAX_PORT_COVERAGE:
            report.append({**row, "shift": 0, "share": 0.0, "model_t_per_call_after": round(model), "skipped": "thin_sample"})
            continue
        if abs(target / model - 1) < 0.05:
            report.append({**row, "shift": 0, "share": 0.0, "model_t_per_call_after": round(model)})
            continue
        step = -1 if target < model else 1
        alts = [neighbour_class(config, it["cls"], step, it["seg"], (it["a"], it["b"])) or it["cls"] for it in group]
        v1 = sum(it["sea_t"] / cls_by_id[alt]["cargo_t"] for it, alt in zip(group, alts))
        share = 0.0 if v1 == v0 else max(0.0, min(1.0, (T / target - v0) / (v1 - v0)))
        for it, alt in zip(group, alts):
            if alt != it["cls"] and share > 0:
                it["parts"] = [(it["cls"], 1 - share), (alt, share)] if share < 1 else [(alt, 1.0)]
        after = T / ((1 - share) * v0 + share * v1)
        report.append({**row, "shift": step, "share": round(share, 3), "model_t_per_call_after": round(after)})
    return report


# ---------------------------------------------------------------------- build

def portwatch_year(chokepoints_live: dict[str, Any] | None, corridor: str, metric: str) -> tuple[float | None, int, str | None]:
    live = (chokepoints_live or {}).get(corridor) or {}
    history = (((live.get("metric_histories") or {}).get(metric) or {}).get("history")) or []
    values = [x.get("value") for x in history[-365:] if isinstance(x.get("value"), (int, float))]
    if len(values) < OBSERVED_MIN_DAYS:
        return None, len(values), None
    return sum(values) / len(values) * 365, len(values), history[-1].get("date")


def observed_check(config: dict[str, Any], corridor_rows: list[dict[str, Any]], chokepoints_live: dict[str, Any] | None) -> dict[str, Any] | None:
    """Model tonnes per corridor vs PortWatch's estimated dry-bulk / tanker transits, last 365 days.

    PortWatch counts every ship of the type (fertiliser, steel, minor bulks...);
    the model only the segments here, so the raw ratio sits above 1 and is read
    against its median over undisturbed baseline corridors (as the container check).
    """

    spec = config.get("observed") or {}
    out = {}
    for metric, segs in (spec.get("portwatch_metric") or {}).items():
        rows = []
        for c in corridor_rows:
            model = sum(c["segments"].get(s, {}).get("sea_t", 0) for s in segs)
            observed, days, latest = portwatch_year(chokepoints_live, c["id"], metric)
            if observed is None or model <= 0:
                continue
            rows.append({"id": c["id"], "observed_t": round(observed), "model_t": round(model), "ratio": round(observed / model, 3),
                         "days": days, "latest_date": latest})
        ratios = sorted(r["ratio"] for r in rows if r["id"] in spec.get("baseline_corridors", []))
        if not ratios:
            continue
        mid = len(ratios) // 2
        base = ratios[mid] if len(ratios) % 2 else (ratios[mid - 1] + ratios[mid]) / 2
        for r in rows:
            r["vs_baseline"] = round(r["ratio"] / base, 3)
        out[metric] = {"segments": segs, "baseline_ratio": round(base, 3), "corridors": rows}
    if not out:
        return None
    return {"baseline_corridors": spec.get("baseline_corridors", []), "window_days": 365, "note_ko": spec.get("note_ko"),
            "source": "PortWatch chokepoint capacity_dry_bulk / capacity_tanker (estimated trade tonnes)", "metrics": out}


def build(config: dict[str, Any], rows: list[dict[str, Any]], lanes: dict[str, Any] | None,
          chokepoints_live: dict[str, Any] | None, raw_meta: dict[str, Any] | None, now: datetime,
          port_sizes: dict[str, Any] | None = None, crop_stages: dict[str, Any] | None = None, terminals: dict[str, Any] | None = None,
          ports_year: dict[str, Any] | None = None) -> dict[str, Any]:
    mat = matrix(config, rows)
    countries = {c["iso3"]: c for c in config["countries"]}
    cls_by_id = classes(config)
    lane_by_key = {l["key"]: l for l in (lanes or {}).get("lanes", [])}
    corridor_meta = {c["id"]: c for c in (lanes or {}).get("corridors", [])}
    port_days = float(config.get("port_days_per_round_trip", 5))

    pairs_out: list[dict[str, Any]] = []
    totals = {s["id"]: {"t": 0.0, "sea_t": 0.0, "drawn_t": 0.0, "own_t": 0.0, "mirror_t": 0.0, "other_t": 0.0, "small_t": 0.0, "unrouted_t": 0.0,
                        "voyages": 0.0, "ship_years": 0.0, "hidden_t": 0.0} for s in segments(config)}
    for (seg, reporter), t in mat["hidden"].items():
        totals[seg]["hidden_t"] += t
    class_tot: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    # corridor -> (segment, class) -> sums; the screen filters cells by ship type, size and cargo.
    corridor_acc: dict[str, dict[tuple[str, str], dict[str, float]]] = defaultdict(lambda: defaultdict(lambda: defaultdict(float)))
    items: list[dict[str, Any]] = []  # routed pairs, classed after the size calibration

    for (seg, origin, dest), cell in sorted(mat["pairs"].items(), key=lambda kv: -kv[1]["t"]):
        tot = totals[seg]
        tot["t"] += cell["t"]
        tot["own_t"] += cell["own_t"]
        tot["mirror_t"] += cell["mirror_t"]
        o, d = node(countries, origin, seg), node(countries, dest, seg)
        if not o or not d:
            tot["other_t"] += cell["t"]
            continue
        share, rule_note = sea_share(config, seg, origin, dest)
        sea_t = cell["t"] * share
        tot["sea_t"] += sea_t
        row: dict[str, Any] = {"segment": seg, "origin": origin, "destination": dest, "t": round(cell["t"]),
                               "basis": "origin_exports" if cell["own_t"] >= cell["mirror_t"] else "mirror_imports",
                               "year": max(cell["years"]), "usd": round(cell["usd"])}
        if share < 1:
            row["sea_share"] = share
            row["sea_note_ko"] = rule_note
        if sea_t <= 0:
            if cell["t"] >= MIN_LANE_T:
                pairs_out.append(row)
            continue
        if sea_t < min_lane_t(config, seg):
            tot["small_t"] += sea_t  # counted, not drawn or routed
            continue
        combos = port_pairs(o, d, seg, sea_t)
        routed = [(a, b, part) for a, b, part in combos if lane_key(a, b) in lane_by_key]
        if not routed:
            tot["unrouted_t"] += sea_t
            row["unrouted"] = True
            pairs_out.append(row)
            continue
        whole = sum(part for *_, part in routed)  # a combo without a lane yet: spread over the others
        if len(combos) > 1:
            row["split"] = True
        for a, b, part in routed:
            cls, route = class_for(config, seg, origin, dest, a, b, lane_by_key[lane_key(a, b)]["distance_nm"])
            items.append({"row": row, "seg": seg, "a": a, "b": b, "sea_t": sea_t * part / whole, "cls": cls, "route": route})
        pairs_out.append(row)

    size_report = calibrate_sizes(config, items, observed_cargo_per_call(config, port_sizes))
    apply_class_mix(config, items)
    apply_port_mix(config, items)
    mixes: dict[int, list[dict[str, Any]]] = defaultdict(list)  # id(row) -> its port and size parts
    ends: dict[int, tuple[str, str]] = {}  # id(part) -> its loading and discharge port
    for it in items:
        row, seg, sea_t, tot = it["row"], it["seg"], it["sea_t"], totals[it["seg"]]
        mix = mixes[id(row)]
        for cls, part in it["parts"]:
            vessel = cls_by_id[cls]
            lane = lane_for(lane_by_key, it["a"], it["b"], vessel, config)
            if not lane:  # variant not routed yet: fall back to the shortest lane
                lane = lane_by_key[lane_key(it["a"], it["b"])]
            t = sea_t * part
            voyages = t / vessel["cargo_t"]
            ship_years = voyages * round_trip_days(lane["distance_nm"], vessel["speed_kn"], port_days) / 365
            pair_t = row["t"] * row.get("sea_share", 1)
            part_row = {"class": cls, "share": round(t / pair_t, 5 if row.get("split") else 3), "sea_t": round(t), "lane": lane["key"], "distance_nm": lane["distance_nm"],
                        "voyages": round(voyages, 1), "ships": round(ship_years, 2)}
            if row.get("split"):
                part_row.update({"from_port": it["a"], "to_port": it["b"]})
            tc = tc_for(config, cls, row["origin"], row["destination"], it["a"], it["b"])
            if tc:
                part_row["tc"] = tc
            mix.append(part_row)
            ends[id(part_row)] = (it["a"], it["b"])
            tot["voyages"] += voyages
            tot["ship_years"] += ship_years
            ct = class_tot[cls]
            ct["sea_t"] += t
            ct["voyages"] += voyages
            ct["ship_years"] += ship_years
            ct[f"seg:{seg}"] += t
            for cid in lane["corridors"]:
                acc = corridor_acc[cid][(seg, cls)]
                acc["sea_t"] += t
                acc["pairs"] += 1
                det = (lane.get("closure_detours") or {}).get(cid) or {}
                if det.get("no_alternative"):
                    acc["stranded_t"] += t
                elif det.get("extra_nm") is not None:
                    acc["detour_t"] += t
                    acc["detour_nm_t"] += det["extra_nm"] * t
                    # Both legs of the round trip go round.
                    acc["extra_ship_years"] += voyages * (2 * det["extra_nm"] / (vessel["speed_kn"] * 24)) / 365
        tot["drawn_t"] += sea_t
        row.update({"sea_t": row.get("sea_t", 0) + sea_t})
        if it["route"]:
            row["route"] = it["route"]
    for row in pairs_out:
        mix = mixes.get(id(row))
        if not mix:
            continue
        main = max(mix, key=lambda m: m["sea_t"])
        a, b = ends[id(main)]
        row.update({"sea_t": round(row["sea_t"]), "from_port": a, "to_port": b, "lane": main["lane"], "distance_nm": main["distance_nm"],
                    "class": main["class"], "voyages": round(sum(m["voyages"] for m in mix), 1),
                    "ships": round(sum(m["ships"] for m in mix), 2), "mix": mix})

    used: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))  # segment -> port -> export / import
    for it in items:
        used[it["seg"]][it["a"]].add("export")
        used[it["seg"]][it["b"]].add("import")

    corridor_rows = []
    for cid, by_cell in corridor_acc.items():
        meta = corridor_meta.get(cid, {})
        cells, segs = [], defaultdict(float)
        for (seg, cls), acc in sorted(by_cell.items(), key=lambda kv: -kv[1]["sea_t"]):
            cells.append({"segment": seg, "class": cls, "sea_t": round(acc["sea_t"]), "stranded_t": round(acc["stranded_t"]),
                          "detour_t": round(acc["detour_t"]), "detour_nm_t": round(acc["detour_nm_t"]),
                          "extra_ships": round(acc["extra_ship_years"], 2)})
            segs[seg] += acc["sea_t"]
        corridor_rows.append({"id": cid, "name_ko": meta.get("name_ko", cid), "via_ko": (meta.get("closure_detour") or {}).get("via_ko"),
                              "sea_t": round(sum(segs.values())), "segments": {k: {"sea_t": round(v)} for k, v in segs.items()}, "cells": cells})
    corridor_rows.sort(key=lambda c: -c["sea_t"])

    class_out = []
    for c in config["classes"]:
        ct = class_tot.get(c["id"], {})
        class_out.append({**c, "totals": {"sea_t": round(ct.get("sea_t", 0)), "voyages": round(ct.get("voyages", 0), 1),
                                           "ship_years": round(ct.get("ship_years", 0), 1),
                                           "by_segment": {k[4:]: round(v) for k, v in ct.items() if k.startswith("seg:")}}})

    seg_out = []
    for s in segments(config):
        tot = totals[s["id"]]
        seg_out.append({**{k: s[k] for k in ("id", "name_ko", "group", "hs", "color", "parent") if k in s},
                        **({"note_ko": s["note_ko"]} if s.get("note_ko") else {}),
                        "totals": {k: round(v, 1) if k in ("voyages", "ship_years") else round(v) for k, v in tot.items()}})

    return {
        "schema_version": config["schema_version"],
        "generated_at": now.isoformat(timespec="seconds"),
        "status": "built",
        "source": config["source"],
        "fetched_at": (raw_meta or {}).get("fetched_at"),
        "years": (raw_meta or {}).get("years"),
        "boundary_ko": ("UN Comtrade 연간 순중량(톤)으로 본 벌크 화물입니다. 국가 쌍마다 수출국 신고와 수입국 신고(미러) 중 큰 값을 "
                        "HS 코드별로 쓰고, 상대국을 숨긴 수출(사우디 490, 호주·이라크 '기타 지역')은 따로 세어 미러로 채웁니다. "
                        "파이프라인·철도·하천은 규칙표로 뺍니다. 연간 자료라 '지금'은 PortWatch 해협 통항으로 봅니다."),
        "port_days_per_round_trip": port_days,
        "vessel_restrictions_ko": config.get("vessel_restrictions_ko", {}),
        "groups": config["groups"],
        "countries": [{k: c[k] for k in ("iso3", "name_ko", "group") if k in c} | ({"note_ko": c["note_ko"]} if c.get("note_ko") else {})
                      for c in config["countries"]],
        "segments": seg_out,
        "ship_types": config["ship_types"],
        "classes": class_out,
        "routes": config.get("routes", []),
        "routes_note_ko": config.get("routes_note_ko"),
        "class_mix_note_ko": config.get("class_mix_note_ko"),
        "port_splits": [{"country": c["iso3"], **sp} for c in config["countries"] for sp in c.get("port_splits", [])],
        "port_splits_note_ko": config.get("port_splits_note_ko"),
        "segment_parents": config.get("segment_parents", []),
        "harvests": harvests(config, crop_stages),
        "terminals": terminals_by_port(config, terminals, used),
        "port_observed": {"since": ((ports_year or {}).get("window") or {}).get("since"), "ports": observed_ports(config, ports_year)},
        "sts_hubs": config.get("sts_hubs", []),
        "shadow_fleet": config.get("shadow_fleet"),
        "route_picks": config.get("route_picks", []),
        "tc_baskets": config.get("tc_baskets", []),
        "tc_routes": config.get("tc_routes", []),
        "tc_note_ko": config.get("tc_note_ko"),
        "size_calibration": {"source": (port_sizes or {}).get("source"), "since": (port_sizes or {}).get("since"), "ports": size_report,
                             "note_ko": ("국가 쌍마다 정한 대표 선형을, 선적 항구에서 PortWatch가 관측한 1회 평균 적재량(벌크선·탱커 기항당 톤)에 맞춰 "
                                         "한 단계 위·아래 선형과 섞었습니다. LNG선은 PortWatch에 따로 분류되지 않아 보정하지 않습니다. "
                                         + config.get("size_calibration_note_ko", "") + " " + config.get("size_reference_ko", ""))},
        "pairs": pairs_out,
        "corridors": corridor_rows,
        "observed_check": observed_check(config, corridor_rows, chokepoints_live),
        "hidden_exports": [{"segment": seg, "reporter": rep, "t": round(t)} for (seg, rep), t in sorted(mat["hidden"].items(), key=lambda kv: -kv[1]) if t >= 100_000],
        "weight_repairs": mat["repaired"],
        "sea_rules": config.get("sea_share", []),
        "excluded": config.get("excluded", []),
        "prefer_importer": config.get("prefer_importer", []),
    }


# ----------------------------------------------------------------------- main

def _load(path: Path) -> dict[str, Any] | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", type=Path, default=CONFIG_PATH)
    parser.add_argument("--fetch", action="store_true", help="always fetch from Comtrade")
    parser.add_argument("--fetch-if-stale", action="store_true", help="fetch when the raw cache is old or the spec changed")
    parser.add_argument("--lanes", action="store_true", help="route missing port pairs (needs searoute)")
    parser.add_argument("--port-sizes-if-stale", action="store_true", help="refetch PortWatch port sizes when over 30 days old")
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    args = parser.parse_args(argv)

    config = json.loads(args.config.read_text(encoding="utf-8"))
    now = datetime.now(timezone.utc)
    meta = _load(RAW_META_PATH)
    if args.fetch or (args.fetch_if_stale and raw_stale(meta, config, now.date())):
        key = os.environ.get("COMTRADE_API_KEY")
        if not key:
            print("COMTRADE_API_KEY missing", file=sys.stderr)
            return 1
        client = ComtradeClient(key)
        rows = fetch(config, client, now.date())
        write_raw(rows, fetch_spec(config, now.date()), client.calls, now)
        meta = _load(RAW_META_PATH)
        print(f"fetched {len(rows)} rows in {client.calls} calls", file=sys.stderr)
    if args.port_sizes_if_stale:
        sizes = _load(PORT_SIZES_PATH)
        if not sizes or (now.date() - date.fromisoformat(sizes["fetched_on"])).days > RAW_MAX_AGE_DAYS:
            try:
                sizes = fetch_port_sizes(config, now.date())
                PORT_SIZES_PATH.write_text(json.dumps(sizes, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
                print(f"fetched PortWatch sizes for {len(sizes['ports'])} ports", file=sys.stderr)
            except Exception as exc:  # noqa: BLE001 — keep the Comtrade build going
                print(f"warning: PortWatch port sizes not refreshed: {exc!r}"[:400], file=sys.stderr)
    if not RAW_PATH.exists():
        print("no raw cache; run with --fetch", file=sys.stderr)
        return 1
    rows = read_raw()
    lanes = _load(LANES_PATH)
    if args.lanes:
        import searoute  # only needed to regenerate lanes

        lanes = build_lanes(config, needed_lanes(config, matrix(config, rows)), lanes, searoute.searoute)
        LANES_PATH.write_text(json.dumps(lanes, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        print(f"wrote {LANES_PATH.name}: {len(lanes['lanes'])} lanes", file=sys.stderr)
    capacity = _load(CAPACITY_PATH) or {}
    payload = build(config, rows, lanes, capacity.get("chokepoints_live"), meta, now, _load(PORT_SIZES_PATH), _load(CROP_STAGES_PATH), _load(TERMINALS_PATH), _load(PORTS_YEAR_PATH))
    args.output.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    missing = sum(s["totals"]["unrouted_t"] for s in payload["segments"])
    print(f"wrote {args.output.name}: {len(payload['pairs'])} pairs; unrouted {missing / 1e6:.1f} Mt", file=sys.stderr)
    if missing:
        print("warning: some pairs have no lane; run with --lanes where searoute is installed", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
