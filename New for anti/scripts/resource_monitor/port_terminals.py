"""Attach GEM coal and LNG terminals to the ports on the map.

A terminal joins the nearest port of the same country within MAX_KM. The link is a distance, not proof that the
terminal belongs to that port, so the distance and the accuracy of the terminal's own position stay with it.
Capacity is what a terminal can handle. It is not throughput or output, and phases are never added up.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
import warnings

from openpyxl import load_workbook

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / "public/data"
CACHE = Path.home() / ".cache/resource_monitor"
OUTPUT = "port_terminals_v1.json"
MAX_KM = 10
LICENSE = "Distributed under a Creative Commons Attribution 4.0 International License"
SOURCES = {
    "gctt": dict(dataset="GEM GCTT", release="2024-12", sheet="Terminals", intro="About", license="CC BY 4.0", bytes=168753,
                 url="https://globalenergymonitor.org/projects/global-coal-terminals-tracker/",
                 citation="Global Energy Monitor, Global Coal Terminals Tracker, December 2024 release.",
                 sha256="c5719e49584430df02c44b5b69d537953bf26f48a69943dbe6c0c97710ccac37"),
    "ggit_lng": dict(dataset="GEM GGIT LNG Terminals", release="2026-10", sheet="LNG Terminals", intro="About GGIT LNG",
                     license="CC BY 4.0", bytes=339526,
                     url="https://globalenergymonitor.org/projects/global-gas-infrastructure-tracker/",
                     citation="Global Energy Monitor, Global Gas Infrastructure Tracker, October 2026 release.",
                     sha256="2e864dabc45183472375b612c7aa0012e11d2987a936ce5f72af7a561b65c2a2"),
}
STATUS = {"operating": "operating", "construction": "development", "proposed": "development",
          "mothballed": "shut_in", "idled": "shut_in"}
# Terminal countries that have no facility in the resource monitor crosswalk.
MORE_COUNTRIES = {"Antigua and Barbuda": "ATG", "Bahamas": "BHS", "Gibraltar": "GIB", "Lithuania": "LTU", "Malta": "MLT",
                  "Mauritius": "MUS", "Puerto Rico": "PRI", "Western Sahara": "ESH"}
LEFT_OUT = {"cancelled", "shelved", "retired"}


def km(a, b):
    (x1, y1), (x2, y2) = ([math.radians(v) for v in p] for p in (a, b))
    h = math.sin((y2 - y1) / 2) ** 2 + math.cos(y1) * math.cos(y2) * math.sin((x2 - x1) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def read_rows(key, cache):
    source, path = SOURCES[key], cache / (key + ".xlsx")
    raw = path.read_bytes()
    if len(raw) != source["bytes"] or hashlib.sha256(raw).hexdigest() != source["sha256"]:
        raise ValueError(f"{key}: unexpected workbook, review the release before import")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        book = load_workbook(path, data_only=True, read_only=True)
        try:
            if not any(LICENSE in str(c) for r in book[source["intro"]].iter_rows(max_row=20, values_only=True) for c in r):
                raise ValueError(f"{key}: license_pending")
            rows = iter(book[source["sheet"]].values)
            header = next(r for r in rows if sum(c is not None for c in r) > 8)
            return [dict(zip(header, r)) for r in rows if any(c is not None for c in r)]
        finally:
            book.close()


def text(value):
    value = str(value).strip() if value is not None else ""
    return value if value.lower() not in ("", "-", "*", "unknown", "n/a", "tbd") else None


def year(value):
    return int(value) if isinstance(value, (int, float)) and 1800 <= value <= 2100 else None


def capacity(value, unit):
    """A blank, * or 0 cell gives no usable capacity. It is not a capacity of zero."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0 or not unit:
        return None
    return dict(value=value, unit=unit)


def units(cache):
    for r in read_rows("gctt", cache):
        kinds = sorted({k.strip().lower() for k in str(r["Terminal Type"]).split(",")} & {"exports", "imports", "domestic"})
        yield dict(source="gctt", cargo="coal", terminal=r["GEM Terminal ID"], unit=r["GEM Unit/Phase ID"],
                   name=text(r["Coal Terminal Name"]), unit_name=text(r["Project Type"]), country=r["Country/Area"],
                   status=r["Status"].strip().lower(), direction=[k.removesuffix("s") for k in kinds],
                   capacity=capacity(r["Capacity (Mt)"], "Mt/y"), handles=text(r["Product Type"]),
                   start_year=year(r["Start Year"]), owner=text(r["Owner"]),
                   point=(r["Longitude"], r["Latitude"]), accuracy=str(r["Location Accuracy"]).strip().lower())
    for r in read_rows("ggit_lng", cache):
        yield dict(source="ggit_lng", cargo="lng", terminal=r["ProjectID"], unit=r["UnitID"],
                   name=text(r["TerminalName"]), unit_name=text(r["UnitName"]), country=r["Country/Area"],
                   status=r["Status"].strip().lower(), direction=[r["FacilityType"].strip().lower()],
                   capacity=capacity(r["Capacity"], text(r["CapacityUnits"])), handles=None,
                   start_year=year(r["ActualStartYear"]), owner=text(r["Owner"]),
                   point=(r["Longitude"], r["Latitude"]), accuracy=str(r["Accuracy"]).strip().lower())


def build(rows, cross, ports):
    cross = {**MORE_COUNTRIES, **cross}
    by_country = {c["iso3"]: c["ports"] for c in ports["countries"]}
    terminals, left, seen = {}, Counter(), set()
    for u in rows:
        if u["status"] in LEFT_OUT:
            left[u["cargo"], u["status"]] += 1
            continue
        if u["country"] is None:
            # One LNG row has no country. The country is not guessed from its coordinates.
            left[u["cargo"], "no_country"] += 1
            continue
        if (u["source"], u["unit"]) in seen or not u["name"] or u["accuracy"] not in ("exact", "approximate"):
            raise ValueError(("Invalid terminal unit", u["source"], u["unit"]))
        seen.add((u["source"], u["unit"]))
        if any(text(v) is None for v in u["point"]):
            left[u["cargo"], "no_coordinates"] += 1
            continue
        point = tuple(round(float(v), 5) for v in u["point"])
        # Floating units of one project can lie at different berths.
        key = (u["source"], u["terminal"], point)
        t = terminals.setdefault(key, dict(
            id=f"{u['source']}:{u['terminal']}", name=u["name"], cargo=u["cargo"], iso3=cross[u["country"]],
            coordinates=list(point), accuracy=u["accuracy"], source=u["source"], units=[]))
        if u["accuracy"] == "approximate":
            t["accuracy"] = "approximate"
        t["units"].append({k: v for k, v in dict(
            id=u["unit"], name=u["unit_name"], status=STATUS[u["status"]], status_raw=u["status"], direction=u["direction"],
            capacity=u["capacity"], handles=u["handles"], start_year=u["start_year"], owner=u["owner"]).items() if v is not None})
    linked, unlinked = defaultdict(list), []
    for t in terminals.values():
        t["units"].sort(key=lambda u: u["id"])
        near = min(((km(t["coordinates"], p["coordinates"]), p["portid"]) for p in by_country.get(t["iso3"], [])), default=None)
        if near and near[0] <= MAX_KM:
            linked[near[1]].append(dict(t, km=round(near[0], 1)))
        else:
            unlinked.append(dict(id=t["id"], name=t["name"], iso3=t["iso3"], cargo=t["cargo"], nearest_km=round(near[0], 1) if near else None))
    order = lambda t: (t["km"], t["id"], t["coordinates"])
    summary = {cargo: dict(
        linked=sum(t["cargo"] == cargo for v in linked.values() for t in v),
        linked_approximate=sum(t["cargo"] == cargo and t["accuracy"] == "approximate" for v in linked.values() for t in v),
        ports=sum(any(t["cargo"] == cargo for t in v) for v in linked.values()),
        unlinked=sum(t["cargo"] == cargo for t in unlinked),
        left_out={s: n for (c, s), n in sorted(left.items()) if c == cargo}) for cargo in ("coal", "lng")}
    return dict(schema_version="port_terminals_v1", max_km=MAX_KM,
                sources={k: {f: v[f] for f in ("dataset", "release", "url", "license", "citation", "sha256")} for k, v in SOURCES.items()},
                summary=summary, ports={k: sorted(v, key=order) for k, v in sorted(linked.items())},
                unlinked=sorted(unlinked, key=lambda t: t["id"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=CACHE)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    cross = json.loads((DATA / "resource_monitor/country_crosswalk.json").read_bytes())
    ports = json.loads((DATA / "resource_ports_v1.json").read_bytes())
    result = build(units(args.cache), cross, ports)
    raw = (json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n").encode()
    print(json.dumps(result["summary"], ensure_ascii=False), len(raw), "bytes")
    if args.write:
        (DATA / OUTPUT).write_bytes(raw)


if __name__ == "__main__":
    main()
