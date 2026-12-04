"""
OAE provincial rice labels for the Chao Phraya models.

FAOSTAT national rice mixes wet and dry seasons and every basin, so the
Chao Phraya wet/off models were scored against the wrong target. OAE
(สำนักงานเศรษฐกิจการเกษตร) publishes province × season series on its open
CKAN catalog (no key):

  wet  ข้าวนาปี  1981–  CSV  (crop_year 2567/68 = BE 2567 = 2024 harvest)
  off  ข้าวนาปรัง 1988–  XLSX (year 2568 = harvest 2025, sown Nov 2024–Apr 2025)

Label = Σ production / Σ harvested area over the provinces the model's
weather points sit in (area-weighted, so a province that dropped out of
the dry season does not drag the mean). t/rai → kg/ha is ×6250.

Writes training/labels_official/<key>.csv (read first by labels.py) and
overwrites yield_kg_ha/label_source in the committed training tables so
train.py can be rerun without re-collecting weather.

    python -m thailand.oae_labels
"""

from __future__ import annotations

import csv
import io
import os
import sys
import urllib.request

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OFFICIAL_DIR = os.path.join(HERE, "training", "labels_official")
TRAINING = os.path.join(HERE, "training")

WET_URL = ("https://catalog.oae.go.th/dataset/d0c2c691-06b6-472f-98b9-3052478e6c63/"
           "resource/dba34f73-8bbe-41ad-8edd-0f55a3e125db/download/untitled-42.csv")
OFF_URL = ("https://catalog.oae.go.th/dataset/78d7a42f-2dfb-4e25-ae0c-521ad065bd0b/"
           "resource/fe0fcc99-8d05-4953-a2cb-88b4918cc8b7/download/untitled-21.xlsx")

# Provinces under CP_RICE_POINTS / OFF_POINTS (plain points only).
PROVINCES = {
    "chao_phraya_rice_wet": ["พระนครศรีอยุธยา", "สุพรรณบุรี", "นครสวรรค์", "ชัยนาท",
                             "สิงห์บุรี", "ปทุมธานี", "อ่างทอง"],
    "chao_phraya_rice_off": ["พระนครศรีอยุธยา", "สุพรรณบุรี", "นครสวรรค์", "ชัยนาท"],
}
SOURCE = {
    "chao_phraya_rice_wet": "oae_provincial_wet_season",
    "chao_phraya_rice_off": "oae_provincial_dry_season",
}
PROD, AREA = "ผลผลิต", "เนื้อที่เก็บเกี่ยว"
UA = {"User-Agent": "yield-model-thailand/1.0"}


def log(msg):
    print(f"[oae] {msg}", flush=True)


def _get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def _long_wet() -> pd.DataFrame:
    text = _get(WET_URL).decode("utf-8-sig")
    rows = list(csv.reader(io.StringIO(text)))
    return pd.DataFrame(rows[1:], columns=rows[0])


def _long_off() -> pd.DataFrame:
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(_get(OFF_URL)), read_only=True)
    rows = list(wb.worksheets[0].iter_rows(values_only=True))
    head = [h for h in rows[0] if h]
    return pd.DataFrame([r[:len(head)] for r in rows[1:]], columns=head)


def season_yield(long: pd.DataFrame, provinces) -> pd.DataFrame:
    df = long[long.prov_dsc.astype(str).str.strip().isin(provinces)
              & long["item"].isin([PROD, AREA])].copy()
    missing = set(provinces) - set(df.prov_dsc.astype(str).str.strip())
    if missing:
        raise RuntimeError(f"OAE file lacks provinces {sorted(missing)}")
    df["be"] = pd.to_numeric(df["year"], errors="coerce")
    df["v"] = pd.to_numeric(df["data"], errors="coerce")
    wide = df.pivot_table(index="be", columns="item", values="v", aggfunc="sum")
    wide = wide[(wide[AREA] > 0) & (wide[PROD] > 0)]
    n = df[df["item"] == AREA].groupby("be").prov_dsc.nunique()
    out = pd.DataFrame({
        "year": (wide.index - 543).astype(int),
        "yield_kg_ha": (wide[PROD] / wide[AREA] * 6250.0).round(1).values,
        "harvested_ha": (wide[AREA] * 0.16).round(0).values,
        "provinces": n.reindex(wide.index).fillna(0).astype(int).values,
    })
    return out.sort_values("year").reset_index(drop=True)


def main():
    os.makedirs(OFFICIAL_DIR, exist_ok=True)
    fetchers = {"chao_phraya_rice_wet": _long_wet, "chao_phraya_rice_off": _long_off}
    for key, fetch in fetchers.items():
        lab = season_yield(fetch(), PROVINCES[key])
        lab["label_source"] = SOURCE[key]
        lab["label_note"] = "area-weighted " + "/".join(PROVINCES[key])
        lab.to_csv(os.path.join(OFFICIAL_DIR, f"{key}.csv"), index=False)
        log(f"{key}: {len(lab)} seasons {lab.year.min()}-{lab.year.max()}, "
            f"last {lab.yield_kg_ha.iloc[-1]:.0f} kg/ha")
        tpath = os.path.join(TRAINING, f"{key}.csv")
        if os.path.exists(tpath):
            t = pd.read_csv(tpath)
            t = t.drop(columns=[c for c in ("yield_kg_ha", "label_source", "label_note")
                                if c in t.columns])
            t = t.merge(lab[["year", "yield_kg_ha", "label_source", "label_note"]],
                        on="year", how="left")
            t.to_csv(tpath, index=False)
            log(f"  relabelled {tpath} ({t.yield_kg_ha.notna().sum()} labelled)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
