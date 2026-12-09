from dart_kfa.audit_fs import audit_related, audit_shareholders

DOC = """(5) 주요 주주현황 주주명 당 기 전 기 보유주식수(주) 지분율(%) 보유주식수(주) 지분율(%)
호 동 철 3,957,200 45.03 3,957,200 45.03 홍 정 희 907,500 10.33 907,500 10.33
하이호금속㈜ 663,362 7.54 663,362 7.54 기 타 3,259,938 37.10 3,259,938 37.10 합 계 8,788,000 100.00
20. 특수관계자와의 거래 (1) 지배ㆍ종속 관계 당사의 지배회사는 없으며, 당사의 종속회사는 다음과 같습니다.
회사명 지분율(%) 당 기 전 기 하이호경금속㈜(*1) 100.00 100.00 ㈜하이호휠 92.29 92.29 HMA, Inc(*2) 75.00 75.00
(*1) 당사의 종속회사인 ㈜하이호휠이 보유한 지분율을 합산한 지분율임. (2) 특수관계자 거래
종속회사 HWM 63,763,857 관계회사 ㈜한강메탈 12,296,939 - - 합 계 547"""


def test_shareholders():
    rows = audit_shareholders(DOC, "하이호금속 주식회사")
    assert [r["name"] for r in rows] == ["호동철", "홍정희", "하이호금속㈜", "기타"]
    assert rows[0]["ratio"] == 0.4503 and rows[2]["kind"] == "treasury" and rows[3]["kind"] == "rest"


def test_related():
    r = audit_related(DOC)
    assert r["parent"] is None
    assert [s["name"] for s in r["subsidiaries"]] == ["하이호경금속㈜", "㈜하이호휠", "HMA, Inc"]
    assert r["subsidiaries"][1]["ratio"] == 0.9229
    assert r["associates"] == ["㈜한강메탈"]
