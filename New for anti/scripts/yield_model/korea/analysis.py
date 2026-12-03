"""
What the weather did to Korean rice, season by season.

Reads the training tables and fitted models (no network) and writes, per
region and for the country:
  - the yield against its trend for every labelled season (%),
  - how each weather feature lines up with that gap over 1981-now
    (correlation of the feature with the detrended yield),
  - the worst seasons and which weather stood out in them,
  - the latest published season: actual vs trend, what the model's weather
    terms say, and which features were furthest from normal.

Korean convention is kg per 10a (1,000 m2), so yields are reported that way.
"""

import json
import os

import numpy as np
import pandas as pd

from . import kosis_rice
from .regions import ALL

HERE = os.path.dirname(os.path.abspath(__file__))
TRAINING = os.path.join(HERE, "training")
MODELS = os.path.join(HERE, "models")

FEATURE_KO = {
    "tmean_jun": "6월 평균기온 (모내기 뒤)",
    "cool_days_jul_aug": "7~8월 저온일 (일평균 20℃ 미만)",
    "tmean_aug": "8월 평균기온 (출수기)",
    "rs_aug_sep": "8~9월 일사량 (등숙기)",
    "rain_days_aug_sep": "8~9월 비 온 날 (5mm 이상)",
    "rain_3day_max_aug_sep": "8~9월 최대 3일 강수",
    "wind_max_aug_sep": "8~9월 최대 풍속 (태풍)",
    "heat_days_33_aug": "8월 폭염일 (33℃ 이상)",
    "tmin_sep": "9월 최저기온 (등숙기 밤)",
    "oni_season": "엘니뇨 지수 (5~9월 ONI)",
}
UNIT = {"tmean_jun": "℃", "cool_days_jul_aug": "일", "tmean_aug": "℃", "rs_aug_sep": "MJ/m²",
        "rain_days_aug_sep": "일", "rain_3day_max_aug_sep": "mm", "wind_max_aug_sep": "m/s",
        "heat_days_33_aug": "일", "tmin_sep": "℃", "oni_season": ""}
MIN_SEASONS = 15
WORST = 5


def _kg10a(kg_ha):
    return None if kg_ha is None or pd.isna(kg_ha) else round(float(kg_ha) / 10.0, 1)


def _model(key):
    p = os.path.join(MODELS, f"{key}.json")
    if not os.path.exists(p):
        return None
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def _trend(df, model):
    """log-yield trend: the model's own when it exists, else a straight line."""
    if model and model.get("trend", {}).get("log_poly_coef"):
        return np.polyval(model["trend"]["log_poly_coef"], df.year)
    lab = df.dropna(subset=["yield_kg_ha"])
    coef = np.polyfit(lab.year, np.log(lab.yield_kg_ha), 2)
    return np.polyval(coef, df.year)


def _weather_effect(row, model):
    """The ridge's weather term for one season, % (None without a model)."""
    if not model:
        return None
    feats = model["features"]
    if any(f not in row or pd.isna(row[f]) for f in feats):
        return None
    x = np.array([float(row[f]) for f in feats])
    mean, scale = np.array(model["scaler"]["mean"]), np.array(model["scaler"]["scale"])
    w = model["ridge"]["intercept"] + float(np.dot((x - mean) / scale, np.array(model["ridge"]["coef"])))
    return round((np.exp(w) - 1) * 100, 1)


def _drivers(df):
    """Correlation of each weather feature with the detrended yield."""
    out = []
    for f in FEATURE_KO:
        if f not in df:
            continue
        d = df[[f, "gap_pct"]].dropna()
        if len(d) < MIN_SEASONS or d[f].std() == 0:
            continue
        r = float(np.corrcoef(d[f], d.gap_pct)[0, 1])
        # Slope per one standard deviation of the feature, in yield %.
        slope = float(np.polyfit((d[f] - d[f].mean()) / d[f].std(), d.gap_pct, 1)[0])
        out.append({"feature": f, "label_ko": FEATURE_KO[f], "corr": round(r, 2),
                    "pct_per_sd": round(slope, 1), "n": len(d)})
    return sorted(out, key=lambda x: -abs(x["corr"]))


def _standouts(row, df, drivers, k=3):
    """Features furthest from normal in the direction that hurts (or helps)."""
    out = []
    for d in drivers:
        f = d["feature"]
        if f not in row or pd.isna(row[f]) or abs(d["corr"]) < 0.15:
            continue
        z = (row[f] - df[f].mean()) / (df[f].std() or 1)
        out.append({"feature": f, "label_ko": d["label_ko"], "value": round(float(row[f]), 1),
                    "unit": UNIT.get(f, ""), "normal": round(float(df[f].mean()), 1),
                    "z": round(float(z), 1), "push_pct": round(float(z) * d["pct_per_sd"], 1)})
    return sorted(out, key=lambda x: abs(x["push_pct"]), reverse=True)[:k]


def region_block(cfg):
    path = os.path.join(TRAINING, f"{cfg.key}.csv")
    if not os.path.exists(path):
        return None
    df = pd.read_csv(path).sort_values("year").reset_index(drop=True)
    model = _model(cfg.key)
    df["trend_kg_ha"] = np.exp(_trend(df, model))
    df["gap_pct"] = (df.yield_kg_ha / df.trend_kg_ha - 1) * 100
    lab = df.dropna(subset=["yield_kg_ha"])
    if len(lab) < MIN_SEASONS:
        return None
    drivers = _drivers(lab)
    seasons = [{"year": int(r.year), "yield_kg_10a": _kg10a(r.yield_kg_ha),
                "trend_kg_10a": _kg10a(r.trend_kg_ha), "gap_pct": round(float(r.gap_pct), 1),
                "weather_effect_pct": _weather_effect(r, model)}
               for r in lab.itertuples()]
    worst = []
    for r in lab.nsmallest(WORST, "gap_pct").itertuples():
        row = lab.loc[r.Index]
        worst.append({"year": int(r.year), "gap_pct": round(float(r.gap_pct), 1),
                      "standouts": _standouts(row, lab, drivers, 2)})
    last = lab.iloc[-1]
    return {
        "label_ko": cfg.label,
        "seasons": seasons,
        "drivers": drivers,
        "worst": worst,
        "latest": {"year": int(last.year), "yield_kg_10a": _kg10a(last.yield_kg_ha),
                   "trend_kg_10a": _kg10a(last.trend_kg_ha), "gap_pct": round(float(last.gap_pct), 1),
                   "weather_effect_pct": _weather_effect(last, model),
                   "standouts": _standouts(last, lab, drivers, 3)},
        "model": None if not model else {
            "beats_trend": model.get("beats_trend"),
            "skill_vs_trend": model.get("recent_skill_vs_trend"),
            "features": model.get("features")},
    }


def national_block():
    try:
        n = kosis_rice.national()
    except (OSError, ValueError, KeyError):
        return None
    n = n.dropna(subset=["yield_kg_ha"])
    n = n[n.year >= 1981]
    if len(n) < MIN_SEASONS:
        return None
    coef = np.polyfit(n.year, np.log(n.yield_kg_ha), 2)
    n["trend"] = np.exp(np.polyval(coef, n.year))
    n["gap_pct"] = (n.yield_kg_ha / n.trend - 1) * 100
    return {"seasons": [{"year": int(r.year), "yield_kg_10a": _kg10a(r.yield_kg_ha),
                         "trend_kg_10a": _kg10a(r.trend), "gap_pct": round(float(r.gap_pct), 1),
                         "production_kt": round(float(r.production_t) / 1000, 1)}
                        for r in n.itertuples()],
            "source_ko": "통계청 미곡생산량 (백미 92.9%, KOSIS DT_1ET0221)"}


def build(oni=None):  # noqa: ARG001 - kept for the run_forecast call shape
    regions = {}
    for cfg in ALL:
        b = region_block(cfg)
        if b:
            regions[cfg.key] = b
    return {"unit": "kg/10a", "national": national_block(), "regions": regions,
            "method_ko": ("추세(연도별 로그 단수 곡선) 대비 몇 % 높았나/낮았나를 날씨 지표와 맞춰 본 것. "
                          "상관과 '1표준편차당 단수 %'는 1981년 이후 전 시즌, "
                          "날씨 효과는 학습된 리지 모델의 날씨 항.")}


if __name__ == "__main__":
    out = build()
    for k, r in out["regions"].items():
        print(k, r["latest"], [(d["feature"], d["corr"]) for d in r["drivers"][:4]])
