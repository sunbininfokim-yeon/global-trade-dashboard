"""공급망 (고객사·공급사): 사업보고서 'II. 사업의 내용'이 스스로 밝힌 거래 상대.

회사는 '주요 매출처는 한국전력공사(3.40%), …' 같은 문장과 '원재료 | 품목 | 매입액 | 용도 |
매입처' 같은 표에 거래 상대를 적는다. 여기서 이름 후보를 꺼내고, DART 고유번호 목록에 있는
회사 이름과 맞는 것만 거래 관계로 남긴다 — 사람이 만든 별칭표는 쓰지 않는다.

방향: 매출처(고객) 문맥이면 이 회사 → 상대(이 회사가 공급), 매입처(공급) 문맥이면 상대 → 이 회사.
한 쪽 회사만 밝혀도 관계가 생기고, 양쪽이 다 밝히면 근거가 둘이 된다.
"""
from __future__ import annotations

import html
import re

from .group_structure import key

PARSER = 2  # 파서가 바뀌면 올린다: 빌더가 이전 버전으로 읽은 보고서를 다시 읽는다

CUSTOMER = re.compile(r"(주요\s*)?(매출처|판매처|납품처|거래처|고객사?|수요처|발주처)")
SUPPLIER = re.compile(r"(주요\s*)?(매입처|구입처|구매처|공급처|공급업체|조달처|협력사)")
SENTENCE = re.compile(
    r"(?P<kw>(?:주요\s*)?(?:매출처|판매처|납품처|거래처|고객사?|수요처|발주처|매입처|구입처|구매처|공급처|공급업체|조달처))"
    r"\s*(?:는|은|로는|으로는|로|으로|:|및\s*비중은?)?\s*(?P<body>.{3,320}?)(?:등\s*(?:입니다|이며|이고|이 있|으로|과|와|의)|입니다|이며|이고|있습니다|\.\s)",
    re.S)
SPLIT = re.compile(r"\s*(?:[,/·、;]|\s및\s|\s와\s|\s과\s|\s등\s|\s+or\s+)\s*")
SHARE = re.compile(r"\(\s*([\d.]+)\s*%\s*\)")
STOP = re.compile(r"^(기타|국내|해외|내수|수출|직수출|로컬|LOCAL|정부|관공서|일반|개인|소비자|대리점|도매상|소매상|"
                  r"당사|회사|당사의|계열사|계열회사|관계회사|종속회사|자회사|본사|지사|협력사|다수|불특정다수|미공개)$", re.I)


LATIN = re.compile(r"[A-Za-z0-9&.,'\- ]+")


def _lk(name: str) -> str:
    return re.sub(r"[^A-Z0-9&]", "", name.upper().replace("CO.,LTD", "").replace("INC", "").replace("LTD", "").replace("CORPORATION", "").replace("CORP", ""))


def _text(fragment: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragment or ""))).strip()


def business_section(doc: str) -> str:
    """'II. 사업의 내용' 부분만 (주석·감사보고서의 거래처 표와 섞이지 않게)."""
    doc = doc or ""
    # 목차에도 'II. 사업의 내용'·'III. 재무에 관한 사항'이 한 줄씩 있다 (한미반도체: 목차 2,519자만
    # 읽었다). 제목마다 다음 III 까지 잘라 가장 긴 구간이 본문이다.
    best = ""
    for m in re.finditer(r"II\.\s*사업의\s*내용", doc):
        j = re.compile(r"III\.\s*재무에\s*관한\s*사항").search(doc, m.end())
        part = doc[m.start(): j.start() if j else m.start() + 400000]
        if len(part) > len(best):
            best = part
    return best or doc[: len(doc) // 4]


def _tokens(text: str):
    """'HICO(6.78%), 한국전력공사 본사 (3.40%), 포스코, 삼동 등' -> (이름 후보, 비중)."""
    for part in SPLIT.split(text):
        part = part.strip(" .:-　")
        if not part:
            continue
        m = SHARE.search(part)
        share = float(m.group(1)) / 100 if m else None
        name = SHARE.sub("", part)
        name = re.sub(r"\((주|유|유한|사)\)|㈜|주식회사", "", name).strip()
        name = re.sub(r"\s*(본사|외\s*\d+\s*개?\s*사?|등)$", "", name).strip()
        if not name or len(name) > 40:
            continue
        yield name, share
        # '전동기 생산 포스코' (표 셀이 이어 붙은 꼴): 마지막 낱말도 후보
        words = name.split()
        if len(words) > 1:
            yield words[-1], share


def mentions(doc: str) -> dict:
    """이름 후보 (아직 회사 목록과 맞추기 전): {'customers': [(name, share)], 'suppliers': [...]}."""
    body = business_section(doc)
    out = {"customers": [], "suppliers": []}
    # 표: 머리글에 '매입처'·'매출처' 같은 열이 있는 표는 그 열의 칸만
    for table in re.findall(r"<TABLE[^>]*>(.*?)</TABLE>", body, re.S | re.I):
        rows = [[_text(c) for c in re.findall(r"<T[DHEU][^>]*>(.*?)</T[DHEU]>", tr, re.S | re.I)]
                for tr in re.findall(r"<TR[^>]*>(.*?)</TR>", table, re.S | re.I)]
        rows = [r for r in rows if r]
        if len(rows) < 2:
            continue
        head = rows[0]
        for ci, h in enumerate(head):
            side = "suppliers" if SUPPLIER.search(h) else "customers" if CUSTOMER.search(h) else None
            if not side or len(h) > 16:
                continue
            for r in rows[1:]:
                if ci < len(r):
                    out[side].extend(_tokens(r[ci]))
    # 문장: '주요 매출처는 … 등 입니다'
    text = _text(body)
    for m in SENTENCE.finditer(text):
        side = "suppliers" if SUPPLIER.search(m.group("kw")) else "customers"
        out[side].extend(_tokens(m.group("body")))
    return out


def name_index(corps):
    """[(corp_code, name, stock_code)] -> lookups by normalised name (상장사 먼저)."""
    exact: dict[str, list] = {}
    listed: list[tuple[str, tuple]] = []
    latin: dict[str, list] = {}
    for corp, name, stock in corps:
        if LATIN.fullmatch(name.strip()):
            latin.setdefault(_lk(name), []).append((corp, name, stock or None))
        k = key(name)
        if len(k) < 2:
            continue
        exact.setdefault(k, []).append((corp, name, stock or None))
        if stock:
            listed.append((k, (corp, name, stock)))
    return {"exact": exact, "listed": listed, "latin": latin}


def resolve(name: str, idx) -> tuple | None:
    """후보 이름 -> (corp_code, name, stock) 또는 None. 같은 이름의 회사가 여럿이면 상장사 하나일 때만,
    상장사 이름의 앞부분이면('한국전력' -> 한국전력공사) 그 상장사가 하나일 때만."""
    if STOP.match(name.strip()) or re.fullmatch(r"[\d\W_]+", name) or re.search(r"[A-Z]사$", name):
        return None
    if LATIN.fullmatch(name.strip()):
        # 영문 이름은 철자 그대로만: 'KEC'(카자흐스탄 전력망)를 한글 발음 '케이이씨'로 읽지 않는다.
        # 다섯 글자 미만 약어는 어느 회사인지 문맥 없이는 알 수 없어 버린다
        lk = _lk(name)
        hits = idx["latin"].get(lk) or []
        return hits[0] if len(lk) >= 5 and len(hits) == 1 else None
    k = key(name)
    if len(k) < 2:
        return None
    hits = idx["exact"].get(k) or []
    listed = [h for h in hits if h[2]]
    if len(listed) == 1:
        return listed[0]
    if len(hits) == 1 and len(k) >= 3:
        return hits[0]
    if len(k) >= 3 and not hits:
        pre = [v for lk, v in idx["listed"] if lk.startswith(k) and len(lk) - len(k) <= 3]
        if len(pre) == 1:
            return pre[0]
    return None


def relations(doc: str, idx, self_corp: str) -> dict:
    """회사 하나의 사업보고서 -> 이름이 확인된 고객사·공급사."""
    raw = mentions(doc)
    out = {}
    for side, cands in raw.items():
        seen = {}
        for name, share in cands:
            hit = resolve(name, idx)
            if not hit or hit[0] == self_corp:
                continue
            cur = seen.get(hit[0])
            if cur is None or (share or 0) > (cur.get("share") or 0):
                seen[hit[0]] = {"corp_code": hit[0], "name": hit[1], "stock_code": hit[2], "share": share, "as": name}
        out[side] = sorted(seen.values(), key=lambda x: (-(x["share"] or 0), x["name"]))[:25]
    return out
