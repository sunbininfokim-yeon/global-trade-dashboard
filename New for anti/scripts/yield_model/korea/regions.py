"""
Korean rice regions: the four paddy belts, labelled from KOSIS provincial
yields (kosis_rice.py).

Each `build` runs against one location's daily weather; collect.py calls it
once per point and averages the results (same rule as france/india: a
threshold crossing does not survive averaging the weather first). Points are
weighted equally inside a region; the provinces' own production/area makes
the label.

Korean paddy rice (japonica, transplanted mid-May to early June, heading in
mid-August, cut late September to October). What moves the yield, from the
RDA crop-weather literature and the known bad years, fixed before training:
  - cool summers: low temperature around panicle initiation and booting
    (late July - mid August) sterilises spikelets -- 1980 (-30%), 1993, 2003;
  - ripening sunshine: cloudy, rainy August-September starves grain fill --
    2003, 2020 (54 days of monsoon, then Bavi/Maysak/Haishen);
  - typhoons at heading/ripening: lodging, white heads, salt wind --
    2002 Rusa, 2003 Maemi, 2012 Bolaven/Tembin/Sanba, 2020;
  - heat during ripening raises night respiration and chalky grain
    (2024's hot September).
"""

from dataclasses import dataclass, field
from typing import Callable

from . import climate as C


@dataclass
class RegionCrop:
    key: str
    label: str
    crop: str
    selector: list                  # KOSIS province codes (after kosis_rice.FOLD)
    points: list                    # [{name, lat, lon, elevation, weight}]
    build: Callable                 # (daily, harvest_year) -> dict
    doc: str
    start_year: int = 1981
    calendar_year_crop: bool = True
    panel: dict = field(default_factory=dict)
    core: list = field(default_factory=list)
    regime_start: int = 0
    min_train: int = 0
    critical_window: list = field(default_factory=list)
    non_weather_drivers: str = ""
    caveat: str = ""


def _count(daily, months, y, test):
    w = C._window(daily, months, y)
    return None if w.empty else float(test(w).sum())


def _mean(daily, months, y, col):
    w = C._window(daily, months, y)
    if w.empty or col not in w:
        return None
    return float(w[col].mean())


def _max_3day_rain(daily, months, y):
    w = C._window(daily, months, y)
    return None if w.empty else float(w.precip.rolling(3, min_periods=1).sum().max())


def _rice(daily, y):
    jul_aug, aug_sep = [(7, 0), (8, 0)], [(8, 0), (9, 0)]
    return {
        "tmean_jun": _mean(daily, [(6, 0)], y, "tmean"),
        # Cool injury: days under a 20 C daily mean at panicle initiation
        # through heading.
        "cool_days_jul_aug": _count(daily, jul_aug, y, lambda w: w.tmean < 20.0),
        "tmean_aug": _mean(daily, [(8, 0)], y, "tmean"),
        # Solar radiation over ripening (MJ/m2/day): the sunshine term.
        "rs_aug_sep": _mean(daily, aug_sep, y, "rs"),
        "rain_days_aug_sep": _count(daily, aug_sep, y, lambda w: w.precip >= 5.0),
        "rain_3day_max_aug_sep": _max_3day_rain(daily, aug_sep, y),
        # Typhoon reach: the windiest day of heading and ripening.
        "wind_max_aug_sep": _mean_max(daily, aug_sep, y, "wind"),
        "heat_days_33_aug": C.heat_days(daily, [(8, 0)], y, threshold=33.0),
        "tmin_sep": _mean(daily, [(9, 0)], y, "tmin"),
    }


def _mean_max(daily, months, y, col):
    w = C._window(daily, months, y)
    if w.empty or col not in w:
        return None
    return float(w[col].max())


CORE = ["rs_aug_sep", "cool_days_jul_aug", "wind_max_aug_sep",
        "rain_days_aug_sep", "tmean_aug", "oni_season"]
WINDOW = [(6, 0), (7, 0), (8, 0), (9, 0)]
DRIVERS = ("Korean rice yields rose with Tongil-type and then japonica breeding "
           "into the 1990s and have been flat since; the government's push "
           "for quality over quantity (fewer high-yield varieties, less "
           "nitrogen) holds them there. The trend is taken out before reading "
           "weather.")
DOC = ("No guide file: RDA crop-weather findings for Korean paddy rice (cool "
       "injury at booting, ripening sunshine, typhoons at heading); features "
       "fixed before training.")


def _region(key, label, selector, points, caveat=""):
    w = 1.0 / len(points)
    return RegionCrop(
        key=key, label=label, crop="rice", selector=selector,
        points=[{**p, "weight": w} for p in points], build=_rice, doc=DOC,
        critical_window=WINDOW, core=CORE, min_train=15,
        non_weather_drivers=DRIVERS, caveat=caveat,
    )


HONAM = _region(
    "honam_rice", "호남 (전북·전남)", ["35", "36"],
    [{"name": "Gimje", "lat": 35.80, "lon": 126.88, "elevation": 10},
     {"name": "Naju", "lat": 35.02, "lon": 126.71, "elevation": 15},
     {"name": "Yeonggwang", "lat": 35.28, "lon": 126.51, "elevation": 20},
     {"name": "Haenam", "lat": 34.57, "lon": 126.60, "elevation": 15}],
    caveat="Nearly 40% of Korea's rice; the south-west coast takes most typhoons.")

CHUNGCHEONG = _region(
    "chungcheong_rice", "충청 (충남·충북)", ["34", "33"],
    [{"name": "Dangjin", "lat": 36.89, "lon": 126.63, "elevation": 20},
     {"name": "Seosan", "lat": 36.78, "lon": 126.45, "elevation": 20},
     {"name": "Nonsan", "lat": 36.19, "lon": 127.10, "elevation": 30},
     {"name": "Cheongju", "lat": 36.64, "lon": 127.49, "elevation": 60}])

GYEONGGI = _region(
    "gyeonggi_rice", "경기·강원", ["31", "32"],
    [{"name": "Gimpo", "lat": 37.62, "lon": 126.72, "elevation": 10},
     {"name": "Icheon", "lat": 37.27, "lon": 127.44, "elevation": 70},
     {"name": "Pyeongtaek", "lat": 36.99, "lon": 127.09, "elevation": 15},
     {"name": "Cheorwon", "lat": 38.15, "lon": 127.31, "elevation": 200}],
    caveat="Cheorwon and the inland north get the earliest cool spells.")

YEONGNAM = _region(
    "yeongnam_rice", "영남 (경북·경남)", ["37", "38"],
    [{"name": "Sangju", "lat": 36.41, "lon": 128.16, "elevation": 70},
     {"name": "Uiseong", "lat": 36.35, "lon": 128.70, "elevation": 90},
     {"name": "Gimhae", "lat": 35.23, "lon": 128.88, "elevation": 10},
     {"name": "Jinju", "lat": 35.18, "lon": 128.11, "elevation": 30}])

ALL = [HONAM, CHUNGCHEONG, GYEONGGI, YEONGNAM]
BY_KEY = {c.key: c for c in ALL}
