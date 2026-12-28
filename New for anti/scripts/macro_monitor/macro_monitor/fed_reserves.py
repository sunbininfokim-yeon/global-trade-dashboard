"""Reserve management purchases (RMP) and how ample reserves are: tabs for the bank-reserves card.

  rmp          planned RMP and reinvestment purchases per monthly period, from the operation-period table on the
               New York Fed's Treasury operational-details page, against the bill purchases actually accepted
               (markets.newyorkfed.org results API). The table states the split; the results do not.
  ratio        reserves (FRED WRESBAL) over all commercial banks' assets (FRED TLAACBW027SBOG, H.8), weekly.
  demand       that ratio against EFFR - IORB, one dot per week: the observed counterpart of the textbook
               reserve-demand curve. No curve is fitted or drawn.
  elasticity   the New York Fed's own reserve-demand-elasticity estimate (its download file), median and 68% band.
  sfos         the Board/New York Fed Senior Financial Officer Survey, from config/sfos_v1.json (read by hand twice
               a year; the PDF's tables are not parsed).

The 12-13% and 8-10% marks come from New York Fed staff report 1019. They are one paper's estimates, not an official
line, and the tabs say so. The survey's LCLOR is never drawn as a level: it publishes size buckets, no system total.
Keyless.
"""

from __future__ import annotations

import html as _html
import io
import json
import re
import subprocess
from datetime import date, datetime
from typing import Any

Points = list[tuple[str, float]]

SCHEDULE = ("https://www.newyorkfed.org/markets/domestic-market-operations/monetary-policy-implementation/"
            "treasury-securities/treasury-securities-operational-details")
RESULTS = "https://markets.newyorkfed.org/api/tsy/all/results/summary/search.json?startDate={a}&endDate={b}"
RDE_PAGE = "https://www.newyorkfed.org/research/reserve-demand-elasticity"
RDE_FILE = "https://www.newyorkfed.org/medialibrary/Research/Interactives/Data/elasticity/download-data"
SR1019 = "https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr1019.pdf"


def _curl(url: str, timeout: int = 60) -> bytes:
    proc = subprocess.run(["curl", "-sS", "-f", "-L", "-m", str(timeout), "-A", "macro-monitor/1.0", url],
                          capture_output=True, check=False)
    if proc.returncode != 0 or not proc.stdout:
        raise RuntimeError(f"{url[:90]}: curl rc={proc.returncode}")
    return proc.stdout


# --- RMP -------------------------------------------------------------------------------------------------------

_ROW = re.compile(r"(\d{1,2}/\d{1,2}/\d{4})\s*-\s*(\d{1,2}/\d{1,2}/\d{4})\s*(The Desk plans to.{0,400}?monthly period\.)")
_AMT = r"\$\s?([\d.]+)\s*billion"


def parse_schedule(page: str) -> list[dict[str, Any]]:
    """Operation periods, oldest first: planned reinvestment and RMP in $bn. A row whose sentence names neither
    (2019's plain 'Treasury securities' reinvestments) is dropped; one that names RMP but cannot be read raises."""
    text = re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", page)))
    iso = lambda s: datetime.strptime(s, "%m/%d/%Y").date().isoformat()  # noqa: E731
    out: dict[str, dict[str, Any]] = {}
    for a, b, s in _ROW.findall(text):
        if "reserve management" not in s:
            continue
        reinv = re.search(_AMT + r" in reinvestment", s)
        rmp = re.search(_AMT + r" in reserve management", s)
        if not rmp and not re.search(r"\bno reserve management", s):
            raise ValueError(f"RMP schedule wording changed: {s[:160]}")
        out[iso(a)] = {"start": iso(a), "end": iso(b), "rmp_bn": float(rmp.group(1)) if rmp else 0.0,
                       "reinvest_bn": float(reinv.group(1)) if reinv else 0.0}
    if not out:
        raise ValueError("RMP schedule: no operation periods found")
    return [out[k] for k in sorted(out)]


def bill_purchases(doc: dict[str, Any]) -> list[tuple[str, float, float]]:
    """(operation date, accepted $bn, submitted $bn) of outright bill purchases, oldest first."""
    rows = [(x["operationDate"], float(x["totalParAmtAccepted"] or 0) / 1e9, float(x["totalParAmtSubmitted"] or 0) / 1e9)
            for x in doc["treasury"]["auctions"]
            if x.get("operationType") == "Outright Bill Purchase" and x.get("auctionStatus") == "Results"]
    return sorted(rows)


def rmp_panel(periods: list[dict[str, Any]], ops: list[tuple[str, float, float]], today: str) -> dict[str, Any]:
    actual: list[float | None] = []
    for p in periods:
        done = [a for d, a, _ in ops if p["start"] <= d <= p["end"]]
        actual.append(round(sum(done), 2) if done and p["end"] < today else None)      # only a finished period compares
    cur = next((p for p in reversed(periods) if p["start"] <= today), periods[-1])
    done = [(d, a) for d, a, _ in ops if cur["start"] <= d <= cur["end"]]
    plan = cur["rmp_bn"] + cur["reinvest_bn"]
    md = lambda s: f"{int(s[5:7])}/{int(s[8:10])}"  # noqa: E731
    now = (f"이번 기간({md(cur['start'])}~{md(cur['end'])})은 RMP {cur['rmp_bn'] * 10:.0f}억 + 재투자 "
           f"{cur['reinvest_bn'] * 10:.0f}억 달러 계획")
    if done and cur["end"] >= today:
        now += f", {md(done[-1][0])}까지 {sum(a for _, a in done) * 10:.0f}억 달러 낙찰({sum(a for _, a in done) / plan * 100:.0f}%)"
    return {
        "id": "rmp", "label": "RMP", "type": "stack", "unit": "십억 달러",
        "view_title_ko": "운영 기간별 단기국채 매입 계획 (막대) · 실제 낙찰 (선)",
        "dates": [p["start"][2:7].replace("-", ".") for p in periods],
        "series": [{"label": "준비금 관리 매입(RMP)", "values": [p["rmp_bn"] for p in periods]},
                   {"label": "MBS 등 상환금 재투자", "values": [p["reinvest_bn"] for p in periods]}],
        "line": {"label": "실제 낙찰(완료된 기간)", "values": actual},
        "periods": periods, "asof": ops[-1][0] if ops else None, "source_url": SCHEDULE,
        "note_ko": (f"{now}입니다. RMP는 은행 준비금을 '충분한' 범위로 유지하려고 연준이 단기국채를 사들이는 것이고, 재투자는 "
                    "상환금을 다시 넣는 것이라 대차대조표를 늘리지 않습니다. 가로축은 기간 시작월이며, 2020년 봄과 2025년 12월 "
                    "사이에는 RMP가 없어 이어 붙였습니다. 2020년 3월 기간은 코로나 대규모 매입으로 대체됐습니다. 2019~20년 "
                    "재투자에는 단기국채 외 국채도 있어 실제 낙찰은 2025년 이후만 표시합니다. 출처: 뉴욕 연은 운영 일정·입찰 결과."),
    }


def fetch_rmp(today: str) -> dict[str, Any]:
    periods = parse_schedule(_curl(SCHEDULE).decode("utf-8", "replace"))
    ops = bill_purchases(json.loads(_curl(RESULTS.format(a="2025-12-01", b=today))))
    return rmp_panel(periods, ops, today)


# --- How ample -------------------------------------------------------------------------------------------------

def reserves_ratio(reserves_mn: Points, assets_bn: Points) -> Points:
    """Reserves as % of bank assets on the Wednesdays both report (H.8 trails H.4.1 by about a week)."""
    a = dict(assets_bn)
    return [(d, round(v / 1000 / a[d] * 100, 3)) for d, v in reserves_mn if d in a and a[d]]


def weekly_spread(rate: Points, iorb: Points, weeks: list[str]) -> dict[str, float]:
    """Mean rate - IORB in bp over the 7 days ending on each date of `weeks`."""
    base = dict(iorb)
    daily = [(date.fromisoformat(d), (v - base[d]) * 100) for d, v in rate if d in base]
    out = {}
    for w in weeks:
        end = date.fromisoformat(w)
        xs = [v for d, v in daily if 0 <= (end - d).days < 7]
        if xs:
            out[w] = round(sum(xs) / len(xs), 2)
    return out


_BANDS = "뉴욕 연은 연구(Staff Report 1019)의 추정으로, 준비금이 은행 자산의 12~13% 아래면 '풍부'에서 '충분'으로, 8~10%면 부족에 가까워집니다. 공식 기준선은 아닙니다."


def ratio_panel(ratio: Points, start: str = "2018-01-01") -> dict[str, Any]:
    pts = [p for p in ratio if p[0] >= start]
    return {"id": "reserves_ratio", "label": "은행자산 대비", "type": "lines", "unit": "%", "compare_ko": "직전 주",
            "dates": [d for d, _ in pts], "series": [{"label": "준비금 ÷ 은행 총자산", "values": [round(v, 2) for _, v in pts]}],
            "refs": [{"value": 12, "label": "12% 풍부→충분"}, {"value": 10, "label": "10% 부족 근접"}],
            "asof": pts[-1][0], "source_url": SR1019,
            "note_ko": f"준비금 절대액보다 은행 덩치에 견준 비율이 넉넉함을 더 잘 보여 줍니다. {_BANDS} 출처: 연준 H.4.1·H.8(FRED)."}


def demand_panel(ratio: Points, effr: dict[str, float]) -> dict[str, Any] | None:
    pts = [{"x": round(v, 2), "y": effr[d], "date": d} for d, v in ratio if d in effr]
    if not pts:
        return None
    return {"id": "reserve_demand", "label": "수요곡선", "type": "scatter", "x_unit": "%", "unit": "bp",
            "x_label": "준비금 ÷ 은행 총자산 (%)", "y_label": "EFFR − IORB (bp)", "points": pts, "asof": pts[-1]["date"],
            "xrefs": [{"value": 12, "label": "12%"}, {"value": 10, "label": "10%"}], "source_url": SR1019,
            "note_ko": ("점 하나가 한 주입니다. 준비금이 넉넉하면 비율이 변해도 금리차가 거의 안 움직이고(오른쪽 평평한 구간), 모자라기 "
                        "시작하면 왼쪽으로 갈수록 금리차가 올라갑니다. 실제 관측값만 찍었고 곡선은 그리지 않았습니다. 은행의 준비금 수요 "
                        f"자체가 바뀌면 점들이 통째로 옮겨 갑니다. {_BANDS}")}


def parse_rde(blob: bytes) -> list[tuple[str, float, float, float]]:
    """(date, median, 16th, 84th percentile) from the New York Fed's download file."""
    import openpyxl
    ws = openpyxl.load_workbook(io.BytesIO(blob), read_only=True, data_only=True)["chart data"]
    head, out = None, []
    for row in ws.iter_rows(values_only=True):
        cells = list(row)
        if head is None:
            if any(str(c).strip() == "Date" for c in cells if c is not None):
                names = [str(c or "") for c in cells]
                find = lambda key: next(i for i, n in enumerate(names) if key in n)  # noqa: E731
                head = (names.index("Date"), find("- 50th"), find("- 16th"), find("- 84th"))
            continue
        d, *vals = (cells[i] for i in head)
        if d is None or any(not isinstance(v, (int, float)) for v in vals):
            continue
        out.append((d.date().isoformat() if isinstance(d, datetime) else str(d)[:10], *map(float, vals)))
    if not out:
        raise ValueError("reserve demand elasticity file: no rows")
    return sorted(out)


def elasticity_panel(rows: list[tuple[str, float, float, float]], start: str = "2018-01-01") -> dict[str, Any]:
    rs = [r for r in rows if r[0] >= start]
    return {"id": "reserve_elasticity", "label": "탄력성", "type": "lines", "unit": "", "compare_ko": "직전 추정",
            "dates": [r[0] for r in rs],
            "series": [{"label": "수요 탄력성(중앙값)", "values": [round(r[1], 2) for r in rs]},
                       {"label": "68% 구간 하단", "values": [round(r[2], 2) for r in rs]},
                       {"label": "68% 구간 상단", "values": [round(r[3], 2) for r in rs]}],
            "refs": [{"value": 0, "label": "0 = 넉넉"}], "asof": rs[-1][0], "source_url": RDE_PAGE,
            "note_ko": ("준비금이 은행 자산의 1%만큼 늘 때 EFFR−IORB가 몇 bp 움직이는지를 뉴욕 연은이 직접 추정한 값입니다. 0에 가까우면 "
                        "준비금이 넉넉하고, 뚜렷한 음수로 내려가면 모자라기 시작한 것입니다. 매월 갱신됩니다.")}


# --- Survey ----------------------------------------------------------------------------------------------------

def sfos_panel(doc: dict[str, Any]) -> dict[str, Any]:
    waves = doc["lclor"]["waves"]
    sens = doc["sensitivity"]
    note = (f"{doc['label_ko']}: 은행 {doc['n_banks']}곳 응답(미국계 {doc['n_domestic']}·외국계 {doc['n_foreign']}), 은행 전체 준비금의 약 4분의 3을 "
            "보유. LCLOR은 은행이 '이 아래로는 불편하다'고 답한 준비금 하한입니다. 연준은 은행별 구간만 공개하고 시스템 전체 합계는 주지 않아, "
            f"준비금 총액과 바로 견줄 하한선은 그리지 않았습니다. {doc['finding_ko']}")
    return {"id": "sfos", "label": "은행 설문", "type": "charts", "asof": doc["survey_end"], "source_url": doc["source_url"],
            "charts": [
                {"title_ko": "LCLOR(불편해지는 준비금 하한) 규모별 은행 비중", "type": "bars", "unit": "%", "legend_index": 0,
                 "view_title_ko": "범례 숫자는 200억 달러 이상 은행 비중", "dates": doc["lclor"]["buckets"],
                 "series": [{"label": w["label"], "values": w["pct"]} for w in waves]},
                {"title_ko": "SOFR가 IORB보다 높아지면 준비금을 줄이겠다는 은행", "type": "bars", "unit": "%",
                 "legend_index": sens["spread_bp"].index(5), "view_title_ko": "범례 숫자는 SOFR−IORB +5bp일 때",
                 "dates": [f"{b:+d}bp" for b in sens["spread_bp"]],
                 "series": [{"label": "미국계", "values": sens["domestic_pct"]}, {"label": "외국계", "values": sens["foreign_pct"]}]}],
            "note_ko": note}
