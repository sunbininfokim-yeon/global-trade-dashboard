"""Shared pieces for the cross-market direction engines.

Prices (Yahoo daily chart JSON), exchange calendars, logistic / ridge fits,
Newey-West gains, quarterly walk-forward, and per-target input selection.

Selection is nested inside the walk-forward: for each test quarter, inputs
are chosen by forward selection on that quarter's past only (fit on the
older part, score on the last INNER rows), then the chosen model is refitted
on the whole past and scored on the quarter. So the reported out-of-sample
numbers include the cost of choosing; nothing from the test quarter leaks
into the choice.
"""
from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import quote

import exchange_calendars as xc
import numpy as np
import pandas as pd
import requests
from scipy.stats import norm
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.preprocessing import StandardScaler

from research_direction_diagnostics import ReviewedCalendar

MIN_PAST = 252
INNER = 500          # at most this many recent past rows score candidates
MIN_GAIN = 0.002     # inner Brier improvement needed to add an input (noise on
                     # ~500 rows is about this size; smaller gains are not kept)
MAX_ADD = 6


def fetch(directory: Path, symbols: dict[str, str], start: str = "2014-01-01") -> None:
    p1 = int(pd.Timestamp(start, tz="UTC").timestamp())
    p2 = int(pd.Timestamp.now(tz="UTC").timestamp()) + 86400
    for key, sym in symbols.items():
        r = requests.get("https://query1.finance.yahoo.com/v8/finance/chart/" + quote(sym, safe=""),
                         params={"period1": p1, "period2": p2, "interval": "1d"},
                         headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
        r.raise_for_status()
        (directory / f"{key}.json").write_bytes(r.content)


def prices(directory: Path, key: str, symbol: str) -> pd.DataFrame:
    chart, = json.loads((directory / f"{key}.json").read_text())["chart"]["result"]
    meta = chart["meta"]
    if meta["symbol"] != symbol or meta["dataGranularity"] != "1d":
        raise ValueError(f"wrong daily series for {key}")
    idx = pd.to_datetime(chart["timestamp"], unit="s", utc=True).tz_convert(
        meta["exchangeTimezoneName"]).tz_localize(None).normalize()
    q = pd.DataFrame(chart["indicators"]["quote"][0], index=idx)[["open", "close"]]
    q = q[~q.index.duplicated(keep="last")]
    return q.where(q.gt(0) & np.isfinite(q))


def calendars(start, end):
    kr = xc.get_calendar("XKRX", start=start, end=end)
    tw = xc.get_calendar("XTAI", start=start, end=end)
    ny = xc.get_calendar("XNYS", start=start, end=end)
    return kr, ReviewedCalendar(kr).sessions, tw, ny


def log_moves(q: pd.DataFrame, sessions) -> tuple[pd.Series, pd.Series, pd.Series]:
    """(gap, body, close-to-close) log moves on `sessions`."""
    lq = np.log(q.reindex(sessions))
    return lq.open - lq.close.shift(), lq.close - lq.open, lq.close.diff()


def up_label(move: pd.Series) -> pd.Series:
    return move.gt(0).astype(float).where(move.notna() & move.ne(0))


# --- fits -------------------------------------------------------------------------

def fit_clf(rows, head, cols):
    sc = StandardScaler().fit(rows[cols])
    reg = LogisticRegression(C=1, max_iter=1000).fit(sc.transform(rows[cols]), rows[head])
    return sc, reg


def p_up(model, rows, cols):
    sc, reg = model
    return reg.predict_proba(sc.transform(rows[cols]))[:, 1]


def fit_gap(rows, target, cols):
    sc = StandardScaler().fit(rows[cols])
    return sc, Ridge(alpha=10.0).fit(sc.transform(rows[cols]), rows[target])


def gap_hat(model, rows, cols):
    sc, reg = model
    return reg.predict(sc.transform(rows[cols]))


def nw(g: np.ndarray) -> tuple[float, float, float]:
    c = g - g.mean()
    var = c @ c
    for lag in range(1, 11):
        if lag < len(c):
            var += 2 * (1 - lag / 11) * (c[lag:] @ c[:-lag])
    se = np.sqrt(max(0.0, var)) / len(g)
    return float(g.mean()), float(se), (float(norm.sf(g.mean() / se)) if se else 1.0)


def quarters(rows: pd.DataFrame, start: str):
    tail = rows.loc[start:]
    for quarter, test in tail.groupby(tail.index.to_period("Q")):
        past = rows[rows.index < quarter.start_time]
        if len(past) >= MIN_PAST:
            yield past, test


# --- selection --------------------------------------------------------------------

def _inner_brier(past: pd.DataFrame, head: str, cols: list[str]) -> float:
    n_hold = max(100, min(INNER, len(past) // 3))
    train, hold = past.iloc[:-n_hold], past.iloc[-n_hold:]
    if len(train) < MIN_PAST // 2 or train[head].nunique() < 2:
        return float("inf")
    p = p_up(fit_clf(train, head, cols), hold, cols)
    return float(((p - hold[head]) ** 2).mean())


def select(past: pd.DataFrame, head: str, base: list[str], candidates: dict[str, list[str]]) -> list[str]:
    """Forward selection of candidate bundles on `past` only. Returns bundle names."""
    chosen: list[str] = []
    cols = list(base)
    best = _inner_brier(past, head, cols)
    for _ in range(MAX_ADD):
        trial = {name: _inner_brier(past, head, cols + feats)
                 for name, feats in candidates.items() if name not in chosen}
        if not trial:
            break
        name = min(trial, key=trial.get)
        if best - trial[name] < MIN_GAIN:
            break
        chosen.append(name)
        cols += candidates[name]
        best = trial[name]
    return chosen


def columns(base: list[str], candidates: dict[str, list[str]], chosen: list[str]) -> list[str]:
    return list(base) + [c for name in chosen for c in candidates[name]]


# --- walk-forward -----------------------------------------------------------------

def validate(frame: pd.DataFrame, heads, gap_col: str, base: list[str], candidates: dict[str, list[str]],
             fixed: dict[str, list[str]], start: str = "2016") -> tuple[dict, dict]:
    """Fixed groups and the per-quarter selected model, scored on the same rows.

    Returns (public summary, internal selection log)."""
    widest = list(dict.fromkeys(base + [c for f in candidates.values() for c in f]
                                + [c for g in fixed.values() for c in g]))
    out, internal = {}, {}
    for head in heads:
        rows = frame.dropna(subset=[head, *widest])
        parts, picks = [], []
        for past, test in quarters(rows, start):
            if past[head].nunique() < 2:
                continue
            part = pd.DataFrame({"y": test[head]}, index=test.index)
            for name, cols in fixed.items():
                part[name] = p_up(fit_clf(past, head, cols), test, cols)
            if candidates:
                chosen = select(past, head, base, candidates)
                cols = columns(base, candidates, chosen)
                part["selected"] = p_up(fit_clf(past, head, cols), test, cols)
                picks.append({"quarter": str(test.index[0].to_period("Q")), "chosen": chosen})
            parts.append(part)
        if not parts:
            out[head] = {"n": 0}
            continue
        s = pd.concat(parts)
        y = s.pop("y")
        loss = s.sub(y, axis=0).pow(2)
        first = next(iter(fixed))
        r = {"n": int(len(s)), "start": str(s.index.min().date()), "end": str(s.index.max().date()),
             "base_rate": round(float(y.mean()), 4), "brier": {}, "hit": {}, "gain_vs_first": {}}
        for name in s.columns:
            r["brier"][name] = round(float(loss[name].mean()), 5)
            r["hit"][name] = round(float(((s[name] >= 0.5) == y).mean()), 4)
        for name in s.columns[1:]:
            g, se, p = nw((loss[first] - loss[name]).to_numpy())
            r["gain_vs_first"][name] = {"gain": round(g, 5), "p": round(p, 4)}
        # The single best model (lowest Brier): its day-by-day out-of-sample
        # record, scored right/wrong at 50%, for the cumulative-accuracy view.
        best = min(r["brier"], key=r["brier"].get)
        bp, ok = s[best], (s[best] >= 0.5) == (y == 1)
        flat = (bp.round(2) == 0.5)
        okv = ok[~flat]
        years = {}
        for yr, grp_ok in okv.groupby(okv.index.year):
            years[str(yr)] = [int(grp_ok.sum()), int(len(grp_ok))]
        tail = s.index[-250:]
        r["best"] = {"model": best, "hit": int(okv.sum()), "n": int(len(okv)), "years": years,
                     "track": {"dates": [d.strftime("%Y-%m-%d") for d in tail],
                               "p_up": [round(float(v), 4) for v in bp.loc[tail]],
                               "up": [int(v) for v in y.loc[tail]]}}
        names = list(fixed)
        r["gain_vs_prev"] = {}
        for a, b in zip(names, names[1:]):
            g, se, p = nw((loss[a] - loss[b]).to_numpy())
            r["gain_vs_prev"][b] = {"vs": a, "gain": round(g, 5), "p": round(p, 4)}
        out[head] = r
        counts: dict[str, int] = {}
        for pk in picks:
            for c in pk["chosen"]:
                counts[c] = counts.get(c, 0) + 1
        if picks:
            internal[head] = {"quarters": len(picks), "pick_share": {k: round(v / len(picks), 3) for k, v in
                                                                     sorted(counts.items(), key=lambda x: -x[1])},
                              "recent": picks[-8:]}
    # Size of the move, fixed groups only.
    rows = frame.dropna(subset=[gap_col, *widest])
    preds = []
    for past, test in quarters(rows, start):
        part = pd.DataFrame({"y": test[gap_col]}, index=test.index)
        for name, cols in fixed.items():
            part[name] = gap_hat(fit_gap(past, gap_col, cols), test, cols)
        preds.append(part)
    if preds:
        s = pd.concat(preds)
        y = s.pop("y")
        sst = float(((y - y.mean()) ** 2).sum())
        out["gap"] = {"n": int(len(s)), "r2": {k: round(1 - float(((y - s[k]) ** 2).sum()) / sst, 4) for k in fixed},
                      "corr": {k: round(float(np.corrcoef(y, s[k])[0, 1]), 4) for k in fixed}}
    return out, internal


def best_model(validation: dict, head: str) -> str | None:
    """Name of the lowest walk-forward Brier for `head` ('selected' or a fixed group)."""
    b = ((validation or {}).get(head) or {}).get("brier") or {}
    return min(b, key=b.get) if b else None


def forecast(frame: pd.DataFrame, day: pd.Timestamp, heads, gap_col: str, base: list[str],
             candidates: dict[str, list[str]], fixed: dict[str, list[str]] | None = None,
             use: dict[str, str] | None = None) -> tuple[dict | None, dict]:
    """Fit on every earlier row and score `day`. Per head, `use[head]` names
    the validated best: a fixed group, or 'selected' (forward selection on
    the earlier rows). Inputs missing on `day` are left out (a fixed group
    with a missing input falls back to selection). Returns (public, internal)."""
    if day not in frame.index or frame.loc[[day], base].isna().any().any():
        return None, {}
    avail = {k: v for k, v in candidates.items() if not frame.loc[[day], v].isna().any().any()}
    out, internal = {}, {}
    for head in heads:
        name = (use or {}).get(head, "selected")
        group = (fixed or {}).get(name)
        if group and not frame.loc[[day], group].isna().any().any():
            past = frame[frame.index < day].dropna(subset=[head, *group])
            if len(past) < MIN_PAST or past[head].nunique() < 2:
                return None, {}
            cols, chosen = list(group), f"fixed:{name}"
        else:
            past = frame[frame.index < day].dropna(subset=[head, *base, *[c for v in avail.values() for c in v]])
            if len(past) < MIN_PAST or past[head].nunique() < 2:
                return None, {}
            chosen = select(past, head, base, avail)
            cols = columns(base, avail, chosen)
        out[f"{head}_up"] = round(float(p_up(fit_clf(past, head, cols), frame.loc[[day]], cols)[0]), 4)
        internal[head] = chosen
        if head == heads[0]:
            gp = frame[frame.index < day].dropna(subset=[gap_col, *cols])
            out["gap_pct"] = round(float(np.expm1(gap_hat(fit_gap(gp, gap_col, cols), frame.loc[[day]], cols)[0])) * 100, 3)
    return out, internal
