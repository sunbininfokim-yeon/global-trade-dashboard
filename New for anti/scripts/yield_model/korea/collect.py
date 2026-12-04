"""
Build one training table per region for Korean rice.

Usage: python3 -m korea.collect [region_key ...]

Same pipeline as france.collect (the code was carried over): daily NASA POWER
weather per point, the region's own formulas at each point, averaged, then
ENSO joined, and KOSIS provincial rice yields as the label (korea/kosis_rice.py).

Output: training/<region_key>.csv, one row per harvest year.
"""

import json
import os
import sys
import time
import urllib.request
from datetime import date

import pandas as pd

from . import climate as C
from . import kosis_rice
from .regions import ALL, BY_KEY

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache")
TRAINING = os.path.join(HERE, "training")

POWER_URL = "https://power.larc.nasa.gov/api/temporal/daily/point"
ONI_URL = "https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt"
POWER_PARAMS = ("T2M_MAX,T2M_MIN,T2M,PRECTOTCORR,RH2M,T2MDEW,"
                "ALLSKY_SFC_SW_DWN,WS2M")

POWER_START = "19810101"
POWER_FILL = -900          # POWER writes -999 for missing

# Derived rather than pinned, for the reason the Brazilian collector gives: a
# literal year freezes the pipeline silently a year later.
END_YEAR = date.today().year

# Rice is transplanted in May and cut in October; Statistics Korea publishes
# the crop in mid-November, so from November the season ahead is next year's.
ROLLOVER_MONTH = 11


def current_season(cfg=None, today=None):
    """The harvest year a forecast should be aimed at right now."""
    today = today or date.today()
    return today.year + (1 if today.month >= ROLLOVER_MONTH else 0)


# ENSO over the rice season (May-September). El Nino summers in Korea tend
# to be cooler and wetter in July-August; fitted, not assumed.
ONI_RICE = (set(), {"AMJ", "MJJ", "JJA", "JAS"})
ONI_WINDOW = {}


def log(msg):
    print(f"[collect] {msg}", flush=True)


def fetch(url, timeout=300):
    req = urllib.request.Request(url, headers={"User-Agent": "yield-model/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def retry_json(url, attempts=6, timeout=300):
    """Fetch with exponential backoff."""
    delay = 30
    for i in range(attempts):
        try:
            return json.loads(fetch(url, timeout=timeout))
        except Exception as e:  # noqa: BLE001 - retry any transport failure
            if i == attempts - 1:
                raise
            log(f"  retry {i + 1} in {delay}s after {e}")
            time.sleep(delay)
            delay = min(delay * 2, 480)


def point_weather(point):
    """
    Daily weather for one location, cached by coordinate.

    Returns date, tmax, tmin, tmean, precip, rh_mean, vpd_max, et0 -- the last
    two computed here rather than fetched, so that ET0 is FAO-56
    Penman-Monteith from radiation, wind and dewpoint rather than a
    temperature-only estimate.
    """
    os.makedirs(CACHE, exist_ok=True)
    slug = f"{point['lat']:.2f}_{point['lon']:.2f}".replace("-", "m").replace(".", "p")
    cached = os.path.join(CACHE, f"power_rs_{slug}.csv")
    if os.path.exists(cached):
        return pd.read_csv(cached, parse_dates=["date"])

    url = (f"{POWER_URL}?parameters={POWER_PARAMS}&community=AG"
           f"&longitude={point['lon']}&latitude={point['lat']}"
           f"&start={POWER_START}&end={END_YEAR}1231&format=JSON")
    log(f"  power {point['name']}: downloading")
    p = retry_json(url)["properties"]["parameter"]

    df = pd.DataFrame({
        "date": pd.to_datetime(list(p["T2M_MAX"].keys()), format="%Y%m%d"),
        "tmax": list(p["T2M_MAX"].values()),
        "tmin": list(p["T2M_MIN"].values()),
        "tmean": list(p["T2M"].values()),
        "precip": list(p["PRECTOTCORR"].values()),
        "rh_mean": list(p["RH2M"].values()),
        "tdew": list(p["T2MDEW"].values()),
        "rs": list(p["ALLSKY_SFC_SW_DWN"].values()),
        "wind": list(p["WS2M"].values()),
    })
    df = df[(df[["tmax", "tmin", "tmean", "precip", "rh_mean",
                 "tdew", "rs", "wind"]] > POWER_FILL).all(axis=1)]
    df = df.sort_values("date").reset_index(drop=True)

    df["et0"] = C.fao56_et0(df, point["lat"], point["elevation"])
    df["vpd_max"] = (C._svp(df.tmax) - C._svp(df.tdew)).clip(lower=0)

    df = df[["date", "tmax", "tmin", "tmean", "precip",
             "rh_mean", "vpd_max", "et0", "rs", "wind"]]
    df.to_csv(cached, index=False)
    log(f"  power {point['name']}: {len(df):,} days, "
        f"mean ET0 {df.et0.mean():.2f} mm/day")
    time.sleep(2)
    return df


def blend_features(cfg, dailies, year):
    """
    Run the region's formulas at each point, then area-weight the results.

    Same order of operations as the Brazilian collector and for the same
    reason, which if anything binds harder here: every headline variable in
    these three guides is a threshold crossing -- Tmax above 30, seven
    consecutive rainless days, RH above 80% -- and none of them survives
    averaging the weather first. A dry spell that breaks in Indore on day 6 and
    in Ujjain on day 12 is not a nine-day dry spell anywhere, but that is what
    the mean rainfall series would show.

    Weights are renormalised over the points that returned a value, so a
    feature undefined at one location is not silently counted as zero.
    """
    acc, wsum = {}, {}
    for p in cfg.points:
        try:
            feats = cfg.build(dailies[p["name"]], year)
        except Exception as e:  # noqa: BLE001 - one bad point must not stop the season
            log(f"  {year} {p['name']}: {e}")
            continue
        for k, v in (feats or {}).items():
            if v is None or (isinstance(v, float) and pd.isna(v)):
                continue
            acc[k] = acc.get(k, 0.0) + float(v) * p["weight"]
            wsum[k] = wsum.get(k, 0.0) + p["weight"]

    return {k: acc[k] / wsum[k] for k in acc if wsum[k] > 0}


def load_oni():
    os.makedirs(CACHE, exist_ok=True)
    cached = os.path.join(CACHE, "oni.csv")
    if os.path.exists(cached):
        return pd.read_csv(cached)

    log("oni: downloading")
    text = fetch(ONI_URL, timeout=60).decode("utf-8", "replace")
    rows = []
    for line in text.splitlines()[1:]:
        parts = line.split()
        if len(parts) != 4:
            continue
        seas, yr, _total, anom = parts
        try:
            rows.append({"season": seas, "year": int(yr), "anom": float(anom)})
        except ValueError:
            continue

    df = pd.DataFrame(rows)
    df.to_csv(cached, index=False)
    return df


def oni_for(oni, year, window):
    prev, cur = window
    vals = list(oni[(oni.year == year - 1) & (oni.season.isin(prev))].anom)
    vals += list(oni[(oni.year == year) & (oni.season.isin(cur))].anom)
    return sum(vals) / len(vals) if vals else None


def build_region(cfg, oni):
    log(f"{cfg.key}: {cfg.label}")
    dailies = {p["name"]: point_weather(p) for p in cfg.points}

    rows = []
    for year in range(cfg.start_year, END_YEAR + 1):
        feats = blend_features(cfg, dailies, year)
        if not feats:
            continue
        feats["year"] = year
        feats["oni_season"] = oni_for(
            oni, year, ONI_WINDOW.get(cfg.key, ONI_RICE))
        rows.append(feats)

    df = pd.DataFrame(rows)
    if df.empty:
        log("  no season produced any feature -- check the build function")
        return df

    yields = kosis_rice.region_yield(cfg.selector)
    df = df.merge(yields[["year", "yield_kg_ha"]], on="year", how="left")

    for name, source in cfg.panel.items():
        if source == "__yield__":
            df[name] = df.yield_kg_ha.shift(1)
        elif source in df.columns:
            df[name] = C.spi(df[source]).reindex(df.index)
        else:
            log(f"  panel feature {name}: source {source} missing, skipped")

    df = df.sort_values("year").reset_index(drop=True)

    os.makedirs(TRAINING, exist_ok=True)
    out = os.path.join(TRAINING, f"{cfg.key}.csv")
    df.to_csv(out, index=False)

    labelled = df.dropna(subset=["yield_kg_ha"])
    log(f"  wrote {len(df)} seasons ({len(labelled)} with yield), "
        f"{len(df.columns)} columns -> {os.path.basename(out)}")
    if len(labelled):
        log(f"  yield {labelled.yield_kg_ha.min():.0f}-"
            f"{labelled.yield_kg_ha.max():.0f} kg/ha, "
            f"labelled {int(labelled.year.min())}-{int(labelled.year.max())}")
    return df


def main():
    keys = sys.argv[1:]
    configs = [BY_KEY[k] for k in keys] if keys else ALL

    oni = load_oni()
    for cfg in configs:
        build_region(cfg, oni)
        log("")
    return 0


if __name__ == "__main__":
    sys.exit(main())
