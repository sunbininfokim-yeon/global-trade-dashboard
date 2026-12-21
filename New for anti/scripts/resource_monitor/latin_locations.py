"""Latin American and Caribbean reference layers and existing rig-series keys."""
import json

from fetch_gem import DATA
from location_layers import Provinces, coal_checks, geology
from regional import LATAM

OUTPUT = "latin_america_supply.json"
REGIONS = {
    "ARG": {"Santa Cruz": "AR-Z", "Jujuy": "AR-Y", "San Luis": "AR-D", "Salta": "AR-A",
            "Córdoba": "AR-X", "La Pampa": "AR-L", "Catamarca": "AR-K", "San Juan": "AR-J"},
    "BOL": {"Santa Cruz": "BO-S"},
    "BRA": {"Rio Grande do Sul": "BR-RS", "Santa Catarina": "BR-SC", "Minas Gerais": "BR-MG",
            "Espírito Santo": "BR-ES", "Goiás": "BR-GO", "Bahia": "BR-BA", "Rio Grande do Norte": "BR-RN",
            "Pará": "BR-PA", "Rio de Janeiro": "BR-RJ", "Amazonas": "BR-AM", "Paraíba": "BR-PB",
            "São Paulo": "BR-SP", "Sergipe": "BR-SE", "Ceará": "BR-CE", "Paraná": "BR-PR",
            "Rondônia": "BR-RO", "Roraima": "BR-RR"},
    "CHL": {"Magallanes": "CL-MA", "Libertador General Bernardo O'Higgins": "CL-LI"},
    "COL": {"Cesar": "CO-CES", "La Guajira": "CO-LAG", "Santander": "CO-SAN", "Córdoba": "CO-COR",
            "Boyacá": "CO-BOY", "Cundinamarca": "CO-CUN", "Norte de Santander": "CO-NSA", "Antioquia": "CO-ANT"},
    "GUY": {"East Berbice-Corentyne": "GY-EB"},
    "JAM": {"Clarendon": "JM-13", "Saint Catherine": "JM-14", "Manchester": "JM-12", "Saint Elizabeth": "JM-11"},
    "MEX": {"Coahuila": "MX-COA", "Chihuahua": "MX-CHH", "Tamaulipas": "MX-TAM", "Baja California": "MX-BCN"},
    "PER": {"Lima": "PE-LIM", "Madre de Dios": "PE-MDD", "La Libertad": "PE-LAL", "Huancavelica": "PE-HUV"},
    "PRY": {"Amambay": "PY-13", "Concepción": "PY-1"},
    "SUR": {"Sipaliwini": "SR-SI"},
    "URY": {"Canelones": "UY-CA", "Rocha": "UY-RO", "Maldonado": "UY-MA"},
    "VEN": {"Zulia": "VE-V", "Aragua": "VE-D", "Anzoátegui": "VE-B", "Bolívar": "VE-F", "Amazonas": "VE-Z"},
}
PREFIX = {iso: next(iter(names.values())).split("-")[0] for iso, names in REGIONS.items()}
PREFIX["GUF"] = "GF"
RIG_KEYS = {"ARG": "Argentina", "BOL": "Bolivia", "BRA": "Brazil", "CHL": "Chile",
            "COL": "Colombia", "ECU": "Ecuador", "GUY": "Guyana", "MEX": "Mexico",
            "PER": "Peru", "SUR": "Suriname", "TTO": "Trinidad and Tobago", "VEN": "Venezuela"}


def check_rigs(data, cross):
    found = {key: cross[key] for key in data["by_country"] if cross.get(key) in LATAM}
    if found != {v: k for k, v in RIG_KEYS.items()}:
        raise ValueError("Review Latin America rig series")
    for key in found:
        series = data["by_country"][key]
        months = [row["period"] for row in series]
        types = data["by_country_drill_for"][key]
        if (not months or months != sorted(set(months))
                or any(len(types[t]) != len(months) for t in ("gas", "oil", "misc"))):
            raise ValueError(("Rig month alignment", key))


def build(cache, shards, world, display, cross, queue):
    provinces = Provinces(cache)
    check_rigs(json.loads((DATA.parent / "rig_count_v1.json").read_bytes()), cross)
    geo = geology(cache, provinces, world, display, cross, PREFIX, REGIONS)
    reviews = location_review(cache, provinces, shards, queue)
    countries = {}
    for iso in LATAM:
        coal = coal_checks(shards.get(iso, []), provinces, PREFIX.get(iso), REGIONS.get(iso, {}))
        countries[iso] = dict(rig_key=RIG_KEYS.get(iso), coal_locations=coal, rare_earth_geology=geo.get(iso),
                              owner_review=owner_review(shards.get(iso, [])), location_review=reviews[iso])
    countries["BRA"]["rare_earth_sites"] = rare_earth_sites(cache)
    return dict(version=1, region_source="ne10m_admin1", rig_source="rig_count_v1.json", countries=countries)


def validate(data, shards, queue, summary):
    if (set(data["countries"]) != set(LATAM) or data["region_source"] != "ne10m_admin1"
            or data["rig_source"] != "rig_count_v1.json" or data["version"] != 1):
        raise ValueError("Latin America coverage")
    pending = {r["id"]: r["reason"] for r in queue["pending"] if r["country"] in LATAM}
    found = {}
    refs = {r["id"]: r for r in summary["BRA"]["rare_earths"]["facility_refs"]}
    sites = data["countries"]["BRA"]["rare_earth_sites"]
    if set(sites) != {"BRA0246", "BRA0288"}:
        raise ValueError("Review Brazilian rare earth references")
    for uid, row in sites.items():
        cap = row["capacity"]
        if (row["location"] is not None or row["source_key"] != "myb_sites"
                or any(row[k] != refs[uid][k] for k in ("row", "operator", "type", "name", "status_raw"))
                or cap["estimated"] is not True or cap["code_raw"] != "E" or cap["unit"] != "Metric tons"
                or cap["year"] != row["year"] or row["year"] != 2024 or not cap["basis"] or cap["value"] <= 0):
            raise ValueError(uid)
    ids = set()
    for iso, layers in data["countries"].items():
        if layers["owner_review"] != owner_review(shards.get(iso, [])):
            raise ValueError(("Missing field disclosure", iso))
        by_id = {s["id"]: s for s in shards.get(iso, [])}
        for uid, note in layers["location_review"].items():
            found[uid] = note["reason"]
            site = by_id[uid]
            if found[uid] == "offshore_other":
                if note["sole_match"] != (note["eez"] == [dict(type="200NM", parties=[iso])]):
                    raise ValueError(uid)
            elif found[uid] == "no_point":
                if site["location"]["lon"] is not None or note["outline_available"] != site["detail"]["has_source_outline"]:
                    raise ValueError(uid)
            elif not isinstance(note["admin1"], list):
                raise ValueError(uid)
        mines = {s["id"]: s for s in shards.get(iso, []) if s["facility_type"] == "coal_mine"}
        if mines.keys() != layers["coal_locations"].keys() or layers["rig_key"] != RIG_KEYS.get(iso):
            raise ValueError(("Latin America links", iso))
        for fid, mine in mines.items():
            code = REGIONS[iso][mine["detail"]["subnational"]]
            if layers["coal_locations"][fid] != dict(source_region=code, map_region=code, check="ok"):
                raise ValueError(("Review coal location", fid))
        geo = layers["rare_earth_geology"]
        if iso not in PREFIX and geo is None:
            continue
        if not geo or geo["source_key"] != "usgs_ree" or geo["commodity"] != "rare_earths":
            raise ValueError(("Geology source", iso))
        for uid in [*geo["points"], *geo["held"]]:
            if not uid.isdigit() or uid in ids:
                raise ValueError(("Duplicate USGS point", uid))
            ids.add(uid)
        for row in geo["points"].values():
            loc = row["location"]
            if (row["region"] not in REGIONS[iso].values() or not row["name"] or "status" in row
                    or "facility_type" in row or loc["accuracy"] != "unknown" or not -120 <= loc["lon"] <= -32
                    or not -57 <= loc["lat"] <= 34):
                raise ValueError(("Review geological point", iso))
    if found != pending:
        raise ValueError('Missing or invalid Latin America review items')
    if len(ids) != 272:
        raise ValueError("Review Latin America USGS release")


def owner_review(items):
    return {r["id"]: dict(government_id=r["detail"]["government_unit_id_raw"],
                          operator_reported=bool(r["operator"]), project_linked=bool(r["detail"].get("projects")))
            for r in items if r["facility_type"] == "oil_gas_field" and not r["owners"]}


def location_review(cache, provinces, shards, queue):
    from africa_wells import ocean
    from fetch_gem import verify
    from shapely import Point
    path = cache / "latin_sea.json"
    verify("latin_eez", path.read_bytes())
    sea, metadata = ocean(path)
    result = {iso: {} for iso in LATAM}
    sites = {s["id"]: s for iso in LATAM for s in shards.get(iso, [])}
    for issue in queue["pending"]:
        iso, uid = issue["country"], issue["id"]
        if iso not in result:
            continue
        site = sites[uid]
        reason = issue["reason"]
        row = dict(reason=reason)
        result[iso][uid] = row
        if reason == "no_point":
            row["outline_available"] = site["detail"]["has_source_outline"]
            continue
        point = Point(issue["lon"], issue["lat"])
        if reason == "inside_other":
            hits = provinces.tree.query(point, predicate="intersects")
            row["admin1"] = sorted(str(provinces.codes[i]) for i in hits if provinces.codes[i])
        elif reason == "offshore_other":
            hits = sea.query(point, predicate="intersects")
            row["eez"] = [dict(type=metadata[i]["pol_type"], parties=[
                metadata[i][k] for k in ("iso_ter1", "iso_ter2", "iso_ter3") if metadata[i].get(k)]) for i in hits]
            row["sole_match"] = row["eez"] == [dict(type="200NM", parties=[iso])]
        else:
            raise ValueError(("Review new regional location issue", uid))
    return result


def rare_earth_sites(cache):
    from usgs import EXCLUDED, equity, table
    sites = {}
    for r in table(cache, "myb_sites"):
        uid = r["USGS Facility ID"]
        if uid not in ("BRA0246", "BRA0288"):
            continue
        if (uid in sites or EXCLUDED.search(" ".join(r.values())) or r["Publication Year"] != "2024"
                or r["Level 2 (Commodity)"] != "Rare earths" or r["Capacity Code"] != "E"
                or r["Shared Capacity"] != r["Global Entry"]):
            raise ValueError(("Review rare earth site", uid))
        sites[uid] = dict(source_key="myb_sites", row=r["Global Entry"], year=2024,
            name=r["Facility Name"], type=r["Feature Type"], status_raw=r["Facility Status"],
            operator=r["Major Operating Company"], owners=equity(r) or None, location=None,
            location_text=r["Location Description"], location_note=r["Location Footnote"] or None,
            capacity=dict(value=int(r["Annual Production Capacity"]), unit=r["Capacity Unit"], year=2024,
                          basis=" / ".join(["Annual Production Capacity", r["Level 5 (Form)"] or r["Descriptor"],
                                            r["Commodity Unit"]]), code_raw=r["Capacity Code"], estimated=True))
    return sites
