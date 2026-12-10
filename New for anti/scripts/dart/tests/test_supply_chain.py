from dart_kfa.supply_chain import business_section, name_index, relations, resolve

CORPS = [
    ("00100001", "효성중공업", "298040"),
    ("00100002", "한국전력공사", "015760"),
    ("00100003", "포스코", ""),
    ("00100004", "티씨머티리얼즈", "125020"),
    ("00100005", "케이이씨", "092220"),
    ("00100006", "삼동", ""),
]
IDX = name_index(CORPS)

DOC = """<P>I. 회사의 개요</P><P>주요 매출처는 포스코입니다.</P>
<P>II. 사업의 내용</P>
<P>주요 매출처는 한국전력공사 본사(3.40%), KEC(6.78%), 해외 등입니다. </P>
<TABLE><TR><TD>품목</TD><TD>매입액</TD><TD>매입처</TD></TR>
<TR><TD>전기강판</TD><TD>1,000</TD><TD>포스코, 티씨머티리얼즈(주)</TD></TR></TABLE>
<P>III. 재무에 관한 사항</P><P>주요 매출처는 삼동입니다.</P>"""


def test_business_section_only():
    s = business_section(DOC)
    assert "한국전력공사" in s and "삼동" not in s


def test_relations_direction_and_share():
    r = relations(DOC, IDX, "00100001")
    cust = {x["name"]: x for x in r["customers"]}
    supp = {x["name"] for x in r["suppliers"]}
    assert "한국전력공사" in cust and abs(cust["한국전력공사"]["share"] - 0.034) < 1e-9
    assert supp == {"포스코", "티씨머티리얼즈"}
    # 영문 약어는 한글 회사(케이이씨)로 읽지 않는다, 일반어(해외)는 회사가 아니다
    assert "케이이씨" not in cust and "해외" not in cust
    assert "효성중공업" not in cust and "효성중공업" not in supp


def test_resolve_rejects_short_latin():
    assert resolve("KEC", IDX) is None
    assert resolve("한국전력공사", IDX)[0] == "00100002"


def test_table_of_contents_is_not_the_business_section():
    toc = "<P>목 차</P><P>II. 사업의 내용</P><P>III. 재무에 관한 사항</P>"
    body = ("<P>II. 사업의 내용</P><P>(4) 주요매출처 현재 당사가 확보하고 있는 고객사로는 글로벌 반도체 기업인 "
            "한국전력공사, Micron Technology 등이 있습니다. </P>" + "<P>설명</P>" * 50 + "<P>III. 재무에 관한 사항</P>")
    r = relations(toc + body, IDX, "00100001")
    assert [x["name"] for x in r["customers"]] == ["한국전력공사"]


SHIP = """<P>II. 사업의 내용</P>
<P>당사의 주요 화주는 Vale(32.5%), 포스코, BHP 등입니다. </P>
<P>발전용 유연탄의 주요 수입처는 인도네시아의 Adaro, PT Bumi Resources 등입니다. </P>
<P>III. 재무에 관한 사항</P>"""


def test_external_counterparties_with_country():
    r = relations(SHIP, IDX, "00100001")
    assert [x["name"] for x in r["customers"]] == ["포스코"]
    ext_c = {x["name"]: x for x in r["external"]["customers"]}
    assert set(ext_c) == {"Vale", "BHP"} and abs(ext_c["Vale"]["share"] - 0.325) < 1e-9
    ext_s = {x["name"]: x for x in r["external"]["suppliers"]}
    assert set(ext_s) == {"Adaro", "PT Bumi Resources"}
    assert ext_s["Adaro"]["country"] == "인도네시아"
    # 일반어·나라 이름은 거래처가 아니다
    assert not any(n in ext_s for n in ("인도네시아", "LNG"))


RD = """<P>사업연도 2025년 01월 01일 부터 2025년 12월 31일 까지</P>
<P>나. 연구개발활동의 개요 및 연구개발비용</P><TABLE><TR><TD>[연구개발비용]</TD><TD>(단위 : 백만원, %)</TD></TR></TABLE>
<TABLE><THEAD><TR><TH>과 목</TH><TH>제57기</TH><TH>제56기</TH><TH>제55기</TH></TR></THEAD>
<TBODY><TR><TD>연구개발비용 총계</TD><TD>37,754,815</TD><TD>35,021,531</TD><TD>28,352,769</TD></TR>
<TR><TD>(정부보조금)</TD><TD>△14,423</TD><TD>△23,389</TD><TD>△13,045</TD></TR>
<TR><TD>연구개발비용 계</TD><TD>37,740,392</TD><TD>34,998,142</TD><TD>28,339,724</TD></TR>
<TR><TD>연구개발비 / 매출액 비율</TD><TD>11.3%</TD><TD>11.6%</TD><TD>10.9%</TD></TR></TBODY></TABLE>"""


def test_rd_costs_table():
    from dart_kfa.supply_chain import rd_costs
    r = rd_costs(RD)
    assert r["row"] == "연구개발비용 계" and r["unit"] == "백만원"
    assert r["values"] == {"2025": 37740392e6, "2024": 34998142e6, "2023": 28339724e6}
    assert abs(r["ratio"]["2025"] - 0.113) < 1e-9
