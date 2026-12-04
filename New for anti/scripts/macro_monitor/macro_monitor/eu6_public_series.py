"""Germany, France, Italy, Spain (euro area) and Sweden, Poland (own currencies): one card list per country,
all keyless -- ECB Data Portal, Eurostat, BIS, and Yahoo month-end closes for indices and USD crosses.

What each country gets, and why it differs:
  * Policy rate: euro members share the ECB deposit rate; Sweden and Poland read their own central bank's
    rate from BIS WS_CBPOL (Riksbank policy rate, NBP reference rate).
  * Liquidity: national M3 is not published (the ECB only gives national *contributions* through NCB
    sites). Euro members get the TARGET2 balance (ECB TGB) and household-loan growth (ECB BSI); Sweden and
    Poland get private-sector credit / GDP (BIS WS_TC, quarterly).
  * Poland's equity card is the MSCI Poland ETF (EPOL, USD): Yahoo has no WIG20 history and stooq answers
    with a bot check.
Not here: national PMIs (S&P Global, licensed), CDS, national CPI definitions (HICP is used throughout so
the six compare like for like), Bund 2-year (only Germany has one on the ECB portal's yield curve).
"""

from __future__ import annotations

from . import emu_public_series as _emu  # noqa: F401  (registers the € formats: bn1eurs, tn_eur2)
from . import us_public_series as ups
from .world_public_series import Card, card, monthly_last, spread_bp

_ECB = "https://data.ecb.europa.eu/data/datasets/{ds}"
_ESTAT = "https://ec.europa.eu/eurostat/databrowser/view/{ds}/default/table"
_BIS = "https://data.bis.org/topics/{t}"
_YAHOO = "https://finance.yahoo.com/quote/{s}"

# iso3 -> (iso2, name, currency, equity (id, label, yahoo symbol), policy-rate card or None for the ECB)
COUNTRIES = {
    "DEU": ("DE", "독일", "EUR", ("dax40", "DAX 40", "^GDAXI"), None),
    "FRA": ("FR", "프랑스", "EUR", ("cac40", "CAC 40", "^FCHI"), None),
    "ITA": ("IT", "이탈리아", "EUR", ("ftse_mib", "FTSE MIB", "FTSEMIB.MI"), None),
    "ESP": ("ES", "스페인", "EUR", ("ibex35", "IBEX 35", "^IBEX"), None),
    "SWE": ("SE", "스웨덴", "SEK", ("omxs30", "OMX 스톡홀름 30", "^OMX"), ("riksbank_rate", "릭스방크 정책금리", "스웨덴 릭스방크")),
    "POL": ("PL", "폴란드", "PLN", ("msci_poland", "MSCI 폴란드 (EPOL, 달러)", "EPOL"), ("nbp_ref_rate", "NBP 기준금리", "폴란드 중앙은행(NBP)")),
}
GDP_SOURCE = "eurostat:namq_10_gdp"
_DE10 = "M.DE.L.L40.CI.0000.EUR.N.Z"


def _gdp(geo: str, unit: str) -> str:
    return f"geo={geo}&unit={unit}&s_adj=SCA&na_item=B1GQ"


def cards_for(iso3: str) -> list[Card]:
    geo, name, cur, (eq_id, eq_label, eq_sym), own_rate = COUNTRIES[iso3]
    euro = cur == "EUR"
    ten = f"M.{geo}.L.L40.CI.0000.{cur}.N.Z"
    out: list[Card] = []
    if euro:
        out += [
            card("deposit_facility", "monthly", "%", "pct2", "ECB 수신금리 DFR",
                 f"{name}는 유로존이라 ECB 예금금리(DFR)가 정책금리입니다. 각 달 말, 최신 점은 최근 영업일. ECB FM.",
                 "ecb:FM.DFR", _ECB.format(ds="FM"),
                 lambda f: monthly_last(f.get("ecb", "FM", "D.U2.EUR.4F.KR.DFR.LEV")), category="rates"),
            card("target2_balance", "monthly", "bn_eur", "bn1eurs", "TARGET2 잔액",
                 f"{name} 중앙은행의 유로시스템 내 TARGET2 순채권(+)·순채무(−), 월말, 십억 유로. ECB TGB. "
                 "자금이 이 나라로 들어오면 늘고, 빠져나가면 줄어듭니다.",
                 f"ecb:TGB.{geo}", _ECB.format(ds="TGB"),
                 lambda f, k=f"M.{geo}.N.A094T.U2.EUR.E": ups.scale(f.get("ecb", "TGB", k), 1e-3),
                 chart="bar", category="liquidity"),
            card("hh_loans_yoy", "monthly", "%", "pct1", "가계대출 증가율",
                 f"{name} 은행의 가계대출 잔액 전년 대비 증가율(ECB BSI)입니다.",
                 f"ecb:BSI.{geo}.A20.2250", _ECB.format(ds="BSI"),
                 lambda f, k=f"M.{geo}.N.A.A20.A.I.U2.2250.Z01.A": f.get("ecb", "BSI", k), category="liquidity"),
            card("eurusd", "monthly", "FX", "fx4", "EUR/USD",
                 "유로/달러 월말 종가입니다(Yahoo EURUSD=X).", "yahoo:EURUSD=X", _YAHOO.format(s="EURUSD=X"),
                 lambda f: f.get("yahoo", "EURUSD=X"), category="fx"),
        ]
    else:
        rid, rlabel, inst = own_rate
        out += [
            card(rid, "monthly", "%", "pct2", rlabel, f"{inst}의 정책금리, 월말 기준. BIS WS_CBPOL.",
                 f"bis:WS_CBPOL:M.{geo}", _BIS.format(t="CBPOL"),
                 lambda f, k=f"M.{geo}": f.get("bisflow", "WS_CBPOL", k), category="rates"),
            card("private_credit_gdp", "quarterly", "%", "pct1", "민간신용 / GDP",
                 f"{name} 민간 비금융부문(가계+기업) 신용 잔액 / GDP, 분기. BIS WS_TC(구조단절 보정).",
                 f"bis:WS_TC:Q.{geo}.P.A.M.770.A", _BIS.format(t="TOTAL_CREDIT"),
                 lambda f, k=f"Q.{geo}.P.A.M.770.A": f.get("bisflow", "WS_TC", k, "2.0"), category="liquidity"),
            card("household_credit_gdp", "quarterly", "%", "pct1", "가계신용 / GDP",
                 f"{name} 가계 신용 잔액 / GDP, 분기. BIS WS_TC.",
                 f"bis:WS_TC:Q.{geo}.H.A.M.770.A", _BIS.format(t="TOTAL_CREDIT"),
                 lambda f, k=f"Q.{geo}.H.A.M.770.A": f.get("bisflow", "WS_TC", k, "2.0"), category="liquidity"),
            card(f"usd{cur.lower()}", "monthly", "FX", "num2", f"USD/{cur}",
                 f"달러/{cur} 월말 종가입니다(Yahoo {cur}=X). 오르면 {cur} 약세.", f"yahoo:{cur}=X",
                 _YAHOO.format(s=f"{cur}=X"), lambda f, s=f"{cur}=X": f.get("yahoo", s), category="fx"),
            card(f"eur{cur.lower()}", "monthly", "FX", "num2", f"EUR/{cur}",
                 f"유로/{cur} 월평균 기준환율입니다(ECB EXR). 오르면 {cur} 약세.", f"ecb:EXR.{cur}",
                 _ECB.format(ds="EXR"), lambda f, k=f"M.{cur}.EUR.SP00.A": f.get("ecb", "EXR", k), category="fx"),
        ]
    out += [
        card("bond_10y", "monthly", "%", "pct2", "국채 10년",
             f"{name} 국채 10년 수익률 월평균(ECB 장기금리 통계, EU 수렴기준 금리)입니다.",
             f"ecb:IRS.{geo}", _ECB.format(ds="IRS"), lambda f, k=ten: f.get("ecb", "IRS", k), category="rates"),
        card("sovereign_debt", "quarterly", "%", "pct1", "정부부채 / GDP",
             f"{name} 일반정부 부채(마스트리히트 기준) / GDP, 분기. Eurostat gov_10q_ggdebt.",
             "eurostat:gov_10q_ggdebt", _ESTAT.format(ds="gov_10q_ggdebt"),
             lambda f, g=geo: f.get("eurostat", "gov_10q_ggdebt", f"geo={g}&unit=PC_GDP&sector=S13&na_item=GD"),
             category="rates"),
        card("current_account", "monthly", "bn_eur", "bn1eurs", "경상수지",
             f"{name} 대외 경상수지(월, 원계열, 십억 유로)입니다. Eurostat ei_bpm6ca_m.",
             "eurostat:ei_bpm6ca_m", _ESTAT.format(ds="ei_bpm6ca_m"),
             lambda f, g=geo: ups.scale(f.get("eurostat", "ei_bpm6ca_m",
                                              f"geo={g}&partner=WRL_REST&bop_item=CA&stk_flow=BAL&s_adj=NSA"
                                              "&sector10=S1&sectpart=S1&currency=MIO_EUR"), 1e-3),
             chart="bar", category="fx"),
        card(eq_id, "monthly", "index", "num0", eq_label, f"{eq_label} 월말 종가입니다(Yahoo {eq_sym}).",
             f"yahoo:{eq_sym}", _YAHOO.format(s=eq_sym), lambda f, s=eq_sym: f.get("yahoo", s), category="equity"),
        card("gdp_qoq", "quarterly", "%", "pct1", "실질GDP QoQ",
             f"{name} 실질GDP(연쇄가격, 계절·영업일조정) 전기 대비 %입니다(연율 아님). Eurostat namq_10_gdp.",
             "eurostat:namq_10_gdp", _ESTAT.format(ds="namq_10_gdp"),
             lambda f, g=geo: f.get("eurostat", "namq_10_gdp", _gdp(g, "CLV_PCH_PRE")), category="growth"),
        card("gdp_yoy", "quarterly", "%", "pct1", "실질GDP YoY",
             f"{name} 실질GDP 전년 동기 대비입니다. Eurostat namq_10_gdp.", "eurostat:namq_10_gdp",
             _ESTAT.format(ds="namq_10_gdp"),
             lambda f, g=geo: f.get("eurostat", "namq_10_gdp", _gdp(g, "CLV_PCH_SM")), category="growth"),
        card("unemployment", "monthly", "%", "pct1", "실업률",
             f"{name} 실업률(ILO 기준, 계절조정)입니다. Eurostat une_rt_m.", "eurostat:une_rt_m",
             _ESTAT.format(ds="une_rt_m"),
             lambda f, g=geo: f.get("eurostat", "une_rt_m", f"geo={g}&s_adj=SA&age=TOTAL&sex=T&unit=PC_ACT"),
             category="growth"),
        card("ip_yoy", "monthly", "%", "pct1", "산업생산 YoY",
             f"{name} 산업생산(광업·제조업·전기가스, 영업일조정) 전년 동월 대비입니다. Eurostat sts_inpr_m.",
             "eurostat:sts_inpr_m", _ESTAT.format(ds="sts_inpr_m"),
             lambda f, g=geo: f.get("eurostat", "sts_inpr_m", f"geo={g}&indic_bt=PRD&nace_r2=B-D&s_adj=CA&unit=PCH_SM"),
             chart="bar", category="growth"),
        card("esi", "monthly", "index", "num1", "경기심리지수 ESI",
             f"EU 집행위원회 경기심리지수(ESI, 장기평균=100)입니다. 100 아래면 평균보다 비관. Eurostat ei_bssi_m_r2.",
             "eurostat:ei_bssi_m_r2", _ESTAT.format(ds="ei_bssi_m_r2"),
             lambda f, g=geo: f.get("eurostat", "ei_bssi_m_r2", f"geo={g}&indic=BS-ESI-I&s_adj=SA"), category="growth"),
        card("house_price_yoy", "quarterly", "%", "pct1", "주택가격 YoY",
             f"{name} 주택가격(명목) 전년 동기 대비입니다. BIS WS_SPP.", f"bis:WS_SPP:Q.{geo}.N.771",
             _BIS.format(t="RPP"), lambda f, k=f"Q.{geo}.N.771": f.get("bisflow", "WS_SPP", k),
             chart="bar", category="growth"),
        card("hicp_yoy", "monthly", "%", "pct1", "HICP YoY",
             f"{name} 조화소비자물가(HICP) 전년 동월 대비입니다. Eurostat prc_hicp_minr(ECOICOP 2판).",
             "eurostat:prc_hicp_minr", _ESTAT.format(ds="prc_hicp_minr"),
             lambda f, g=geo: f.get("eurostat", "prc_hicp_minr", f"unit=RCH_A&geo={g}&coicop18=TOTAL"),
             category="inflation"),
        card("core_hicp_yoy", "monthly", "%", "pct1", "근원 HICP",
             f"{name} HICP(에너지·식품·주류·담배 제외) 전년 동월 대비입니다. Eurostat prc_hicp_minr.",
             "eurostat:prc_hicp_minr", _ESTAT.format(ds="prc_hicp_minr"),
             lambda f, g=geo: f.get("eurostat", "prc_hicp_minr", f"unit=RCH_A&geo={g}&coicop18=TOT_X_NRG_FOOD"),
             category="inflation"),
    ]
    if iso3 != "DEU":
        out.append(card("spread_vs_bund", "monthly", "bp", "bp0", "독일 대비 10년 스프레드",
                        f"{name} − 독일 10년 국채 수익률 월평균 차이(bp)입니다. 재정·신용 위험 프리미엄.",
                        f"ecb:IRS.{geo}-DE", _ECB.format(ds="IRS"),
                        lambda f, k=ten: spread_bp(f.get("ecb", "IRS", k), f.get("ecb", "IRS", _DE10)),
                        category="rates"))
    return out


CARDS_BY_ISO = {iso: cards_for(iso) for iso in COUNTRIES}
