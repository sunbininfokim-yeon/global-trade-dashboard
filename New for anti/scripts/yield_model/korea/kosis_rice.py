"""
Provincial rice yields from Statistics Korea (KOSIS 101/DT_1ET0221,
미곡생산량 백미 92.9%, 1965 onward, by 시도).

Usage: python3 -m korea.kosis_rice     # refresh data/kosis_rice.csv (needs KOSIS_API_KEY)

The extract is committed, so collect/train run offline; CI refreshes it.
A region's label is production over area across its provinces (so a large
province counts for more), in kg of milled rice per hectare. A year in
which one of the region's provinces is missing is dropped.

Metropolitan cities are folded into the province around them (광주 into
전남, 대구 into 경북 and so on); KOSIS code 12 (전남광주통합특별시) is
read as 전남 for the same reason.
"""

import os
import sys
from pathlib import Path

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "data", "kosis_rice.csv")
ORG, TBL = "101", "DT_1ET0221"
FIRST_YEAR = 1975

# KOSIS 시도 code -> the province code used here.
FOLD = {"12": "36", "24": "36", "11": "31", "23": "31", "25": "34", "29": "34",
        "21": "38", "26": "38", "22": "37"}
PROVINCE_KO = {"31": "경기", "32": "강원", "33": "충북", "34": "충남", "35": "전북",
               "36": "전남", "37": "경북", "38": "경남", "39": "제주", "00": "전국"}


def log(msg):
    print(f"[kosis_rice] {msg}", flush=True)


def _kosis():
    sys.path.insert(0, str(Path(HERE).resolve().parents[1] / "macro_monitor"))
    from macro_monitor import kosis  # noqa: PLC0415
    return kosis


def _item(name):
    """Item name -> area / yield / production, or None."""
    n = str(name).replace(" ", "")
    if "10a" in n:
        return "yield_kg_10a"
    if "면적" in n:
        return "area_ha"
    if "생산량" in n:
        return "production_t"
    return None


def _crop(name):
    """'논벼:면적' -> '논벼'; names without a prefix -> ''."""
    n = str(name).replace(" ", "")
    return n.split(":")[0] if ":" in n else ""


# The table carries 미곡 (all rice), 논벼 (paddy) and 밭벼 (upland, a few
# hundred hectares) side by side; paddy rice is the crop the weather model
# is about.
CROP_PREFERENCE = ("논벼", "미곡", "")


def parse(rows):
    """KOSIS rows -> long table year, code, area_ha, production_t, yield_kg_10a."""
    crops = {_crop(r.get("ITM_NM")) for r in rows}
    want = next((c for c in CROP_PREFERENCE if c in crops), None)
    if want is None:
        want = sorted(crops)[0]
    log(f"items {sorted({str(r.get('ITM_NM')) for r in rows})}; using {want or '(no prefix)'}")
    recs = {}
    for r in rows:
        if _crop(r.get("ITM_NM")) != want:
            continue
        item = _item(r.get("ITM_NM"))
        code = str(r.get("C1") or "")
        try:
            year, val = int(str(r.get("PRD_DE"))[:4]), float(str(r.get("DT")).replace(",", ""))
        except (TypeError, ValueError):
            continue
        if not item or not code:
            continue
        recs.setdefault((year, code), {"year": year, "code": code, "name": r.get("C1_NM")})[item] = val
    return pd.DataFrame(list(recs.values()))


def fetch():
    kosis = _kosis()
    rows = kosis.data(ORG, TBL, prd_se="Y", start=str(FIRST_YEAR), end="2100")
    df = parse(rows)
    if df.empty:
        raise RuntimeError("KOSIS returned no rice rows")
    log(f"{len(df)} rows {df.year.min()}-{df.year.max()}, items "
        + ", ".join(c for c in ("area_ha", "production_t", "yield_kg_10a") if c in df))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    df.sort_values(["year", "code"]).to_csv(OUT, index=False)
    return df


def load(path=OUT):
    return pd.read_csv(path, dtype={"code": str})


def provinces(path=OUT):
    """Per province and year: area_ha and production_t, cities folded in."""
    df = load(path)
    df = df[df.code != "00"].copy()
    if "production_t" not in df:
        df["production_t"] = float("nan")
    if "yield_kg_10a" in df:
        # kg per 10a x ha: 1 ha = 10 x 10a, so t = ha x kg/10a / 100.
        df["production_t"] = df["production_t"].fillna(df.area_ha * df.yield_kg_10a / 100.0)
    df["code"] = df.code.map(lambda c: FOLD.get(c, c))
    return df.groupby(["year", "code"], as_index=False)[["area_ha", "production_t"]].sum(min_count=1)


def region_yield(selector, path=OUT):
    """year, yield_kg_ha for the provinces in `selector` (production / area)."""
    p = provinces(path)
    p = p[p.code.isin(selector)].dropna(subset=["area_ha", "production_t"])
    p = p[p.area_ha > 0]
    g = p.groupby("year").agg(area_ha=("area_ha", "sum"), production_t=("production_t", "sum"),
                              n=("code", "nunique")).reset_index()
    # Every province of the region must report; a partial year would read as
    # a yield of whichever provinces happened to.
    g = g[g.n >= len(set(selector) & set(p.code))]
    g["yield_kg_ha"] = g.production_t * 1000.0 / g.area_ha
    return g[["year", "yield_kg_ha", "area_ha", "production_t"]]


def national(path=OUT):
    df = load(path)
    n = df[df.code == "00"].copy()
    if n.empty:
        p = provinces(path).groupby("year")[["area_ha", "production_t"]].sum().reset_index()
        n = p
    if "production_t" not in n or n.production_t.isna().all():
        n["production_t"] = n.area_ha * n.yield_kg_10a / 100.0
    n["yield_kg_ha"] = n.production_t * 1000.0 / n.area_ha
    return n[["year", "yield_kg_ha", "area_ha", "production_t"]].sort_values("year")


if __name__ == "__main__":
    fetch()
