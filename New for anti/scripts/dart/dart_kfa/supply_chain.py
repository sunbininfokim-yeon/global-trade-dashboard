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

PARSER = 3  # 3: 공시에 이름만 있고 DART 에 없는 상대(해외·비상장)도 external 로 남긴다, 해운·연료 낱말 추가.
# 파서가 바뀌면 올린다: 빌더가 이전 버전으로 읽은 보고서를 다시 읽는다

# 낱말을 산업마다 넓힌다: 해운(화주·용선처), 발전·시멘트·제철(연료·원료 수입처·원산지)
CUST_WORDS = r"매출처|판매처|납품처|거래처|고객사?|수요처|발주처|화주|용선처|용선자"
SUPP_WORDS = r"매입처|구입처|구매처|공급처|공급업체|조달처|협력사|수입처|원료\s*공급처|연료\s*구매처|원산지|선적처"
CUSTOMER = re.compile(rf"(주요\s*)?({CUST_WORDS})")
SUPPLIER = re.compile(rf"(주요\s*)?({SUPP_WORDS})")
SENTENCE = re.compile(
    rf"(?P<kw>(?:주요\s*)?(?:{CUST_WORDS}|{SUPP_WORDS.replace('|협력사', '')}))"
    r"\s*(?:는|은|로는|으로는|로|으로|:|및\s*비중은?)?\s*(?P<body>.{3,320}?)(?:등\s*(?:입니다|이며|이고|이 있|으로|과|와|의)|입니다|이며|이고|있습니다|\.\s)",
    re.S)
# 문장·칸에 나라 이름이 하나만 있으면 그 나라 거래처로 본다 (공시에 없는 나라는 추측하지 않는다)
COUNTRY = re.compile(r"(인도네시아|호주|브라질|러시아|캐나다|남아공|남아프리카|콜롬비아|미국|중국|일본|대만|베트남|인도|칠레|페루|"
                     r"사우디|카타르|UAE|아랍에미리트|오만|쿠웨이트|말레이시아|필리핀|태국|멕시코|독일|프랑스|영국|네덜란드|싱가포르|몽골|카자흐스탄)")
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
    """'HICO(6.78%), 한국전력공사 본사 (3.40%), 포스코, 삼동 등' -> (이름 후보, 비중, 나라)."""
    found = set(COUNTRY.findall(text))
    country = found.pop() if len(found) == 1 else None
    for part in SPLIT.split(text):
        part = part.strip(" .:-　")
        if not part:
            continue
        m = SHARE.search(part)
        share = float(m.group(1)) / 100 if m else None
        name = SHARE.sub("", part)
        name = re.sub(r"\((주|유|유한|사)\)|㈜|주식회사", "", name).strip()
        name = re.sub(r"\s*(본사|외\s*\d+\s*개?\s*사?|등)$", "", name).strip()
        own = COUNTRY.search(name)
        name = re.sub(r"\(\s*(?:%s)\s*\)" % COUNTRY.pattern[1:-1], "", name).strip()
        if not name or len(name) > 40:
            continue
        c = own.group(1) if own else country
        yield name, share, c
        # '전동기 생산 포스코' (표 셀이 이어 붙은 꼴): 마지막 낱말도 후보 (영문 회사명은 여러 낱말이라 제외)
        words = name.split()
        if len(words) > 1 and not LATIN.fullmatch(name):
            yield words[-1], share, c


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


GENERIC = re.compile(r"^(LNG|LPG|LNGC|VLCC|VLOC|COA|OEM|ODM|EMS|FOB|CIF|USA|US|EU|UK|CIS|ASEAN|COAL|IRON ORE|ORE|STEEL|"
                     r"OIL|GAS|CRUDE|NAPHTHA|COKE|SCRAP|CO|LTD|INC|CORP|GROUP|AND|THE|ETC|KOREA|JAPAN|CHINA|TOTAL|OTHERS?)$", re.I)
CO_SUFFIX = re.compile(r"(상사|산업|공업|전자|전기|화학|물산|건설|해운|상선|에너지|코리아|인터내셔널|인터네셔널|글로벌|테크|제철|제강|"
                       r"광업|자원|발전|전력|가스|석유|정유|시멘트|중공업|조선|엔지니어링|홀딩스|그룹|공사|머티리얼즈?|케미칼)$")


def _external(name: str) -> bool:
    """회사 목록에 없지만 회사 이름으로 보이는 것 (Vale, Adaro, PT Bumi Resources, ○○상사)."""
    n = name.strip()
    if STOP.match(n) or GENERIC.match(n) or COUNTRY.fullmatch(n) or re.fullmatch(r"[\d\W_]+", n) or re.search(r"[A-Z]사$", n):
        return False
    if LATIN.fullmatch(n):
        letters = re.sub(r"[^A-Za-z]", "", n)
        return len(letters) >= 3 and bool(re.search(r"[A-Z]", n))
    # 한글: 띄어쓰기·조사·'사업' 이 섞이면 문장 조각이다 ('당사의 주요 거래처는 한국가스공사', '발전사업건설공사')
    return (3 <= len(n) <= 16 and " " not in n and bool(CO_SUFFIX.search(n))
            and not re.search(r"사업|건설공사|공사비|[은는이가을를의에]$", n))


def relations(doc: str, idx, self_corp: str) -> dict:
    """회사 하나의 사업보고서 -> 이름이 확인된 고객사·공급사."""
    raw = mentions(doc)
    out = {"external": {"customers": [], "suppliers": []}}
    for side, cands in raw.items():
        seen, ext = {}, {}
        for cand in cands:
            name, share = cand[0], cand[1]
            country = cand[2] if len(cand) > 2 else None
            hit = resolve(name, idx)
            if not hit:
                if _external(name):
                    k = name.upper()
                    cur = ext.get(k)
                    if cur is None or (share or 0) > (cur.get("share") or 0):
                        ext[k] = {"name": name, "share": share, "country": country or (cur or {}).get("country")}
                continue
            if hit[0] == self_corp:
                continue
            cur = seen.get(hit[0])
            if cur is None or (share or 0) > (cur.get("share") or 0):
                seen[hit[0]] = {"corp_code": hit[0], "name": hit[1], "stock_code": hit[2], "share": share, "as": name}
        out[side] = sorted(seen.values(), key=lambda x: (-(x["share"] or 0), x["name"]))[:25]
        out["external"][side] = sorted(ext.values(), key=lambda x: (-(x["share"] or 0), x["name"]))[:15]
    return out


# --------------------------------------------------------------------------- 연구개발비 (사업의 내용)
# 재무제표 본문에 연구개발비 줄이 없는 회사가 대부분이다 (삼성전자도 주석·사업의 내용에만). 사업보고서
# 'II. 사업의 내용 > 연구개발활동'의 [연구개발비용] 표는 서식이 정해져 있어 3개년이 같이 나온다:
#   과목 | 제57기 | 제56기 | 제55기 / 연구개발비용 총계 / (정부보조금) / 연구개발비용 계 / 매출액 대비 비율
# 공급망과 같은 문서에서 읽으므로 호출이 늘지 않는다.
_UNIT = {"원": 1, "천원": 1e3, "백만원": 1e6, "십억원": 1e9, "억원": 1e8}
_RD_ROWS = (r"^연구개발비용?\s*계$", r"^연구개발비용?\s*합\s*계$", r"^연구개발비용?\s*총\s*계$", r"^합\s*계$", r"^계$", r"^연구개발비용?$")


def _cell_num(s: str):
    s = s.replace(",", "").replace(" ", "").replace("△", "-").replace("(", "-").replace(")", "")
    m = re.fullmatch(r"-?\d+(?:\.\d+)?", s)
    return float(s) if m else None


def fiscal_year_of(doc: str) -> int | None:
    t = re.search(r'AUNIT="PERIODTO"\s+AUNITVALUE="(\d{4})\d{4}"', doc or "")
    if t:
        return int(t.group(1))
    m = re.search(r"(\d{4})\s*년\s*\d{1,2}\s*월\s*\d{1,2}\s*일\s*(?:<[^>]+>|\s)*까지", doc or "")
    return int(m.group(1)) if m else None


def rd_costs(doc: str) -> dict | None:
    """-> {'values': {year: 원}, 'ratio': {year: 매출 대비 비율(0~1)}, 'unit': '백만원', 'row': '연구개발비용 계'}."""
    # 문서 전체에서 찾는다 (이 서식의 표는 사업의 내용에만 있다; 목차 구분이 깨진 문서도 있어 범위를 좁히지 않는다)
    body = doc or ""
    fy = fiscal_year_of(doc)
    for m in re.finditer(r"<TABLE[^>]*>(.*?)</TABLE>", body, re.S | re.I):
        table = m.group(1)
        rows = [[_text(c) for c in re.findall(r"<T[DHEU][^>]*>(.*?)</T[DHEU]>", tr, re.S | re.I)]
                for tr in re.findall(r"<TR[^>]*>(.*?)</TR>", table, re.S | re.I)]
        rows = [r for r in rows if r and any(r)]
        if len(rows) < 2 or not any("연구개발" in c for r in rows for c in r[:1]) and "연구개발" not in _text(body[max(0, m.start() - 2500):m.start()]):
            continue
        head = rows[0]
        periods = [c for c in head[1:] if re.fullmatch(r"제\s*\d+\s*기.*|\d{4}\s*년?.*", c)]
        if not periods:
            continue
        years = []
        for i, c in enumerate(periods):
            y = re.match(r"(\d{4})", c)
            years.append(int(y.group(1)) if y else (fy - i if fy else None))
        if None in years:
            continue
        labels = {re.sub(r"\s+", " ", re.sub(r"\(\*\d*\)|\*\d*|주\d\)", "", r[0])).strip(): r for r in rows[1:]}
        pick = None
        for pat in _RD_ROWS:
            pick = next((lab for lab in labels if re.match(pat, lab)), None)
            if pick and (pat not in (r"^합\s*계$", r"^계$") or any("연구개발" in lab for lab in labels) or "연구개발비" in _text(table)):
                break
            pick = None
        if not pick:
            continue
        vals = [_cell_num(c) for c in labels[pick][1:1 + len(years)]]
        if not any(v is not None for v in vals):
            continue
        around = _text(body[max(0, m.start() - 2500):m.start()])[-300:] + " " + _text(table)[:200]
        u = re.search(r"단위\s*[:：]?\s*(백만원|십억원|억원|천원|원)", around)
        scale = _UNIT[u.group(1)] if u else 1
        out = {"values": {}, "ratio": {}, "unit": u.group(1) if u else "원", "row": pick}
        for y, v in zip(years, vals):
            if v is not None:
                out["values"][str(y)] = v * scale
        ratio = next((lab for lab in labels if "매출" in lab and ("비율" in lab or "대비" in lab)), None)
        if ratio:
            for y, c in zip(years, labels[ratio][1:]):
                v = _cell_num(c.replace("%", ""))
                if v is not None:
                    out["ratio"][str(y)] = v / 100
        return out
    return None
