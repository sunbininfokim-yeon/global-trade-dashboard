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

Per day, for the market-microstructure price-level chart (public/data/tw_price_levels_v1.json), also:
    MI_MARGN  信用交易統計     margin loan balance (融資金額, NT$) and short balance (融券, lots)
    MI_QFIIS  外資持股統計     foreign shares held, stock by stock      } foreign holding ratio of listed common
    MI_INDEX  每日收盤行情     closing price, stock by stock            } stocks, weighted by market value
The exchange's own sector table (MI_QFIIS_cat) counts shares, not value, which would let thousands of small
names outweigh TSMC; the ratio here is sum(foreign shares x close) / sum(issued shares x close).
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
MARGIN = BASE + "/marginTrading/MI_MARGN?date={d}&selectType=MS&response=json"
QFIIS = BASE + "/fund/MI_QFIIS?date={d}&selectType=ALLBUT0999&response=json"
PRICES = BASE + "/afterTrading/MI_INDEX?date={d}&type=ALLBUT0999&response=json"
PAGE = "https://www.twse.com.tw/zh/trading/foreign/bfi82u.html"
PUBLIC = Path(__file__).resolve().parents[3] / "public" / "data" / "tw_price_levels_v1.json"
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


# ---------------------------------------------------------------- per-day extras (price-level chart overlays)

def _tables(doc: dict[str, Any]) -> list[dict[str, Any]]:
    return doc.get("tables") or [doc]


def parse_margin(doc: dict[str, Any]) -> dict[str, float] | None:
    if doc.get("stat") != "OK":
        return None
    rows = {r[0]: r for t in _tables(doc) for r in (t.get("data") or []) if r}
    loan, short = rows.get("融資金額(仟元)"), rows.get("融券(交易單位)")
    if not loan:
        raise ValueError("MI_MARGN: no 融資金額 row")
    return {"margin_loan_eok": round(_num(loan[-1]) * 1000 / EOK, 1),
            "short_lots": _num(short[-1]) if short else None}


def _common(code: str) -> bool:
    return len(code) == 4 and code.isdigit() and not code.startswith("0")       # 00xx = ETFs


def foreign_hold_pct(qfiis: dict[str, Any], prices: dict[str, Any]) -> float | None:
    """Market-value weighted foreign holding ratio of listed common stocks, %."""
    if qfiis.get("stat") != "OK" or prices.get("stat") != "OK":
        return None
    close: dict[str, float] = {}
    for t in _tables(prices):
        f = t.get("fields") or []
        if "收盤價" not in f or "證券代號" not in f:
            continue
        ic, ip = f.index("證券代號"), f.index("收盤價")
        for r in t.get("data") or []:
            try:
                close[str(r[ic]).strip()] = _num(r[ip])
            except (ValueError, IndexError):
                continue                                   # '--': no trade that day
    num = den = 0.0
    for t in _tables(qfiis):
        f = t.get("fields") or []
        if "發行股數" not in f:
            continue
        ic, iss, held = f.index("證券代號"), f.index("發行股數"), f.index("全體外資及陸資持有股數")
        for r in t.get("data") or []:
            code = str(r[ic]).strip()
            px = close.get(code)
            if not px or not _common(code):
                continue
            num += _num(r[held]) * px
            den += _num(r[iss]) * px
    return round(num / den * 100, 3) if den else None


def update_extras(store: dict[str, Any], *, fetch: Fetch = fetch_json, max_requests: int = 60) -> int:
    """Margin and foreign holding for stored days that lack them, newest first. Returns requests made."""
    n = 0
    for d in sorted(store["days"], reverse=True):
        row = store["days"][d]
        ymd = d.replace("-", "")
        try:
            if "margin_loan_eok" not in row:
                if n >= max_requests:
                    break
                n += 1
                row.update(parse_margin(fetch(MARGIN.format(d=ymd))) or {"margin_loan_eok": None})
            if "foreign_hold_pct" not in row:
                if n + 2 > max_requests:
                    break
                n += 2
                row["foreign_hold_pct"] = foreign_hold_pct(fetch(QFIIS.format(d=ymd)), fetch(PRICES.format(d=ymd)))
        except (OSError, ValueError) as exc:
            print(f"  TWSE extras {d}: {exc}")
            break
    return n


def quarterly_expiries(dates: list[str]) -> list[str]:
    """TAIFEX index futures/options settle on the third Wednesday of the month (the trading day before it when
    that is a holiday); the March/June/September/December ones are the quarterly expiries."""
    out = []
    for ym in sorted({d[:7] for d in dates if int(d[5:7]) in (3, 6, 9, 12)}):
        first = date(int(ym[:4]), int(ym[5:7]), 1)
        wed = first + timedelta(days=(2 - first.weekday()) % 7 + 14)
        cand = [d for d in dates if d[:7] == ym and d <= wed.isoformat()]
        if cand and dates[-1] >= wed.isoformat():
            out.append(cand[-1])
    return out


def publish(store: dict[str, Any], days: int = 250) -> dict[str, Any] | None:
    rows = [(d, v) for d, v in sorted(store["days"].items()) if v.get("close")][-days:]
    if len(rows) < 20:
        return None
    first, last = rows[0][0], rows[-1][0]
    doc = {
        "schema": "tw-index-investor-levels-v1", "quality": "observed", "market": "TWSE",
        "label_ko": "대만 가권", "unit": "억 대만달러 (시장 전체 순매수)", "step": 1000.0,
        "investors": [{"key": k, "ko": ko} for k, ko in WHO],
        "method_ko": "실측 가권 종가(TWSE FMTQIK) 레벨(1,000pt)에 실측 3대 법인 순매수(TWSE BFI82U, 억 대만달러)를 귀속.",
        "scope_ko": "대만증권거래소 상장시장(TWSE) 3대 법인 순매수. 장외(TPEx) 제외. 개인 순매수는 거래소가 따로 내지 않아 없습니다 "
                    "(3대 법인 합계의 반대편에 개인·기타가 있습니다).",
        "foreign_hold_note_ko": "외국인 보유율 = 상장 보통주(ETF 제외) 전체의 외국인 보유 주식 x 종가 / 발행 주식 x 종가 (TWSE MI_QFIIS · MI_INDEX).",
        "credit_note_ko": "융자(신용매수) 잔액은 억 대만달러, 융권(신용매도) 잔액은 거래 단위(1,000주) 수. TWSE MI_MARGN, 시장 전체.",
        "source": ["https://www.twse.com.tw/zh/trading/foreign/bfi82u.html", "https://www.twse.com.tw/zh/trading/historical/fmtqik.html",
                   "https://www.twse.com.tw/zh/trading/margin/mi-margn.html", "https://www.twse.com.tw/zh/trading/foreign/mi-qfiis.html"],
        "n_days": len(rows), "date_start": first, "date_end": last, "flow_date_end": last,
        "quarterly_expiries": quarterly_expiries([d for d, _ in rows]),
        "days": [{"date": d, "close": v["close"], **{k: v.get(k) for k, _ in WHO},
                  "foreign_hold_pct": v.get("foreign_hold_pct")} for d, v in rows],
        "credit": [{"date": d, "margin_loan_eok": v.get("margin_loan_eok"), "short_lots": v.get("short_lots")}
                   for d, v in rows if v.get("margin_loan_eok") is not None],
    }
    return doc
