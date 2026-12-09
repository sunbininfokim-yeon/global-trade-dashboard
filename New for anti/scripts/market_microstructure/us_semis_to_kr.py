#!/usr/bin/env python3
"""US semiconductors -> Samsung Electronics / SK hynix / KOSPI next session.

Research engine. The existing pre-open model (us_kr_preopen_20261022_v1)
reads QQQ, SPY, VIX, SMH, MU, NVDA and AMD. This engine asks which overnight
US inputs carry into 삼성전자, SK하이닉스 and the KOSPI, and lets each target
use its own set.

Row = Korean session d. US inputs are close-to-close log returns of the last
US session that closed before d's KRX open (the US session dated before d).
Targets on d, against the previous Korean close: opening / closing direction
(classification) and the open gap (ridge regression).

Two kinds of model, scored walk-forward from 2016 on the same rows:
  fixed groups  market -> + semis -> + Micron -> + TSMC ADR, and big tech;
                shown on the dashboard so the value of each input is visible.
  selected      per target and per quarter, forward selection over every US
                candidate on that quarter's past only (xmarket.select). The
                chosen tickers are kept in an internal file, not published.
SanDisk (listed 2025-02) is compared separately on its short window.
Prices only; a price link is not evidence that one market moves the other.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

import xmarket as x

KR_SYMBOLS = {"kospi": "^KS11", "samsung": "005930.KS", "hynix": "000660.KS"}
US_SYMBOLS = {"ndx": "^NDX", "spx": "^GSPC", "vix": "^VIX", "sox": "^SOX", "nvda": "NVDA", "amd": "AMD",
              "avgo": "AVGO", "mu": "MU", "tsm": "TSM", "sndk": "SNDK", "msft": "MSFT", "aapl": "AAPL",
              "googl": "GOOGL", "amzn": "AMZN", "meta": "META", "intc": "INTC", "qcom": "QCOM",
              "amat": "AMAT", "lrcx": "LRCX", "asml": "ASML", "wdc": "WDC"}
SYMBOLS = {**KR_SYMBOLS, **US_SYMBOLS}
NAMES = {"samsung": "삼성전자", "hynix": "SK하이닉스", "kospi": "코스피"}
TARGETS = ("samsung", "hynix", "kospi")
HEADS = ("opening", "closing")

OWN = ["prev_own", "own_vol20"]
MARKET = ["us_ndx", "us_spx", "us_vix"] + OWN
SEMIS = ["us_sox", "us_nvda", "us_amd", "us_avgo"]
BIGTECH = ["us_msft", "us_aapl", "us_googl", "us_amzn", "us_meta"]
FIXED = {"market": MARKET, "semis": MARKET + SEMIS, "memory": MARKET + SEMIS + ["us_mu"],
         "foundry": MARKET + SEMIS + ["us_mu", "us_tsm"], "bigtech": MARKET + BIGTECH,
         "all": MARKET + SEMIS + ["us_mu", "us_tsm"] + BIGTECH}
# Every US series except SanDisk (too short for the 2016~ walk-forward).
CANDIDATES = {k: [f"us_{k}"] for k in US_SYMBOLS if k != "sndk"}
SNDK_FIXED = {"market": MARKET, "memory": MARKET + SEMIS + ["us_mu"],
              "memory_sndk": MARKET + SEMIS + ["us_mu", "us_sndk"]}
GROUPS_KO = {"market": "시장 (나스닥100·S&P500·VIX)", "semis": "+ 반도체 (SOX·엔비디아·AMD·브로드컴)",
             "memory": "+ 반도체 + 마이크론", "foundry": "+ 반도체 + 마이크론 + TSMC ADR",
             "bigtech": "+ 빅테크 (MS·애플·구글·아마존·메타)", "all": "전부", "selected": "종목별 자동 선택",
             "memory_sndk": "+ 반도체 + 마이크론 + 샌디스크"}


def fetch(directory: Path) -> None:
    x.fetch(directory, SYMBOLS)


def prices(directory: Path, key: str) -> pd.DataFrame:
    return x.prices(directory, key, SYMBOLS[key])


def calendars(start, end):
    kr, kr_s, _, ny = x.calendars(start, end)
    return kr, kr_s, ny


def panel(directory: Path, end: pd.Timestamp) -> dict[str, pd.DataFrame]:
    q = {k: prices(directory, k) for k in SYMBOLS}
    start = min(v.index.min() for v in q.values()) - pd.Timedelta(days=10)
    _, kr_s, ny = calendars(start, end + pd.Timedelta(days=3))
    ny_s = ny.sessions[ny.sessions <= end]
    kr_s = kr_s[kr_s <= end]
    us = {k: np.log(q[k].close.reindex(ny_s)).diff() for k in US_SYMBOLS}
    pos = ny_s.searchsorted(kr_s, side="left") - 1  # US session strictly before d
    last_us = pd.DatetimeIndex([ny_s[i] if i >= 0 else pd.NaT for i in pos])
    out = {}
    for k in TARGETS:
        f = pd.DataFrame(index=kr_s)
        for name, s in us.items():
            f[f"us_{name}"] = s.reindex(last_us).to_numpy()
        gap, _, close = x.log_moves(q[k], kr_s)
        f["prev_own"], f["own_vol20"] = close.shift(), close.shift().rolling(20).std()
        f["gap"], f["close_ret"] = gap, close
        f["opening"], f["closing"] = x.up_label(gap), x.up_label(close)
        out[k] = f
    return out


def validate(frame: pd.DataFrame) -> tuple[dict, dict]:
    pub, internal = x.validate(frame, HEADS, "gap", OWN, CANDIDATES, FIXED)
    sndk, _ = x.validate(frame, HEADS, "gap", OWN, {}, SNDK_FIXED, start="2025")
    return {"long": pub, "sndk": sndk}, internal


def forecast(frame: pd.DataFrame, day: pd.Timestamp, validation: dict | None = None) -> tuple[dict | None, dict]:
    use = {h: x.best_model((validation or {}).get("long"), h) for h in HEADS}
    return x.forecast(frame, day, HEADS, "gap", OWN, CANDIDATES, FIXED, {h: u for h, u in use.items() if u})
