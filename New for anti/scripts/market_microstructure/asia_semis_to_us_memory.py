#!/usr/bin/env python3
"""Asian semiconductors (Korea, Taiwan, Japan) -> Micron / SanDisk same day.

Research engine. The frozen Korea -> US engine (kr_to_us_semiconductor.py,
#1121) reads Samsung and SK hynix against the KOSPI and has no SanDisk, no
TSMC and no other Asian memory maker. This one adds them.

Row = US session d. The Korean, Taiwanese and Japanese sessions of the same
calendar date all close before the US open (15:30 KST, 13:30 TST, 15:30 JST),
so their moves of d are known before MU and SNDK open. Each Asian stock is
read as its gap and intraday move relative to its own index (KOSPI, TAIEX,
Nikkei), so a market-wide day counts once, through the index.

Targets on US date d against the previous US close: opening / closing
direction and the open gap.

  base       previous US day: Nasdaq 100, SOX, the target itself, its 20d vol
  kr         + KOSPI, Samsung, SK hynix, Hanmi Semiconductor
  tw         + TAIEX, TSMC, Nanya Technology (DRAM)
  asia       kr + tw
  asia_jp    asia + Nikkei, Kioxia (NAND; SanDisk's fab partner; listed 2024-12)
  asia_hk    asia + Hong Kong (Hang Seng, SMIC, Hua Hong; closes 17:00 KST)

Tested and left out (2026-12-09, 2016~ walk-forward for Micron): Japanese
chip equipment (Tokyo Electron, Advantest, Lasertec, Disco, Renesas) did not
improve the open (Brier 0.2152 vs 0.2151 without) and hurt the close
(0.2393 vs 0.2361); mainland Shanghai listings cannot be scheduled
(exchange_calendars records XSHG holidays only to 2025).
  selected   per quarter, forward selection over every Asian bundle on that
             quarter's past only (choices kept internal)

Micron is scored from 2016; SanDisk only exists from 2025-02, so its scores
cover a short window and say so. A missing Asian session (holiday) drops that
market's inputs for the day. Prices only; not evidence of causation.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

import xmarket as x

ASIA = {"kospi": ("^KS11", "kr"), "samsung": ("005930.KS", "kr"), "hynix": ("000660.KS", "kr"),
        "hanmi": ("042700.KS", "kr"), "taiex": ("^TWII", "tw"), "tsmc": ("2330.TW", "tw"),
        "nanya": ("2408.TW", "tw"), "nikkei": ("^N225", "jp"), "kioxia": ("285A.T", "jp"),
        # Hong Kong-listed Chinese foundries (Shanghai's calendar is not
        # recorded past 2025 in exchange_calendars, so mainland listings are out)
        "hsi": ("^HSI", "hk"), "smic": ("0981.HK", "hk"), "huahong": ("1347.HK", "hk")}
US = {"ndx": "^NDX", "sox": "^SOX", "mu": "MU", "sndk": "SNDK"}
SYMBOLS = {**{k: v[0] for k, v in ASIA.items()}, **US}
INDEX = {"kr": "kospi", "tw": "taiex", "jp": "nikkei", "hk": "hsi"}
NAMES = {"mu": "마이크론", "sndk": "샌디스크"}
TARGETS = ("mu", "sndk")
HEADS = ("opening", "closing")


def _bundle(k: str) -> list[str]:
    return [f"{k}_gap", f"{k}_body"]


BASE = ["prev_ndx", "prev_sox", "prev_asset", "asset_vol20"]
KR = sum((_bundle(k) for k in ("kospi", "samsung", "hynix", "hanmi")), [])
TW = sum((_bundle(k) for k in ("taiex", "tsmc", "nanya")), [])
JP = sum((_bundle(k) for k in ("nikkei", "kioxia")), [])
HK = sum((_bundle(k) for k in ("hsi", "smic", "huahong")), [])
FIXED = {"base": BASE, "kr": BASE + KR, "tw": BASE + TW, "asia": BASE + KR + TW, "asia_hk": BASE + KR + TW + HK}
# SanDisk: no Hong Kong. Its window is short (listed 2025-02) and every extra
# market's holidays shrink it further (91 -> 38 scored days with HK), while
# HK showed no clear gain there (p 0.10 open, 0.17 close).
FIXED_JP = {k: v for k, v in FIXED.items() if k != "asia_hk"} | {"asia_jp": BASE + KR + TW + JP}
CANDIDATES = {k: _bundle(k) for k in ASIA if k not in ("nikkei", "kioxia")}
CANDIDATES_JP = {k: _bundle(k) for k, (_, m) in ASIA.items() if m != "hk"}
GROUPS_KO = {"base": "미국 전일 (나스닥100·SOX·자기 자신)", "kr": "+ 한국 (코스피·삼성·하이닉스·한미반도체)",
             "tw": "+ 대만 (가권·TSMC·난야)", "asia": "+ 한국 + 대만", "asia_jp": "+ 한국 + 대만 + 일본 (닛케이·키오시아)",
             "asia_hk": "+ 한국 + 대만 + 홍콩 (항셍·SMIC·화홍)",
             "selected": "종목별 자동 선택"}


def setup(target: str) -> tuple[dict, dict, str]:
    """(fixed groups, candidates, walk-forward start) for a target."""
    if target == "sndk":
        return FIXED_JP, CANDIDATES_JP, "2025"
    return FIXED, CANDIDATES, "2016"


def fetch(directory: Path) -> None:
    x.fetch(directory, SYMBOLS)


def prices(directory: Path, key: str) -> pd.DataFrame:
    return x.prices(directory, key, SYMBOLS[key])


def calendars(start, end):
    import exchange_calendars as xc
    kr, kr_s, tw, ny = x.calendars(start, end)
    jp = xc.get_calendar("XTKS", start=start, end=end)
    hk = xc.get_calendar("XHKG", start=start, end=end)  # closes 16:00 HKT = 17:00 KST
    return {"kr": (kr, kr_s), "tw": (tw, tw.sessions), "jp": (jp, jp.sessions), "hk": (hk, hk.sessions)}, ny


def panel(directory: Path, end: pd.Timestamp) -> dict[str, pd.DataFrame]:
    q = {k: prices(directory, k) for k in SYMBOLS}
    start = min(v.index.min() for v in q.values()) - pd.Timedelta(days=10)
    cals, ny = calendars(start, end + pd.Timedelta(days=3))
    ny_s = ny.sessions[ny.sessions <= end]
    asia = pd.DataFrame(index=ny_s)
    for market, idx in INDEX.items():
        sessions = cals[market][1]
        sessions = sessions[sessions <= end]
        ig, ib, _ = x.log_moves(q[idx], sessions)
        cols = {f"{idx}_gap": ig, f"{idx}_body": ib}
        for k, (_, m) in ASIA.items():
            if m != market or k == idx:
                continue
            g, b, _ = x.log_moves(q[k], sessions)
            cols[f"{k}_gap"], cols[f"{k}_body"] = g - ig, b - ib
        # Same calendar date only: an Asian holiday leaves the inputs empty.
        asia = asia.join(pd.DataFrame(cols, index=sessions))
    us = {k: np.log(q[k].close.reindex(ny_s)).diff() for k in US}
    out = {}
    for k in TARGETS:
        f = asia.copy()
        f["prev_ndx"], f["prev_sox"] = us["ndx"].shift(), us["sox"].shift()
        f["prev_asset"] = us[k].shift()
        f["asset_vol20"] = us[k].shift().rolling(20).std()
        gap, _, close = x.log_moves(q[k], ny_s)
        f["gap"], f["close_ret"] = gap, close
        f["opening"], f["closing"] = x.up_label(gap), x.up_label(close)
        out[k] = f
    return out


def validate(frame: pd.DataFrame, target: str) -> tuple[dict, dict]:
    fixed, cand, start = setup(target)
    return x.validate(frame, HEADS, "gap", BASE, cand, fixed, start=start)


def forecast(frame: pd.DataFrame, target: str, day: pd.Timestamp, validation: dict | None = None) -> tuple[dict | None, dict]:
    fixed, cand, _ = setup(target)
    use = {h: x.best_model(validation, h) for h in HEADS}
    return x.forecast(frame, day, HEADS, "gap", BASE, cand, fixed, {h: u for h, u in use.items() if u})
