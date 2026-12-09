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
