"""Taiwan manufacturing PMI from the Chung-Hua Institution for Economic Research (CIER, 中華經濟研究院). Keyless.

    feed   https://www.cier.edu.tw/eco_cat/pmi-ch/feed/     one post per monthly release (1st business day)
    xlsx   'PMI-歷史資料-季節調整.xlsx', linked from each release page: the seasonally adjusted PMI and its
           components since 2012-07, plus one (not seasonally adjusted) sheet per industry.

The workbook is replaced a little after the release, so on release day it can stop a month short. The newest
month is then read from the release text ("...回跌3.9個百分點至58.6%") and kept only if the stated change
agrees with the workbook's previous month to 0.1 -- a number the text and the table both carry.
"""

from __future__ import annotations

import html
import io
import re
import time
import urllib.request
from datetime import datetime
from typing import Any
from urllib.parse import quote, urlsplit, urlunsplit

FEED = "https://www.cier.edu.tw/eco_cat/pmi-ch/feed/"
COMPONENTS = (("PMI", "제조업 PMI"), ("新增", "신규주문"), ("生產", "생산"), ("人力", "고용"),
              ("供應商", "공급자 납기"), ("存貨", "재고"), ("客戶", "고객 재고"))
INDUSTRY_KO = {"化學暨生技": "화학·바이오", "電子暨光學": "전자·광학", "食品暨紡織": "식품·섬유",
               "基礎原物料": "기초 원자재", "交通工具": "운송장비", "電力暨機械": "전력·기계"}


def get(url: str, pause: float = 1.5) -> bytes:
    time.sleep(pause)
    parts = urlsplit(url)
    url = urlunsplit(parts._replace(path=quote(parts.path, safe="/%")))      # the file names are Chinese
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def latest_release(feed_xml: str) -> dict[str, Any]:
    item = re.search(r"<item>(.*?)</item>", feed_xml, re.S)
    if not item:
        raise ValueError("CIER PMI feed has no item")
    body = item.group(1)
    title = html.unescape(re.search(r"<title>(.*?)</title>", body, re.S).group(1)).strip()
    m = re.match(r"(\d{4})年(\d{1,2})月", title)
    if not m:
        raise ValueError(f"CIER PMI title without a month: {title!r}")
    text = re.sub(r"\s+", "", html.unescape(re.sub(r"<[^>]+>", "", body)))
    return {"month": f"{m.group(1)}-{int(m.group(2)):02d}", "title": title,
            "link": html.unescape(re.search(r"<link>(.*?)</link>", body, re.S).group(1)).strip(), "text": text}


def headline_from_text(text: str) -> tuple[float, float] | None:
    """(signed change, level) of the seasonally adjusted PMI as the release's first sentence states it."""
    m = re.search(r"經季節調整後之[臺台]灣製造業(?:採購經理人指數（PMI）|PMI)[^。]*?"
                  r"(上升|攀升|回升|躍升|揚升|上揚|下跌|回跌|續跌|微跌|下滑|滑落|跌)(\d+\.\d)個百分點至(\d{2}\.\d)%", text)
    if not m:
        return None
    sign = 1 if m.group(1) in ("上升", "攀升", "回升", "躍升", "揚升", "上揚") else -1
    return sign * float(m.group(2)), float(m.group(3))


def workbook_url(page_html: str) -> str:
    m = re.search(r'href="(https://www\.cier\.edu\.tw/wp-content/uploads/[^"]*PMI-歷史資料-季節調整\.xlsx)"', page_html)
    if not m:
        raise ValueError("CIER release page has no seasonally adjusted history workbook")
    return m.group(1)


def read_workbook(raw: bytes) -> dict[str, Any]:
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    out: dict[str, Any] = {"total": {}, "industries": {}}
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        head = [str(x or "").replace("\n", "") for x in rows[1]] if len(rows) > 1 else []
        series: dict[str, dict[str, float]] = {}
        for r in rows[2:]:
            if not isinstance(r[0], datetime):
                continue
            mo = r[0].strftime("%Y-%m")
            for j, h in enumerate(head):
                if j and h and isinstance(r[j], (int, float)):
                    series.setdefault(h, {})[mo] = float(r[j])
        if not series:
            continue
        if "製造業" in (head[1] if len(head) > 1 else "") and "季調後" in ws.title:
            for key, _ in COMPONENTS:
                col = next((h for h in head[1:] if h.startswith(key) or (key == "PMI" and "PMI" in h)), None)
                if col:
                    out["total"][key] = series[col]
        else:
            name = next((ko for zh, ko in INDUSTRY_KO.items() if zh in ws.title), None)
            pmi = next((series[h] for h in head[1:] if "PMI" in h), None)
            if name and pmi:
                out["industries"][name] = pmi
    if not out["total"].get("PMI"):
        raise ValueError("CIER workbook: no seasonally adjusted manufacturing PMI sheet")
    return out


def with_release(book: dict[str, Any], rel: dict[str, Any]) -> tuple[dict[str, Any], str | None]:
    """Add the release month's headline PMI when the workbook stops a month short and the text checks out."""
    pmi = book["total"]["PMI"]
    last = max(pmi)
    if rel["month"] <= last:
        return book, None
    got = headline_from_text(rel["text"])
    if not got:
        return book, "release text: headline PMI not found"
    delta, level = got
    if abs(pmi[last] + delta - level) > 0.11:
        return book, f"release text {level} ({delta:+}) disagrees with workbook {last} {pmi[last]}"
    pmi[rel["month"]] = level
    return book, None


def fetch() -> tuple[dict[str, Any], dict[str, Any], str | None]:
    rel = latest_release(get(FEED).decode("utf-8", "replace"))
    page = get(rel["link"]).decode("utf-8", "replace")
    url = workbook_url(page)
    book, note = with_release(read_workbook(get(url)), rel)
    book["workbook_url"] = url
    return book, rel, note


# ---------------------------------------------------------------- cards

def points(book: dict[str, Any]) -> list[tuple[str, float]]:
    return [(f"{m}-01", v) for m, v in sorted(book["total"]["PMI"].items())]


def components_panel(book: dict[str, Any], months: int = 60) -> dict[str, Any]:
    ms = sorted(book["total"]["PMI"])[-months:]
    return {"id": "tw_pmi_components", "label": "구성 지수", "type": "lines", "unit": "", "compare_ko": "직전 달",
            "dates": [f"{m[2:4]}.{int(m[5:7])}" for m in ms],
            "series": [{"label": ko, "values": [book["total"].get(k, {}).get(m) for m in ms]} for k, ko in COMPONENTS
                       if book["total"].get(k)],
            "note_ko": "계절조정 확산지수(50 위 = 확장). 대만 PMI는 신규주문·생산·고용·공급자 납기·재고 다섯 항목의 평균입니다. "
                       "공급자 납기는 높을수록 납기가 길어진 것(공급 병목). 고객 재고는 PMI에 안 들어가며 50 위면 고객사 재고가 과다. 중화경제연구원(CIER)."}


def industry_panel(book: dict[str, Any]) -> dict[str, Any] | None:
    ind = book.get("industries") or {}
    if not ind:
        return None
    last = max(max(v) for v in ind.values())
    rows = [{"label": k, "value": v[last], "sub": f"전달 {v.get(_prev(last), float('nan')):.1f}" if _prev(last) in v else ""}
            for k, v in ind.items() if last in v]
    rows.sort(key=lambda r: -r["value"])
    return {"id": "tw_pmi_industries", "label": "산업별", "type": "hbar", "unit": "", "asof": last, "rows": rows,
            "note_ko": f"{last} 산업별 PMI(계절조정 전, 50 위 = 확장). 중화경제연구원(CIER) 역사자료."}


def _prev(m: str) -> str:
    y, mo = int(m[:4]), int(m[5:7])
    return f"{y - 1}-12" if mo == 1 else f"{y}-{mo - 1:02d}"
