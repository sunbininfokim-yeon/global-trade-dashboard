"""Cross-edition coordinates from the USGS Indo-Pacific and Africa mineral facility layers."""
import json
import re
from collections import defaultdict

from pyogrio.raw import read as read_gdb

from africa import GIS_LINKS
from fetch_gem import SOURCES, verify
import southeast_asia
from usgs import COUNTRY, EXCLUDED, map_entry, site_product, table

# Annual ID -> older GIS ID, GIS product, exact GIS name and annual name.
# VNM028 cites a restricted source. VNM176 has differing coordinates across products.
ASIA_POINTS = {
    "MYS0067": ("MYS108", "Rare Earths", "Lynas Advanced Material Plant", "Lynas Advanced Materials Plant (LAMP)"),
    "VNM0147": ("VNM069", "Rare Earths", "Plant in Dinh Vu Industrial Park", "Plant in Dinh Vu Industrial Park"),
    "VNM0148": ("VNM017", "Rare Earths", "Plant in Bac Ninh Industrial Zone", "Plant in Bac Ninh Industrial Zone"),
    "VNM0149": ("VNM054", "Rare Earths", "Plant in Lao Cau", "Plant in Lao Cau"),
    "VNM0150": ("VNM086", "Rare Earths", "Dong Pao Rare Earth Mine", "Dong Pao rare earth mine"),
    "VNM0152": ("VNM057", "Rare Earths", "Mine in Ky Anh", "Mine in Ky Anh"),
    "VNM0154": ("VNM018", "Rare Earths", "Mine in Cat Khanh", "Mine in Cat Khanh"),
    "VNM0232": ("VNM029", "Rare Earths", "Plant in Song Binh", "Plant in Song Bing"),
    "VNM0237": ("VNM162", "Rare Earths", "Plant in Quan Ngang Industrial Park", "Plant in Quan Ngang Industrial Park"),
    "VNM0091": ("VNM163", "Cobalt", "Ban Phuc Nickel Mine (Ta Khoa Mine)", "Ban Phuc nickel mine"),
    # Onsan sites are held: several operators there and an ICMM group already covers part of them.
    "KOR0038": ("KOR074", "Gold", "Eunsan Mine", "Eunsan Mine"),
    "KOR0039": ("KOR076", "Gold", "Gasa-Do Mine", "Gasa-do Mine"),
    "KOR0048": ("KOR067", "Zinc", "Gukjeon Mine", "Guk-jeon Mine"),
    "KOR0055": ("KOR071", "Nickel", "Refinery in Hamam", "Plant in Haman"),
    "KOR0091": ("KOR041", "Zinc", "Kumho Mine", "Kumho Mine"),
    "TWN0016": ("TWN028", "Lead", "Smelter in Anle District", "Plant in Keelung City"),
    "TWN0017": ("TWN026", "Lead", "Smelter in Daliao District", "Plant in Kaohsiung City"),
    **southeast_asia.POINTS,
}
WD_POINTS = {
    "COD0031": ("Q138158169", "copper", "Kamoa-Kakula Copper Complex", "Kakula-Kamoa Copper Complex"),
    "ZWE0110": ("Q123515707", "lithium", "Sandawana mines", "Sandawana Mine"),
}
POINTS = {**ASIA_POINTS, **GIS_LINKS, **WD_POINTS}
DIVISION_PAIRS = {
    "MDG0031": ("Toamasina", "Atsinanana"),
    "MDG0032": ("Toamasina", "Atsinanana"),
    "MDG0027": ("Toamasina", "Atsinanana"),
    "MDG0028": ("Toamasina", "Atsinanana"),
    "MDG0040": ("Toliary", "Anosy"),
    "TWN0016": ("Keelung City [Taiwan Province]", "Keelung"),
    "TWN0017": ("Kaohsiung City", "Kaohsiung"),
    **southeast_asia.DIVISIONS,
}
OPERATOR_PAIRS = {
    "KOR0091": ("Seongan M&P Korea", "SungAn M&P Korea Corp."),
    "ZMB0050": ("Chambishi Copper Smelter Co. Ltd.", "Chambishi Copper Smelter Co., Ltd."),
    "NAM0039": ("Swakop Uranium (Pty) Ltd.", "Swakop Uranium (Pty.) Ltd."),
    "MDG0032": ("Bass Metals Ltd.", "Greenwing Resources Ltd."),
    "BDI0024": ("Rainbow Rare Earths Ltd.", "Rainbow Mining Burundi SM"),
    "NAM0021": ("Imerys Gecko Holdings (Pty) Ltd.", "Northern Graphite Corp."),
    "NAM0026": ("Desert Lion Energy, Inc.", "Lepidico-Huni/Urib Joint Venture"),
    "NAM0027": ("Desert Lion Energy, Inc.", "Lepidico-Huni/Urib Joint Venture"),
    "ZWE0094": ("Zimbabwe German Graphite Mines (Private) Ltd.", "Zimbabwe German Graphite Mines (Pvt.) Ltd."),
    "VNM0148": ("Vietnam Rare Earth Co., Ltd. (VERX)", "Vietnam Rare Earth Co., Ltd. (VREX)"),
    "VNM0152": ("Ha Tinh Minerals and Trading Corp.", "Ha Tinh Minerals and Trading JSC"),
    **southeast_asia.OPERATORS,
}


def geocoded_sites(cache, cross):
    annual = defaultdict(list)
    for r in table(cache, "myb_sites"):
        uid = r["USGS Facility ID"]
        if uid in POINTS and site_product(r) and map_entry(uid, r["Global Entry"]):
            annual[r["USGS Facility ID"]].append(r)
    yield from wikidata_sites(cache, cross, annual)
    yield from from_layer(cache, cross, annual, "indopac", ASIA_POINTS, "INDOPAC", "DsgAttr01", "LocConf")
    yield from from_layer(cache, cross, annual, "africa_gis", GIS_LINKS, "Africa", "DsgAttr02", "LocConfid")


def wikidata_sites(cache, cross, annual):
    for uid, (qid, commodity, label, name) in WD_POINTS.items():
        key = "wd_" + uid
        raw = (cache / SOURCES[key]["public_file"]).read_bytes()
        verify(key, raw)
        entity = json.loads(raw)["entities"][qid]

        def claim(prop):
            c, = [v for v in entity["claims"][prop] if v["rank"] != "deprecated"]
            return c["mainsnak"]["datavalue"]["value"]

        r, = annual[uid]
        iso = cross[r[COUNTRY]]
        point = claim("P625")
        if (SOURCES[key]["license"] != "CC0-1.0" or entity["labels"]["en"]["value"] != label
                or claim("P17")["id"] != {"COD": "Q974", "ZWE": "Q954"}[iso]
                or point["globe"] != "http://www.wikidata.org/entity/Q2"
                or r["Facility Name"] != name or r["Feature Type"] != "Mines and Quarries"
                or site_product(r) != commodity or EXCLUDED.search(str(r))):
            raise ValueError(uid)
        yield dict(id="usgs:" + uid, name=name, facility_type="metal_mine", commodities=[commodity],
                   country_iso3=iso, shared_with=[], status="unknown", status_raw=r["Facility Status"],
                   operator=r["Major Operating Company"], owners=None, metrics=[],
                   source={k: SOURCES["myb_sites"][k] for k in ("dataset", "release", "url", "license")},
                   location=dict(lon=round(point["longitude"], 5), lat=round(point["latitude"], 5),
                                 accuracy="approximate", setting="unknown"),
                   detail=dict(usgs_refs=[uid], subnational=r["First-Level Administrative Division Name"],
                               location_source_key=key, location_source_id=qid, location_name=label,
                               location_revision=entity["lastrevid"], location_raw="P625"))


def from_layer(cache, cross, annual, key, links, prefix, attr, confidence):
    src = SOURCES[key]
    path = (cache / src["public_file"]).resolve()
    verify(key, path.read_bytes())
    if src["license"] != "USGS public domain":
        raise ValueError(f"Review {key} release")
    meta, _, _, columns = read_gdb("/vsizip/" + str(path) + f"/{prefix}_GIS.gdb",
                                  layer=("AFR" if prefix == "Africa" else prefix) + "_Mineral_Facilities", read_geometry=False)
    if meta["crs"] != "EPSG:4326":
        raise ValueError("GIS datum changed")
    gis = defaultdict(list)
    for row in zip(*columns):
        r = dict(zip(meta["fields"], row))
        gis[r["FeatureUID"], r[attr]].append(r)
    for uid, (gid, product, old_name, new_name) in links.items():
        point, *repeats = [p for p in gis[gid, product] if p["FeatureNam"] == old_name]
        same = ("Longitude", "Latitude", confidence, "ADM1", "OperateNam")
        if any(p[k] != point[k] for p in repeats for k in same):
            raise ValueError(f"Several locations for {gid}")
        if key == "africa_gis" and (point["LocSource1"] not in {
                "USGS Global GeoDB", "USGS Global GeoDB, revised", "Google Earth",
                "Google Earth-105", "Google Earth-178/179", "Google Earth-104", "Google Earth-172",
                "Google Earth; Company website, Revised"} or re.search(r"\b(snl|osm)\b", str(point), re.I)):
            raise ValueError(f"Review location provenance for {gid}")
        rows = annual[uid]
        iso = cross[point["Country"]]
        if not rows or point["FeatureNam"] != old_name or EXCLUDED.search(str(point)):
            raise ValueError(gid)
        for r in rows:
            divisions = (point["ADM1"], r["First-Level Administrative Division Name"])
            pair = (point["OperateNam"], r["Major Operating Company"])
            if (cross[r[COUNTRY]] != iso or r["Facility Name"] != new_name
                    or (divisions[0] != divisions[1] and divisions != DIVISION_PAIRS.get(uid))
                    or (pair[0].casefold() != pair[1].casefold() and pair != OPERATOR_PAIRS.get(uid))
                    or EXCLUDED.search(str(r))):
                raise ValueError((gid, uid, pair))
        kinds = {"Mines and Quarries": "metal_mine", "Mineral Processing Plant": "processing_plant"}
        kind, = {kinds[r["Feature Type"]] for r in rows}
        status, = {r["Facility Status"] for r in rows}
        if uid == "ZMB0050" and kind == "processing_plant":
            kind = "smelter"
        products = sorted({site_product(r) for r in rows})
        expected = "uranium_ore" if product == "Uranium" else product.strip().replace(" elements (REE)", "s").lower().replace(" ", "_")
        if expected not in products:
            raise ValueError(uid)
        # The GIS repeats one coordinate across multiple Chambishi installations.
        accuracy = "approximate" if uid == "ZMB0050" or uid in southeast_asia.APPROXIMATE else {"E": "exact", "A": "approximate"}[point[confidence]]
        source = {k: SOURCES["myb_sites"][k] for k in ("dataset", "release", "url", "license")}
        yield dict(id="usgs:" + uid, name=new_name, facility_type=kind, commodities=products,
                   country_iso3=iso, shared_with=[], status="unknown", status_raw=status,
                   operator=rows[0]["Major Operating Company"], owners=None, metrics=[], source=source,
                   location=dict(lon=round(float(point["Longitude"]), 5), lat=round(float(point["Latitude"]), 5),
                                 accuracy=accuracy, setting="unknown"),
                   detail=dict(usgs_refs=[uid], subnational=None if divisions[1] == "NA" else divisions[1],
                               location_source_key=key,
                               location_source_id=gid, location_name=old_name, location_raw=point[confidence]))
