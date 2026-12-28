"""Russian IHFC site labels, source depths and Arctic marine checks."""
import re

ARCTIC = ("https://geo.vliz.be/geoserver/MarineRegions/wfs?service=WFS&version=1.0.0"
          "&request=GetFeature&typeName=eez&outputFormat=application/json&bbox=40,68,68,77")


def marine_match(point, world, display, arctic):
    if not arctic or not (40 <= point.x <= 68 and 68 <= point.y <= 77):
        return False
    loc = dict(lon=point.x, lat=point.y, setting="offshore")
    for layer in (world, display):
        if len(layer.tree.query(point, predicate="intersects")) or layer.check("RUS", loc, 15)[0] != "offshore_ok":
            return False
    tree, props = arctic
    hits = tree.query(point, predicate="intersects")
    if len(hits) != 1:
        return False
    zone = props[hits[0]]
    return (zone["mrgid"] == 5690 and zone["pol_type"] == "200NM" and zone["iso_ter1"] == "RUS"
            and not zone["iso_ter2"] and not zone.get("iso_ter3"))


def label_scope(name):
    # Classify only the literal notation. Never infer a well ID, count or field.
    if re.fullmatch(r"[A-Za-z']+(?:[- ][A-Za-z']+)*[- ](?:S)?[0-9]+[A-Za-z]?", name):
        return "single_number"
    if re.search(r"[0-9][,/-][0-9]", name):
        return "multiple_or_range"
    return "unclassified"


def describe(record, rows, provinces):
    loc = record["location"]
    if loc["setting"] == "onshore":
        region = provinces.lookup(loc["lon"], loc["lat"], "RU")
        if not region or any(provinces.lookup(float(r["long_EW"]), float(r["lat_NS"]), "RU") != region for r in rows):
            raise ValueError(("Review drilling site region", record["id"]))
        record["map_region"] = region
    record["label_scope"] = "unclassified" if record["aliases"] else label_scope(record["name"])
    record["publication_years"] = sorted({int(r["Year"]) for r in rows if r["Year"]})
    depths = {(r["total_depth_MD"], r["total_depth_TVD"]) for r in rows}
    if depths == {("", "")}:
        return
    if len(depths) == 1 and record["label_scope"] == "single_number":
        md, tvd = depths.pop()
        if md.isdigit() and int(md) > 0 and (not tvd or tvd.isdigit() and 0 < int(tvd) <= int(md)):
            record["depth"] = dict(basis="total_depth_MD", unit="m", value=int(md))
            return
    record["depth_review"] = "inconsistent_or_ambiguous"
