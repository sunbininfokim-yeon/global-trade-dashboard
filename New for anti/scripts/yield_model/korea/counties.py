"""
The five biggest rice-growing 시군 in each of the four regions, read one by one.

Usage:
  python3 -m korea.counties fetch   # refresh data/kosis_rice_sigungu.csv (needs KOSIS_API_KEY)
  python3 -m korea.counties         # weather + labels -> training/counties/

Added 2026-12-09 at sean's request ("4개 권역 상위 5개 산지분석"). A regional
yield averages coastal and inland, early and late counties; a county is
where the weather actually lands. Each county gets one weather point (its
paddy belt, not the city hall), the same season features as its region
(regions._rice), and its own yield as the label.

Labels: Statistics Korea 시군별 논벼 생산량 (KOSIS 101/DT_1ET0034, 정곡
92.9%). The county series runs 1965-1976 and then from 1996 on -- KOSIS has
no county rows for 1977-1995, and the 1995 city-county mergers (김제군 +
김제시 -> 김제시) changed the codes then anyway -- so a county is read from
1996: 31 seasons by 2026.

Which counties: by mean production over the last five published years,
inside the region's provinces. The list is recomputed on every run, so a
county that overtakes another moves in by itself; it needs a weather point
in POINTS first (the test checks the current top five have one).
"""

import json
import os
import sys

import pandas as pd

from . import kosis_rice
from .collect import END_YEAR, ONI_RICE, load_oni, oni_for, point_weather
from .regions import ALL

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "data", "kosis_rice_sigungu.csv")
TRAINING = os.path.join(HERE, "training", "counties")
ORG, TBL = "101", "DT_1ET0034"
FIRST_LABEL_YEAR = 1996
TOP_N = 5
RECENT_YEARS = 5
WEATHER_START = 1996

# (lat, lon, elevation m) of each county's main paddy plain. More than the
# current top five per region, so a change in the ranking does not leave a
# county without weather.
POINTS = {
    # 경기 / 강원
    "31240": ("화성", 37.17, 126.83, 10), "31070": ("평택", 36.99, 127.02, 10),
    "31210": ("이천", 37.24, 127.46, 70), "31320": ("여주", 37.30, 127.62, 60),
    "31220": ("안성", 37.01, 127.25, 40), "31200": ("파주", 37.80, 126.78, 15),
    "31230": ("김포", 37.65, 126.65, 10), "32360": ("철원", 38.20, 127.25, 200),
    "32020": ("원주", 37.32, 127.90, 120),
    # 충북 / 충남
    "33010": ("청주", 36.70, 127.42, 50), "33020": ("충주", 36.99, 127.90, 80),
    "33350": ("진천", 36.86, 127.43, 70), "33370": ("음성", 36.94, 127.62, 90),
    "34390": ("당진", 36.92, 126.63, 15), "34050": ("서산", 36.72, 126.45, 10),
    "34060": ("논산", 36.20, 127.08, 20), "34370": ("예산", 36.68, 126.82, 25),
    "34330": ("부여", 36.27, 126.88, 15), "34340": ("서천", 36.08, 126.73, 10),
    "34040": ("아산", 36.82, 126.95, 15), "34360": ("홍성", 36.58, 126.62, 20),
    # 전북 / 전남
    "35030": ("익산", 35.98, 126.92, 15), "35060": ("김제", 35.82, 126.85, 5),
    "35040": ("정읍", 35.62, 126.85, 25), "35020": ("군산", 35.95, 126.80, 10),
    "35370": ("고창", 35.45, 126.65, 20), "35380": ("부안", 35.75, 126.73, 5),
    "35050": ("남원", 35.42, 127.38, 120), "36400": ("해남", 34.55, 126.55, 15),
    "36410": ("영암", 34.82, 126.60, 10), "36040": ("나주", 35.02, 126.72, 15),
    "36350": ("고흥", 34.62, 127.28, 15), "36440": ("영광", 35.28, 126.48, 15),
    "36390": ("강진", 34.65, 126.78, 15), "36480": ("신안", 34.83, 126.25, 10),
    # 경북 / 경남
    "37080": ("상주", 36.42, 128.15, 70), "37020": ("경주", 35.87, 129.25, 40),
    "37320": ("의성", 36.37, 128.65, 90), "37400": ("예천", 36.63, 128.45, 80),
    "37050": ("구미", 36.17, 128.38, 40), "37010": ("포항", 36.05, 129.30, 20),
    "37040": ("안동", 36.57, 128.72, 100), "38330": ("창녕", 35.55, 128.45, 20),
    "38400": ("합천", 35.57, 128.17, 40), "38320": ("함안", 35.30, 128.42, 10),
    "38340": ("고성(경남)", 34.98, 128.32, 15), "38080": ("밀양", 35.50, 128.75, 15),
}


def log(msg):
    print(f"[counties] {msg}", flush=True)


def parse(rows):
    """KOSIS rows -> year, code, name, area_ha, production_t, yield_kg_10a (5-digit codes only)."""
    recs = {}
    for r in rows:
        code = str(r.get("C1") or "")
        if len(code) != 5 or not str(r.get("ITM_NM", "")).replace(" ", "").startswith("논벼"):
            continue
        item = kosis_rice._item(r.get("ITM_NM"))
        try:
            year, val = int(str(r.get("PRD_DE"))[:4]), float(str(r.get("DT")).replace(",", ""))
        except (TypeError, ValueError):
            continue
        if item:
            recs.setdefault((year, code), {"year": year, "code": code, "name": r.get("C1_NM")})[item] = val
    return pd.DataFrame(list(recs.values()))


def fetch():
    kosis = kosis_rice._kosis()
    rows = []
    # KOSIS refuses more than 40,000 cells a call: ~170 counties x 3 items x 20 years.
    for a, b in ((1965, 1984), (1985, 2004), (2005, 2100)):
        rows += kosis.data(ORG, TBL, prd_se="Y", start=str(a), end=str(b))
    df = parse(rows)
    if df.empty:
        raise RuntimeError("KOSIS returned no county rice rows")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    df.sort_values(["year", "code"]).to_csv(OUT, index=False)
    log(f"{len(df)} rows, {df.code.nunique()} counties, {df.year.min()}-{df.year.max()}")
    return df


def load(path=OUT):
    return pd.read_csv(path, dtype={"code": str})


def _province(code):
    return kosis_rice.FOLD.get(code[:2], code[:2])


def top_counties(df, selector, n=TOP_N, recent=RECENT_YEARS):
    """The region's n biggest producers over its last `recent` published years."""
    sub = df[df.code.map(_province).isin(selector)].dropna(subset=["production_t"])
    years = sorted(sub.year.unique())[-recent:]
    sub = sub[sub.year.isin(years)]
    total = sub.groupby("year").production_t.sum().mean()
    g = sub.groupby("code").agg(name=("name", "last"), production_t=("production_t", "mean"))
    g = g.sort_values("production_t", ascending=False).head(n)
    return [{"code": c, "name": r["name"], "production_t": round(float(r.production_t)),
             "share_pct": round(float(r.production_t / total * 100), 1),
             "years": f"{years[0]}-{years[-1]}"} for c, r in g.iterrows()]


def county_yield(df, code):
    c = df[(df.code == code) & (df.year >= FIRST_LABEL_YEAR)].dropna(subset=["area_ha", "production_t"])
    c = c[c.area_ha > 0]
    return pd.DataFrame({"year": c.year, "yield_kg_ha": c.production_t * 1000.0 / c.area_ha,
                         "area_ha": c.area_ha, "production_t": c.production_t})


def build_county(cfg, county, df, oni):
    lat_lon = POINTS.get(county["code"])
    if not lat_lon:
        log(f"  {county['name']} ({county['code']}): no weather point in POINTS, skipped")
        return None
    name, lat, lon, elev = lat_lon
    point = {"name": f"{cfg.key}:{county['code']}", "lat": lat, "lon": lon, "elevation": elev}
    daily = point_weather(point)
    rows = []
    for year in range(WEATHER_START, END_YEAR + 1):
        try:
            feats = cfg.build(daily, year) or {}
        except Exception as e:  # noqa: BLE001 - one season must not stop the county
            log(f"  {year} {name}: {e}")
            continue
        feats = {k: v for k, v in feats.items() if v is not None}
        if not feats:
            continue
        feats["year"] = year
        feats["oni_season"] = oni_for(oni, year, ONI_RICE)
        rows.append(feats)
    out = pd.DataFrame(rows).merge(county_yield(df, county["code"]), on="year", how="left")
    os.makedirs(TRAINING, exist_ok=True)
    out.sort_values("year").to_csv(os.path.join(TRAINING, f"{county['code']}.csv"), index=False)
    log(f"  {county['name']}: {out.yield_kg_ha.notna().sum()} labelled seasons")
    return {**county, "lat": lat, "lon": lon}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["fetch"]:
        fetch()
        return 0
    df = load()
    oni = load_oni()
    index = {}
    for cfg in ALL:
        log(f"{cfg.key}: {cfg.label}")
        built = [build_county(cfg, c, df, oni) for c in top_counties(df, cfg.selector)]
        index[cfg.key] = [b for b in built if b]
    with open(os.path.join(TRAINING, "index.json"), "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
