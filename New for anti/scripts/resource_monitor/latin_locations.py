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


def build(cache, shards, world, display, cross):
    provinces = Provinces(cache)
    check_rigs(json.loads((DATA.parent / "rig_count_v1.json").read_bytes()), cross)
    geo = geology(cache, provinces, world, display, cross, PREFIX, REGIONS)
    countries = {}
    for iso in LATAM:
        coal = coal_checks(shards.get(iso, []), provinces, PREFIX.get(iso), REGIONS.get(iso, {}))
        countries[iso] = dict(rig_key=RIG_KEYS.get(iso), coal_locations=coal, rare_earth_geology=geo.get(iso))
    return dict(version=1, region_source="ne10m_admin1", rig_source="rig_count_v1.json", countries=countries)


def validate(data, shards):
    if (set(data["countries"]) != set(LATAM) or data["region_source"] != "ne10m_admin1"
            or data["rig_source"] != "rig_count_v1.json" or data["version"] != 1):
        raise ValueError("Latin America coverage")
    ids = set()
    for iso, layers in data["countries"].items():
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
    if len(ids) != 272:
        raise ValueError("Review Latin America USGS release")
