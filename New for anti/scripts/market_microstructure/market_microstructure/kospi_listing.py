"""KOSPI listing with market cap: FinanceDataReader first, Naver as fallback.

FinanceDataReader's StockListing("KOSPI") (KRX data site) broke on
2026-12-02: it returns no usable rows. Naver's mobile market-value API
lists the same market sorted by market cap and is reachable from the
GitHub runners. Both are observed listings; nothing is estimated.

Columns returned: Code (6 digits), Name, Marcap (KRW), Close, Amount
(trading value, KRW), Stocks (shares = Marcap / Close). ETFs, ETNs and
other non-stock rows from Naver are dropped, so the universe matches the
KRX stock listing (ordinary and preferred shares). ``df.attrs["source"]``
names the source actually used.
"""
from __future__ import annotations

import json
import urllib.request

import pandas as pd

NAVER_URL = "https://m.stock.naver.com/api/stocks/marketValue/KOSPI?page={page}&pageSize=100"
FDR_SOURCE = "FinanceDataReader StockListing(KOSPI)"
NAVER_SOURCE = "Naver 증권 시가총액 순위 (m.stock.naver.com marketValue)"


def _num(v) -> float | None:
    try:
        return float(str(v).replace(",", ""))
    except (TypeError, ValueError):
        return None


def naver_rows(pages: list[dict]) -> pd.DataFrame:
    rows = []
    for page in pages:
        for s in page.get("stocks") or []:
            if s.get("stockEndType") != "stock":
                continue
            cap, close = _num(s.get("marketValueRaw")), _num(s.get("closePriceRaw"))
            if not cap or cap <= 0:
                continue
            rows.append({"Code": str(s.get("itemCode", "")).zfill(6), "Name": s.get("stockName", ""),
                         "Marcap": cap, "Close": close, "Amount": _num(s.get("accumulatedTradingValueRaw")),
                         "Stocks": cap / close if close else None})
    df = pd.DataFrame(rows, columns=["Code", "Name", "Marcap", "Close", "Amount", "Stocks"])
    return df.drop_duplicates(subset=["Code"]).sort_values("Marcap", ascending=False).reset_index(drop=True)


def _fetch_naver_page(page: int) -> dict:
    req = urllib.request.Request(NAVER_URL.format(page=page), headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def naver_kospi_listing(*, min_rows: int = 0, max_pages: int = 40, fetch=_fetch_naver_page) -> pd.DataFrame:
    """All KOSPI stocks by market cap. Stops when a page comes back short,
    or once `min_rows` stocks are in hand (0 = the whole market)."""
    pages = []
    for page in range(1, max_pages + 1):
        doc = fetch(page)
        pages.append(doc)
        got = doc.get("stocks") or []
        if len(got) < 100:
            break
        if min_rows and len(naver_rows(pages)) >= min_rows:
            break
    df = naver_rows(pages)
    df.attrs["source"] = NAVER_SOURCE
    return df


def kospi_listing(*, min_rows: int = 100, full: bool = False) -> pd.DataFrame:
    """FDR first; Naver when FDR fails or has fewer than `min_rows` usable caps.
    `full` asks Naver for the whole market (index-wide totals need it)."""
    try:
        import FinanceDataReader as fdr

        df = fdr.StockListing("KOSPI")
        if df is not None and not df.empty and {"Code", "Name", "Marcap"} <= set(df.columns):
            caps = pd.to_numeric(df["Marcap"], errors="coerce")
            if int((caps > 0).sum()) >= min_rows:
                df = df.copy()
                df["Code"] = df["Code"].astype(str).str.zfill(6)
                df.attrs["source"] = FDR_SOURCE
                return df
    except Exception:  # noqa: BLE001  (FDR raised UnboundLocalError from 2026-12-02)
        pass
    return naver_kospi_listing(min_rows=0 if full else min_rows)
