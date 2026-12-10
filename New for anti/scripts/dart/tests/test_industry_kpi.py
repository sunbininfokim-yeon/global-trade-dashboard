"""산업 핵심 지표: 실제 사업보고서 표 모양(HD한국조선해양·한화오션·현대로템)을 줄인 예."""
from dart_kfa.industry_kpi import industry_kpis, inventory, order_backlog, profile, utilization


def T(rows):
    return "<TABLE>" + "".join("<TR>" + "".join(f"<TD>{c}</TD>" for c in r) + "</TR>" for r in rows) + "</TABLE>"


HEAD = '<TU AUNIT="PERIODTO" AUNITVALUE="20251231">2025.12.31</TU>'
PROD = "<TITLE>3. 원재료 및 생산설비</TITLE><P>4) 가동률</P>" + T([
    ["사업부문", "품목", "사업소", "당기 가동가능시간", "당기 실제가동시간", "평균가동률"],
    ["조 선", "선 박 外", "HD현대중공업㈜", "58,283천M/H (*1)", "61,767천M/H", "106.0%"],
    ["엔진부품(Turbocharger) 4ST", "600개", "180개", "30.0%"],
])
SALES = "<TITLE>4. 매출 및 수주상황</TITLE><P>매출 표</P><P>나. 수주상황 (단위 : 백만원)</P>" + T([
    ["품 목", "수 주 일 자", "납기", "기초계약잔액", "신규계약액", "기납품액", "수주잔고"],
    ["조 선", "'25.12.31 까지", "-", "-", "72,168,671", "-", "23,669,403", "-", "25,036,454", "-", "70,801,620"],
    ["해양플랜트", "'25.12.31 까지", "-", "-", "3,629,748", "-", "58,915", "-", "1,243,576", "-", "2,445,087"],
    ["합 계", "-", "75,798,419", "-", "23,728,318", "-", "26,280,030", "-", "73,246,707"],
])
FIN = "<TITLE>8. 기타 재무에 관한 사항</TITLE><P>재고자산 현황 (단위 : 백만원)</P>" + T([
    ["사업부문", "계정과목", "제26기", "제25기", "제24기"],
    ["상 선", "상 품", "-", "-", "-"],
    ["재 공 품", "1,317,314", "1,087,586", "1,044,279"],
    ["해양", "재 공 품", "1,223,163", "909,815", "759,094"],
    ["합 계", "상 품", "-", "-", "-"],
    ["재 공 품", "2,540,477", "1,997,401", "1,803,373"],
    ["합계", "2,540,477", "1,997,401", "1,803,373"],
    ["총자산대비 재고자산 구성비율(%)", "15.1%", "15.6%", "20.7%"],
    ["재고자산회전율(회수)", "3.8회", "3.6회", "2.9회"],
]) + "<TITLE>9. 기타</TITLE>"
DOC = HEAD + PROD + SALES + FIN


def test_backlog_total_row_and_segments():
    b = order_backlog(DOC)
    assert b["value"] == 73246707e6 and b["currency"] == "KRW"
    assert [s["name"] for s in b["segments"]] == ["조 선", "해양플랜트"]


def test_backlog_without_total_sums_rows_and_flags_secrecy():
    doc = "<TITLE>4. 매출 및 수주상황</TITLE><P>수주 상황 (단위 :백만원)</P>" + T([
        ["품목", "수주일자", "납기", "수주총액", "기납품액", "수주잔고"],
        ["철도A", "2016-01-21", "*2", "-", "426,648", "-", "283,892", "-", "142,756"],
        ["철도B", "2016-03-10", "2031-06-30", "-", "200,212", "-", "184,762", "-", "15,450"],
    ]) + "<P>방산부문 계약사항은 비공개사항으로 공시하지 않습니다.</P><TITLE>5. 위험관리</TITLE>"
    b = order_backlog(doc)
    assert b["value"] == (142756 + 15450) * 1e6 and b["note"]


def test_utilization_names_and_headline():
    u = utilization(DOC)
    assert u["headline"] == 1.06 and u["rows"][0]["name"].startswith("조 선")
    assert u["rows"][1]["name"].startswith("엔진부품") and u["rows"][1]["rate"] == 0.3


def test_inventory_uses_total_block_and_dash_positions():
    i = inventory(DOC)
    assert i["total"] == {"2025": 2540477e6, "2024": 1997401e6, "2023": 1803373e6}
    assert i["turnover"]["2025"] == 3.8 and i["days"]["2025"] == round(365 / 3.8, 1)
    assert i["mix"] == {"재공품": 2540477e6}  # 부문 줄과 합계 블록을 이중으로 세지 않는다


def test_profile_from_ksic_or_from_filing():
    assert profile("3111", {})["id"] == "shipbuilding"
    assert profile("64992", {"backlog_years": 2.75})["id"] == "order_based"  # 지주회사: 공시 표로
    assert profile("64992", {"utilization": {"headline": 0.9}})["id"] == "manufacturing"
    k = industry_kpis(DOC, "3111", revenue=29933215227000.0)
    assert k["fiscal_year"] == 2025 and k["core"][:3] == ["backlog", "backlog_years", "utilization"]
    assert k["backlog_years"] == round(73246707e6 / 29933215227000.0, 2)
