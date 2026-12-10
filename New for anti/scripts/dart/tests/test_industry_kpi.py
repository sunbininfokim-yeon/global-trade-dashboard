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
    assert k["fiscal_year"] == 2025 and k["core"][:3] == ["backlog", "backlog_years", "book_to_bill"]
    assert k["backlog_years"] == round(73246707e6 / 29933215227000.0, 2)


PRICES = HEAD + (
    "<TITLE>2. 주요 제품 및 서비스</TITLE><P>나. 주요 제품 등의 가격변동 추이</P><P>(단위 : 원/배럴)</P>" + T([
        ["구분", "제51기(2025년)", "제50기(2024년)", "제49기(2023년)"],
        ["정유부문", "휘발유", "118,876", "128,087", "130,361"],
        ["경유", "130,479", "136,209", "144,374"],
    ]) + "<P>다. 주요 제품 등의 매출</P>" + T([["품목", "2025년", "2024년"], ["휘발유", "9,000", "8,000"]])
    + "<TITLE>3. 원재료 및 생산설비</TITLE><P>평균 원유도입가격은 다음과 같습니다.</P>" + T([
        ["품목", "2025년", "2024년", "2023년"],
        ["원유(단위:$/배럴)", "70.38", "81.42", "85.02"],
    ]) + "<P>나. 생산능력</P>" + T([["품목", "2025년", "2024년", "2023년"], ["정제", "669", "669", "669"]])
    + "<TITLE>4. 매출 및 수주상황</TITLE>")


def test_price_trends_only_price_tables_and_units():
    from dart_kfa.industry_kpi import price_trends
    p = price_trends(PRICES)
    assert [x["name"] for x in p["products"]] == ["휘발유", "경유"]  # 매출 표는 빠진다
    assert p["products"][0]["unit"] == "원/배럴" and p["products"][0]["group"] == "정유부문"
    assert [x["name"] for x in p["materials"]] == ["원유"] and p["materials"][0]["unit"] == "$/배럴"  # 생산능력 표는 빠진다
    assert p["gap_pp"] > 0  # 제품값이 원유값보다 덜 떨어졌다


def test_ship_price_spec_cell_goes_to_name():
    from dart_kfa.industry_kpi import price_trends
    doc = HEAD + "<TITLE>2. 주요 제품</TITLE><P>가격변동추이 (단위 : 백만$)</P>" + T([
        ["품 목", "2025년", "2024년", "2023년"],
        ["CRUDE OIL TANKER", "320,000 DWT", "128.0", "129.0", "128.0"],
    ]) + "<TITLE>3. 원재료</TITLE>"
    x = price_trends(doc)["products"][0]
    assert x["values"] == {"2025": 128.0, "2024": 129.0, "2023": 128.0} and "320,000 DWT" in x["name"]


def test_new_orders_book_to_bill():
    k = industry_kpis(DOC, "3111", revenue=26280030e6)
    assert k["backlog"]["new_orders"] == 23728318e6 and k["book_to_bill"] == round(23728318 / 26280030, 2)
    assert "contract_assets" in k["core"]


# ---- 주석 표: 방향이 다른 세 회사의 모양
def test_contract_estimates_rows_orientation():  # HD한국조선해양: 지표가 행, 합계 열
    from dart_kfa.industry_kpi import contract_estimates
    doc = "<P>총계약수익과 총계약원가의 추정치 변경 (단위 : 백만원)</P>" + T([
        ["", "조선", "해양플랜트", "부문 합계"],
        ["총계약수익의 변동", "(1,136,938)", "54,668", "(1,082,270)"],
        ["추정총계약원가의 변동", "(977,276)", "(119,499)", "(1,096,775)"],
        ["당기 손익에 미친 영향", "657,041", "135,690", "792,731"],
        ["미래 손익에 미칠 영향", "(816,703)", "38,477", "(778,226)"],
    ])
    e = contract_estimates(doc)
    assert e == {"revenue_change": -1082270e6, "cost_change": -1096775e6, "current_effect": 792731e6, "future_effect": -778226e6}


def test_contract_estimates_columns_orientation_thousand_won():  # 삼성중공업: 지표가 열, 천원
    from dart_kfa.industry_kpi import contract_estimates
    doc = "<P>총계약수익과 총계약원가의 추정치 변경 당기 (단위 : 천원)</P>" + T([
        ["", "", "", "추정총계약수익의 변동", "추정총계약원가의 변동", "보고기간 손익에 미치는 영향", "미래 손익에 미치는 영향", "계약자산의 변동"],
        ["부문", "보고부문", "조선해양", "1,206,366,423", "1,017,709,000", "299,581,868", "(110,924,445)", "299,581,868"],
        ["부문 합계", "1,198,725,402", "946,750,162", "380,553,878", "(128,578,638)", "380,553,878"],
    ])
    e = contract_estimates(doc)
    assert e["current_effect"] == 380553878e3 and e["future_effect"] == -128578638e3 and e["cost_change"] == 946750162e3


def test_loss_provision_both_orientations():
    from dart_kfa.industry_kpi import loss_provision
    hd = "<P>28. 충당부채 (연결) 기타충당부채에 대한 공시 당기 (단위 : 백만원)</P>" + T([
        ["", "공사손실충당부채", "하자보수충당부채", "기타충당부채 합계"],
        ["기초", "98,265", "143,193", "241,458"], ["전입액", "18,914", "63,811", "82,725"], ["기말", "76,342", "161,096", "237,438"],
    ])
    assert loss_provision(hd) == {"end": 76342e6, "begin": 98265e6}
    shi = "<P>충당부채 공사손실충당부채 당기 (단위 : 천원)</P>" + T([
        ["", "", "", "", "", "기초", "증감액", "기말"],
        ["기타충당부채", "손실부담계약충당부채", "부문", "보고부문", "조선해양", "88,766,009", "(85,467,998)", "3,298,011"],
    ])
    assert loss_provision(shi) == {"end": 3298011e3, "begin": 88766009e3}


def test_inventory_allowance_total_row_and_accounts():  # 삼성전자: 첫 줄이 '재고자산' 합계
    from dart_kfa.industry_kpi import inventory_allowance
    doc = "<P>8. 재고자산 (연결) 재고자산 세부내역 당기 (단위 : 백만원)</P>" + T([
        ["", "", "평가전금액", "재고자산 평가충당금", "장부금액 합계"],
        ["재고자산", "58,478,593", "(5,841,765)", "52,636,828"],
        ["재고자산", "제품 및 상품", "13,982,644", "(1,703,543)", "12,279,101"],
        ["반제품 및 재공품", "26,775,342", "(2,998,412)", "23,776,930"],
        ["기간동안 비용으로 인식한 재고자산의 원가", "", "", "199,140,734"],
    ])
    a = inventory_allowance(doc)
    assert a["gross"] == 58478593e6 and a["allowance"] == 5841765e6 and abs(a["ratio"] - 0.0999) < 1e-3
    assert a["by_account"][0]["name"] == "반제품및재공품"


# ---- 물량·수출 비중·방산 수주 (기아·한국전력·대한항공·HD현대일렉트릭·KAI 모양)
def test_volume_prefers_sales_row_then_production_total():
    from dart_kfa.industry_kpi import volume
    kepco = HEAD + "<TITLE>II. 사업의 내용</TITLE><P>최근 전력판매량 실적 및 증감율 ( 단위 : 억kWh, % )</P>" + T([
        ["구 분", "2025년", "2024년", "2023년"], ["전력판매량(*)", "5,494", "5,498", "5,460"], ["전년동기대비 증감율", "△0.1", "0.7", "△0.4"],
    ]) + "<TITLE>III. 재무에 관한 사항</TITLE>"
    v = volume(kepco)
    assert v["basis"] == "판매량" and v["series"] == {"2025": 5494.0, "2024": 5498.0, "2023": 5460.0}
    kia = HEAD + "<TITLE>II. 사업의 내용</TITLE><TITLE>3. 원재료 및 생산설비</TITLE><P>(2) 생산실적 및 가동률 (단위 : 대)</P>" + T([
        ["품 목", "사업소", "제82기('25)", "제81기('24)", "제80기('23)"],
        ["완성차 등", "국내공장", "1,597,342", "1,548,219", "1,606,253"],
        ["합 계", "2,851,092", "2,792,385", "2,890,355"],
    ]) + "<TITLE>4. 매출 및 수주상황</TITLE>"
    v = volume(kia)
    assert v["basis"] == "생산실적" and v["unit"] == "대" and v["series"]["2025"] == 2851092.0
    air = HEAD + "<TITLE>3. 원재료 및 생산설비</TITLE><P>(다) 생산실적 (단위: 여객-백만인km, 화물-백만톤km, 금액-백만원)</P>" + T([
        ["사업부문", "품목", "2025년", "2024년", "2023년"],
        ["수송", "금액", "수송", "금액", "수송", "금액"],
        ["항공운송", "1. 여객", "78,010", "9,844,711", "76,665", "9,778,603", "68,053", "9,013,850"],
    ]) + "<TITLE>4. 매출</TITLE>"
    assert volume(air)["series"] == {"2025": 78010.0, "2024": 76665.0, "2023": 68053.0}  # 수량 칸만


def test_export_share_from_sales_table():
    from dart_kfa.industry_kpi import export_share
    doc = HEAD + "<TITLE>4. 매출 및 수주상황</TITLE><P>가. 매출실적 (단위 : 백만원)</P>" + T([
        ["사업부문", "매출유형", "품 목", "제9기", "제8기", "제7기"],
        ["전기전자부문", "제품", "변압기", "수 출", "3,147,338", "2,368,875", "1,792,796"],
        ["국 내", "932,160", "953,474", "910,003"],
        ["합 계", "4,079,498", "3,322,349", "2,702,799"],
    ]) + "<TITLE>5. 위험관리</TITLE>"
    x = export_share(doc)
    assert abs(x["share"]["2025"] - 3147338 / 4079498) < 1e-4 and x["export"]["2025"] == 3147338e6


def test_backlog_defense_opening_closing_only():  # KAI: 보안상 기초·기말만, '수주잔고'는 표 앞 문장에
    doc = "<TITLE>4. 매출 및 수주상황</TITLE><P>나. 수주에 관한 사항 보안관계상 상세히 기재하지 아니하고 기초 수주잔고에서 순증감액을 표시한 후 기말잔고를 표시하였습니다.</P>" + \
        "<TABLE><TR><TD>(단위 : 억원)</TD></TR></TABLE>" + T([
            ["구 분", "기 초(2025.01.01)", "기 말(2025.12.31)", "비 고"],
            ["수량", "금액", "수량", "금액"],
            ["방 산", "-", "83,618", "-", "109,868", "-"],
            ["합 계", "-", "247,000", "-", "273,437", "-"],
        ]) + "<TITLE>5. 위험관리</TITLE>"
    b = order_backlog(doc)
    assert b["value"] == 273437e8 and b["note"]


# ---- v5: 주력 품목 매출·가로형 생산표·부문별 가격 대표값
def test_sales_mix_regroups_channels_and_skips_trailing_total():  # 기아 모양: 품목 내수/수출/합계, 끝에 전체 합계 내수/수출
    from dart_kfa.industry_kpi import sales_mix
    doc = HEAD + "<TITLE>4. 매출 및 수주상황</TITLE><P>(2) 별도 기준 매출현황 (단위 : 백만원)</P>" + T([
        ["매출 유형", "품목", "2025년", "2024년", "2023년"],
        ["제품", "승용", "내수", "100", "90", "80"], ["수출", "300", "210", "200"], ["합계", "400", "300", "280"],
        ["RV", "내수", "200", "200", "200"], ["수출", "400", "300", "300"], ["합계", "600", "500", "500"],
        ["합계", "내수", "300", "290", "280"], ["수출", "700", "510", "500"],
    ]) + "<TITLE>5. 위험관리</TITLE>"
    m = sales_mix(doc)
    assert [x["name"] for x in m["items"]] == ["RV", "승용"] and m["total"] == 1000e6
    assert m["items"][0]["share"] == 0.6 and m["items"][1]["yoy"] == round(400 / 300 - 1, 4)


def test_sales_mix_drops_share_columns_and_type_only_rows():  # 삼성바이오로직스 모양
    from dart_kfa.industry_kpi import sales_mix
    doc = HEAD + "<TITLE>4. 매출 및 수주상황</TITLE><P>가. 매출 실적 (1) 유형별 매출실적</P><TABLE><TR><TD>(단위 : 억원)</TD></TR></TABLE>" + T([
        ["사업부문", "매출유형", "품목", "2025년도", "2024년도", "2023년도"],
        ["금액", "비중", "금액", "비중", "금액", "비중"],
        ["CDMO", "제품 등", "항체의약품", "43,583", "95.6%", "33,804", "96.7%", "26,554", "90.4%"],
        ["서비스", "기타", "1,987", "4.4%", "1,167", "3.3%", "2,834", "9.6%"],
        ["합 계", "45,570", "100.0%", "34,971", "100.0%", "29,388", "100.0%"],
    ]) + "<TITLE>5. 위험관리</TITLE>"
    m = sales_mix(doc)
    assert m["items"][0]["name"] == "항체의약품" and m["items"][0]["share"] == round(43583 / 45570, 4)
    assert m["items"][0]["yoy"] == round(43583 / 33804 - 1, 4) and m["total"] == 45570e8


def test_transposed_production_table():  # 생산능력/생산실적/가동률이 줄
    from dart_kfa.industry_kpi import volume
    doc = HEAD + "<TITLE>3. 원재료 및 생산설비</TITLE><P>가동률을 산출합니다. (단위 : 배치)</P>" + T([
        ["구 분", "2025년도(제15기)", "2024년도(제14기)", "2023년도(제13기)"],
        ["생산능력", "1,034", "833", "733"], ["생산실적", "733", "626", "523"], ["가동률", "70.9%", "75.2%", "71.4%"],
    ]) + "<TITLE>4. 매출 및 수주상황</TITLE>"
    v = volume(doc)
    assert v["series"] == {"2025": 733.0, "2024": 626.0, "2023": 523.0} and v["unit"] == "배치"
    u = utilization(doc)
    assert abs(u["headline"] - 0.709) < 1e-9


def test_price_headline_uses_first_segment():  # 한국전력: 소매 판매단가 vs 자회사 도매가
    from dart_kfa.industry_kpi import price_trends
    doc = HEAD + "<TITLE>2. 주요 제품 및 서비스</TITLE><P>다. 주요 제품 등의 가격변동추이 (단위 : 원/kWh)</P>" + T([
        ["매출구분", "품 목", "회사", "제65기(2025)", "제64기(2024)", "제63기(2023)"],
        ["전기판매매출", "주 택 용", "한국전력공사", "110", "100", "90"],
        ["산 업 용", "120", "100", "90"],
        ["원자력발전 매출", "원자력", "한국수력원자력(주)", "50", "100", "90"],
        ["화력발전매출", "화 력", "남동발전", "60", "100", "90"],
    ]) + "<TITLE>3. 원재료 및 생산설비</TITLE>"
    p = price_trends(doc)
    assert p["products_basis"] == "전기판매매출" and abs(p["products_yoy"] - 0.15) < 1e-9
    assert {g["group"] for g in p["by_group"]["products"]} == {"전기판매매출", "원자력발전 매출", "화력발전매출"}


# ---- v6: 중간지주 회사별 수주잔고, 자동차 가격 매출 가중
def test_backlog_entities_split_by_company():  # 한화에어로스페이스 모양: 해당회사 칸, 이어지는 줄은 회사 칸 없음
    from dart_kfa.industry_kpi import backlog_entities
    doc = "<COMPANY-NAME AREGCIK=\"1\">한화에어로스페이스(주)</COMPANY-NAME><TITLE>4. 매출 및 수주상황</TITLE><P>나. 수주상황 (단위 : 백만원)</P>" + T([
        ["해당회사", "사업", "품목", "수주총액", "기납품액", "수주잔고"],
        ["한화에어로스페이스㈜및 해외 종속회사", "항공", "상세", "-", "44,747,710", "-", "13,946,620", "-", "30,801,090"],
        ["방산", "상세", "-", "52,614,515", "-", "17,716,814", "-", "34,897,701"],
        ["한화오션㈜ 및 종속회사", "해양", "상세", "-", "43,728,837", "-", "12,022,281", "-", "31,706,556"],
        ["합 계", "-", "141,091,062", "-", "43,685,715", "-", "97,405,347"],
    ]) + "<TITLE>5. 위험관리</TITLE>"
    es = backlog_entities(doc)
    assert [round(e["value"] / 1e12, 2) for e in es] == [65.7, 31.71]
    assert es[0]["is_self"] and not es[1]["is_self"] and es[0]["businesses"] == ["항공", "방산"]


def test_weighted_price_by_model_and_channel():
    from dart_kfa.industry_kpi import _weighted_price
    p = {"products": [{"name": "승 용", "channel": "dom", "yoy": 0.10}, {"name": "R V", "channel": "dom", "yoy": 0.0},
                      {"name": "R V", "channel": "exp", "yoy": 0.20}], "products_basis": None}
    mix = {"year": "2025", "items": [
        {"name": "RV", "series": {"2025": 400.0}, "by_channel": {"dom": {"2025": 100.0}, "exp": {"2025": 300.0}}},
        {"name": "승용", "series": {"2025": 100.0}, "by_channel": {"dom": {"2025": 100.0}}}]}
    w = _weighted_price(p, mix)
    assert w["n"] == 3 and abs(w["yoy"] - (100 * 0.10 + 100 * 0 + 300 * 0.20) / 500) < 1e-9


# ---- v7: 감사보고서 주석 (비상장 외감사: 고려해운 모양)
def test_audit_notes_fleet_lease_lcm():
    from dart_kfa.industry_kpi import fleet, inventory_lcm, lease_commitments
    doc = ("<P>당기말과 전기말 현재 당사가 보유한 선박의 운항능력은 각각 152,790 TEU 및 156,031 TEU입니다.</P>"
           "<P>향후 지급할 최소리스료는 다음과 같습니다.</P>" + T([
               ["(단위: 천원, USD)"], ["연도", "선박", "컨테이너", "차량운반구"],
               ["2026년", "USD 147,652,840", "USD 45,703,026", "323,461"],
               ["합 계", "USD 668,123,689", "USD 106,343,448", "665,183"]])
           + "<P>5. 재고자산의 평가 (단위: 천원)</P>" + T([
               ["구 분", "취득원가", "저가법 평가액"], ["당기말", "전기말", "당기말", "전기말"],
               ["저장품(*)", "53,537,968", "60,858,336", "51,039,897", "59,599,975"]]))
    f = fleet(doc)
    assert f["current"] == 152790 and f["prior"] == 156031 and f["unit"] == "TEU"
    ls = lease_commitments(doc)["items"]
    assert ls[0] == {"asset": "선박", "value": 668123689.0, "currency": "USD", "within_1y": 147652840.0}
    assert ls[2]["currency"] == "KRW" and ls[2]["value"] == 665183e3
    l = inventory_lcm(doc)
    assert l["allowance"] == (53537968 - 51039897) * 1e3 and l["items"] == ["저장품"]
