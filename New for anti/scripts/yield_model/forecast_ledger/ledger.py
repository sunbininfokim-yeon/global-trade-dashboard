"""
Live record of the crop monitor's forecasts, scored once the harvest is in.

Every model was validated once, on history, when it was trained. Nothing
checked it afterwards: a model kept its "beats trend" status however its
published numbers turned out. This keeps that record.

Each run reads every *_yield_forecast.json (and, with --backfill, every
earlier version of them in git history) and stores, per model and season,
the weekly published point and trend. A season is scored on its last
forecast published before harvest began (HARVEST_MONTH), so in-season
weather counts but the harvest itself does not:

  model signal  log(point / trend)
  actual        provisional: USDA PSD national yield vs its own trend over
                the ten seasons before (same yardstick as the stage-call
                ledger). A country number for a regional model, so 잠정.
                final: the model's own label once it reaches the training
                table (last_actual.year == season), vs the published trend.
  closer        |actual - signal| < |actual|: the forecast beat trend-only.

A model is flagged when it is still using its weather/ENSO point (not the
trend) and has MIN_SCORED or more scored seasons with fewer than half
closer than trend. The flag is the cue to retrain or turn it off.

    python -m forecast_ledger.ledger [--backfill] [--offline]
"""

from __future__ import annotations

import argparse
import io
import json
import math
import os
import subprocess
import sys
import urllib.request
import zipfile
from datetime import date, datetime, timezone

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))       # New for anti
REPO = os.path.normpath(os.path.join(ROOT, ".."))
DATA = os.path.join(ROOT, "public", "data")
STORE = os.path.join(HERE, "ledger.json")
OUT = os.path.join(DATA, "forecast_ledger_v1.json")
PSD_CACHE = os.path.join(HERE, "psd_yields.csv")
PSD_ZIP = "https://apps.fas.usda.gov/psdonline/downloads/psd_alldata_csv.zip"

MIN_SCORED = 2
NEUTRAL = 0.02      # |log| under 2% on both sides counts as agreeing

COUNTRY = {
    "yield_forecast.json": ("United States", "미국"),
    "argentina_yield_forecast.json": ("Argentina", "아르헨티나"),
    "brazil_yield_forecast.json": ("Brazil", "브라질"),
    "australia_yield_forecast.json": ("Australia", "호주"),
    "canada_yield_forecast.json": ("Canada", "캐나다"),
    "china_yield_forecast.json": ("China", "중국"),
    "india_yield_forecast.json": ("India", "인도"),
    "korea_yield_forecast.json": ("Korea, South", "한국"),
    "russia_yield_forecast.json": ("Russia", "러시아"),
    "south_africa_yield_forecast.json": ("South Africa", "남아공"),
    "thailand_yield_forecast.json": ("Thailand", "태국"),
    "france_yield_forecast.json": (None, "프랑스"),   # PSD has only the EU
}
# crop word (forecast JSON or region key) -> canonical crop
CROP = {"soja": "soy", "soy": "soy", "soybean": "soy", "soybeans": "soy",
        "maiz": "corn", "milho": "corn", "corn": "corn", "grain_maize": "corn", "maize": "corn",
        "trigo": "wheat", "wheat": "wheat", "winter_wheat": "winter_wheat",
        "spring_wheat": "spring_wheat", "algodon": "cotton", "algodao": "cotton",
        "cotton": "cotton", "sunflower": "sunflower", "barley": "barley",
        "spring_barley": "barley", "canola": "canola", "rice": "rice"}
PSD_COMMODITY = {"soy": "Oilseed, Soybean", "corn": "Corn", "wheat": "Wheat",
                 "winter_wheat": "Wheat", "spring_wheat": "Wheat", "cotton": "Cotton",
                 "sunflower": "Oilseed, Sunflowerseed", "barley": "Barley",
                 "canola": "Oilseed, Rapeseed", "rice": "Rice, Milled"}
SOUTH = {"Argentina", "Brazil", "South Africa"}
# First month of harvest by (country, crop); pubs from then on are not forecasts.
HARVEST_MONTH = {
    ("United States", "corn"): 10, ("United States", "soy"): 10,
    ("United States", "winter_wheat"): 7, ("United States", "spring_wheat"): 8,
    ("United States", "cotton"): 10,
    ("Argentina", "soy"): 4, ("Argentina", "corn"): 4, ("Argentina", "cotton"): 4,
    ("Argentina", "wheat"): 12, ("Brazil", "soy"): 2, ("Brazil", "corn"): 6,
    ("Brazil", "cotton"): 6, ("Brazil", "wheat"): 10, ("South Africa", "corn"): 5,
    ("Russia", "winter_wheat"): 7, ("Russia", "wheat"): 7, ("Russia", "barley"): 7,
    ("Russia", "sunflower"): 9, ("Russia", "corn"): 9, ("Russia", "soy"): 9,
    ("Canada", "canola"): 9, ("Canada", "spring_wheat"): 8, ("Canada", "soy"): 9,
    ("Canada", "corn"): 10, ("Australia", "wheat"): 11, ("Australia", "barley"): 11,
    ("Australia", "canola"): 11, ("China", "rice"): 9, ("India", "rice"): 10,
    ("India", "soy"): 10, ("India", "cotton"): 10, ("India", "wheat"): 3,
    ("Korea, South", "rice"): 9, ("Thailand", "rice"): 11,
}
# Seasons PSD files under the previous market year (harvest early in the
# calendar year that the season is named for).
OFFSET_EXCEPT = {"chao_phraya_rice_off": -1}


def log(msg):
    print(f"[forecast-ledger] {msg}", flush=True)


def _crop_of(region, crop):
    if crop and crop in CROP:
        return CROP[crop]
    for word in sorted(CROP, key=len, reverse=True):
        if word in region:
            return CROP[word]
    return None


def rows_of(fname, doc, stamp):
    """Flatten one forecast JSON into per-model rows."""
    country, _ = COUNTRY.get(fname, (None, None))
    regions = doc.get("regions")
    if not isinstance(regions, dict):
        return []
    out = []

    def add(region, crop_word, x):
        if not isinstance(x, dict) or x.get("point") is None or not x.get("trend"):
            return
        season = x.get("season") or doc.get("season")
        try:
            season = int(season)
        except (TypeError, ValueError):
            return
        crop = _crop_of(region, crop_word)
        uses_model = (x.get("point_basis") != "trend"
                      and abs(float(x["point"]) - float(x["trend"])) > 1e-6)
        la = x.get("last_actual") or {}
        out.append({"file": fname, "region": region, "crop": crop, "season": season,
                    "date": stamp, "point": round(float(x["point"]), 2),
                    "trend": round(float(x["trend"]), 2), "uses_model": bool(uses_model),
                    "basis": x.get("point_basis"),
                    "label_ko": x.get("label_ko") or x.get("label") or region,
                    "last_actual": ({"year": int(la["year"]), "yield": float(la["yield"])}
                                    if la.get("year") and la.get("yield") else None),
                    "country": country})

    for key, v in regions.items():
        if isinstance(v, dict) and isinstance(v.get("crops"), dict):
            for c, x in v["crops"].items():
                add(key, c, {**x, "season": x.get("season") or doc.get("season")})
        else:
            add(key, (v or {}).get("crop") if isinstance(v, dict) else None, v)
    return out


def _stamp(doc, fallback):
    g = str(doc.get("generated_at") or "")[:10]
    return g if len(g) == 10 else fallback


def current_rows():
    rows = []
    for fname in COUNTRY:
        path = os.path.join(DATA, fname)
        try:
            with open(path, encoding="utf-8") as fh:
                doc = json.load(fh)
        except (OSError, ValueError):
            continue
        rows += rows_of(fname, doc, _stamp(doc, date.today().isoformat()))
    return rows


def history_rows():
    """Every committed version of every forecast JSON (needs git history)."""
    rows = []
    for fname in COUNTRY:
        rel = os.path.relpath(os.path.join(DATA, fname), REPO)
        try:
            shas = subprocess.run(["git", "-C", REPO, "log", "--format=%H %cs", "--", rel],
                                  check=True, capture_output=True, text=True).stdout.split("\n")
        except subprocess.CalledProcessError:
            continue
        for line in filter(None, shas):
            sha, day = line.split()
            try:
                blob = subprocess.run(["git", "-C", REPO, "show", f"{sha}:{rel}"],
                                      check=True, capture_output=True, text=True).stdout
                doc = json.loads(blob)
            except (subprocess.CalledProcessError, ValueError):
                continue
            rows += rows_of(fname, doc, _stamp(doc, day))
    return rows


def load_store():
    try:
        with open(STORE, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {"started": date.today().isoformat(), "models": {}}


def record(store, rows):
    added = 0
    for r in rows:
        mkey = f"{r['file']}|{r['region']}|{r['crop']}"
        m = store["models"].setdefault(mkey, {
            "file": r["file"], "region": r["region"], "crop": r["crop"],
            "country": r["country"], "label_ko": r["label_ko"], "seasons": {}})
        m["label_ko"] = r["label_ko"]
        s = m["seasons"].setdefault(str(r["season"]), {"pubs": []})
        if any(p["date"] == r["date"] for p in s["pubs"]):
            continue
        s["pubs"].append({k: r[k] for k in ("date", "point", "trend", "uses_model", "basis")})
        s["pubs"].sort(key=lambda p: p["date"])
        added += 1
        if r["last_actual"]:
            la = r["last_actual"]
            m.setdefault("actuals", {})[str(la["year"])] = round(la["yield"], 2)
    return added


# ---------------------------------------------------------------- USDA PSD

def fetch_psd():
    req = urllib.request.Request(PSD_ZIP, headers={"User-Agent": "yield-model/1.0"})
    with urllib.request.urlopen(req, timeout=600) as r:
        z = zipfile.ZipFile(io.BytesIO(r.read()))
    name = next(n for n in z.namelist() if n.endswith(".csv"))
    df = pd.read_csv(z.open(name), encoding="latin-1", low_memory=False,
                     usecols=["Commodity_Description", "Country_Name", "Market_Year",
                              "Attribute_Description", "Value"])
    countries = {c for c, _ in COUNTRY.values() if c}
    df = df[(df.Attribute_Description == "Yield") & df.Country_Name.isin(countries)
            & df.Commodity_Description.isin(set(PSD_COMMODITY.values()))
            & (df.Market_Year >= 1995)]
    out = (df.rename(columns={"Country_Name": "country", "Commodity_Description": "commodity",
                              "Market_Year": "year", "Value": "yield"})
           [["country", "commodity", "year", "yield"]]
           .groupby(["country", "commodity", "year"], as_index=False).last())
    out = out[out["yield"] > 0].sort_values(["country", "commodity", "year"])
    out.to_csv(PSD_CACHE, index=False)
    log(f"PSD: {len(out)} national yields -> {PSD_CACHE}")
    return out


def load_psd(offline):
    if not offline:
        try:
            return fetch_psd()
        except Exception as exc:  # noqa: BLE001
            log(f"PSD unavailable ({exc}); using cache")
    return pd.read_csv(PSD_CACHE) if os.path.exists(PSD_CACHE) else None


def market_year(m, season):
    off = OFFSET_EXCEPT.get(m["region"])
    if off is None:
        off = -1 if m["country"] in SOUTH and m["crop"] in ("soy", "corn", "cotton") else 0
    return season + off


def psd_residual(psd, m, season):
    if psd is None or not m.get("country") or m["crop"] not in PSD_COMMODITY:
        return None
    s = psd[(psd.country == m["country"]) & (psd.commodity == PSD_COMMODITY[m["crop"]])]
    s = s.set_index("year")["yield"]
    my = market_year(m, season)
    if my not in s.index:
        return None
    prior = s[(s.index < my) & (s.index >= my - 10)]
    if len(prior) < 8:
        return None
    fit = np.polyfit(prior.index.values.astype(float), np.log(prior.values.astype(float)), 1)
    return {"residual": float(np.log(s[my]) - np.polyval(fit, my)),
            "market_year": f"{my}/{str(my + 1)[2:]}", "yield": round(float(s[my]), 2)}


# ---------------------------------------------------------------- scoring

def cutoff(m, season):
    month = HARVEST_MONTH.get((m["country"], m["crop"]))
    if month is None:
        return None
    return f"{season:04d}-{month:02d}-01"


def final_pub(m, season, pubs):
    cut = cutoff(m, season)
    if cut is None:
        return None
    before = [p for p in pubs if p["date"] < cut]
    return before[-1] if before else None


def _verdict(signal, actual):
    closer = abs(actual - signal) < abs(actual)
    same = (abs(signal) < NEUTRAL and abs(actual) < NEUTRAL) or (signal * actual > 0)
    return closer, same


def score_model(m, psd, today):
    out = []
    for season_s, s in sorted(m["seasons"].items()):
        season = int(season_s)
        cut = cutoff(m, season)
        if cut is None or cut > today:
            continue
        pub = final_pub(m, season, s["pubs"])
        if pub is None:
            continue
        signal = math.log(pub["point"] / pub["trend"])
        row = {"season": season, "published": pub["date"], "uses_model": pub["uses_model"],
               "signal_pct": round(signal * 100, 1)}
        actual = (m.get("actuals") or {}).get(season_s)
        if actual:
            a = math.log(actual / pub["trend"])
            closer, same = _verdict(signal, a)
            row["final"] = {"actual": actual, "actual_pct": round(a * 100, 1),
                            "closer": closer, "same_direction": same}
        p = psd_residual(psd, m, season)
        if p:
            closer, same = _verdict(signal, p["residual"])
            row["provisional"] = {"market_year": p["market_year"], "yield_t_ha": p["yield"],
                                  "actual_pct": round(p["residual"] * 100, 1),
                                  "closer": closer, "same_direction": same}
        if "final" in row or "provisional" in row:
            out.append(row)
    return out


def summarize(store, psd, today):
    models = []
    for mkey, m in sorted(store["models"].items()):
        scored = score_model(m, psd, today)
        live = [r for r in scored if r["uses_model"]]
        best = [r.get("final") or r.get("provisional") for r in live]
        closer = sum(1 for b in best if b["closer"])
        latest = max(m["seasons"].items(), key=lambda kv: int(kv[0]))[1]["pubs"][-1]
        flag = bool(latest["uses_model"] and len(best) >= MIN_SCORED and closer * 2 < len(best))
        models.append({"key": mkey, "file": m["file"], "region": m["region"], "crop": m["crop"],
                       "country_ko": COUNTRY.get(m["file"], (None, ""))[1],
                       "label_ko": m["label_ko"], "uses_model_now": latest["uses_model"],
                       "seasons_tracked": len(m["seasons"]), "scored": scored,
                       "live_scored": len(best), "live_closer": closer, "flag": flag})
    return models


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--backfill", action="store_true")
    ap.add_argument("--offline", action="store_true")
    a = ap.parse_args(argv)
    store = load_store()
    rows = (history_rows() if a.backfill else []) + current_rows()
    added = record(store, rows)
    with open(STORE, "w", encoding="utf-8") as fh:
        json.dump(store, fh, ensure_ascii=False, indent=1, sort_keys=True)
        fh.write("\n")
    log(f"{added} new publications recorded, {len(store['models'])} models")
    psd = load_psd(a.offline)
    today = date.today().isoformat()
    models = summarize(store, psd, today)
    flagged = [m for m in models if m["flag"]]
    payload = {"schema_version": 1,
               "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "started": store["started"], "min_scored": MIN_SCORED,
               "method_ko": ("수확 시작 전 마지막 예측을 실제와 비교합니다. 실제는 자체 통계가 들어오면 그것(확정), "
                             "그 전에는 USDA 국가 단수(잠정, 직전 10시즌 추세 대비). 예측이 추세보다 실제에 "
                             "가까웠으면 '추세보다 나음'."),
               "models": models,
               "flagged": [m["key"] for m in flagged]}
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    for m in models:
        for r in m["scored"]:
            b = r.get("final") or r.get("provisional")
            log(f"{m['country_ko']} {m['label_ko']} {r['season']}: forecast {r['signal_pct']:+.1f}% "
                f"vs actual {b['actual_pct']:+.1f}% ({'final' if 'final' in r else 'USDA'}) "
                f"{'closer' if b['closer'] else 'not closer'}{'' if r['uses_model'] else ' [trend shown]'}")
    for m in flagged:
        print(f"::warning::live record: {m['country_ko']} {m['label_ko']} beat trend in "
              f"{m['live_closer']}/{m['live_scored']} scored seasons")
    log(f"-> {OUT} ({len(flagged)} flagged)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
