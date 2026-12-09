"""지분·이사: 5% 대량보유자와 보유목적, 최대주주·특수관계인, 등기이사 임기·추천인.

Sources (all OpenDART, all filed by the company or the holder itself):

* majorstock.json -- every 주식등의 대량보유상황보고서 (자본시장법 §147, filed
  with 금융위원회·거래소, not 공정위). The latest report per 보고자 is the
  current position; its body (document.xml) carries
    - 보유목적: 경영권 영향 (일반서식) / 일반투자 / 단순투자 (약식서식),
    - 보고자 및 특별관계자별 보유내역 -- each 특별관계자 and 공동보유자 with
      shares and %, which is how a 우군 shows up in a filing (한진칼: 한국산업은행
      10.58% sits inside 조원태's 31.15% as 공동보유자),
    - 주요계약 (담보·신탁·공동보유 ...).
* hyslrSttus.json -- 최대주주 및 특수관계인 (사업보고서), with 관계.
* exctvSttus.json -- 등기임원, 임기만료일.
* 주주총회소집공고 body -- 이사 후보별 추천인 (이사회 / 사외이사후보추천위원회 /
  주주제안), 분리선출 감사위원 여부, 최대주주와의 관계.

Nothing here infers an alliance that is not filed: a holder is on the
controlling side only when it is a 특수관계인 / 특별관계자 / 공동보유자 in a
filing. Everything else stays a separate bloc for the simulator.
"""
from __future__ import annotations

import datetime as dt
import html
import re

from .regulatory_capital import number
from .subsidiaries import report_tables

PURPOSES = ("경영권 영향", "일반투자", "단순투자")
# Bump when bulk_report / nominations read a filing differently: the builder reuses an earlier
# parse of the same 접수번호 only when it was made by this version.
# 2: Latin holder names kept (Sun Metals Holdings Limited, Choi Aileen were dropped as code rows).
PARSER_VERSION = 2

# 상법 rules the simulator applies, with their source. Kept as data so the
# screen shows the article next to each result.
RULES = {
    "ordinary": {"label": "보통결의", "present": 1 / 2, "total": 1 / 4, "law": "상법 제368조 제1항",
                 "items": "이사·감사 선임, 재무제표 승인, 이익배당, 이사 보수"},
    "special": {"label": "특별결의", "present": 2 / 3, "total": 1 / 3, "law": "상법 제434조",
                "items": "정관 변경, 이사·감사 해임(제385조), 합병·분할, 영업양도, 자본감소, 주식의 포괄적 교환"},
    "cumulative": {"label": "집중투표", "law": "상법 제382조의2, 제542조의7",
                   "note": "자산 2조원 이상 상장사는 2026-09 시행 개정 상법으로 정관 배제 불가(12월 결산법인은 2027년 정기주총부터). "
                           "그 외 회사는 정관이 배제하지 않았을 때만, 1%(상장 특례) 이상 주주가 주총 6주 전 청구."},
    "audit_3pct": {"label": "감사위원 선임·해임 3% 룰", "cap": 0.03, "law": "상법 제542조의12 제4항·제7항",
                   "note": "최대주주는 특수관계인 합산 3%, 그 밖의 주주는 각자 3%를 넘는 의결권 행사 불가 "
                           "(사외이사 감사위원까지 합산 적용은 2026-07-23 시행). 자산 2조원 이상은 분리선출 감사위원 2명 이상."},
}


def _text(fragment: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragment or ""))).strip()


def _pct(cell) -> float | None:
    v = number(str(cell or "").replace("%", ""))
    return v / 100 if v is not None else None


def _date(text: str) -> str | None:
    m = re.search(r"(\d{4})\s*[년.\-]\s*(\d{1,2})\s*[월.\-]\s*(\d{1,2})", text or "")
    return f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}" if m else None


def _name(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"㈜|\(주\)|주식회사", "", s or "")).strip()


# --------------------------------------------------------------------------- 정기보고서 5% 이상 주주


def five_pct_table(doc: str) -> dict | None:
    """정기보고서 'Ⅶ. 주주에 관한 사항 > 3. 주식의 분포 > 가. 주식 소유현황' (DART 표준 표
    ACLASS="SH5_PRE_STT"): 5% 이상 주주와 우리사주조합. 비상장사(교보생명)는 5% 대량보유
    보고 의무가 없어서 재무적투자자·전략적 주주가 보이는 곳은 이 표뿐이다."""
    m = re.search(r'<TABLE-GROUP[^>]*ACLASS="SH5_PRE_STT".*?</TABLE-GROUP>', doc or "", re.S)
    if not m:
        return None
    block = m.group(0)
    as_of = _date(_text(block[:1500]))
    holders, cat = [], None
    for tr in re.findall(r"<TR[^>]*>(.*?)</TR>", block, re.S):
        cells = [_text(c) for c in re.findall(r"<T[DEHU][^>]*>(.*?)</T[DEHU]>", tr, re.S)]
        if not cells or any(c in ("구분", "주주명") for c in cells):
            continue
        if re.search(r"5%\s*이상|우리사주", cells[0]):
            cat = "esop" if "우리사주" in cells[0] else "5pct"
            cells = cells[1:]
        if cat is None or len(cells) < 3:
            continue
        name, shares, ratio = cells[0], number(cells[1]), _pct(cells[2])
        if cat == "esop" and (name == "-" or re.fullmatch(r"[\d,.\s]+", name)):   # 우리사주조합 row has no 주주명
            name = "우리사주조합"
        if not name or name in ("-", "합계", "계") or ratio is None:
            continue
        holders.append({"name": _name(name), "shares": shares, "ratio": ratio, "kind": cat})
    return {"as_of": as_of, "holders": holders} if holders else None


# --------------------------------------------------------------------------- 대량보유 보고서


def bulk_report(doc: str) -> dict:
    """One 주식등의 대량보유상황보고서 body -> purpose, holders, contracts."""
    text = _text(doc)
    m = re.search(r"보유\s*목적\s*(경영권\s*영향|일반\s*투자|단순\s*투자)", text)
    purpose = re.sub(r"\s+", " ", m.group(1)).replace("경영권 영향", "경영권 영향") if m else None
    if purpose:
        purpose = {"경영권영향": "경영권 영향", "일반투자": "일반투자", "단순투자": "단순투자"}[purpose.replace(" ", "")]
    tables = list(report_tables(doc))
    detail = {}                                   # 특별관계자 개요: name -> 구체적 관계
    holders, contracts, voting_total = [], [], None
    for i, t in enumerate(tables):
        rows = t["rows"]
        if not rows:
            continue
        head = " ".join(rows[0]).replace(" ", "")
        if "보고자와의구체적관계" in head:
            cols = [c.replace(" ", "") for c in rows[0]]
            ni, ri = cols.index("성명(명칭)") if "성명(명칭)" in cols else 1, cols.index("보고자와의구체적관계")
            body = rows[1:]
            nxt = tables[i + 1]["rows"] if i + 1 < len(tables) else []
            if len(nxt) == 1 and len(nxt[0]) == len(cols):    # the last row is cut into its own table
                body = body + nxt
            for r in body:
                if len(r) == len(cols) and r[ni] and r[ni] != "-":
                    detail[_name(r[ni])] = r[ri]
        elif head.startswith("관계성명(명칭)") and "종류별" in t["before"][-60:]:
            role = None
            for r in rows[1:]:
                if len(r) < 4 or number(r[-1]) is None:
                    continue
                if r[0] in ("보고자", "특별관계자"):
                    role, r = r[0], r[1:]
                # skip the column-code row ('A | a1 | a2 | B ...') but keep Latin names --
                # 'Sun Metals Holdings Limited' 10.72% sits in KZ정밀's 영풍 report
                if not r or not r[0] or re.fullmatch(r"[A-Za-z]\d?|\d+", r[0].strip()):
                    continue
                holders.append({"name": _name(r[0]), "role": role, "shares": number(r[-2]), "ratio": _pct(r[-1])})
        elif "의결권있는발행주식총수(I)" in head:
            for r in rows[1:]:
                if r and number(r[0]) is not None and number(r[0]) > 1000:
                    voting_total = number(r[0])
                    break
        elif "계약의종류" in head and "계약상대방" in head:
            cols = [c.replace(" ", "") for c in rows[0]]
            ix = {k: cols.index(k) for k in ("성명(명칭)", "주식등의수", "계약상대방", "계약의종류", "비율") if k in cols}
            for r in rows[1:]:
                if len(r) != len(cols) or not r[ix.get("성명(명칭)", 1)] or r[ix.get("성명(명칭)", 1)] == "-":
                    continue
                contracts.append({"name": _name(r[ix.get("성명(명칭)", 1)]), "shares": number(r[ix["주식등의수"]]) if "주식등의수" in ix else None,
                                  "counterparty": r[ix["계약상대방"]] if "계약상대방" in ix else None,
                                  "type": r[ix["계약의종류"]] if "계약의종류" in ix else None,
                                  "ratio": _pct(r[ix["비율"]]) if "비율" in ix else None})
    for h in holders:
        h["relation"] = detail.get(h["name"]) or ("본인" if h["role"] == "보고자" else None)
        h["joint"] = bool(h["relation"] and "공동보유" in h["relation"])
    return {"purpose": purpose, "holders": holders, "contracts": contracts, "voting_shares": voting_total}


def major_holders(rows: list[dict]) -> list[dict]:
    """majorstock.json rows -> the latest report per 보고자 (5% 이상 보유자)."""
    latest = {}
    for r in rows or []:
        k = r.get("repror")
        if k and (k not in latest or (r.get("rcept_dt"), r.get("rcept_no")) > (latest[k].get("rcept_dt"), latest[k].get("rcept_no"))):
            latest[k] = r
    out = []
    for r in latest.values():
        out.append({"reporter": _name(r["repror"]), "ratio": _pct(r.get("stkrt")), "shares": number(r.get("stkqy")),
                    "change": _pct(r.get("stkrt_irds")), "form": r.get("report_tp"), "date": r.get("rcept_dt"),
                    "reason": re.sub(r"\s+", " ", (r.get("report_resn") or "").replace("-", " ")).strip(),
                    "receipt": r.get("rcept_no")})
    # a reporter who fell under 5% files a last report showing the drop
    out = [h for h in out if (h["ratio"] or 0) >= 0.05]
    out.sort(key=lambda h: -(h["ratio"] or 0))
    return out


# --------------------------------------------------------------------------- 최대주주·특수관계인


def control_group(rows: list[dict]) -> dict | None:
    """hyslrSttus rows (보통주) -> 최대주주 and 특수관계인 with their stakes."""
    people = {}
    for r in rows or []:
        if "보통" not in (r.get("stock_knd") or "보통"):
            continue
        name = _name(re.sub(r"\(주\d*\)|\s*\(\s*주\s*\d+\s*\)", "", r.get("nm") or ""))
        if not name or name in ("계", "합계"):
            continue
        p = people.setdefault(name, {"name": name, "relation": r.get("relate"), "ratio": 0.0, "shares": 0.0})
        p["ratio"] += _pct(r.get("trmend_posesn_stock_qota_rt")) or 0
        p["shares"] += number(r.get("trmend_posesn_stock_co")) or 0
    if not people:
        return None
    members = sorted(people.values(), key=lambda p: -p["ratio"])
    largest = next((p for p in members if p["relation"] == "본인"), members[0])
    return {"largest": largest["name"], "members": members, "total": sum(p["ratio"] for p in members),
            "as_of": (rows[0] or {}).get("stlm_dt") if rows else None}


# --------------------------------------------------------------------------- 등기이사


# 2026-07 개정 상법은 사외이사를 '독립이사'로 부른다 -- 분기보고서부터 그 이름으로 온다
ROLE = re.compile(r"사내이사|사외이사|독립이사|기타\s*비상무|감사위원|감사")


def directors(rows: list[dict], today: dt.date | None = None) -> list[dict]:
    today = today or dt.date.today()
    out = []
    for r in rows or []:
        reg = (r.get("rgist_exctv_at") or "").strip()
        if not ROLE.search(reg) or "미등기" in reg:
            continue
        end = _date(r.get("tenure_end_on") or "")
        out.append({"name": _name(r.get("nm")), "type": reg, "position": r.get("ofcps"), "job": r.get("chrg_job"),
                    "full_time": r.get("fte_at"), "relation": r.get("mxmm_shrholdr_relate"),
                    "since": (r.get("hffc_pd") or "").split("~")[0].strip() or None, "tenure_end": end,
                    "months_left": None if not end else round((dt.date.fromisoformat(end) - today).days / 30.4, 1)})
    out.sort(key=lambda d: (d["tenure_end"] or "9999", d["type"], d["name"]))
    return out


# --------------------------------------------------------------------------- 주총 이사 후보 추천인


def _recommender_kind(s: str) -> str:
    t = (s or "").replace(" ", "")
    if re.search(r"주주|제안", t) and "이사회" not in t:
        return "shareholder"
    if "추천위원회" in t or "추천위" in t:
        return "committee"
    if "이사회" in t:
        return "board"
    return "other"


def nominations(doc: str) -> list[dict]:
    """주주총회소집공고: every 이사·감사 후보 with 추천인, 분리선출 여부, 최대주주와의 관계.
    Columns are found by header names; the agenda line before the table gives the 안건."""
    out = []
    for t in report_tables(doc):
        rows = t["rows"]
        if not rows:
            continue
        cols = [c.replace(" ", "") for c in rows[0]]
        if "추천인" not in cols or not any("후보자" in c for c in cols):
            continue
        ix = {"name": next(i for i, c in enumerate(cols) if "후보자" in c and "성명" in c) if any("성명" in c for c in cols) else 0,
              "rec": cols.index("추천인")}
        for key, rx in (("outside", r"사외이사후보자"), ("separate", r"분리선출"), ("relation", r"최대주주와의관계")):
            ix[key] = next((i for i, c in enumerate(cols) if re.search(rx, c)), None)
        agenda = re.findall(r"제\s*[\d\-]+\s*호[^:：]*[:：]\s*([^□■]{2,60}?(?:선임|해임)의\s*건)", t["before"])
        for r in rows[1:]:
            if len(r) != len(cols) or not r[ix["name"]] or r[ix["name"]].startswith("총"):
                continue
            get = lambda k: r[ix[k]] if ix.get(k) is not None else None
            out.append({"name": _name(r[ix["name"]]), "outside": get("outside"), "separate_audit": get("separate"),
                        "relation": get("relation"), "recommender": r[ix["rec"]],
                        "recommender_kind": _recommender_kind(r[ix["rec"]]),
                        "agenda": re.sub(r"\s+", " ", agenda[-1]).strip() if agenda else None})
    seen, uniq = set(), []
    for n in out:
        if n["name"] not in seen:
            seen.add(n["name"])
            uniq.append(n)
    return uniq


# --------------------------------------------------------------------------- 시뮬레이터 입력


def _key(n: str) -> str:
    return re.sub(r"\s|\(.*?\)|㈜|주식회사|유한회사", "", n or "")


def blocs(control: dict | None, holders: list[dict], bulk: dict[str, dict], voting_shares: float | None,
          treasury: float | None, board: list[dict] | None = None) -> list[dict]:
    """Voting blocs, each a filed position.

    A bloc is a set of 5% reports that name each other: report A lists B's
    reporter (or anyone in B's list) among its 특별관계자·공동보유자 with shares.
    The 사업보고서 최대주주·특수관계인 list is NOT the grouping key -- in a
    family split (영풍 장씨/최씨, 한미 송영숙/임종훈) relatives stay legal
    특수관계인 but file separately and vote against each other. The bloc that
    holds the 최대주주 is labelled so; any member of the 사업보고서 list that
    sits in another bloc is taken out of it. Ratios are of 발행주식 총수 as
    filed (자기주식 has no vote -- the simulator rescales)."""
    names_of = {}
    for h in holders:
        rep = bulk.get(h["receipt"]) or {}
        names_of[h["receipt"]] = {_key(h["reporter"])} | {_key(x["name"]) for x in rep.get("holders", []) if (x.get("shares") or 0) > 0}
    # union-find over reports that share a holder name
    parent = {h["receipt"]: h["receipt"] for h in holders}
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]; x = parent[x]
        return x
    for i, a in enumerate(holders):
        for b in holders[i + 1:]:
            if names_of[a["receipt"]] & names_of[b["receipt"]]:
                parent[find(a["receipt"])] = find(b["receipt"])
    clusters: dict[str, list[dict]] = {}
    for h in holders:
        clusters.setdefault(find(h["receipt"]), []).append(h)

    members = (control or {}).get("members", [])
    largest = _key((control or {}).get("largest"))
    officers = {_key(d["name"]): d for d in board or [] if d.get("type") in ("사내이사", "기타비상무이사")}
    out, claimed = [], set()
    for group in clusters.values():
        group.sort(key=lambda h: -(h["ratio"] or 0))
        lead = group[0]
        names = set().union(*(names_of[h["receipt"]] for h in group))
        claimed |= names
        purposes = [(bulk.get(h["receipt"]) or {}).get("purpose") for h in group]
        holds_largest = bool(largest) and largest in names
        insiders = [officers[n]["name"] for n in names if n in officers]
        # per-holder ratios: the 3% rule caps each shareholder, so the simulator needs the parts
        parts: dict[str, float] = {}
        for h in group:
            for x in (bulk.get(h["receipt"]) or {}).get("holders", []):
                if (x.get("ratio") or 0) > 0:
                    parts[_key(x["name"])] = max(parts.get(_key(x["name"]), 0), x["ratio"])
        out.append({
            "id": f"b{len(out)}", "label": " · ".join(h["reporter"] for h in group) + (" 측" if len(group) > 1 or holds_largest else ""),
            # each report already states its group's 합계; reports in one bloc overlap, so take the largest
            "ratio": lead["ratio"] or 0, "reports": [h["receipt"] for h in group],
            "control": holds_largest, "insiders": insiders,
            "side": "control" if holds_largest else ("contest" if "경영권 영향" in purposes else "neutral"),
            "purpose": next((p for p in purposes if p), None),
            "capped_group": holds_largest,
            "parts": sorted(parts.values(), reverse=True) or [lead["ratio"] or 0],
            "basis": "대량보유 보고 " + ", ".join(f"{h['reporter']} {h['date']}" for h in group),
            "includes": sorted({x["name"] for h in group for x in (bulk.get(h["receipt"]) or {}).get("holders", [])
                                if (x.get("shares") or 0) > 0} - {h["reporter"] for h in group})[:30],
        })
    if control and not any(b["control"] for b in out):
        # no 5% report names the 최대주주 (rare: a pure 사업보고서 position) -- use the 특수관계인 list,
        # minus anyone who files in another bloc
        keep = [m for m in members if _key(m["name"]) not in claimed]
        ratio = sum(m.get("ratio") or 0 for m in keep)
        if ratio > 0:
            out.insert(0, {"id": "control", "label": f"{control.get('largest')} 측 (최대주주·특수관계인)", "ratio": ratio,
                           "control": True, "side": "control", "capped_group": True, "purpose": None, "reports": [],
                           "insiders": [officers[_key(m['name'])]["name"] for m in keep if _key(m["name"]) in officers],
                           "basis": "사업보고서 최대주주 등 소유 현황", "includes": [m["name"] for m in keep][:30],
                           "parts": sorted((m.get("ratio") or 0 for m in keep), reverse=True)})
    out.sort(key=lambda b: (not b["control"], -b["ratio"]))
    named = sum(b["ratio"] for b in out)
    out.append({"id": "rest", "label": "그 밖의 주주 (소액주주 등)", "ratio": max(0.0, 1 - named), "side": "neutral",
                "control": False, "capped_group": False, "dispersed": True, "insiders": [], "reports": [], "parts": [],
                "basis": "100% − 위 블록", "includes": []})
    return out


def governance(*, majorstock: list[dict], bulk_docs: dict[str, str], hyslr: list[dict], exctv: list[dict],
               agm_doc: str | None, agm: dict | None, voting_shares: float | None, treasury: float | None,
               total_assets: float | None, parents: list[dict] | None = None, today: dt.date | None = None,
               known_reports: dict[str, dict] | None = None, known_nominations: list[dict] | None = None) -> dict:
    """known_reports / known_nominations: what an earlier run parsed from the same 접수번호 -- a filed
    report never changes, so the builder passes those instead of downloading the body again."""
    holders = major_holders(majorstock)
    bulk = {h["receipt"]: bulk_report(bulk_docs[h["receipt"]]) for h in holders if bulk_docs.get(h["receipt"])}
    for h in holders:
        if h["receipt"] not in bulk and (known_reports or {}).get(h["receipt"]):
            bulk[h["receipt"]] = known_reports[h["receipt"]]
    for h in holders:
        rep = bulk.get(h["receipt"]) or {}
        h.update(purpose=rep.get("purpose"), related=rep.get("holders", []), contracts=rep.get("contracts", []))
        pledged = sum(c["ratio"] or 0 for c in rep.get("contracts", []) if c.get("type") and "담보" in c["type"])
        h["pledged_ratio"] = pledged or None
    control = control_group(hyslr)
    board = directors(exctv, today)
    noms = nominations(agm_doc) if agm_doc else (known_nominations or [])
    by_name = {n["name"]: n for n in noms}
    for d in board:
        n = by_name.get(d["name"])
        if n:
            d.update(recommender=n["recommender"], recommender_kind=n["recommender_kind"], separate_audit=n["separate_audit"])
    large = total_assets is not None and total_assets >= 2e12
    return {
        "parser": PARSER_VERSION,
        "major_holders": holders, "control": control, "chain": parents or [],
        "directors": board, "nominations": noms, "agm": agm,
        "blocs": blocs(control, holders, bulk, voting_shares, treasury, board),
        "voting_shares": voting_shares, "treasury_shares": treasury,
        "large_listed": large, "total_assets": total_assets, "rules": RULES,
        "basis": "OpenDART 대량보유상황보고(자본시장법 §147, 금융위·거래소 제출), 사업보고서 최대주주·임원 현황, 주주총회소집공고. "
                 "우군은 공시된 특별관계자·공동보유자만 표시하며 추정하지 않습니다.",
    }
