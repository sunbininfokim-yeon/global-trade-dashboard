"""Russian reference layers, separate from facility counts and reviewed decisions."""
from collections import Counter

from location_layers import Provinces, coal_checks, geology

REGIONS = {
    "Kemerovo": "RU-KEM", "Sakha": "RU-SA", "Krasnoyarsk": "RU-KYA", "Khakassia": "RU-KK",
    "Zabaykalsky": "RU-ZAB", "Rostov": "RU-ROS", "Komi": "RU-KO", "Irkutsk": "RU-IRK",
    "Primorsky": "RU-PRI", "Novosibirsk": "RU-NVS", "Chukotka": "RU-CHU", "Buryatia": "RU-BU",
    "Amur": "RU-AMU", "Tyva": "RU-TY", "Khabarovsk": "RU-KHA", "Sakhalin": "RU-SAK",
    "Tuva": "RU-TY", "Magadan": "RU-MAG", "Khakassia Republic": "RU-KK", "Altay": "RU-ALT",
    "Kamchatka": "RU-KAM", "Komi Republic": "RU-KO", "Chelyabinsk": "RU-CHE", "Orenburg": "RU-ORE",
}
REE_REGIONS = {
    "Murmanskaya oblast'": "RU-MUR", "Khabarovskiy kray": "RU-KHA", "Krasnoyarskiy kray": "RU-KYA",
    "Respublika Buryatiya": "RU-BU", "Irkutskaya oblast'": "RU-IRK", "Respublika Tyva": "RU-TY",
    "Respublika Sakha": "RU-SA", "Respublika Kareliya": "RU-KR", "Primorskiy kray": "RU-PRI",
    "Zabaykal'skiy kray": "RU-ZAB", "Yeveryskaya avtonomnaya oblast'": "RU-YEV", "Tyva": "RU-TY",
    "Respublika Altay": "RU-AL", "Kamchatskaya kray": "RU-KAM", "Amurskaya oblast'": "RU-AMU",
    "Chelyabinskaya oblast'": "RU-CHE",
}
RIG_COVERAGE = dict(status="not_covered", value=None, source="Baker Hughes International Rig Count",
                    url="https://rigcount.bakerhughes.com/rig-count-faqs", checked="2026-12-21")


def build(cache, shard, world, display, cross):
    provinces = Provinces(cache)
    return dict(rig_count=RIG_COVERAGE, region_source="ne10m_admin1",
                coal_locations=coal_checks(shard, provinces, "RU", REGIONS),
                rare_earth_geology=geology(cache, provinces, world, display, cross,
                                          {"RUS": "RU"}, {"RUS": REE_REGIONS})["RUS"])


def validate(data, shard):
    if data["rig_count"] != RIG_COVERAGE or data["region_source"] != "ne10m_admin1":
        raise ValueError("Review Russian rig or boundary source")
    mines = {s["id"]: s for s in shard if s["facility_type"] == "coal_mine"}
    notes = data["coal_locations"]
    if mines.keys() != notes.keys():
        raise ValueError("Incomplete coal geography")
    for fid, mine in mines.items():
        note = notes[fid]
        actual = note["map_region"]
        label = mine["detail"]["subnational"]
        expected = REGIONS[label] if label else None
        missing = mine["location"]["lon"] is None
        if (note["source_region"] != expected or (actual is None) != missing
                or (actual and actual not in REGIONS.values()) or note["check"] != (
                    "no_point" if missing else "map_only" if not expected else "ok" if actual == expected else "review")):
            raise ValueError(("Review coal region", fid))
    geo = data["rare_earth_geology"]
    pts = geo["points"]
    if (geo["source_key"] != "usgs_ree" or geo["commodity"] != "rare_earths"
            or len(pts) + len(geo["held"]) != 148 or pts.keys() & geo["held"].keys()
            or Counter(geo["held"].values()) != {"location_note": 36, "boundary": 1}):
        raise ValueError("Review REE coverage")
    coords = set()
    for uid, row in pts.items():
        loc = row["location"]
        xy = (loc["lon"], loc["lat"])
        if (not uid.isdigit() or not row["name"] or row["region"] not in REE_REGIONS.values()
                or xy in coords or loc["accuracy"] != "unknown" or not (-180 <= xy[0] <= 180 and 40 <= xy[1] <= 90)
                or any(round(v, 5) != v for v in xy)
                or row["category_raw"] not in {"Deposit", "Occurrence", "Occurrence(?)", "Showing", "Showing(?)"}
                or row["production_raw"] not in {"Producer", "No production", "No production(?)"}
                or set(row) != {"name", "region", "feature_raw", "category_raw", "production_raw",
                                "parent_raw", "location"}):
            raise ValueError(("Review rare earth point", uid))
        coords.add(xy)
