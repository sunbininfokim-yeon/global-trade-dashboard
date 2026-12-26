"""미국 10-K 본문 표에서 회사가 밝힌 운영 지표(판매량·생산량·판매단가·단위원가 등)를 읽는다.

이 값들은 XBRL 태그가 없어 표를 직접 읽는다. 해석을 줄이려고 다음 표만 쓴다.
  A) 제목 줄에 당기·전기 연도가 내림차순으로 한 번만 나오는 표: 행마다 연도별 값.
  B) 제목 줄이 '당기 한 해'이고 열이 사업부문인 표 (Peabody 의 톤당 매출·원가): 부문별 값.
행 이름과 단위는 원문 그대로 남긴다. 숫자 개수가 연도 수와 맞지 않는 행은 버린다. 업종별 낱말만 있고 회사 규칙은 없다.
석유·소매는 시험에서 매장량 변동표 같은 엉뚱한 표가 걸려(OXY) 넣지 않았다. 새 업종은 원문 대조를 한 뒤에 더한다.
"""
from __future__ import annotations

import re
from html.parser import HTMLParser

PROFILES = {
    "us_mining": [
        ("unit_cost", "단위 원가", r"unit net cash (\(credits\) )?costs?|cash costs? per (pound|ounce|ton)|costs? per ton|costs applicable to sales per|all-in sustaining costs? per"),
        ("price", "평균 판매단가", r"average realized (\w+ )?price|(revenues?|sales) per ton|average (sales|selling) price"),
        ("volume", "판매량·생산량", r"^(production|sales|sold|produced)\b|tons? (sold|produced)|(sales|production|sold|produced) \((in )?(millions|thousands)"),
    ],
    "us_airline": [
        ("volume", "수송 실적", r"(available seat miles|revenue passenger miles)"),
        ("load", "탑승률", r"(passenger )?load factor"),
        ("price", "좌석·마일당 수익", r"\b(prasm|trasm|passenger revenue per available seat mile|total revenue per available seat mile|(passenger mile )?yield)\b"),
        ("unit_cost", "좌석·마일당 비용", r"\bcasm|(operating )?(cost|expense) per available seat mile"),
    ],
}
MONEY_TABLE = re.compile(r"^(net )?(cash provided|income|earnings)", re.I)
SEGMENT_HEAD = re.compile(r"^(?:for the )?(?:fiscal )?years? ended [a-z]+ \d{1,2}, ?(\d{4})$", re.I)
_NUM = re.compile(r"^\(?-?\$?\s*\d[\d,]*(?:\.\d+)?\)?$")


class _Tables(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.stack, self.text, self.hidden = [], [], "", 0

    def handle_starttag(self, tag, attrs):
        if tag == "ix:header":
            self.hidden += 1
        elif tag == "table":
            self.stack.append({"rows": [], "caption": self.text[-400:]})
        elif tag == "tr" and self.stack:
            self.stack[-1]["rows"].append([])
        elif tag in ("td", "th") and self.stack and self.stack[-1]["rows"]:
            self.stack[-1]["rows"][-1].append("")

    def handle_endtag(self, tag):
        if tag == "ix:header":
            self.hidden -= 1
        elif tag == "table" and self.stack:
            t = self.stack.pop()
            if not self.stack:
                self.out.append(t)
                self.text = ""

    def handle_data(self, data):
        if self.hidden:
            return
        if self.stack and self.stack[-1]["rows"] and self.stack[-1]["rows"][-1]:
            self.stack[-1]["rows"][-1][-1] += data
        elif not self.stack:
            self.text = (self.text + data)[-800:]


def _clean(cell):
    return re.sub(r"\s+", " ", re.sub(r"[\u200b\ufeff]", "", cell.replace("\xa0", " "))).strip()


def tables(html: str) -> list[dict]:
    p = _Tables()
    p.feed(html)
    out = []
    for t in p.out:
        rows = []
        for r in t["rows"]:
            cells = [c for c in map(_clean, r) if c and c not in ("$", "%", ")", "—%")]
            if cells:
                rows.append(cells)
        if rows:
            out.append({"rows": rows, "caption": _clean(t["caption"])})
    return out


def _number(cell):
    c = cell.replace("$", "").replace("%", "").replace("¢", "").replace(" ", "")
    if c in ("—", "–", "-"):
        return 0.0
    if not _NUM.match(c + (")" if c.startswith("(") and not c.endswith(")") else "")):
        return None
    neg = c.startswith("(") or c.startswith("-")
    v = float(re.sub(r"[^\d.]", "", c))
    return -v if neg else v


def _numbers(cells):
    """숫자 칸들. 각주 문자(a, b, (1))는 건너뛰고, 다른 글자가 섞이면 None."""
    out = []
    for c in cells:
        if re.fullmatch(r"\(?[a-z]{1,2}\)?(,\s*[a-z])*|\*+|cents|pts?\.?|N/?[AM]", c, re.I):
            continue
        v = _number(c)
        if v is None:
            return None
        out.append(v)
    return out


def _label(text):
    text = re.sub(r"\s*(\(\d{1,2}\)|\([a-z]\))+\s*(?=$|[:,])", "", text).strip(" :")
    return re.sub(r"(?<=\b(?:pound|ounce))[a-e](?:,\s?[a-e])*$", "", text)


def _unit(*texts):
    for t in texts:
        m = re.search(r"\(((?:in )?(?:millions?|thousands?|billions?|000)[^()]*|[^()]*per [^()]*|(?:pounds|ounces|tons|MBbld?|MMcfd|MBoed|cents)[^()]*)\)", t or "", re.I)
        if m:
            return m.group(1)
    m = next((m for t in texts if (m := re.search(r"\bper (pound|ounce|ton|boe|bbl|barrel|mcf|available seat mile|square foot)", t or "", re.I))), None)
    return m.group(0) if m else None


def _by_year(table, fy, patterns):
    """표 A: 행 목록 또는 None."""
    head = None
    for i, r in enumerate(table["rows"][:5]):
        years = [int(m.group(1)) for c in r if (m := re.fullmatch(r"(?:fiscal |FY ?)?(20\d\d)(?:\s*\(?[a-z0-9]?\)?)?", c, re.I))]
        if len(years) >= 2:
            head = (i, years)
            break
    if not head or head[1][0] != fy or any(a - b != 1 for a, b in zip(head[1], head[1][1:])):
        return None
    n, section, out = len(head[1]), None, []
    for r in table["rows"][head[0] + 1:]:
        label, nums = _label(r[0]), _numbers(r[1:])
        if nums is not None and not nums:
            section = label
            continue
        if nums is None or len(nums) < n or MONEY_TABLE.search(label):
            continue
        for cat, _, pat in patterns:
            if re.search(pat, label, re.I):
                per = re.search(r"\bper (pound|ounce|ton)\b", label, re.I) if cat in ("price", "unit_cost") else None
                unit = per.group(0).lower() if per else _unit(label, section)
                if cat == "volume" and re.fullmatch(r"(production|sales|sold|produced)", label, re.I) and not unit:
                    break           # 단위를 모르는 'Sales' 는 매출액일 수 있다
                out.append({"category": cat, "section": section if not _unit(label) or _unit(section) else None, "label": label, "unit": unit,
                            "values": {str(y): v for y, v in zip(head[1][:3], nums)}})
                break
    return out


def _by_segment(table, fy, patterns):
    """표 B: {'columns': [...], 'rows': [...]} 또는 None."""
    rows = table["rows"]
    at = next((i for i, r in enumerate(rows[:3]) if len(r) == 1 and (m := SEGMENT_HEAD.match(r[0])) and int(m.group(1)) == fy), None)
    if at is None or len(rows) < at + 3:
        return None
    cols = rows[at + 1]
    if len(cols) < 2 or any(_number(c) is not None for c in cols):
        return None
    out = []
    for r in rows[at + 2:]:
        nums = _numbers(r[1:])
        if not nums or len(nums) != len(cols):
            continue
        cat = next((c for c, _, pat in patterns if re.search(pat, _label(r[0]), re.I)), None)
        if cat:
            out.append({"category": cat, "label": _label(r[0]), "unit": _unit(r[0]), "values": nums})
    return {"columns": cols, "rows": out} if len(out) >= 2 else None


def sec_operating(html: str, profile_id: str, fiscal_year: int) -> dict | None:
    patterns = PROFILES.get(profile_id)
    if not patterns:
        return None
    best, segments = None, None
    for t in tables(html):
        rows = _by_year(t, fiscal_year, patterns)
        if rows:
            cats = {r["category"] for r in rows}
            # 회사 전체 표가 부문별 표보다 앞에 나온다: 종류가 더 많을 때만 뒤의 표로 바꾼다
            if best is None or len(cats) > len(best[0]):
                best = (cats, rows)
        if segments is None:
            segments = _by_segment(t, fiscal_year, patterns)
    if (not best or len(best[1]) < 2) and not segments:
        return None
    names = {c: n for c, n, _ in patterns}
    return {"fiscal_year": fiscal_year, "categories": names, "rows": (best[1][:16] if best and len(best[1]) >= 2 else None), "by_segment": segments,
            "source": "SEC 10-K 본문 표 (행 이름·단위는 원문 그대로)"}
