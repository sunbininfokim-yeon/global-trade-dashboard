"""Rare-earth geology for Northeast Asia, separate from facility counts, quotas and production."""
from collections import Counter

from location_layers import Provinces, geology
from regional import NORTHEAST_ASIA

OUTPUT = "northeast_asia_supply.json"
CHINA = {"Guangdong": "GD", "Guangxi": "GX", "Nei Mongol": "NM", "Jiangxi": "JX", "Anhui": "AH", "Hainan": "HI",
         "Xinjiang": "XJ", "Fujian": "FJ", "Hunan": "HN", "Sichuan": "SC", "Chongqing": "CQ", "Guizhou": "GZ",
         "Shaanxi": "SN", "Jilin": "JL", "Hebei": "HE", "Liaoning": "LN", "Hubei": "HB", "Gansu": "GS",
         "Yunnan": "YN", "Xizang": "XZ", "Jiangsu": "JS", "Heilongjiang": "HL", "Shandong": "SD", "Shanxi": "SX"}
# The source mixes romanizations of the same prefecture or province.
JAPAN = {"Hukusima": "07", "Fukushima": "07", "Ibaraki": "08", "Gihu": "21", "Shizuoka": "22", "Siga": "25",
         "Kyoto": "26", "Hirosima": "34", "Yamaguchi": "35", "Ehime": "38", "Kōchi": "39"}
KOREA = {"Chungcheongnam-do": "44", "Chungcheongbuk-do": "43", "Jeollanam-do": "46", "Jeonranamdo": "46",
         "Jeollabuk-do": "45", "Jeonrabugdo": "45", "Gwangju": "29", "Gwangju Gwang'yeogsi": "29",
         "Gang'weondo": "42", "Gangwon-do": "42", "Gyeonggi-do": "41", "Daejeon": "30"}
REGIONS = {"CHN": {k: "CN-" + v for k, v in CHINA.items()}, "JPN": {k: "JP-" + v for k, v in JAPAN.items()},
           "KOR": {k: "KR-" + v for k, v in KOREA.items()}, "TWN": {}}
PREFIX = {"CHN": "CN", "JPN": "JP", "KOR": "KR", "TWN": "TW"}


def build(cache, world, display, cross):
    geo = geology(cache, Provinces(cache), world, display, cross, PREFIX, REGIONS)
    return dict(version=1, region_source="ne10m_admin1",
                countries={iso: dict(rare_earth_geology=geo.get(iso)) for iso in NORTHEAST_ASIA})


def validate(data):
    if tuple(data["countries"]) != NORTHEAST_ASIA or data["region_source"] != "ne10m_admin1":
        raise ValueError("Northeast Asia scope")
    for iso, entry in data["countries"].items():
        geo = entry["rare_earth_geology"]
        if iso not in PREFIX:
            if geo is not None:
                raise ValueError(("Unexpected geology", iso))
            continue
        if (geo["source_key"] != "usgs_ree" or geo["commodity"] != "rare_earths"
                or geo["points"].keys() & geo["held"].keys()
                or Counter(geo["held"].values()).keys() - {"location_note", "boundary", "source"}):
            raise ValueError(("Review rare-earth geology", iso))
        for uid, row in geo["points"].items():
            if row["region"] not in REGIONS[iso].values() or row["location"]["accuracy"] != "unknown" or not row["name"]:
                raise ValueError(("Review rare-earth point", uid))
