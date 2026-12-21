"""Reviewed source IDs from the USGS Africa mineral facility layer. No proximity joins."""
from collections import defaultdict
import re

from pyogrio.raw import read

from fetch_gem import SOURCES, verify
from usgs import EXCLUDED

# Only missing GEM points. Never replace a reported point or attach an entire project.
FILL = {
    "gem-goget:L100000310984": ("NGA004", "Amenam-Kpono Oil and Gas Field (Nigeria)"),
    "gem-goget:L100000311025": ("NGA009", "Dibi Oil and Gas Field (Nigeria)"),
    "gem-goget:L100000311076": ("NGA024", "Idu Oil and Gas Field (Nigeria)"),
    "gem-goget:L100000311113": ("NGA028", "Meren Oil Field (Nigeria)"),
    "gem-goget:L100000311132": ("NGA047", "Obagi Oil and Gas Field (Nigeria)"),
}

# Distinct field IDs, excluding blocks, existing fields, ambiguous aliases and boundary conflicts.
FIELDS = {
    "CIV003": "Baobab oilfield",
    "CMR004": "Matanda gas field",
    "CMR009": "Sanaga gas field",
    "CMR013": "Yoyo gas field",
    "COD017": "Kinkasi Well",
    "COD023": "Liawenda Well",
    "COD029": "Makelekese Well",
    "COD031": "Mibale Well",
    "COD053": "Motoba Well",
    "COD054": "Muanda Well",
    "COD084": "Tschiende Well",
    "COD085": "Tshiala Well",
    "COG003": "Djambala field",
    "COG014": "Foukanda field",
    "COG015": "Ikalou field",
    "COG016": "Ikalou Sud field",
    "COG017": "Kitina field",
    "COG018": "Kombi field",
    "COG019": "Kouakouala field",
    "COG021": "Libondo field",
    "COG022": "Likalala field",
    "COG024": "Loango field",
    "COG025": "Loufika field",
    "COG029": "Mwafi field",
    "COG033": "Sendji field",
    "GAB001": "Anguille",
    "GAB002": "Atora",
    "GAB003": "Avocette",
    "GAB004": "Avouma oilfield, Etame marine block",
    "GAB006": "Banio",
    "GAB010": "Ebouri oilfield, Etame marine block",
    "GAB012": "Etame oilfield, Etame marine block",
    "GAB015": "Gonelle",
    "GAB016": "Mutamba Iroru",
    "GAB017": "Obangue oilfield",
    "GAB018": "Omko",
    "GAB019": "Onal",
    "GAB023": "Remboue II",
    "GAB024": "Remboue oilfield",
    "GAB026": "South Tchibala oilfield, Etame marine block",
    "GAB027": "Tchatamba Marin oilfield",
    "GAB028": "Tchatamba South oilfield",
    "GAB029": "Tchatamba West oilfield",
    "GAB030": "Torpille",
    "GAB031": "Tsiengui oilfield",
    "GHA023": "Jubilee field",
    "GNQ001": "Alba field",
    "GNQ002": "Alen field",
    "GNQ003": "Aseng field",
    "GNQ004": "Ceiba field",
    "GNQ011": "Okume Complex, Akom North field",
    "GNQ012": "Okume Complex, Ebano field",
    "GNQ013": "Okume Complex, Elon field",
    "GNQ014": "Okume Complex, Okume field",
    "GNQ015": "Okume Complex, Oveng field",
    "GNQ016": "Zafiro field",
    "NER001": "Agadem oilfields",
    "NGA004": "Amenamkpono field",
    "NGA009": "Dibi field",
    "NGA024": "Idu field",
    "NGA028": "Meren field",
    "NGA047": "Obagi field",
    "SDN001": "4 Diffra oilfield, Block 4",
    "SDN002": "Al-Barasaya oilfield, Block 17",
    "SDN004": "Bamboo field, Block 2",
    "SDN009": "Fula, Block 6",
    "SDN010": "Hadida oilfields, Block 6",
    "SDN011": "Helgig field, Block 2",
    "SDN023": "Neem oilfield, Block 4",
    "SDN036": "Rawat Central, Block 25",
    "SDN044": "Wateesh oilfields, Block 25",
    "TCD008": "Maikeri field",
    "TCD009": "Mangara field",
    "TCD013": "Moundouli field",
    "TCD015": "Nya field",
    "TCD018": "Timbre field",
    "ZAF165": "Oribi field",
    "ZAF166": "Oryx field"
}
NEW = FIELDS.keys() - {gid for gid, _ in FILL.values()}


def gis_rows(cache):
    src = SOURCES["africa_gis"]
    path = (cache / src["public_file"]).resolve()
    verify("africa_gis", path.read_bytes())
    meta, _, _, columns = read("/vsizip/" + str(path) + "/Africa_GIS.gdb",
                               layer="AFR_Mineral_Facilities", read_geometry=False)
    if meta["crs"] != "EPSG:4326" or src["license"] != "USGS public domain":
        raise ValueError("Review Africa GIS release")
    for values in zip(*columns):
        yield dict(zip(meta["fields"], values))


def clean(value):
    return None if value in (None, "", "NA", "<null>") else value


def checked(row):
    return (not EXCLUDED.search(str(row)) and not re.search(r"\b(SNL|OSM)\b", str(row), re.I)
            and re.fullmatch(r"Google Earth(?:-[0-9/]+)?|USGS Global GeoDB", row["LocSource1"]))


def location(row):
    setting = row["MemoLoc"].lower().split(",")[0]
    return dict(lon=round(float(row["Longitude"]), 5), lat=round(float(row["Latitude"]), 5),
                setting=setting if setting in ("offshore", "onshore") else "unknown",
                accuracy={"A": "approximate", "E": "exact"}[row["LocConfid"]])


def fields(rows, cross):
    matches = defaultdict(list)
    for r in rows:
        gid = r["FeatureUID"]
        # NGA004 also has a gas record for a group of ten fields.
        if gid not in FIELDS or (gid == "NGA004" and r["DsgAttr02"] != "Petroleum"):
            continue
        if (r["FeatureNam"] != FIELDS[gid] or r["FeatureTyp"] != "Oil and Gas Fields"
                or cross[r["Country"]] != gid[:3] or not checked(r)):
            raise ValueError(gid)
        matches[gid].append(r)
    if matches.keys() != FIELDS.keys():
        raise ValueError("Missing USGS African field")
    result = {}
    for gid, group in matches.items():
        r = group[0]
        loc = location(r)
        if any(location(x) != loc or x["DsgAttr06"] != r["DsgAttr06"] for x in group):
            raise ValueError(gid)
        products = sorted({{"Natural gas": "gas", "Petroleum": "oil"}[x["DsgAttr02"]] for x in group})
        detail = dict(location_source_key="africa_gis", location_source_id=gid, location_name=FIELDS[gid],
                      location_raw=r["LocConfid"], location_year=int(r["DsgAttr06"]))
        if gid in NEW:
            detail.update(subnational=clean(r["ADM1"]), product_raw=[[x["DsgAttr02"], clean(x["DsgAttr03"])]
                          for x in group], scope="field_group" if "oilfields" in FIELDS[gid] else "field",
                          operator_raw=clean(r["OperateNam"]), owners_raw=owner_strings(r))
        result[gid] = dict(location=loc, detail=detail, commodities=products, status_raw=clean(r["LocOpStat"]))
    return result


def owner_strings(r):
    return [v for i in range(1, 5) if (v := clean(r["OwnerName" + str(i)]))]


def supplement(records, points):
    pending = set(FILL)
    for site in records:
        fid = site["id"]
        if fid in FILL:
            gid, name = FILL[fid]
            data = points[gid]
            loc = site["location"]
            if (site["name"] != name or site["country_iso3"] != gid[:3]
                    or loc["lat"] is not None or loc["lon"] is not None
                    or data["location"]["setting"] not in (loc["setting"], "unknown")
                    or not set(data["commodities"]) <= set(site["commodities"])):
                raise ValueError(f"Review USGS/GEM assignment {fid}")
            loc.update(data["location"], setting=loc["setting"])
            site["detail"].update(data["detail"])
            pending.remove(fid)
        yield site
    if pending:
        raise ValueError(pending)
    source = {k: SOURCES["africa_gis"][k] for k in ("dataset", "release", "url", "license")}
    for gid in sorted(NEW):
        yield dict(id="africa_gis:" + gid, name=FIELDS[gid], facility_type="oil_gas_field",
                   country_iso3=gid[:3], shared_with=[], status="unknown", operator=None, owners=None,
                   metrics=[], source=source, **points[gid])


# Exact cross-edition identities. PHRC combines two USGS rows and remains unlinked.
REFINERIES = {
    "ct:1753404": ("AGO047", "Sonangol Luanda Refinery", "Petroleum refinery at Luanda"),
    "ct:1753567": ("GAB021", "SOGARA Port Gentil Refinery", "Port Gentil"),
    "ct:1753582": ("GHA029", "TOR Tema Refinery", "Refinery at Tema"),
    "ct:1753779": ("ZAF218", "SAPREF Durban Refinery", "Sapref Refinery"),
    "ct:1753782": ("ZAF153", "Natref Sasolburg Refinery", "Natref Refinery"),
    "ct:3143765": ("CMR008", "SONARA Limbe Refinery", "Refinery at Limbe"),
    "ct:3143855": ("COG032", "CORAF Pointe Noire Refinery", "Pointe Noire"),
    "ct:3144040": ("NGA087", "NNPC Warri Refinery", "Warri Refinery"),
    "ct:3144041": ("NGA026", "NNPC Kaduna Refinery", "Kaduna Refinery"),
    "ct:3144112": ("ZAF048", "Engen Durban Refinery", "Enref Refinery"),
    "ct:3144113": ("ZAF026", "Astron Cape Town Refinery", "Chevref Refinery"),
    "ct:3144125": ("SDN039", "KRC Khartoum Refinery", "Refinery at Jali"),
    "ct:3144126": ("SDN038", "El Obeid Refinery", "Refinery at El-Obeid"),
    "ct:3144174": ("ZMB017", "Indeni Petroleum Refinery", "Indeni Refinery"),
    "ct:40040654": ("TCD014", "Djarmaya Oil Refinery", "N'Djamena Refinery"),
    "ct:40040655": ("NER009", "SORAZ Refinery", "Soraz Refinery"),
    "ct:40040656": ("SEN012", "Societe Africaine de Raffinage (SAR) Refinery", "SAR Refinery"),
}


def refinery_history(rows, cross):
    sites = {}
    for fid, (gid, _, label) in REFINERIES.items():
        r, = [x for x in rows if x["FeatureUID"] == gid and x["DsgAttr02"] == "Petroleum"]
        if (cross[r["Country"]] != gid[:3] or r["FeatureNam"] != label or not checked(r)
                or r["DsgAttr03"] != "Refined"):
            raise ValueError(gid)
        sites[fid] = dict(id=gid, name=label, year=int(r["DsgAttr06"]), source_key="africa_gis",
                          operator=clean(r["OperateNam"]), owners_raw=owner_strings(r))
    return sites


def refinery_owners(site, cache, history):
    import json
    fid = site["id"]
    key = "ct_owner_" + fid[3:]
    raw = (cache / SOURCES[key]["public_file"]).read_bytes()
    verify(key, raw)
    apply_ownership(site, json.loads(raw), history)


def apply_ownership(site, doc, history):
    from regional import LATAM
    fid = site["id"]
    key = "ct_owner_" + fid[3:]
    if (str(doc["id"]) != fid[3:] or doc["name"] != site["name"] or doc["country"] != site["country_iso3"]
            or doc["subsector"] != "oil-and-gas-refining" or not isinstance(doc["owners"], (list, type(None)))):
        raise ValueError(fid)
    if site["country_iso3"] in LATAM:
        point = doc["centroid"]
        if (point["srid"] != 4326 or not doc["owners"]
                or any(round(point[k], 5) != site["location"][k[:3]] for k in ("latitude", "longitude"))):
            raise ValueError(("Review refinery identity", fid))
    site["owners"] = [dict(name=o["name"].strip(), source_id=o["id"], share_pct=None)
                      for o in (doc["owners"] or [])] or None
    site["detail"] = dict(owner_source_key=key, owner_as_of=None)
    if fid in history:
        if site["name"] != REFINERIES[fid][1] or history[fid]["id"][:3] != site["country_iso3"]:
            raise ValueError(fid)
        site["detail"]["historical_refinery"] = history[fid]
