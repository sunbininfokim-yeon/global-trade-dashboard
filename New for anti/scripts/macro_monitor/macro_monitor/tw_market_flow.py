"""Taiwan equity flows from the Taiwan Stock Exchange's own report pages (keyless JSON).

    BFI82U  三大法人買賣金額統計表   net buying by foreign investors, investment trusts and dealers, NT$
            type=day&dayDate=YYYYMMDD        one trading day
            type=month&monthDate=YYYYMM01    a whole month
    FMTQIK  市場成交資訊             every trading day of a month with the TAIEX close (發行量加權股價指數)

Cards (TWN):
  fii_flow_tw   foreign net buying, monthly sum, 억 대만달러 (NT$100m), with trusts and dealers in a panel
  taiex         '가격대별 수급' panel: each trading day's net buying put in the TAIEX band of that day's close,
                summed per band -- where on the index foreigners, trusts and dealers bought and sold.

The exchange asks for slow clients (it blocks bursts), so requests are spaced PAUSE seconds. Days already
read are kept in config/tw_investor_flows_v1.json and never fetched again; a daily run reads one or two.
Listed (TWSE) market only -- TPEx (OTC) flows are not included.
"""

from __future__ import annotations

import json
import time
import urllib.request
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Callable

BASE = "https://www.twse.com.tw/rwd/zh"
DAY = BASE + "/fund/BFI82U?type=day&dayDate={d}&response=json"
MONTH = BASE + "/fund/BFI82U?type=month&monthDate={m}01&response=json"
CLOSES = BASE + "/afterTrading/FMTQIK?date={m}01&response=json"
PAGE = "https://www.twse.com.tw/zh/trading/foreign/bfi82u.html"
STORE = Path(__file__).resolve().parents[1] / "config" / "tw_investor_flows_v1.json"
PAUSE = 3.0
EOK = 1e8                                   # NT$ -> 억 대만달러
WHO = (("foreign", "외국인"), ("trust", "투신"), ("dealer", "자영상"))

Fetch = Callable[[str], Any]


def fetch_json(url: str, pause: float = PAUSE) -> Any:
    time.sleep(pause)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=40) as r:
        raw = r.read().decode("utf-8", "replace")
    if not raw.lstrip().startswith("{"):
        raise ValueError(f"TWSE answered HTML, not JSON: {url}")
    return json.loads(raw)


def _num(s: str) -> float:
    return float(str(s).replace(",", ""))


def parse_flows(doc: dict[str, Any]) -> dict[str, float] | None:
    """Net buying (NT$) by group from a BFI82U answer; None when the exchange has no data (holiday)."""
    if doc.get("stat") != "OK" or not doc.get("data"):
        return None
    out = {"foreign": 0.0, "trust": 0.0, "dealer": 0.0}
    seen = set()
    for row in doc["data"]:
        name, net = row[0], _num(row[-1])
        if name.startswith("合計"):
            continue
        if "外資" in name:                       # 外資及陸資(不含外資自營商) + 外資自營商
            out["foreign"] += net; seen.add("foreign")
        elif "投信" in name:
            out["trust"] += net; seen.add("trust")
        elif "自營商" in name:                    # 自行買賣 + 避險 (or one 自營商 row in older reports)
            out["dealer"] += net; seen.add("dealer")
    if "foreign" not in seen:
        raise ValueError("BFI82U: no foreign-investor row")
    return out


def roc_date(s: str) -> str:
    """'115/11/02' (Republic of China calendar) -> '2026-11-02'."""
    y, m, d = (int(x) for x in s.strip().split("/"))
    return f"{y + 1911:04d}-{m:02d}-{d:02d}"


def parse_closes(doc: dict[str, Any]) -> dict[str, float]:
    if doc.get("stat") != "OK":
        return {}
    i = next(j for j, f in enumerate(doc["fields"]) if "加權股價指數" in f)
    return {roc_date(r[0]): _num(r[i]) for r in doc.get("data") or []}


def _months(first: str, last: str) -> list[str]:
    y, m = int(first[:4]), int(first[5:7])
    out = []
    while f"{y:04d}-{m:02d}" <= last:
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def load() -> dict[str, Any]:
    if STORE.exists():
        return json.loads(STORE.read_text(encoding="utf-8"))
    return {"months": {}, "days": {}}


def save(store: dict[str, Any]) -> None:
    store["months"] = dict(sorted(store["months"].items()))
    store["days"] = dict(sorted(store["days"].items()))
    STORE.write_text(json.dumps(store, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def update(store: dict[str, Any], today: date, *, months_from: str = "2016-01", days_from: str | None = None,
           fetch: Fetch = fetch_json, max_requests: int = 600) -> dict[str, int]:
    """Fill what is missing. Monthly sums: every month not stored, plus the last two (still moving).
    Daily: every trading day (from FMTQIK) since days_from (default: a year back) not stored."""
    cur = today.strftime("%Y-%m")
    prev = (today.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
    n = {"months": 0, "days": 0, "requests": 0}

    def get(url: str) -> Any:
        if n["requests"] >= max_requests:
            raise TimeoutError("request budget used up")
        n["requests"] += 1
        return fetch(url)

    try:
        for m in _months(months_from, cur):
            if m in store["months"] and m not in (cur, prev):
                continue
            flows = parse_flows(get(MONTH.format(m=m.replace("-", ""))))
            if flows:
                store["months"][m] = {k: round(v / EOK, 2) for k, v in flows.items()}
                n["months"] += 1
        start = days_from or (today - timedelta(days=366)).isoformat()
        for m in _months(start[:7], cur):
            if m < prev and store.get("complete_months", {}).get(m):
                continue
            closes = parse_closes(get(CLOSES.format(m=m.replace("-", ""))))
            for d, close in sorted(closes.items()):
                if d < start or d > today.isoformat():
                    continue
                row = store["days"].get(d)
                if row and row.get("close") == close:
                    continue
                if not row:
                    flows = parse_flows(get(DAY.format(d=d.replace("-", ""))))
                    if not flows:
                        continue
                    row = {k: round(v / EOK, 2) for k, v in flows.items()}
                    n["days"] += 1
                row["close"] = close
                store["days"][d] = row
            if m < prev and closes:
                store.setdefault("complete_months", {})[m] = True
    except TimeoutError:
        pass                                    # the rest comes on the next run
    return n


# ---------------------------------------------------------------- cards

def foreign_points(store: dict[str, Any], today: date) -> list[tuple[str, float]]:
    """Completed months only: a month two days old would be the card's headline otherwise."""
    cur = today.strftime("%Y-%m")
    return [(f"{m}-01", v["foreign"]) for m, v in sorted(store["months"].items()) if m < cur]


def month_to_date(store: dict[str, Any], today: date) -> str | None:
    cur = today.strftime("%Y-%m")
    v = store["months"].get(cur)
    days = [d for d in store["days"] if d.startswith(cur)]
    if not v:
        return None
    return (f" 이번 달({cur}, 거래일 {len(days)}일) 외국인 {v['foreign']:+,.0f}억 · 투신 {v['trust']:+,.0f}억 · "
            f"자영상 {v['dealer']:+,.0f}억(진행 중, '주체별' 탭 마지막 막대).")


def flows_panel(store: dict[str, Any], months: int = 60) -> dict[str, Any] | None:
    ms = sorted(store["months"])[-months:]
    if not ms:
        return None
    return {"id": "tw_flows_by_investor", "label": "주체별", "type": "bars", "unit": "억 대만달러", "compare_ko": "직전 달",
            "dates": [f"{m[2:4]}.{int(m[5:7])}" for m in ms],
            "series": [{"label": ko, "values": [store["months"][m].get(k) for m in ms]} for k, ko in WHO],
            "note_ko": "대만증권거래소 상장시장(TWSE) 3대 법인 월간 순매수(억 대만달러). 외국인 = 외국·중국 투자자(외국계 자영상 포함), "
                       "투신 = 국내 자산운용, 자영상 = 증권사 자기매매(헤지 포함). 장외(TPEx) 시장은 빠집니다. TWSE BFI82U."}


def level_panel(store: dict[str, Any], step: float = 1000.0, days: int = 250) -> dict[str, Any] | None:
    """Each day's net buying in the band of that day's TAIEX close, summed per band."""
    rows = [(d, v) for d, v in sorted(store["days"].items()) if v.get("close")][-days:]
    if len(rows) < 20:
        return None
    bands: dict[int, dict[str, float]] = {}
    for _, v in rows:
        b = int(v["close"] // step)
        acc = bands.setdefault(b, {"n": 0, **{k: 0.0 for k, _ in WHO}})
        acc["n"] += 1
        for k, _ in WHO:
            acc[k] += v.get(k) or 0.0
    keys = list(range(min(bands), max(bands) + 1))
    lab = lambda b: f"{b * step / 1000:,.0f}k"            # noqa: E731
    last_d, last = rows[-1]
    cur = int(last["close"] // step)
    top = max(((k, ko, b) for b in bands for k, ko in WHO), key=lambda t: abs(bands[t[2]][t[0]]))
    return {"id": "tw_price_levels", "label": "가격대별 수급", "type": "bars", "unit": "억 대만달러",
            "legend_index": keys.index(cur) if cur in keys else None,
            "view_title_ko": f"{rows[0][0]}~{last_d} · 범례 = 지금 가권이 있는 {lab(cur)} 구간 합계",
            "dates": [lab(b) for b in keys],
            "series": [{"label": ko, "values": [round(bands[b][k], 0) if b in bands else None for b in keys]} for k, ko in WHO],
            "note_ko": f"{rows[0][0]}~{last_d} 거래일 {len(rows)}일. 그날 가권 종가가 속한 {step:,.0f}포인트 구간에 그날 3대 법인 순매수를 더했습니다"
                       f"(억 대만달러, 가로축 = 구간 하단). 지금 가권 {last['close']:,.0f}은 {lab(cur)} 구간. "
                       f"가장 큰 칸은 {lab(top[2])} 구간 {top[1]} {bands[top[2]][top[0]]:+,.0f}억"
                       f"({bands[top[2]]['n']}일). 상장시장(TWSE)만, 장외(TPEx) 제외. 대만증권거래소 BFI82U·FMTQIK."}
