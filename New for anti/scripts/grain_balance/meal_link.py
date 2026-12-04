"""
Soybean meal supply: the big meal exporters' soybean crops.

Meal is crushed from beans, so a short soybean crop should mean less meal
to ship. Whether it does differs by country, and this checks it on USDA PSD
history (1995-) before saying anything:

  r      correlation of the year-on-year change in the country's soybean
         production and in its meal exports, same marketing year, over
         the last WINDOW seasons
  slope  % change in meal exports per 1% change in the crop

Argentina crushes most of its own beans (2011-25: r 0.78, slope 0.33);
Brazil and the US ship beans instead, so their crop does not move their
meal exports. A country's crop is turned into a meal-export effect only
when r >= MIN_R. (A trend-deviation version was tried first: Argentina's
2026 crop read anywhere from -22% to +44% depending on the trend form, so
year-on-year it is.)

The crop signal is the crop monitor's own forecast where it has a model
for that country (forecast yield vs its trend, regions averaged), else
USDA's current estimate vs last season. A risk line is added when the
implied meal-export change is RISK_PCT or worse.

The same history is checked against the IMF meal price; it is reported,
not used, because a short Argentine crop has not reliably raised it.
"""

from __future__ import annotations

import json
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.normpath(os.path.join(HERE, "..", "..", "public", "data"))

MIN_R = 0.5
WINDOW = 15   # seasons of history the link is measured on
RISK_PCT = -5.0
FIRST = 1995
BEAN, MEAL = "Oilseed, Soybean", "Meal, Soybean"
# PSD country -> (Korean, crop-monitor JSON, its soybean regions). The
# monitor's season is the harvest year; PSD's southern marketing year y is
# harvested in y+1, the US in y.
REGION_KO = {"pampas_soja": "팜파스", "mato_grosso_soja": "마투그로수",
             "parana_soja": "파라나·남부"}
EXPORTERS = [
    ("Argentina", "아르헨티나", "argentina_yield_forecast.json", ["pampas_soja"], 1),
    ("Brazil", "브라질", "brazil_yield_forecast.json", ["mato_grosso_soja", "parana_soja"], 1),
    ("United States", "미국", None, [], 0),
]


def _series(df, commodity, country, attr):
    s = df[(df.Commodity_Description == commodity) & (df.Country_Name == country)
           & (df.Attribute_Description == attr)]
    return s.groupby("Market_Year").Value.sum().astype(float)


def _yoy(s):
    s = s[s > 0]
    return np.log(s).diff()


def history(df, country, cur):
    """Last WINDOW seasons before `cur`: year-on-year change in the crop vs
    in meal exports (no trend to choose, and a rebound after a drought
    counts as the extra meal it is)."""
    crop = _yoy(_series(df, BEAN, country, "Production"))
    meal = _yoy(_series(df, MEAL, country, "Exports"))
    j = pd.concat([crop, meal], axis=1, keys=["crop", "meal"]).dropna()
    j = j[j.index < cur].tail(WINDOW)
    if len(j) < WINDOW or j.meal.std() == 0:
        return None
    return {"n": len(j), "years": [int(j.index.min()), int(j.index.max())],
            "r": round(float(j.crop.corr(j.meal)), 2),
            "slope": round(float(np.polyfit(j.crop, j.meal, 1)[0]), 2)}


def usda_change(df, country, cur):
    s = _series(df, BEAN, country, "Production")
    if cur not in s.index or (cur - 1) not in s.index or not s[cur - 1] > 0:
        return None
    return round(float((s[cur] / s[cur - 1] - 1) * 100), 1)


def monitor_change(path, keys):
    """Crop monitor's forecast yield vs its own trend, regions averaged.
    Its labels usually lag a season, so last-harvest is not on hand; vs
    trend stands in for vs last season when that season was near normal
    (USDA's year-on-year number is shown beside it). Yield only: area is
    not forecast."""
    try:
        with open(os.path.join(DATA, path), encoding="utf-8") as fh:
            regions = json.load(fh).get("regions", {})
    except (OSError, ValueError):
        return None
    devs, seasons, names = [], set(), []
    for k in keys:
        r = regions.get(k) or {}
        if not r.get("point") or not r.get("trend") or r.get("point_basis") == "trend":
            continue
        devs.append(r["point"] / r["trend"] - 1)
        seasons.add(r.get("season"))
        names.append(REGION_KO.get(k, r.get("label_ko") or k))
    if not devs:
        return None
    return {"pct": round(float(np.mean(devs)) * 100, 1),
            "season": max(seasons), "regions": names}


def _dev(s, last):
    """Log deviation from a quadratic trend fitted through `last` (price check)."""
    s = s[(s.index >= FIRST) & (s.index <= last) & (s > 0)]
    f = np.polyfit(s.index.values, np.log(s.values), 2)
    return pd.Series(np.log(s.values) - np.polyval(f, s.index.values), index=s.index)


def price_check(df, prices, country="Argentina", cut=-0.10):
    """Short-crop years vs the IMF meal price over the following 12 months."""
    if prices is None:
        return None
    p = prices[prices.crop == "soybean_meal"].copy()
    if p.empty:
        return None
    p["date"] = pd.to_datetime(p["date"])
    m = p.set_index("date").price
    crop = _dev(_series(df, BEAN, country, "Production"), int(m.index.max().year) - 2)
    rows = []
    for y, a in crop.items():
        cur = m[(m.index >= f"{y + 1}-04-01") & (m.index < f"{y + 2}-04-01")]
        pre = m[(m.index >= f"{y}-04-01") & (m.index < f"{y + 1}-04-01")]
        if len(cur) == 12 and len(pre) == 12:
            rows.append((y, a, float(np.log(cur.mean() / pre.mean()))))
    if len(rows) < 15:
        return None
    j = pd.DataFrame(rows, columns=["y", "a", "dp"])
    short = j[j.a <= cut]
    return {"n": len(j), "r": round(float(j.a.corr(j.dp)), 2),
            "short_years": [int(y) for y in short.y],
            "short_mean_pct": round(float(short.dp.mean()) * 100, 1) if len(short) else None,
            "other_mean_pct": round(float(j[j.a > cut].dp.mean()) * 100, 1)}


def block(df, cur, prices=None):
    w = df[(df.Commodity_Description == MEAL) & (df.Attribute_Description == "Exports")]
    world = w[w.Country_Name == "World"] if "World" in set(w.Country_Name) else w[w.Country_Name != "World"]
    world_cur = float(world[world.Market_Year == cur].Value.sum())
    rows, risks = [], []
    for name, ko, path, keys, lag in EXPORTERS:
        ex = _series(df, MEAL, name, "Exports")
        if cur not in ex.index or not world_cur:
            continue
        h = history(df, name, cur)
        usda = usda_change(df, name, cur)
        mon = monitor_change(path, keys) if path else None
        if mon and mon["season"] is not None and mon["season"] != cur + lag:
            mon = None  # the monitor has moved on to another season
        linked = bool(h and h["r"] >= MIN_R)
        basis = mon["pct"] if mon else usda
        implied = round(h["slope"] * basis, 1) if linked and basis is not None else None
        row = {"country": name, "country_ko": ko,
               "share_pct": round(float(ex[cur]) / world_cur * 100, 1),
               "meal_exports_kt": round(float(ex[cur])),
               "history": h, "linked": linked,
               "usda_change_pct": usda, "monitor": mon,
               "basis": "monitor" if mon else ("usda" if usda is not None else None),
               "implied_meal_exports_pct": implied}
        rows.append(row)
        if implied is not None and implied <= RISK_PCT:
            risks.append({"kind": "supply", "country_ko": ko,
                          "text_ko": f"{ko} 대두 작황 부진 → 대두박 수출 {implied:+.0f}% "
                                     f"(세계 대두박 수출의 {row['share_pct']:.0f}%)"})
    if not rows:
        return None, []
    world_implied = sum(r["implied_meal_exports_pct"] * r["share_pct"] / 100
                        for r in rows if r["implied_meal_exports_pct"] is not None)
    return {"season_my": cur, "min_r": MIN_R, "risk_pct": RISK_PCT,
            "exporters": rows,
            "world_implied_pct": round(world_implied, 1),
            "price_check": price_check(df, prices)}, risks
