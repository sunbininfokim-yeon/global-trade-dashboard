"""Cross-edition coordinates from the USGS Indo-Pacific facilities layer only."""
from collections import defaultdict

from pyogrio.raw import read as read_gdb

from fetch_gem import SOURCES, verify
from usgs import COUNTRY, EXCLUDED, MYB, PRODUCT, table

# Annual ID -> older GIS ID, GIS product, exact GIS name and annual name.
# VNM028 cites a restricted source. VNM176 has differing coordinates across products.
POINTS = {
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
}
OPERATOR_PAIRS = {
    "VNM0148": ("Vietnam Rare Earth Co., Ltd. (VERX)", "Vietnam Rare Earth Co., Ltd. (VREX)"),
    "VNM0152": ("Ha Tinh Minerals and Trading Corp.", "Ha Tinh Minerals and Trading JSC"),
}


def geocoded_sites(cache, cross):
    src = SOURCES["indopac"]
    path = (cache / src["public_file"]).resolve()
    verify("indopac", path.read_bytes())
    if src["license"] != "USGS public domain":
        raise ValueError("Review Indo-Pacific release")
    meta, _, _, columns = read_gdb("/vsizip/" + str(path) + "/INDOPAC_GIS.gdb",
                                  layer="INDOPAC_Mineral_Facilities", read_geometry=False)
    if meta["crs"] != "EPSG:4326":
        raise ValueError("GIS datum changed")
    gis = defaultdict(list)
    for row in zip(*columns):
        r = dict(zip(meta["fields"], row))
        gis[r["FeatureUID"], r["DsgAttr01"]].append(r)
    annual = defaultdict(list)
    for r in table(cache, "myb_sites"):
        if r["USGS Facility ID"] in POINTS and r[PRODUCT] in MYB:
            annual[r["USGS Facility ID"]].append(r)
    for uid, (gid, product, old_name, new_name) in POINTS.items():
        point, = gis[gid, product]
        rows = annual[uid]
        iso = cross[point["Country"]]
        if not rows or point["FeatureNam"] != old_name or EXCLUDED.search(str(point)):
            raise ValueError(gid)
        for r in rows:
            pair = (point["OperateNam"], r["Major Operating Company"])
            if (cross[r[COUNTRY]] != iso or r["Facility Name"] != new_name
                    or r["First-Level Administrative Division Name"] != point["ADM1"]
                    or (pair[0] != pair[1] and pair != OPERATOR_PAIRS.get(uid))
                    or EXCLUDED.search(str(r))):
                raise ValueError((gid, uid, pair))
        kinds = {"Mines and Quarries": "metal_mine", "Mineral Processing Plant": "processing_plant"}
        kind, = {kinds[r["Feature Type"]] for r in rows}
        status, = {r["Facility Status"] for r in rows}
        products = sorted({MYB[r[PRODUCT]] for r in rows})
        if product.lower().replace(" ", "_") not in products:
            raise ValueError(uid)
        source = {k: SOURCES["myb_sites"][k] for k in ("dataset", "release", "url", "license")}
        yield dict(id="usgs:" + uid, name=new_name, facility_type=kind, commodities=products,
                   country_iso3=iso, shared_with=[], status="unknown", status_raw=status,
                   operator=rows[0]["Major Operating Company"], owners=None, metrics=[], source=source,
                   location=dict(lon=round(float(point["Longitude"]), 5), lat=round(float(point["Latitude"]), 5),
                                 accuracy={"E": "exact", "A": "approximate"}[point["LocConf"]], setting="unknown"),
                   detail=dict(usgs_refs=[uid], subnational=point["ADM1"], location_source_key="indopac",
                               location_source_id=gid, location_name=old_name, location_raw=point["LocConf"]))
