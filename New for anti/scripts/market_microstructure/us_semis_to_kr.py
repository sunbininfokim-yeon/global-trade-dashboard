#!/usr/bin/env python3
"""US semiconductors -> Samsung Electronics / SK hynix next Korean session.

Research engine. The existing pre-open model (us_kr_preopen_20261022_v1)
reads QQQ, SPY, VIX, SMH, MU, NVDA and AMD. This engine asks, input group by
input group, what actually carries the overnight US move into 삼성전자 and
SK하이닉스, and adds what that model lacks: the SOX index itself, Broadcom,
the TSMC ADR, SanDisk, and the big-tech platforms.

Row = Korean session d. US inputs are the close-to-close log returns of the
last US session that closed before d's KRX open (the US session dated before
d). Targets on d, against the previous Korean close:
  opening  direction of the open           (classification)
  closing  direction of the close          (classification)
  gap      size of the open move, log      (ridge regression)

Feature groups (each adds to `market`):
  market   Nasdaq 100, S&P 500, VIX change, own last move, own 20d vol
  semis    + SOX, NVDA, AMD, AVGO
  memory   + SOX, NVDA, AMD, AVGO, MU
  foundry  + SOX, NVDA, AMD, AVGO, MU, TSM (ADR)
  bigtech  + MSFT, AAPL, GOOGL, AMZN, META
  all      everything above
SanDisk (SNDK) trades only from 2025-02-13, so it is compared in its own set
(memory vs memory + SNDK) on that shorter window.

Scoring is walk-forward: from 2016 each quarter is predicted by a model
fitted only on earlier rows. Every group in a set is scored on the same rows.
Brier (lower is better) and the gain over `market` with a Newey-West 10-lag
one-sided p; for the gap, out-of-sample R^2 and correlation. Prices only; a
price link is not evidence that one market moves the other.
"""
from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import quote

import exchange_calendars as xc
import numpy as np
import pandas as pd
import requests
from scipy.special import expit
from scipy.stats import norm
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.preprocessing import StandardScaler

from research_direction_diagnostics import ReviewedCalendar

KR_SYMBOLS = {"kospi": "^KS11", "samsung": "005930.KS", "hynix": "000660.KS"}
US_SYMBOLS = {"ndx": "^NDX", "spx": "^GSPC", "vix": "^VIX", "sox": "^SOX", "nvda": "NVDA", "amd": "AMD",
              "avgo": "AVGO", "mu": "MU", "tsm": "TSM", "sndk": "SNDK", "msft": "MSFT", "aapl": "AAPL",
              "googl": "GOOGL", "amzn": "AMZN", "meta": "META"}
SYMBOLS = {**KR_SYMBOLS, **US_SYMBOLS}
NAMES = {"samsung": "삼성전자", "hynix": "SK하이닉스", "kospi": "코스피"}
TARGETS = ("samsung", "hynix", "kospi")
HEADS = ("opening", "closing")
MIN_PAST = 252

MARKET = ["us_ndx", "us_spx", "us_vix", "prev_own", "own_vol20"]
SEMIS = ["us_sox", "us_nvda", "us_amd", "us_avgo"]
BIGTECH = ["us_msft", "us_aapl", "us_googl", "us_amzn", "us_meta"]
GROUPS = {
    "long": {"market": MARKET, "semis": MARKET + SEMIS, "memory": MARKET + SEMIS + ["us_mu"],
             "foundry": MARKET + SEMIS + ["us_mu", "us_tsm"], "bigtech": MARKET + BIGTECH,
             "all": MARKET + SEMIS + ["us_mu", "us_tsm"] + BIGTECH},
    "sndk": {"market": MARKET, "memory": MARKET + SEMIS + ["us_mu"],
             "memory_sndk": MARKET + SEMIS + ["us_mu", "us_sndk"]},
}
GROUPS_KO = {"market": "시장 (나스닥100·S&P500·VIX)", "semis": "+ 반도체 (SOX·엔비디아·AMD·브로드컴)",
             "memory": "+ 반도체 + 마이크론", "foundry": "+ 반도체 + 마이크론 + TSMC ADR",
             "bigtech": "+ 빅테크 (MS·애플·구글·아마존·메타)", "all": "전부",
             "memory_sndk": "+ 반도체 + 마이크론 + 샌디스크"}


# --- data ---------------------------------------------------------------------

def fetch(directory: Path, start: str = "2014-01-01") -> None:
    p1 = int(pd.Timestamp(start, tz="UTC").timestamp())
    p2 = int(pd.Timestamp.now(tz="UTC").timestamp()) + 86400
    for key, sym in SYMBOLS.items():
        r = requests.get("https://query1.finance.yahoo.com/v8/finance/chart/" + quote(sym, safe=""),
                         params={"period1": p1, "period2": p2, "interval": "1d"},
                         headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
        r.raise_for_status()
        (directory / f"{key}.json").write_bytes(r.content)


def prices(directory: Path, key: str) -> pd.DataFrame:
    chart, = json.loads((directory / f"{key}.json").read_text())["chart"]["result"]
    meta = chart["meta"]
    if meta["symbol"] != SYMBOLS[key] or meta["dataGranularity"] != "1d":
        raise ValueError(f"wrong daily series for {key}")
    idx = pd.to_datetime(chart["timestamp"], unit="s", utc=True).tz_convert(
        meta["exchangeTimezoneName"]).tz_localize(None).normalize()
    q = pd.DataFrame(chart["indicators"]["quote"][0], index=idx)[["open", "close"]]
    q = q[~q.index.duplicated(keep="last")]
    return q.where(q.gt(0) & np.isfinite(q))


def calendars(start, end):
    kr = xc.get_calendar("XKRX", start=start, end=end)
    ny = xc.get_calendar("XNYS", start=start, end=end)
    return kr, ReviewedCalendar(kr).sessions, ny


def panel(directory: Path, end: pd.Timestamp) -> dict[str, pd.DataFrame]:
    q = {k: prices(directory, k) for k in SYMBOLS}
    start = min(v.index.min() for v in q.values()) - pd.Timedelta(days=10)
    _, kr_s, ny = calendars(start, end + pd.Timedelta(days=3))
    ny_s = ny.sessions[ny.sessions <= end]
    kr_s = kr_s[kr_s <= end]
    us = {k: np.log(q[k].close.reindex(ny_s)).diff() for k in US_SYMBOLS}
    # Latest US session strictly before each Korean date (it closed before the KRX open).
    pos = ny_s.searchsorted(kr_s, side="left") - 1
    last_us = pd.DatetimeIndex([ny_s[i] if i >= 0 else pd.NaT for i in pos])
    out = {}
    for k in TARGETS:
        f = pd.DataFrame(index=kr_s)
        for name, s in us.items():
            f[f"us_{name}"] = s.reindex(last_us).to_numpy()
        lq = np.log(q[k].reindex(kr_s))
        own = lq.close.diff()
        f["prev_own"], f["own_vol20"] = own.shift(), own.shift().rolling(20).std()
        gap, close = lq.open - lq.close.shift(), own
        f["gap"], f["close_ret"] = gap, close
        f["opening"] = gap.gt(0).astype(float).where(gap.notna() & gap.ne(0))
        f["closing"] = close.gt(0).astype(float).where(close.notna() & close.ne(0))
        out[k] = f
    return out


# --- models -------------------------------------------------------------------

def fit_clf(rows, head, cols):
    sc = StandardScaler().fit(rows[cols])
    reg = LogisticRegression(C=1, max_iter=1000).fit(sc.transform(rows[cols]), rows[head])
    return sc, reg


def p_up(model, rows, cols):
    sc, reg = model
    return reg.predict_proba(sc.transform(rows[cols]))[:, 1]


def fit_gap(rows, cols):
    sc = StandardScaler().fit(rows[cols])
    return sc, Ridge(alpha=10.0).fit(sc.transform(rows[cols]), rows["gap"])


def gap_hat(model, rows, cols):
    sc, reg = model
    return reg.predict(sc.transform(rows[cols]))


def _nw(g: np.ndarray):
    c = g - g.mean()
    var = c @ c
    for lag in range(1, 11):
        if lag < len(c):
            var += 2 * (1 - lag / 11) * (c[lag:] @ c[:-lag])
    se = np.sqrt(max(0.0, var)) / len(g)
    return float(g.mean()), float(se), (float(norm.sf(g.mean() / se)) if se else 1.0)


def _quarters(rows: pd.DataFrame, start: str):
    tail = rows.loc[start:]
    for quarter, test in tail.groupby(tail.index.to_period("Q")):
        past = rows[rows.index < quarter.start_time]
        if len(past) >= MIN_PAST:
            yield past, test


def validate(frame: pd.DataFrame, grp: dict[str, list[str]], start: str = "2016") -> dict:
    widest = max(grp.values(), key=len)
    out = {}
    for head in HEADS:
        rows = frame.dropna(subset=[head, *widest])
        parts = []
        for past, test in _quarters(rows, start):
            if past[head].nunique() < 2:
                continue
            part = pd.DataFrame({"y": test[head]}, index=test.index)
            for name, cols in grp.items():
                part[name] = p_up(fit_clf(past, head, cols), test, cols)
            parts.append(part)
        if not parts:
            out[head] = {"n": 0}
            continue
        s = pd.concat(parts)
        y = s.pop("y")
        loss = s.sub(y, axis=0).pow(2)
        r = {"n": int(len(s)), "start": str(s.index.min().date()), "end": str(s.index.max().date()),
             "base_rate": round(float(y.mean()), 4), "brier": {}, "hit": {}, "gain_vs_market": {}}
        for name in grp:
            up = s[name] >= 0.5
            r["brier"][name] = round(float(loss[name].mean()), 5)
            r["hit"][name] = round(float((up == y).mean()), 4)
        for name in list(grp)[1:]:
            g, se, p = _nw((loss["market"] - loss[name]).to_numpy())
            r["gain_vs_market"][name] = {"gain": round(g, 5), "ci95": [round(g - 1.96 * se, 5), round(g + 1.96 * se, 5)],
                                         "p": round(p, 4)}
        # Each group against the one listed before it (e.g. + SanDisk vs memory).
        names = list(grp)
        r["gain_vs_prev"] = {}
        for a, b in zip(names, names[1:]):
            g, se, p = _nw((loss[a] - loss[b]).to_numpy())
            r["gain_vs_prev"][b] = {"vs": a, "gain": round(g, 5), "p": round(p, 4)}
        out[head] = r
    # Size of the open move.
    rows = frame.dropna(subset=["gap", *widest])
    preds = []
    for past, test in _quarters(rows, start):
        part = pd.DataFrame({"y": test["gap"]}, index=test.index)
        for name, cols in grp.items():
            part[name] = gap_hat(fit_gap(past, cols), test, cols)
        preds.append(part)
    if preds:
        s = pd.concat(preds)
        y = s.pop("y")
        sst = float(((y - y.mean()) ** 2).sum())
        out["gap"] = {"n": int(len(s)), "r2": {k: round(1 - float(((y - s[k]) ** 2).sum()) / sst, 4) for k in grp},
                      "corr": {k: round(float(np.corrcoef(y, s[k])[0, 1]), 4) for k in grp},
                      "sign_hit": {k: round(float((np.sign(s[k]) == np.sign(y))[y != 0].mean()), 4) for k in grp}}
    return out


def best_group(validation: dict) -> str:
    """The long-set group with the lowest walk-forward Brier for the open."""
    brier = ((validation or {}).get("opening") or {}).get("brier") or {}
    return min(brier, key=brier.get) if brier else "memory"


def forecast(frame: pd.DataFrame, day: pd.Timestamp, group: str = "memory") -> dict | None:
    """Today's probabilities and expected open gap from `group` (falling back
    to `market` when an input is missing), fitted on every earlier row."""
    for name in dict.fromkeys([group, "market"]):
        cols = GROUPS["long"][name]
        if day not in frame.index or frame.loc[[day], cols].isna().any().any():
            continue
        out = {"group": name}
        for head in HEADS:
            past = frame[frame.index < day].dropna(subset=[head, *cols])
            if len(past) < MIN_PAST or past[head].nunique() < 2:
                return None
            out[f"{head}_up"] = round(float(p_up(fit_clf(past, head, cols), frame.loc[[day]], cols)[0]), 4)
        past = frame[frame.index < day].dropna(subset=["gap", *cols])
        out["gap_pct"] = round(float(np.expm1(gap_hat(fit_gap(past, cols), frame.loc[[day]], cols)[0])) * 100, 3)
        return out
    return None
