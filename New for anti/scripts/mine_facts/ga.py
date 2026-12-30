"""Owners of Australian mines from Geoscience Australia's Australian Operating Mines service (CC BY 4.0).

A mine is matched when the names agree and the points are close, and only when one mine fits. Mines that already
have an owner are left alone.

    python ga.py              # needs services.ga.gov.au
"""
import json
import re
import urllib.request
from datetime import date

import msha
import search
import store

SERVICE = "https://services.ga.gov.au/gis/rest/services/AustralianOperatingMines/MapServer"
PAGE = "https://ecat.ga.gov.au/geonetwork/srv/api/records/49b68e76-1e97-47ea-b2f2-195f8d814f22"


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": search.UA}), timeout=90) as r:
        return json.loads(r.read())


def rows():
    """(name, owners text, (lat, lon), layer name) of every mine in the service."""
    for layer in get(SERVICE + "?f=json")["layers"]:
        if layer.get("subLayerIds"):
            continue
        feats = get(f"{SERVICE}/{layer['id']}/query?where=1%3D1&outFields=*&outSR=4326&f=geojson").get("features") or []
        if not feats:
            continue
        cols = list(feats[0]["properties"])
        name = next((c for c in cols if re.fullmatch(r"(?i)(?:mine_?|deposit_?)?name", c)), None) or next((c for c in cols if re.search(r"(?i)name", c)), None)
        owner = next((c for c in cols if re.search(r"(?i)owner|company|operator", c)), None)
        if not name or not owner:
            raise SystemExit(f"layer {layer['name']} has no name or owner column: {cols}")
        for f in feats:
            p, g = f["properties"], (f.get("geometry") or {}).get("coordinates")
            if p.get(name) and p.get(owner) and g:
                yield p[name], str(p[owner]).strip(), (g[1], g[0]), layer["name"]


def owners(text):
    """"BHP Ltd (60%); Mitsui 40%" -> [["BHP Ltd", 60], ["Mitsui", 40]]"""
    out = []
    for part in re.split(r"\s*[;|/]\s*|,\s+(?!(?:Pty|Ltd|Inc|LLC)\b)", text):
        m = re.search(r"\(?\s*(\d{1,3}(?:\.\d+)?)\s*%\s*\)?", part)
        name = re.sub(r"\(?\s*\d{1,3}(?:\.\d+)?\s*%\s*\)?", " ", part).strip(" -–,()")
        if name:
            out.append([" ".join(name.split()), float(m[1]) if m else None])
    return out if sum(s or 0 for _, s in out) <= 100.01 else [[n, None] for n, _ in out]


def match(sites, mines):
    out = {}
    for f in sites:
        loc, want = f.get("location") or {}, msha.core(f["name"])
        if loc.get("lat") is None or not want:
            continue
        hits = {}
        for m in mines:
            have, far = msha.core(m[0]), msha.km((loc["lat"], loc["lon"]), m[2])
            a, b = set(want.split()), set(have.split())
            if have and (have == want and far <= 25 or a and b and (a <= b or b <= a) and far <= 6):
                hits[(m[1])] = m
        if len(hits) == 1:
            out[f["id"]] = next(iter(hits.values()))
    return out


def main():
    today = date.today()
    mines = list(rows())
    owned = store.read(store.DATA / "facility_owners_v1.json", {"facilities": {}})["facilities"]
    everything = list(store.facilities())
    sites = [f for f in everything if f["country_iso3"] == "AUS" and f["facility_type"] in store.MINES and not f.get("owners") and not f.get("operator") and f["id"] not in owned]
    facts, n = store.found(), 0
    for i, (name, text, _, layer) in match(sites, mines).items():
        old = facts.get(i, {})
        if old.get("owners") and old.get("owners_from") != "ga":  # a company's own page is kept
            continue
        source = dict(title="Australian Operating Mines", publisher="Geoscience Australia", url=PAGE, date=None)
        facts[i] = {**old, "owners": owners(text), "owners_as_of": today.isoformat()[:7], "owners_source": source, "owners_from": "ga",
                    "owners_note": f"호주 정부 광산 지도의 {name}({layer}). 출처에 소유 기준일이 없어 확인한 달을 적음",
                    "checked": {**(old.get("checked") or {}), "owners": dict(state="found", date=today.isoformat())}}
        n += 1
    index = store.save(facts, {f["id"]: f["country_iso3"] for f in everything})
    print("GA mines", len(mines), "without owner", len(sites), "matched", n, index["totals"])


if __name__ == "__main__":
    main()
