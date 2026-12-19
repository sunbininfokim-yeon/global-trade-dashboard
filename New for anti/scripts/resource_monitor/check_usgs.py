"""Watch the USGS National Minerals Information Center catalog, including replacement files."""
import hashlib
import json
import re

BASE = "https://www.sciencebase.gov/catalog"
CATALOG = BASE + "/items?parentId=5c8c03e4e4b0938824529f7d&format=json&fields=id,title&max=1000"


def edition(title):
    m = re.search(r"Mineral Commodity Summaries (20\d\d)\b", title, re.I)
    if m:
        return "mcs", int(m[1])
    if re.search(r"Minerals Yearbook,? volume III", title, re.I):
        m = re.search(r"\b(20\d\d)\b", title)
        if m:
            return "myb_production", int(m[1])
    return None


GIS_REGIONS = {"indopac": "indo-pacific", "africa_gis": "africa"}


def gis_title(key, title):
    title = title.lower()
    return key in GIS_REGIONS and GIS_REGIONS[key] in title and "geospatial" in title


def discover(catalog, sources):
    items = catalog["items"]
    if catalog["total"] != len(items):
        raise ValueError("Incomplete USGS catalog")
    known = {x["id"]: x["title"] for x in items}
    changes = []
    for key in ("mcs", "myb_production", *GIS_REGIONS):
        current_id = sources[key]["catalog_id"]
        if current_id not in known:
            raise ValueError(f"{key}: pinned USGS record disappeared")
        pinned = edition(known[current_id])
        if key in GIS_REGIONS:
            if not gis_title(key, known[current_id]):
                raise ValueError(f"{key}: unknown geospatial release title")
        elif not pinned or pinned[0] != key or str(pinned[1]) not in sources[key]["public_file"]:
            raise ValueError(f"{key}: unknown USGS release title")
        for uid, title in known.items():
            if uid == current_id:
                continue
            candidate = edition(title)
            if ((pinned and candidate and candidate[0] == key and candidate[1] >= pinned[1])
                    or gis_title(key, title)):
                changes.append((title, BASE + "/item/" + uid))
    return changes


def check_catalog(sources, fetch):
    def get(url):
        return json.loads(fetch({"download": url}))

    changed = discover(get(CATALOG), sources)
    if changed:
        raise SystemExit(f"New USGS release, review before adoption: {changed}")
    records = {}
    for key, src in sources.items():
        if "catalog_id" not in src:
            continue
        uid = src["catalog_id"]
        if uid not in records:
            records[uid] = get(BASE + "/item/" + uid + "?format=json")
        catalog = records[uid]
        rights = catalog.get("rights", "")
        if key == "africa_gis" and hashlib.sha256(rights.encode()).hexdigest() != src["rights_sha256"]:
            raise ValueError("Review changed Africa GIS rights")
        if catalog["id"] != uid or (key not in GIS_REGIONS and "CC0-1.0" not in rights):
            raise ValueError(f"{key}: review USGS license and identity")
        matches = [r for r in catalog["files"] if r["name"] == src["public_file"]]
        if len(matches) != 1 or matches[0]["size"] != src["bytes"] or matches[0]["url"] != src["download"]:
            raise ValueError(f"{key}: USGS replaced a file, check revision and SHA256")
    print("USGS NMIC catalog and current file identities verified")
