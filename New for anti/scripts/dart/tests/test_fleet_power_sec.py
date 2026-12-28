"""선대·기단 구성, 발전 실적, 비상장 주주 표, 미국 산업 틀: 실제 공시 표 모양을 줄인 예."""
from dart_kfa import industry_kpi as ik
from dart_kfa.audit_fs import audit_shareholders
from dart_kfa.sec_industry import profile, sec_industry


def T(rows):
    return "<TABLE>" + "".join("<TR>" + "".join(f"<TD>{c}</TD>" for c in r) + "</TR>" for r in rows) + "</TABLE>"


HEAD = '<TU AUNIT="PERIODTO" AUNITVALUE="20251231">2025.12.31</TU>'


def test_only_shipping_air_power_are_reread():
    assert ik.kpi_version("50112") == ik.kpi_version("51100") == ik.kpi_version("35113") == 8
    assert ik.kpi_version("26429") == ik.kpi_version(None) == ik.VERSION == 7


def test_aircraft_by_model_with_lease_and_prefers_whole_sum():
    doc = HEAD + ("<TITLE>1. 사업의 개요</TITLE><P>당사는 2025년 12월말 기준 리스계약을 통하여 B737-800 19대, B737-8 5대, B777-200 4대, "
                  "B737-900 3대 총 31대의 항공기를 보유하고 있습니다.</P>")
    f = ik.fleet_for(doc, "51100")
    assert f["current"] == 31 and f["tenure"] == [{"name": "리스", "count": 31}]
    assert [(i["name"], i["count"]) for i in f["items"]][0] == ("B737-800", 19)
    assert ik.fleet_for(doc, "26429") is None  # 다른 업종의 '총 N대'는 기단이 아니다


def test_ships_from_operating_days_and_basis_only_when_defined():
    rows = [["선종", "제25기 운항가능일수", "제24기 운항가능일수"], ["벌크", "73,000", "69,350"], ["LNG", "3,650", "1,825"]]
    body = HEAD + "<TITLE>3. 원재료 및 생산설비</TITLE>" + T(rows)
    f = ik.fleet_for(body, "50112")
    assert (f["current"], f["prior"]) == (210.0, 195.0) and f["items"][1] == {"name": "LNG", "count": 10.0, "prior": 5.0}
    assert "용선" not in f["basis"]
    assert "사선 + 용선" in ik.fleet_for(body + "<P>운항가능일수 = (사선척수 x 365일) + 용선 운항일수</P>", "50112")["basis"]


def _power(unit_cap="MW", cap=("1,000", "1,000", "900"), gen=("4,380", "4,000", "3,900"), price=("제25기", "제24기", "제23기"), pv=("150.0", "160.0", "170.0")):
    return (HEAD + "<TITLE>2. 주요 제품 및 서비스</TITLE><P>나. 주요 제품 등의 가격변동추이 (단위 : 원/kWh)</P>" + T([["품 목", *price], ["전 기", *pv]])
            + "<TITLE>3. 원재료 및 생산설비</TITLE><P>가. 주요 원재료의 현황 (단위 : 백만원, %)</P>"
            + T([["품목", "매입처", "매입액", "비율"], ["유연탄", "Glencore 외", "300,000", "75.0"], ["LNG", "한국가스공사", "138,000", "25.0"], ["합 계", "438,000", "100"]])
            + "<P>다. 생산능력</P>" + T([[f"(단위 : {unit_cap})"]]) + T([["사업부문", "품목", "사업소", "제25기", "제24기", "제23기"], ["발전", "전기", "가발전소", *cap], ["난방", "열", "가발전소", "900", "900", "900"]])
            + "<P>라. 생산실적</P>" + T([["(단위 : GWh, Gcal)"]])
            + T([["사업부문", "품목", "사업소", "제25기", "제24기", "제23기"], ["발전", "전기", "가발전소", *gen], ["지역난방", "열(Gcal)", "가발전소", "413,463", "404,778", "362,976"]]))


def test_generation_capacity_output_price_and_fuel():
    g = ik.generation(_power())
    assert g["capacity"]["mw"] == 1000 and g["output"]["gwh"] == 4380  # 열(Gcal)은 더하지 않는다
    assert g["load_factor"]["series"]["2025"] == 0.5 and g["load_factor"]["series"]["2024"] == round(4000 / 8784, 4)
    assert g["price"]["series"] == {"2025": 150.0, "2024": 160.0, "2023": 170.0}
    assert g["fuel"]["value"] == 438000e6 and g["fuel"]["per_kwh"] == 100.0


def test_oldest_first_header_is_not_read_backwards():
    # 한국동서발전 가격 표: 제21기 … 제25기 순서
    doc = _power(price=("제23기", "제24기", "제25기"), pv=("170.0", "160.0", "150.0"))
    assert ik.generation(doc)["price"]["value"] == 150.0
    assert ik.price_trends(doc)["products"][0]["values"] == {"2025": 150.0, "2024": 160.0, "2023": 170.0}
    assert ik._period_years(["2025년", "2024년"], 2025) == [2025, 2024] and ik._period_years(["당기", "전기"], 2025) == [2025, 2024]


def test_commissioning_year_above_full_load_is_dropped():
    g = ik.generation(_power(unit_cap="GWh", cap=("10,742", "912", "-"), gen=("5,406", "1,387", "-")))
    assert set(g["load_factor"]["series"]) == {"2025"}


def test_generation_only_for_power_companies():
    assert "generation" in ik.industry_kpis(_power(), "35113") and "generation" not in ik.industry_kpis(_power(), "20119")


def test_shareholder_table_shapes():
    a = T([["주주명", "주식수", "지분율"], ["한국서부발전(주)", "14,400,000주", "48.6%"], ["GS에너지(주)", "12,600,000주", "42.6%"], ["(주)하나은행", "2,600,000주", "8.8%"]])
    assert [(h["name"], h["shares"], h["ratio"]) for h in audit_shareholders(a)][0] == ("한국서부발전(주)", 14400000.0, 0.486)
    two = T([["주 주 명", "소유주식수(주)", "지분율(%)"], ["보통주", "우선주", "보통주", "우선주"], ["보임코퍼레이션(주)", "12,566,000", "3,920,000", "51.37", "62.82"],
             ["한국남동발전(주)", "11,900,000", "2,320,000", "48.63", "37.18"]])
    assert [h["ratio"] for h in audit_shareholders(two)] == [0.5137, 0.4863]
    # 투자주식 표처럼 지분율 합이 100%가 아니면 주주로 읽지 않는다
    assert audit_shareholders(T([["주주명", "주식수", "지분율"], ["가", "100", "5%"], ["나", "100", "7%"]])) == []


def _facts(**tags):
    gaap = {}
    for tag, vals in tags.items():
        flow = tag in ("Revenues", "NetIncomeLoss", "CostOfRevenue", "ResearchAndDevelopmentExpense", "ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost")
        gaap[tag] = {"units": {"USD": [{"end": f"{y}-12-31", "val": v, "form": "10-K", "filed": f"{y + 1}-02-01", "accn": "x",
                                        **({"start": f"{y}-01-01"} if flow else {})} for y, v in vals.items()]}}
    return {"facts": {"us-gaap": gaap}}


def test_sec_industry_frame():
    f = _facts(Revenues={2024: 100, 2025: 200}, CostOfRevenue={2024: 50, 2025: 100}, RevenueRemainingPerformanceObligation={2024: 300, 2025: 500},
               InventoryNet={2024: 20, 2025: 40}, InventoryFinishedGoodsNetOfReserves={2025: 30}, ResearchAndDevelopmentExpense={2025: 1},
               ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost={2025: 20}, ContractualObligation={2025: 999},
               UnrecordedUnconditionalPurchaseObligationBalanceSheetAmount={2025: 18}, PurchaseObligation={2025: 24}, PurchaseObligationDueInNextTwelveMonths={2025: 11})
    k = sec_industry(f, "3721", "2025-12-31")
    assert k["profile"]["id"] == "us_aero" and k["core"][:2] == ["backlog", "backlog_years"] and k["backlog_years"] == 2.5
    assert k["inventory"]["days"]["2025"] == 146.0 and k["inventory"]["mix"] == {"완제품": 30, "태그 없는 나머지": 10}
    assert k["rd"]["values"]["2025"] == 20
    assert (k["purchase_commitments"]["value"], k["purchase_commitments"]["within_1y"]) == (24, 11)
    assert sec_industry(f, "6021", "2025-12-31") is None and profile(None)[0] == "us_general"
    only_total = _facts(Revenues={2025: 1}, ContractualObligation={2025: 999})
    assert sec_industry(only_total, "5961", "2025-12-31") is None  # 부채·리스가 섞인 총계는 구매 약정이 아니다
