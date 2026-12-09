"""Map daily investor nets onto price bins (public-data proxy).

True tick-level “이 호가에서 누가 샀다” is not free (KRX 분단위 투자자/체결).
This module attributes each day's 개인/외국인/기관 순매수 to that day's OHLC
price zone — the usual public approximation for “어느 가격대에서 누가 샀나”.
"""

from __future__ import annotations

import json

from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd

ACTORS = ("retail", "foreign", "institution")
ACTOR_KO = {"retail": "개인", "foreign": "외국인", "institution": "기관"}


def parse_signed_qty(s: Any) -> int | None:
    if s is None:
        return None
    if isinstance(s, (int, float)):
        return int(s)
    t = str(s).strip().replace(",", "").replace("+", "")
    if t in {"", "-", "N/A"}:
        return None
    return int(t)


def _parse_pct(s: Any) -> float | None:
    """'46.00%' -> 46.0 (foreigners' share of listed shares, not the limit-usage rate)."""
    try:
        v = float(str(s).replace("%", "").replace(",", "").strip())
    except (TypeError, ValueError):
        return None
    return v if 0 <= v <= 100 else None


def parse_close_krw(s: Any) -> float | None:
    if s is None:
        return None
    if isinstance(s, (int, float)):
        return float(s)
    t = str(s).strip().replace(",", "")
    if not t:
        return None
    return float(t)


def fetch_naver_investor_trend(ticker: str, *, page_size: int = 60) -> list[dict[str, Any]]:
    """Daily investor net-buying rows, newest first.

    Naver caps a single request at 60 rows -- pageSize=90 is a hard 400, and
    `page` is accepted but ignored (page=2 returns the same newest 60). The
    only way further back is `bizdate`, which returns the 60 rows *before* that
    date, so a longer window is walked one 60-row page at a time.
    """
    import requests

    url = f"https://m.stock.naver.com/api/stock/{ticker}/trend"
    headers = {"User-Agent": "Mozilla/5.0"}
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    bizdate: str | None = None

    while len(out) < page_size:
        params: dict[str, Any] = {"pageSize": 60}
        if bizdate:
            params["bizdate"] = bizdate
        r = requests.get(url, params=params, headers=headers, timeout=30)
        r.raise_for_status()
        data = r.json()
        if not isinstance(data, list):
            raise ValueError(f"unexpected trend payload for {ticker}: {type(data)}")

        fresh = [row for row in data if row.get("bizdate") not in seen]
        if not fresh:
            break                       # walked past the start of the history
        for row in fresh:
            seen.add(row.get("bizdate"))
        out.extend(fresh)

        oldest = fresh[-1].get("bizdate")
        if not oldest:
            break
        bizdate = oldest                # next page ends just before this row

    return out[:page_size]


def fetch_ohlc_panel(ticker: str, start: str) -> pd.DataFrame:
    """Daily OHLC from FinanceDataReader (index=date)."""
    import FinanceDataReader as fdr

    df = fdr.DataReader(ticker, start)
    if df is None or df.empty:
        return pd.DataFrame()
    out = df.rename(
        columns={
            "Open": "open",
            "High": "high",
            "Low": "low",
            "Close": "close",
            "Volume": "volume",
        }
    )
    out.index = pd.to_datetime(out.index).normalize()
    return out[["open", "high", "low", "close", "volume"]].sort_index()


def trend_to_frame(rows: list[dict[str, Any]]) -> pd.DataFrame:
    recs = []
    for row in rows:
        biz = str(row.get("bizdate") or "")
        if len(biz) != 8:
            continue
        dt = pd.Timestamp(f"{biz[:4]}-{biz[4:6]}-{biz[6:8]}")
        recs.append(
            {
                "date": dt,
                "close_naver": parse_close_krw(row.get("closePrice")),
                "retail_net_shares": parse_signed_qty(row.get("individualPureBuyQuant")),
                "foreign_net_shares": parse_signed_qty(row.get("foreignerPureBuyQuant")),
                "institution_net_shares": parse_signed_qty(row.get("organPureBuyQuant")),
                "volume": parse_signed_qty(row.get("accumulatedTradingVolume")),
                "foreign_hold_pct": _parse_pct(row.get("foreignerHoldRatio")),
            }
        )
    if not recs:
        return pd.DataFrame()
    df = pd.DataFrame(recs).set_index("date").sort_index()
    return df[~df.index.duplicated(keep="last")]


def _bin_edges(prices: np.ndarray, n_bins: int) -> np.ndarray:
    lo = float(np.nanmin(prices))
    hi = float(np.nanmax(prices))
    if not np.isfinite(lo) or not np.isfinite(hi) or hi <= lo:
        return np.array([lo, lo + 1.0], dtype=float)
    return np.linspace(lo, hi, n_bins + 1)


def _empty_bins(edges: np.ndarray, *, value_unit: str = "shares") -> list[dict[str, Any]]:
    bins = []
    for i in range(len(edges) - 1):
        row: dict[str, Any] = {
            "bin": i,
            "price_lo": round(float(edges[i]), 2),
            "price_hi": round(float(edges[i + 1]), 2),
            "price_mid": round(float((edges[i] + edges[i + 1]) / 2), 2),
            "n_days": 0,
            "retail_net_shares": 0,
            "foreign_net_shares": 0,
            "institution_net_shares": 0,
            "retail_net_krw": 0,
            "foreign_net_krw": 0,
            "institution_net_krw": 0,
            "value_unit": value_unit,
        }
        bins.append(row)
    return bins


def aggregate_by_close_bins(joined: pd.DataFrame, *, n_bins: int = 12) -> list[dict[str, Any]]:
    """Attribute each day's full net to that day's close bin (shares + KRW≈shares×close)."""
    px = joined["close"].astype(float).to_numpy()
    edges = _bin_edges(px, n_bins)
    bins = _empty_bins(edges)
    idx = np.clip(np.digitize(px, edges[1:-1], right=False), 0, len(bins) - 1)
    for i, (_, row) in enumerate(joined.iterrows()):
        b = bins[int(idx[i])]
        b["n_days"] += 1
        close = float(row["close"])
        for a in ACTORS:
            key = f"{a}_net_shares"
            v = row.get(key)
            if v is not None and not (isinstance(v, float) and np.isnan(v)):
                iv = int(v)
                b[key] += iv
                b[f"{a}_net_krw"] += int(round(iv * close))
    return bins


def aggregate_by_range_bins(joined: pd.DataFrame, *, n_bins: int = 12) -> list[dict[str, Any]]:
    """Spread each day's net uniformly across OHLC range bins (volume-profile style)."""
    lo = float(joined["low"].min())
    hi = float(joined["high"].max())
    edges = _bin_edges(np.array([lo, hi], dtype=float), n_bins)
    bins = _empty_bins(edges)
    for _, row in joined.iterrows():
        day_lo = float(row["low"])
        day_hi = float(row["high"])
        close = float(row["close"])
        if not np.isfinite(day_lo) or not np.isfinite(day_hi) or day_hi < day_lo:
            continue
        touched = []
        for i, b in enumerate(bins):
            if b["price_hi"] < day_lo or b["price_lo"] > day_hi:
                continue
            overlap = min(b["price_hi"], day_hi) - max(b["price_lo"], day_lo)
            if overlap > 0:
                touched.append((i, overlap))
        total = sum(w for _, w in touched) or 1.0
        for i, w in touched:
            frac = w / total
            bins[i]["n_days"] += 1
            for a in ACTORS:
                key = f"{a}_net_shares"
                v = row.get(key)
                if v is None or (isinstance(v, float) and np.isnan(v)):
                    continue
                iv = int(round(int(v) * frac))
                bins[i][key] += iv
                bins[i][f"{a}_net_krw"] += int(round(iv * close))
    return bins


def _top_zone(
    bins: list[dict[str, Any]],
    actor: str,
    *,
    side: str = "buy",
    metric: str = "shares",
    unit_label: str = "원",
) -> dict[str, Any] | None:
    key = f"{actor}_net_shares" if metric == "shares" else f"{actor}_net_krw"
    # index market flows use eok stored in *_net_krw field with value_unit=eok — handled separately
    scored = []
    for b in bins:
        v = int(b.get(key) or 0)
        if side == "buy" and v > 0:
            scored.append((v, b))
        elif side == "sell" and v < 0:
            scored.append((-v, b))
    if not scored:
        return None
    scored.sort(key=lambda x: x[0], reverse=True)
    _, b = scored[0]
    lo, hi = b["price_lo"], b["price_hi"]
    net = int(b[key])
    if metric == "shares":
        qty = f"{net:+,}주"
        label_range = f"{int(lo):,}–{int(hi):,}{unit_label}"
    else:
        qty = f"{net:+,}원"
        label_range = f"{int(lo):,}–{int(hi):,}{unit_label}"
    return {
        "actor": actor,
        "actor_ko": ACTOR_KO[actor],
        "side": side,
        "metric": metric,
        "net_shares": int(b.get(f"{actor}_net_shares") or 0),
        "net_krw": int(b.get(f"{actor}_net_krw") or 0),
        "net": net,
        "price_lo": lo,
        "price_hi": hi,
        "price_mid": b["price_mid"],
        "n_days": b["n_days"],
        "label_ko": (
            f"{ACTOR_KO[actor]} 순매수 집중 {label_range} ({qty})"
            if side == "buy"
            else f"{ACTOR_KO[actor]} 순매도 집중 {label_range} ({qty})"
        ),
    }


def build_ticker_levels(
    ticker: str,
    *,
    page_size: int = 60,
    n_bins: int = 12,
    label_ko: str | None = None,
) -> dict[str, Any]:
    trend = fetch_naver_investor_trend(ticker, page_size=page_size)
    inv = trend_to_frame(trend)
    if inv.empty:
        return {
            "ticker": ticker,
            "label_ko": label_ko,
            "quality": "missing",
            "note_ko": "네이버 trend 수급이 비어 있음",
        }

    start = (inv.index.min() - pd.Timedelta(days=5)).strftime("%Y-%m-%d")
    ohlc = fetch_ohlc_panel(ticker, start)
    # Avoid volume name clash with Naver trend volume.
    ohlc = ohlc.rename(columns={"volume": "volume_fdr"})
    out = inv.join(ohlc, how="inner")
    if "close" not in out.columns or out["close"].isna().all():
        out["close"] = out["close_naver"]
        out["high"] = out["close_naver"]
        out["low"] = out["close_naver"]
        out["open"] = out["close_naver"]
    else:
        out["close"] = out["close"].fillna(out["close_naver"])
        out["high"] = out["high"].fillna(out["close"])
        out["low"] = out["low"].fillna(out["close"])
        out["open"] = out["open"].fillna(out["close"])

    if "volume_fdr" in out.columns:
        out["volume"] = out["volume"].fillna(out["volume_fdr"])

    joined = out.dropna(subset=["close", "retail_net_shares", "foreign_net_shares"])
    if joined.empty:
        return {
            "ticker": ticker,
            "label_ko": label_ko,
            "quality": "missing",
            "note_ko": "OHLC·수급 조인 실패",
        }

    close_bins = aggregate_by_close_bins(joined, n_bins=n_bins)
    range_bins = aggregate_by_range_bins(joined, n_bins=n_bins)

    days = []
    for dt, row in joined.iterrows():
        close = float(row["close"])
        retail = int(row["retail_net_shares"])
        foreign = int(row["foreign_net_shares"])
        inst = (
            int(row["institution_net_shares"])
            if pd.notna(row.get("institution_net_shares"))
            else None
        )
        days.append(
            {
                "date": dt.strftime("%Y-%m-%d"),
                "open": float(row["open"]) if pd.notna(row.get("open")) else None,
                "high": float(row["high"]) if pd.notna(row.get("high")) else None,
                "low": float(row["low"]) if pd.notna(row.get("low")) else None,
                "close": close,
                "volume": int(row["volume"]) if pd.notna(row.get("volume")) else None,
                "retail_net_shares": retail,
                "foreign_net_shares": foreign,
                "institution_net_shares": inst,
                "retail_net_krw": int(round(retail * close)),
                "foreign_net_krw": int(round(foreign * close)),
                "institution_net_krw": None if inst is None else int(round(inst * close)),
                "foreign_hold_pct": (float(row["foreign_hold_pct"])
                                     if pd.notna(row.get("foreign_hold_pct")) else None),
            }
        )

    highlights = {
        "close_bin": {
            a: {
                "buy": _top_zone(close_bins, a, side="buy", metric="shares"),
                "sell": _top_zone(close_bins, a, side="sell", metric="shares"),
                "buy_krw": _top_zone(close_bins, a, side="buy", metric="krw"),
                "sell_krw": _top_zone(close_bins, a, side="sell", metric="krw"),
            }
            for a in ACTORS
        },
        "range_bin": {
            a: {
                "buy": _top_zone(range_bins, a, side="buy", metric="shares"),
                "sell": _top_zone(range_bins, a, side="sell", metric="shares"),
            }
            for a in ACTORS
        },
    }

    latest = days[-1] if days else None
    return {
        "ticker": ticker,
        "label_ko": label_ko,
        "as_of": latest["date"] if latest else None,
        "n_days": len(days),
        "date_start": days[0]["date"] if days else None,
        "date_end": days[-1]["date"] if days else None,
        "unit": "shares + estimated KRW (= net shares × that-day close)",
        "quality": "observed",
        "net_shares_quality": "observed",
        "net_krw_quality": "estimated",
        "net_krw_method": "net_shares_times_close",
        "actor_scope": list(ACTORS),
        "actor_scope_note_ko": (
            "개인·외국인·기관만 포함. 기타법인·기타외국인은 미포함이므로 "
            "세 주체 합계가 0일 필요는 없음. 미포함 주체의 값은 추정해 채우지 않음."
        ),
        "bin_attribution": "daily_close",
        "data_policy_ko": (
            "네이버 순매수 수량·FDR OHLC는 실측. 원화 금액은 수량×종가 추정값. "
            "demo/시드/합성 금지. 실패면 missing."
        ),
        "method_ko": (
            "실측 일별 개인/외국인/기관 순매수(네이버) + 실측 종가(FDR)를 "
            "종가 빈에 귀속해 표로 만든 것. 틱/호가 단위 매집은 공개되지 않음. "
            "순매수 수량·종가는 실측이고, 원화 금액은 순매수 수량×종가 추정값이며 "
            "KRX 실제 순매수 거래대금과 다름."
        ),
        "source": [
            "https://m.stock.naver.com/api/stock/{ticker}/trend?pageSize= (live)",
            "FinanceDataReader OHLC (live)",
        ],
        "latest_close_row": latest,
        "days": days,
        "bins_by_close": close_bins,
        "bins_by_range": range_bins,
        "highlights": highlights,
        "disclaimer_ko": "투자 권유 아님. 실측 일별 수급×종가.",
    }


class KospiUniverseError(RuntimeError):
    """The requested KOSPI ranking could not be observed completely."""


# One listing call per run: the CLI turns this on so the holders block reuses
# the listing the universe was ranked from instead of hitting data.krx.co.kr a
# second time (it blocks by IP). Off by default so each call stays a fresh read.
_LISTING_CACHE: dict[str, pd.DataFrame] | None = None


def _kospi_common_listing(*, minimum_n: int) -> pd.DataFrame:
    """Fetch and validate the ordinary-share listing; never invent a universe."""
    from market_microstructure.kospi_listing import kospi_listing

    try:
        kospi = _LISTING_CACHE.get("KOSPI") if _LISTING_CACHE is not None else None
        if kospi is None:
            kospi = kospi_listing(min_rows=minimum_n)
            if _LISTING_CACHE is not None and kospi is not None and not kospi.empty:
                _LISTING_CACHE["KOSPI"] = kospi
    except Exception as exc:  # noqa: BLE001
        raise KospiUniverseError(f"KOSPI listing failed: {type(exc).__name__}: {exc}") from exc
    if kospi is None or kospi.empty:
        raise KospiUniverseError("KOSPI listing is empty")
    missing = {"Marcap", "Code", "Name"} - set(kospi.columns)
    if missing:
        raise KospiUniverseError(f"KOSPI listing missing columns: {', '.join(sorted(missing))}")
    df = kospi.dropna(subset=["Marcap", "Code", "Name"]).copy()
    df["Marcap"] = pd.to_numeric(df["Marcap"], errors="coerce")
    df["Code"] = df["Code"].astype(str).str.strip().str.zfill(6)
    names = df["Name"].astype(str)
    df = df[
        np.isfinite(df["Marcap"]) & (df["Marcap"] > 0)
        & df["Code"].str.fullmatch(r"\d{6}")
        & names.str.strip().ne("")
        & ~names.str.endswith("우") & ~names.str.contains("우선", na=False)
    ].drop_duplicates(subset=["Code"])
    if len(df) < minimum_n:
        raise KospiUniverseError(
            f"KOSPI listing has {len(df)} valid ordinary shares; need {minimum_n}"
        )
    out = df.sort_values("Marcap", ascending=False).reset_index(drop=True)
    out.attrs["source"] = kospi.attrs.get("source", "FinanceDataReader")
    return out


def default_kospi_universe(
    *, top_n: int = 10, listing: pd.DataFrame | None = None,
) -> list[tuple[str, str]]:
    """KOSPI ordinary shares by Marcap; fail if the requested top-N is unavailable."""
    if top_n < 1:
        raise ValueError("top_n must be positive")
    df = listing if listing is not None else _kospi_common_listing(minimum_n=top_n)
    if len(df) < top_n:
        raise KospiUniverseError(f"KOSPI listing has {len(df)} shares; need {top_n}")
    df = df.sort_values("Marcap", ascending=False).head(int(top_n))
    out: list[tuple[str, str]] = []
    for _, row in df.iterrows():
        out.append((str(row["Code"]).zfill(6), str(row["Name"])))
    return out


def high_vol_kospi_universe(
    *,
    top_n: int = 10,
    pool: int = 100,
    lookback_days: int = 40,
    listing: pd.DataFrame | None = None,
) -> dict[str, Any]:
    """Rank eligible shares; known history exclusions are not source failures.

    Empty/malformed responses and exceptions remain unresolved source errors.
    Retry only those tickers once, sequentially after the initial pool closes.
    A valid short history or a full zero-volume window is a normal exclusion;
    neither proves the listing date or the legal suspension status.
    """
    import FinanceDataReader as fdr
    from concurrent.futures import ThreadPoolExecutor, as_completed
    import time

    if top_n < 1 or pool < top_n or lookback_days < 2:
        raise ValueError("pool must be at least top_n; top_n positive; lookback_days >= 2")
    df = listing if listing is not None else _kospi_common_listing(minimum_n=pool)
    if len(df) < pool:
        raise KospiUniverseError(f"KOSPI listing has {len(df)} shares; need pool={pool}")
    df = df.sort_values("Marcap", ascending=False).head(int(pool)).reset_index(drop=True)
    start = (pd.Timestamp.now().normalize() - pd.Timedelta(days=lookback_days + 20)).strftime(
        "%Y-%m-%d"
    )

    def _one(code: str, name: str, marcap_rank: int) -> dict[str, Any]:
        try:
            px = fdr.DataReader(code, start)
            if px is None or px.empty or "Close" not in px.columns:
                return {"status": "error", "reason": "empty_or_missing_close"}
            close = pd.to_numeric(px["Close"], errors="coerce")
            if not np.isfinite(close).all() or (close < 0).any():
                return {"status": "error", "reason": "invalid_close"}
            if "Volume" in px.columns:
                volume = pd.to_numeric(px["Volume"], errors="coerce")
                if not np.isfinite(volume).all() or (volume < 0).any():
                    return {"status": "error", "reason": "invalid_volume"}
                if len(px) >= 16 and (volume == 0).all():
                    return {"status": "excluded", "reason": "no_trading_volume",
                            "close_observations": len(px)}
            if (close == 0).any():
                return {"status": "error", "reason": "invalid_close"}
            r = close.pct_change(fill_method=None).dropna()
            if len(r) < 15:
                return {"status": "excluded", "reason": "insufficient_history",
                        "close_observations": len(px), "return_observations": len(r)}
            vol = float(r.tail(lookback_days).std(ddof=1) * np.sqrt(252))
            if not np.isfinite(vol):
                return {"status": "error", "reason": "invalid_volatility"}
            return {"status": "scored", "score": (vol, code, name, marcap_rank)}
        except Exception as exc:  # noqa: BLE001
            return {"status": "error", "reason": f"{type(exc).__name__}: {exc}"}

    outcomes: dict[str, dict[str, Any]] = {}
    jobs = [
        (str(row["Code"]).zfill(6), str(row["Name"]), int(i) + 1)
        for i, row in df.iterrows()
    ]
    with ThreadPoolExecutor(max_workers=16) as ex:
        futs = {ex.submit(_one, c, n, rk): c for c, n, rk in jobs}
        for fut in as_completed(futs):
            outcomes[futs[fut]] = fut.result()
    retries = []
    # No second executor, no listing re-fetch, no retry of successful/skipped stocks.
    for code, name, rank in jobs:
        if outcomes[code]["status"] != "error":
            continue
        first_reason = outcomes[code]["reason"]
        time.sleep(1)
        outcomes[code] = _one(code, name, rank)
        retries.append({"ticker": code, "attempts": 2, "first_reason": first_reason,
                        "final_status": outcomes[code]["status"]})
    scored = [outcomes[c]["score"] for c, _, _ in jobs if outcomes[c]["status"] == "scored"]
    excluded = [{"ticker": c, "label_ko": n, **outcomes[c]} for c, n, _ in jobs
                if outcomes[c]["status"] == "excluded"]
    failures = [f"{c} ({outcomes[c]['reason']})" for c, _, _ in jobs
                if outcomes[c]["status"] == "error"]
    if failures:
        raise KospiUniverseError(
            f"KOSPI high-vol screen incomplete: scored {len(scored)}/{len(jobs)}; "
            f"excluded {len(excluded)}; unavailable after one sequential retry: {', '.join(failures)}"
        )
    if len(scored) < top_n:
        raise KospiUniverseError(
            f"KOSPI high-vol screen has {len(scored)} eligible scores; need {top_n}; "
            f"excluded {len(excluded)}/{len(jobs)}"
        )
    scored.sort(key=lambda x: (-x[0], x[3]))
    top = scored[: int(top_n)]
    pairs = [(c, n) for _, c, n, _ in top]
    ranks = [
        {
            "vol_rank": i + 1,
            "ticker": c,
            "label_ko": n,
            "realized_vol_ann": round(v, 4),
            "marcap_rank_in_pool": rk,
            "pool": int(pool),
        }
        for i, (v, c, n, rk) in enumerate(top)
    ]
    return {
        "pairs": pairs,
        "pool": int(pool),
        "lookback_days": lookback_days,
        "scored_n": len(scored),
        "excluded_n": len(excluded),
        "excluded": excluded,
        "retried_n": len(retries),
        "retries": retries,
        "ranks": ranks,
        "quality": "observed",
        "source": "FinanceDataReader KOSPI Marcap + Close returns (live)",
        "note_ko": (f"코스피 시총 {pool}위 내 보통주 → 산출 가능 {len(scored)}종목의 "
                    f"실현변동성 상위 {top_n}. 이력 부족·거래량 없는 기간 {len(excluded)}종목 제외. "
                    f"조회 오류 {len(retries)}종목만 순차 1회 재시도."),
    }


def _parse_naver_flow_date(raw: str) -> pd.Timestamp | None:
    # '26.08.07' or '2026.08.07'
    t = str(raw).strip()
    m = None
    if len(t) >= 8 and t[2] == ".":
        yy, mm, dd = t.split(".")[:3]
        year = 2000 + int(yy) if len(yy) == 2 else int(yy)
        m = pd.Timestamp(year=year, month=int(mm), day=int(dd))
    return m


# The contract for this block is the KOSPI *stock* market (scope kospi_cash,
# the Naver investorDealTrendDay definition documented in DATA_SOURCES.md).
# KRX 12008 as first collected into krx-month-paste (krx_12008_kospi_investor)
# counts every listed security, ETF/ETN included, so 개인·기관 differ from the
# stock figure by the day's ETF flow -- a different quantity, not a stand-in.
# Only a 12008 export restricted to 주식 is accepted: the dataset below, with
# every row marked security_scope == "stock" (CURSOR_HANDOFF_KOSPI_STOCK_FLOW.md).
KRX_12008_STOCK_DATASET = "krx_12008_kospi_stock_investor"
KRX_12008_STOCK_SOURCE = "KRX 12008 투자자별 거래실적 (유가증권·주식·거래대금) · krx-month-paste"
KOSPI_STOCK_SCOPE_KO = "유가증권시장 주식 투자자별 순매수 (ETF·ETN 제외)."
NAVER_KOSPI_TREND_URL = "https://m.stock.naver.com/api/index/KOSPI/trend"
# Sources whose days are the same stock-only quantity and may be carried
# forward together; anything else in a previous file is not reused.
STOCK_FLOW_SOURCES = {None, "naver", "krx_12008_stock"}


def load_krx_12008_kospi_flows(root: Any) -> pd.DataFrame:
    """KRX 12008 KOSPI *stock* investor nets in 억원 from krx-month-paste.

    Reads only the stock-scoped dataset and only rows that say so
    (security_scope == "stock"); the ETF-inclusive 12008 hive is ignored.
    Re-collected days appear more than once; the latest collection wins. An
    actor whose buy - sell does not reproduce its own net (beyond KRX's
    1 백만원 rounding) is left empty rather than trusted.
    """
    import gzip
    import json
    from pathlib import Path

    base = Path(root) / "data" / "normalized" / KRX_12008_STOCK_DATASET
    latest: dict[str, dict[str, Any]] = {}
    for part in sorted(base.glob("year=*/month=*/part.jsonl.gz")):
        with gzip.open(part, "rt", encoding="utf-8") as fh:
            for line in fh:
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                day = row.get("date")
                if not day or row.get("security_scope") != "stock":
                    continue
                prev = latest.get(day)
                if prev is None or str(row.get("collected_at") or "") >= str(prev.get("collected_at") or ""):
                    latest[day] = row
    recs: list[dict[str, Any]] = []
    for day, row in latest.items():
        vals: dict[str, Any] = {}
        for actor in ACTORS:
            b, s_, n = (row.get(f"{actor}_{side}_krw") for side in ("buy", "sell", "net"))
            ok = all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in (b, s_, n)) \
                and abs((b - s_) - n) <= 1_000_000
            vals[f"{actor}_net_eok"] = round(float(n) / 1e8, 2) if ok else None
        if vals["retail_net_eok"] is None and vals["foreign_net_eok"] is None:
            continue
        recs.append({"date": pd.Timestamp(day), **vals})
    if not recs:
        return pd.DataFrame()
    return pd.DataFrame(recs).set_index("date").sort_index()


def fetch_kospi_market_investor_history(*, max_days: int = 60, krx_root: Any = None) -> pd.DataFrame:
    """KOSPI cash (stock) market 개인/외국인/기관계 순매수 (억원).

    The stock-scoped KRX 12008 export in krx-month-paste when present; the
    Naver mobile JSON otherwise. Both are the same stock-only quantity.
    """
    if krx_root:
        krx = load_krx_12008_kospi_flows(krx_root)
        if not krx.empty:
            out = krx.tail(max_days).copy()
            out.attrs["source_key"] = "krx_12008_stock"
            return out
    out = _fetch_naver_kospi_market_investor_history(max_days=max_days)
    out.attrs["source_key"] = "naver"
    return out


def _fetch_naver_kospi_market_investor_history(*, max_days: int = 60) -> pd.DataFrame:
    """Stock-only market nets in 억원, keyed by actual KS11 trading dates.

    The retired HTML page is HTTP 410. The mobile API returns one day and
    echoes even a holiday/future bizdate with zero amounts, so a successful
    response alone is not a trading-day observation. Use the same KS11
    calendar/closes as the price-bin join; never request or fill holidays.
    """
    import FinanceDataReader as fdr
    import requests

    if max_days < 1:
        return pd.DataFrame()
    today = pd.Timestamp.now(tz="Asia/Seoul").normalize().tz_localize(None)
    start = (today - pd.Timedelta(days=max_days * 2 + 40)).strftime("%Y-%m-%d")
    try:
        prices = fdr.DataReader("KS11", start, today.strftime("%Y-%m-%d"))
        close = pd.to_numeric(prices["Close"], errors="coerce")
        close.index = pd.to_datetime(close.index).normalize()
        close = close[~close.index.duplicated(keep="last")].sort_index()
        close = close[(close.index <= today) & np.isfinite(close) & (close > 0)].tail(max_days)
    except Exception as exc:  # noqa: BLE001
        out = pd.DataFrame()
        out.attrs["fetch_note_ko"] = f"KS11 거래일 조회 실패: {type(exc).__name__}"
        return out

    recs: list[dict[str, Any]] = []
    failed: list[str] = []
    consecutive_failures = 0
    with requests.Session() as session:
        dates = list(reversed(close.index))
        for i, dt in enumerate(dates):
            day = dt.strftime("%Y%m%d")
            try:
                response = session.get(NAVER_KOSPI_TREND_URL, params={"bizdate": day},
                                       headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
                response.raise_for_status()
                row = response.json()
                if not isinstance(row, dict) or row.get("bizdate") != day:
                    raise ValueError("unexpected KOSPI trend date/payload")
                values = {}
                for actor, field in (("retail", "personalValue"), ("foreign", "foreignValue"),
                                     ("institution", "institutionalValue")):
                    raw = row.get(field)
                    try:
                        value = float(str(raw).strip().replace(",", ""))
                        values[f"{actor}_net_eok"] = value if np.isfinite(value) else None
                    except (TypeError, ValueError):
                        values[f"{actor}_net_eok"] = None
                if not any(v is not None for v in values.values()):
                    raise ValueError("no numeric investor nets")
                recs.append({"date": dt, **values})
                consecutive_failures = 0
            except Exception:  # noqa: BLE001
                failed.append(dt.strftime("%Y-%m-%d"))
                consecutive_failures += 1
                if consecutive_failures >= 3:
                    failed.extend(day.strftime("%Y-%m-%d") for day in dates[i + 1:])
                    break  # Bound an unavailable endpoint to three failed calls.
    out = pd.DataFrame(recs).set_index("date").sort_index() if recs else pd.DataFrame()
    out.attrs["index_close_by_date"] = {dt.strftime("%Y-%m-%d"): float(v) for dt, v in close.items()}
    if failed:
        out.attrs["fetch_note_ko"] = f"Naver KOSPI 수급 조회 실패 {len(failed)}일: {', '.join(failed)}"
    return out


_NET_COLS = ("retail_net_eok", "foreign_net_eok", "institution_net_eok")


def _frame_from_previous(previous: dict[str, Any] | None) -> pd.DataFrame | None:
    """The previously published stock-only days, reusable as observations."""
    if not isinstance(previous, dict) or previous.get("quality") != "observed":
        return None
    if previous.get("flow_source") not in STOCK_FLOW_SOURCES:
        return None
    recs = []
    for d in previous.get("days") or []:
        try:
            dt = pd.Timestamp(d["date"])
            close_v = float(d["close"])
        except (KeyError, TypeError, ValueError):
            continue
        recs.append({"date": dt, "close": close_v, **{c: d.get(c) for c in _NET_COLS},
                     "_src": previous.get("flow_source") or "naver"})
    if not recs:
        return None
    return pd.DataFrame(recs).set_index("date").sort_index()


def build_kospi_index_levels(
    *, max_days: int = 60, step: float = 250.0, krx_root: Any = None,
    previous: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Infomax-style: KOSPI close level × market investor nets (억원).

    When today's source returns nothing, previously published stock-only days
    are kept and the block says how far they run instead of blanking to missing.
    """
    flows = fetch_kospi_market_investor_history(max_days=max_days, krx_root=krx_root)
    source_key = flows.attrs.get("source_key", "naver")
    frames: list[pd.DataFrame] = []
    fetch_note = flows.attrs.get("fetch_note_ko")
    if flows.empty:
        fetch_note = fetch_note or "오늘 수집 소스에서 코스피 시장 수급을 받지 못함"
    else:
        try:
            cached_close = flows.attrs.get("index_close_by_date")
            if cached_close:
                idx = pd.DataFrame({"Close": cached_close})
            else:
                import FinanceDataReader as fdr

                start = (flows.index.min() - pd.Timedelta(days=5)).strftime("%Y-%m-%d")
                idx = fdr.DataReader("KS11", start)
        except Exception as exc:  # noqa: BLE001
            idx, fetch_note = None, f"KS11 지수 조회 실패: {type(exc).__name__}"
        if idx is not None and not idx.empty:
            close = idx.rename(columns={"Close": "close"})
            close.index = pd.to_datetime(close.index).normalize()
            joined = flows.join(close[["close"]], how="inner")
            if not joined.empty:
                frames.append(joined[["close", *_NET_COLS]].assign(_src=source_key))
        elif fetch_note is None:
            fetch_note = "KS11 지수 없음"
    prev = _frame_from_previous(previous)
    fresh_dates = set(frames[0].index) if frames else set()
    if prev is not None:
        # Fresh observations win on the same date; frames[0] goes last.
        frames.insert(0, prev)
    if not frames:
        return {"quality": "missing", "note_ko": fetch_note or "코스피 시장 수급 히스토리 없음",
                "flow_source": source_key}
    joined = pd.concat(frames)
    joined = joined[~joined.index.duplicated(keep="last")].sort_index().tail(max_days)
    carried_days = int(sum(1 for d in joined.index if d not in fresh_dates))
    source_key = str(joined["_src"].iloc[-1])
    flow_date_end = joined.index.max().strftime("%Y-%m-%d")

    # Psychological step bins (e.g. 250pt): floor to step
    lo = float(np.floor(joined["close"].min() / step) * step)
    hi = float(np.ceil(joined["close"].max() / step) * step)
    if hi <= lo:
        hi = lo + step
    edges = np.arange(lo, hi + step * 0.5, step, dtype=float)
    bins = []
    for i in range(len(edges) - 1):
        bins.append(
            {
                "bin": i,
                "price_lo": float(edges[i]),
                "price_hi": float(edges[i + 1]),
                "price_mid": float((edges[i] + edges[i + 1]) / 2),
                "n_days": 0,
                "retail_net_shares": 0,  # unused; keep schema
                "foreign_net_shares": 0,
                "institution_net_shares": 0,
                "retail_net_krw": 0,  # store 억원 here for index
                "foreign_net_krw": 0,
                "institution_net_krw": 0,
                "value_unit": "eok",
            }
        )
    px = joined["close"].astype(float).to_numpy()
    idx_bin = np.clip(np.digitize(px, edges[1:-1], right=False), 0, len(bins) - 1)
    days = []
    for i, (dt, row) in enumerate(joined.iterrows()):
        b = bins[int(idx_bin[i])]
        b["n_days"] += 1
        for a, col in (
            ("retail", "retail_net_eok"),
            ("foreign", "foreign_net_eok"),
            ("institution", "institution_net_eok"),
        ):
            v = row.get(col)
            if v is None or (isinstance(v, float) and np.isnan(v)):
                continue
            b[f"{a}_net_krw"] += int(round(float(v)))
        days.append(
            {
                "date": dt.strftime("%Y-%m-%d"),
                "close": float(row["close"]),
                "retail_net_eok": float(row["retail_net_eok"])
                if pd.notna(row.get("retail_net_eok"))
                else None,
                "foreign_net_eok": float(row["foreign_net_eok"])
                if pd.notna(row.get("foreign_net_eok"))
                else None,
                "institution_net_eok": float(row["institution_net_eok"])
                if pd.notna(row.get("institution_net_eok"))
                else None,
            }
        )

    def _top_eok(actor: str, side: str) -> dict[str, Any] | None:
        key = f"{actor}_net_krw"
        scored = []
        for b in bins:
            v = int(b.get(key) or 0)
            if side == "buy" and v > 0:
                scored.append((v, b))
            elif side == "sell" and v < 0:
                scored.append((-v, b))
        if not scored:
            return None
        scored.sort(key=lambda x: x[0], reverse=True)
        _, b = scored[0]
        net = int(b[key])
        return {
            "actor": actor,
            "actor_ko": ACTOR_KO[actor],
            "side": side,
            "net_eok": net,
            "price_lo": b["price_lo"],
            "price_hi": b["price_hi"],
            "n_days": b["n_days"],
            "label_ko": (
                f"코스피 {int(b['price_lo']):,}–{int(b['price_hi']):,}에서 "
                f"{ACTOR_KO[actor]} 순매수 {net:+,}억원"
                if side == "buy"
                else f"코스피 {int(b['price_lo']):,}–{int(b['price_hi']):,}에서 "
                f"{ACTOR_KO[actor]} 순매도 {net:+,}억원"
            ),
        }

    highlights = {
        a: {"buy": _top_eok(a, "buy"), "sell": _top_eok(a, "sell")} for a in ACTORS
    }
    # Infomax-like one-liner
    retail_buy = highlights["retail"]["buy"]
    foreign_sell = highlights["foreign"]["sell"]
    headline = None
    if retail_buy and foreign_sell and retail_buy["price_lo"] == foreign_sell["price_lo"]:
        headline = (
            f"코스피 {int(retail_buy['price_lo']):,} 이상 구간에서 개인 사고 외국인 팔았다 "
            f"(개인 {retail_buy['net_eok']:+,}억 / 외인 {foreign_sell['net_eok']:+,}억, 실측)"
        )
    elif retail_buy:
        headline = retail_buy["label_ko"] + " (실측)"

    is_krx = source_key == "krx_12008_stock"
    return {
        "schema": "kospi-index-investor-levels-v1",
        "quality": "observed",
        "bin_attribution": "daily_close_step",
        "data_policy_ko": (
            "실측만(KRX 12008 시장수급·FDR KS11). demo 금지." if is_krx
            else "실측만(네이버 시장수급·FDR KS11). demo 금지."
        ),
        "unit": "억원 (시장 전체 순매수)",
        "step": step,
        "method_ko": (
            "실측 코스피 종가(KS11) 레벨(심리적 step)에 실측 시장 개인·외인·기관 순매수(억원)를 귀속."
        ),
        "flow_source": source_key,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "flow_date_end": flow_date_end,
        "carried_forward_days": carried_days,
        "fetch_note_ko": fetch_note,
        "scope_ko": KOSPI_STOCK_SCOPE_KO,
        "source": [
            KRX_12008_STOCK_SOURCE if is_krx else NAVER_KOSPI_TREND_URL,
            "FinanceDataReader KS11 (live)",
            "ref framing: https://news.einfomax.co.kr/news/articleView.html?idxno=4427169",
        ],
        "n_days": len(days),
        "date_start": days[0]["date"] if days else None,
        "date_end": days[-1]["date"] if days else None,
        "latest": days[-1] if days else None,
        "headline_ko": headline,
        "days": days,
        "bins_by_close": bins,
        "highlights": highlights,
    }


def close_day_table(tickers: dict[str, Any]) -> list[dict[str, Any]]:
    """그날 종가 기준 개인/외인/기관 순매수 표 (주·원)."""
    rows = []
    for code, block in tickers.items():
        latest = block.get("latest_close_row")
        if not latest:
            continue
        rows.append(
            {
                "ticker": code,
                "label_ko": block.get("label_ko"),
                "date": latest.get("date"),
                "close": latest.get("close"),
                "retail_net_shares": latest.get("retail_net_shares"),
                "foreign_net_shares": latest.get("foreign_net_shares"),
                "institution_net_shares": latest.get("institution_net_shares"),
                "retail_net_krw": latest.get("retail_net_krw"),
                "foreign_net_krw": latest.get("foreign_net_krw"),
                "institution_net_krw": latest.get("institution_net_krw"),
            }
        )
    rows.sort(key=lambda r: abs(r.get("retail_net_krw") or 0), reverse=True)
    return rows


def _carried_universe(prev: dict[str, Any] | None, mode: str, reason: str):
    """Last published membership, unchanged, when today's listing is down."""
    if not isinstance(prev, dict) or prev.get("universe_mode") != mode:
        return None
    meta = prev.get("universe_meta") or {}
    marcap = [(t["ticker"], t["label_ko"]) for t in (meta.get("marcap_top") or {}).get("tickers") or []]
    high_vol = [tuple(p[:2]) for p in (meta.get("high_vol_in_marcap_top") or {}).get("pairs") or []]
    if mode in ("marcap", "both") and not marcap:
        return None
    if mode in ("high_vol", "both") and not high_vol:
        return None
    seen: dict[str, str] = {}
    for c, n in marcap + high_vol:
        seen.setdefault(c, n)
    since = (meta.get("carried_forward") or {}).get("since") or prev.get("as_of")
    new_meta = json.loads(json.dumps(meta))
    new_meta["carried_forward"] = {
        "since": since, "reason": reason,
        "note_ko": f"코스피 종목 목록(시총)을 받지 못해 {since} 기준 종목 구성을 그대로 씁니다. 종목별 수급·가격은 오늘 새로 받은 값입니다.",
    }
    for key in ("marcap_top", "high_vol_in_marcap_top"):
        if key in new_meta:
            new_meta[key]["quality"] = "carried_forward"
    return list(seen.items()), {c for c, _ in marcap}, {c for c, _ in high_vol}, new_meta, prev.get("universe")


def build_investor_price_levels_report(
    tickers: list[tuple[str, str]] | None = None,
    *,
    page_size: int = 60,
    n_bins: int = 12,
    kospi_top_n: int | None = 10,
    universe_mode: str = "both",
    high_vol_pool: int = 100,
    krx_root: Any = None,
    previous_index_levels: dict[str, Any] | None = None,
    previous_universe: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """universe_mode: both | high_vol | marcap | custom(tickers). Real data only.

    previous_universe: the last published report. Used only when the KOSPI
    listing is unavailable: its observed marcap / high-vol membership is
    reused as is (labelled carried_forward with its date), so the per-name
    flows -- which come from a different source -- keep updating. Without it
    a listing outage still raises.
    """
    universe_meta: dict[str, Any] = {}
    marcap_set: set[str] = set()
    high_vol_set: set[str] = set()

    carried = listing = None
    if tickers is None:
        # Both rankings must use the same observed listing. A source outage must
        # propagate to the CLI before a reduced universe can replace the
        # snapshot -- unless the last published membership can be carried.
        try:
            listing = _kospi_common_listing(
                minimum_n=max(kospi_top_n or 10, high_vol_pool)
                if universe_mode in ("high_vol", "both") else kospi_top_n or 10
            )
        except KospiUniverseError as exc:
            carried = _carried_universe(previous_universe, universe_mode, str(exc))
            if carried is None:
                raise
    if carried is not None:
        tickers, marcap_set, high_vol_set, universe_meta, uni_name = carried
    elif tickers is None:
        if universe_mode in ("marcap", "both"):
            marcap_pairs = default_kospi_universe(top_n=kospi_top_n or 10, listing=listing)
            marcap_set = {c for c, _ in marcap_pairs}
            universe_meta["marcap_top"] = {
                "n": len(marcap_pairs),
                "tickers": [{"ticker": c, "label_ko": n} for c, n in marcap_pairs],
                "quality": "observed",
                "source": f"{listing.attrs.get('source', 'FinanceDataReader')} Marcap (live)",
            }
        else:
            marcap_pairs = []

        if universe_mode in ("high_vol", "both"):
            hv = high_vol_kospi_universe(
                top_n=kospi_top_n or 10, pool=high_vol_pool, listing=listing
            )
            high_vol_pairs = list(hv["pairs"])
            high_vol_set = {c for c, _ in high_vol_pairs}
            universe_meta["high_vol_in_marcap_top"] = hv
        else:
            high_vol_pairs = []

        if universe_mode == "marcap":
            tickers = marcap_pairs
            uni_name = "kospi_top_marcap_common"
        elif universe_mode == "high_vol":
            tickers = high_vol_pairs
            uni_name = f"kospi_high_vol_in_marcap_top{high_vol_pool}"
        else:
            # both: union, marcap first then high-vol extras
            seen: dict[str, str] = {}
            for c, n in marcap_pairs + high_vol_pairs:
                seen.setdefault(c, n)
            tickers = list(seen.items())
            uni_name = f"kospi_marcap_top{kospi_top_n or 10}_plus_high_vol_in_top{high_vol_pool}"
    else:
        uni_name = "custom"
        universe_mode = "custom"

    names: dict[str, Any] = {}
    errors: list[str] = []
    for code, label in tickers:
        try:
            block = build_ticker_levels(
                code, page_size=page_size, n_bins=n_bins, label_ko=label
            )
            block["in_marcap_top"] = code in marcap_set if marcap_set else None
            block["in_high_vol"] = code in high_vol_set if high_vol_set else None
            names[code] = block
        except Exception as e:  # noqa: BLE001
            errors.append(f"{code}: {type(e).__name__}: {e}")
            names[code] = {
                "ticker": code,
                "label_ko": label,
                "quality": "missing",
                "error": f"{type(e).__name__}: {e}",
                "in_marcap_top": code in marcap_set if marcap_set else None,
                "in_high_vol": code in high_vol_set if high_vol_set else None,
            }

    try:
        index_levels = build_kospi_index_levels(max_days=max(page_size, 40), krx_root=krx_root,
                                                previous=previous_index_levels)
    except Exception as e:  # noqa: BLE001
        index_levels = {"quality": "missing", "error": f"{type(e).__name__}: {e}"}
        errors.append(f"KS11: {type(e).__name__}: {e}")

    day_table = close_day_table(names)
    # split day tables for UI
    day_marcap = [r for r in day_table if names.get(r["ticker"], {}).get("in_marcap_top")]
    day_high_vol = [r for r in day_table if names.get(r["ticker"], {}).get("in_high_vol")]

    return {
        "schema_version": "investor-price-levels-v1",
        "as_of": datetime.now(timezone.utc).date().isoformat(),
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "market": "KOSPI",
        "data_policy_ko": (
            "공개 실측 수량·가격 기반. 개별주 원화 금액은 수량×종가 추정값. "
            "코스피 시장 순매수 금액은 출처 거래대금. demo/시드/합성 금지. 실패=missing."
        ),
        "universe": uni_name,
        "universe_mode": universe_mode,
        "universe_n": len(tickers),
        "universe_meta": universe_meta,
        "n_bins": n_bins,
        "page_size": page_size,
        "infomax_style_ko": (
            "코스피 지수 레벨별 실측 주체 순매수 + 시총상위/시총100내고변동 개별주 "
            "종가 빈·당일 표 (주/원)."
        ),
        "kospi_index_levels": index_levels,
        "close_day_table": day_table,
        "close_day_table_marcap": day_marcap,
        "close_day_table_high_vol": day_high_vol,
        "tickers": names,
        "ui_hint_ko": (
            "1) kospi_index_levels (실측 억원)\n"
            "2) close_day_table_marcap / close_day_table_high_vol\n"
            "3) tickers.*.bins_by_close — 실측 일별 수급을 종가 빈에 귀속\n"
            "quality=observed only; missing면 빈칸"
        ),
        "cannot_do_ko": [
            "체결/호가 단위 주체별 매집도 (비공개/유료) — 대신 실측 일별×종가 빈",
            "장중 1분 투자자별 실적 (KRX 유료)",
        ],
        "errors": errors,
        "disclaimer_ko": "투자 권유 아님. 실측 일별 수급·종가 기반.",
    }


def markdown_investor_price_levels(rep: dict[str, Any]) -> str:
    lines = [
        f"# Investor × price levels (KOSPI) — {rep.get('as_of')}",
        "",
        rep.get("data_policy_ko") or "",
        "",
        rep.get("disclaimer_ko") or "",
        "",
        f"Universe: `{rep.get('universe')}` n={rep.get('universe_n')} · "
        f"mode=`{rep.get('universe_mode')}`",
        "",
    ]
    meta = rep.get("universe_meta") or {}
    hv = meta.get("high_vol_in_marcap_top") or {}
    if hv:
        lines.extend([hv.get("note_ko") or "", ""])
        for exclusion in hv.get("excluded", []):
            lines.append(f"- 제외: {exclusion['ticker']} {exclusion['label_ko']} — {exclusion['reason']}")
        for retry in hv.get("retries", []):
            lines.append(f"- 재시도 1회: {retry['ticker']} — {retry['final_status']}")
        lines.append("")
    if hv.get("ranks"):
        lines.append(
            f"### 시총 {hv.get('pool')}위 내 고변동 top "
            f"(lookback={hv.get('lookback_days')}d, quality=`{hv.get('quality')}`)"
        )
        lines.append("")
        lines.append("| vol순위 | 종목 | 연율변동성 | 시총순위(풀내) |")
        lines.append("|--------:|------|----------:|---------------:|")
        for r in hv["ranks"]:
            lines.append(
                f"| {r['vol_rank']} | {r['label_ko']} ({r['ticker']}) | "
                f"{r['realized_vol_ann']:.2%} | {r['marcap_rank_in_pool']} |"
            )
        lines.append("")

    idx = rep.get("kospi_index_levels") or {}
    if idx.get("quality") != "missing":
        lines.append("## 코스피 지수 레벨 (실측)")
        lines.append("")
        if idx.get("headline_ko"):
            lines.append(f"**{idx['headline_ko']}**")
            lines.append("")
        lines.append(
            f"- 표본 {idx.get('n_days')}일 · step={idx.get('step')}pt · unit=억원 · "
            f"quality=`{idx.get('quality')}`"
        )
        hi = idx.get("highlights") or {}
        for a in ACTORS:
            buy = (hi.get(a) or {}).get("buy")
            sell = (hi.get(a) or {}).get("sell")
            if buy:
                lines.append(f"- {buy['label_ko']}")
            if sell:
                lines.append(f"- {sell['label_ko']}")
        lines.append("")
        lines.append("| 코스피 레벨 | 개인(억) | 외국인(억) | 기관(억) | n |")
        lines.append("|------------|--------:|----------:|--------:|--:|")
        for b in idx.get("bins_by_close") or []:
            if not b.get("n_days"):
                continue
            lines.append(
                f"| {int(b['price_lo']):,}–{int(b['price_hi']):,} | "
                f"{b['retail_net_krw']:+,} | {b['foreign_net_krw']:+,} | "
                f"{b['institution_net_krw']:+,} | {b['n_days']} |"
            )
        lines.append("")

    def _day_section(title: str, rows: list[dict[str, Any]]) -> None:
        lines.append(f"## {title}")
        lines.append("")
        lines.append("원화 금액은 순매수 수량×종가 추정값. 세 주체 합계는 기타법인·기타외국인을 포함하지 않음.")
        lines.append("")
        lines.append("| 종목 | 종가 | 개인(주) | 외인(주) | 기관(주) | 개인(원) | 외인(원) |")
        lines.append("|------|-----:|--------:|--------:|--------:|--------:|--------:|")
        for r in rows:
            lines.append(
                f"| {r.get('label_ko')} ({r.get('ticker')}) | {int(r.get('close') or 0):,} | "
                f"{(r.get('retail_net_shares') or 0):+,} | {(r.get('foreign_net_shares') or 0):+,} | "
                f"{(r.get('institution_net_shares') or 0):+,} | "
                f"{(r.get('retail_net_krw') or 0):+,} | {(r.get('foreign_net_krw') or 0):+,} |"
            )
        lines.append("")

    if rep.get("close_day_table_marcap"):
        _day_section("당일 종가 표 — 시총 상위", rep["close_day_table_marcap"])
    if rep.get("close_day_table_high_vol"):
        _day_section("당일 종가 표 — 시총100위 내 고변동", rep["close_day_table_high_vol"])
    if not rep.get("close_day_table_marcap") and not rep.get("close_day_table_high_vol"):
        _day_section("당일 종가 표", rep.get("close_day_table") or [])

    for code, block in (rep.get("tickers") or {}).items():
        tags = []
        if block.get("in_marcap_top"):
            tags.append("marcap")
        if block.get("in_high_vol"):
            tags.append("high_vol")
        tag_s = f" [{'·'.join(tags)}]" if tags else ""
        lines.append(f"## {block.get('label_ko') or code} (`{code}`){tag_s}")
        lines.append("")
        if block.get("quality") == "missing":
            lines.append(f"- missing: {block.get('error') or block.get('note_ko')}")
            lines.append("")
            continue
        lines.append(
            f"- 표본 {block.get('n_days')}일 ({block.get('date_start')} → {block.get('date_end')}) "
            f"· quality=`{block.get('quality')}` · bin=`{block.get('bin_attribution')}`"
        )
        hi = ((block.get("highlights") or {}).get("close_bin") or {})
        for a in ACTORS:
            buy = (hi.get(a) or {}).get("buy")
            sell = (hi.get(a) or {}).get("sell")
            if buy:
                lines.append(f"- {buy['label_ko']}")
            if sell:
                lines.append(f"- {sell['label_ko']}")
        lines.append("")
        lines.append("| 가격대(종가빈) | 개인(주) | 외국인(주) | 기관(주) | 개인(원) | n |")
        lines.append("|---------------|--------:|----------:|--------:|--------:|--:|")
        for b in block.get("bins_by_close") or []:
            lines.append(
                f"| {int(b['price_lo']):,}–{int(b['price_hi']):,} | "
                f"{b['retail_net_shares']:+,} | {b['foreign_net_shares']:+,} | "
                f"{b['institution_net_shares']:+,} | {b['retail_net_krw']:+,} | {b['n_days']} |"
            )
        lines.append("")
    if rep.get("errors"):
        lines.append("## Errors")
        lines.append("")
        for e in rep["errors"]:
            lines.append(f"- {e}")
        lines.append("")
    return "\n".join(lines)
