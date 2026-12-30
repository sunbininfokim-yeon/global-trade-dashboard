"""News beside the US macro cards: official releases first, press articles behind a toggle. Free, keyless.

official  the agency that publishes the number, newest first:
          Fed monetary-policy press RSS (federalreserve.gov/feeds/press_monetary.xml),
          BEA RSS (apps.bea.gov/rss/rss.xml, items carry the release name),
          Treasury debt-management releases already collected in config/ust_toolkit_feed_v1.json,
          BLS: bls.gov refuses automated clients (403), so the card links the release's 'latest' page instead
          of reading it -- no fetch, no workaround.
press     Google News RSS search (English and Korean) with a per-card query, kept only when the headline names
          the card's subject (REQUIRE), within the last 45 days.

Taiwan (TW_CARDS): the central bank's press-release RSS (cbc.gov.tw, filtered per card by a title pattern),
CIER's PMI release feed, and the exchange's report page as a link; press from the same Google News search with
the headline required to name Taiwan.

Korea (KR_CARDS): the Bank of Korea's monetary-policy and statistics-release RSS (bok.or.kr), Statistics Korea's
press RSS (국가데이터처, mods.go.kr), the finance ministry's press RSS (mofe.go.kr) and the trade ministry's press
RSS (motir.go.kr, which answers POST only -- the method its own RSS button uses), each filtered per card by a
title pattern; FSS statistics (FISIS), ECOS and KRX as links. The FSC feed answers 503 to scripts and is left out.
English press must name Korea; Korean press about another country (미국 CPI, 중국 수출...) is dropped.

Written onto each card as `news_official` and `news_press` (lists of {title, url, source, published_at});
macro.js mmNewsRail shows the official list with a toggle to the press list.
"""

from __future__ import annotations

import html as _html
import json
import re
import subprocess
import time
from datetime import date, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Callable
from urllib.parse import quote

FED = "https://www.federalreserve.gov/feeds/press_monetary.xml"
FED_SPEECH = "https://www.federalreserve.gov/feeds/speeches.xml"
FED_TESTIMONY = "https://www.federalreserve.gov/feeds/testimony.xml"
BEA = "https://apps.bea.gov/rss/rss.xml"
CBC_TW = "https://www.cbc.gov.tw/tw/rss-302-1.xml"
CIER_PMI = "https://www.cier.edu.tw/eco_cat/pmi-ch/feed/"
BOK_MPC = "https://www.bok.or.kr/portal/bbs/P0000559/news.rss?menuNo=200690"     # 통화정책방향, 의사록, 금융안정
BOK_STATS = "https://www.bok.or.kr/portal/bbs/B0000501/news.rss?menuNo=201263"   # 경제통계 보도자료
BOK_OUTLOOK = "https://www.bok.or.kr/portal/bbs/P0002359/news.rss?menuNo=200066"  # 경제전망보고서 (2월·5월·8월·11월)
BOK_SPEECH = "https://www.bok.or.kr/portal/bbs/P0002575/news.rss?menuNo=200041"   # 주요연설문
BOK_ETC = "https://www.bok.or.kr/portal/bbs/B0000502/news.rss?menuNo=201265"      # 보도자료(기타): 외환보유액, 물가상황점검회의
MODS = "https://mods.go.kr/board.es?mid=a10301010000&bid=a103010100&act=rss"     # 국가데이터처 보도자료
MOEF = "https://mofe.go.kr/com/detailRssTagService.do?bbsId=MOSFBBS_000000000028"  # 재정경제부 보도·참고자료
MOTIR = "https://www.motir.go.kr/kor/article/ATCL3f49a5a8c/rss"
BOE = "https://www.bankofengland.co.uk/rss/"                                     # + news | publications | speeches | statistics
ONS = "https://www.ons.gov.uk/releasecalendar?rss"                               # ~10 latest releases
HMT = "https://www.gov.uk/government/organisations/hm-treasury.atom"
BOJ = "https://www.boj.or.jp/en/rss/whatsnew.xml"                                # English, about a month of posts
MOF_JP = "https://www.mof.go.jp/english/news.rss"
NBS = "https://www.stats.gov.cn/sj/zxfb/rss.xml"
RBI_PRESS = "https://www.rbi.org.in/pressreleases_rss.xml"                         # 10 latest
RBI_NOTIF = "https://www.rbi.org.in/notifications_rss.xml"                                 # 数据发布, ~500 posts                  # 산업통상부 보도/해명 (POST)
FED_OTHER = "https://www.federalreserve.gov/feeds/press_other.xml"      # surveys of banks (SFOS) are announced here, not in the monetary feed
FEEDS = {"fed": FED, "fed_other": FED_OTHER, "fed_speech": FED_SPEECH, "fed_testimony": FED_TESTIMONY, "bea": BEA, "cbc": CBC_TW, "cier": CIER_PMI,
         "bok_mpc": BOK_MPC, "bok": BOK_STATS, "bok_outlook": BOK_OUTLOOK, "bok_speech": BOK_SPEECH, "bok_etc": BOK_ETC, "mods": MODS, "moef": MOEF, "motir": MOTIR,
         "boe_news": BOE + "news", "boe_pub": BOE + "publications", "boe_speech": BOE + "speeches",
         "boe_stats": BOE + "statistics", "ons": ONS, "hmt": HMT, "boj": BOJ, "mof_jp": MOF_JP, "nbs": NBS, "rbi_press": RBI_PRESS, "rbi_notif": RBI_NOTIF}
POST_FEEDS = {"motir"}
# Feed posts that are official but crowd out what the card is about: the Board's discount-rate minutes take two of
# the six slots on every Fed card and pushed the September dot plot off the rate card.
NOISE = {"fed": re.compile(r"discount rate meetings", re.I),
         # Japan's MoF posts every bill auction and the daily JGB rate table: dozens a week, none of them news.
         "mof_jp": re.compile(r"Treasury Discount Bills|Special Participants|^Interest Rate \("),
         # RBI posts a redemption-price notice for every Sovereign Gold Bond tranche: gold, but not gold loans.
         "rbi_press": re.compile(r"Sovereign Gold Bond", re.I),
         "rbi_notif": re.compile(r"Sovereign Gold Bond", re.I)}
# Speeches and testimony about policy, not supervision or community banking. Topic, not speaker: no names.
_FED_TALK = "fed_speech:[Mm]onetary [Pp]olicy|[Oo]utlook|[Ii]nflation|[Ee]conomy|[Ll]abor [Mm]arket"
_FED_HILL = "fed_testimony:[Mm]onetary [Pp]olicy"
_FED_SFOS = "fed_other:[Ss]enior [Ff]inancial [Oo]fficers?"
SOURCE_CAP = {"한국은행 연설": 1, "연준 연설": 2, "연준 의회 증언": 1, "영란은행 연설": 2}
TREASURY_STORE = Path(__file__).resolve().parents[1] / "config" / "ust_toolkit_feed_v1.json"
GNEWS = "https://news.google.com/rss/search?q={q}&{loc}"
LOC = {"en": "hl=en-US&gl=US&ceid=US:en", "ko": "hl=ko&gl=KR&ceid=KR:ko"}
KEEP_OFFICIAL, KEEP_PRESS, PRESS_DAYS = 6, 8, 45

# Official pages for sources with no free feed (or one that refuses automated readers): linked, never fetched.
LINKS = {
    "rmp": ("뉴욕연준 국채 매입 일정(RMP·재투자) — 최신", "https://www.newyorkfed.org/markets/domestic-market-operations/monetary-policy-implementation/treasury-securities/treasury-securities-operational-details"),
    "h41": ("연준 H.4.1 대차대조표 — 최신", "https://www.federalreserve.gov/releases/h41/"),
    "h6": ("연준 H.6 통화량(M2) — 최신", "https://www.federalreserve.gov/releases/h6/"),
    "h8": ("연준 H.8 은행 자산·부채 — 최신", "https://www.federalreserve.gov/releases/h8/"),
    "g17": ("연준 G.17 산업생산·가동률 — 최신", "https://www.federalreserve.gov/releases/g17/"),
    "g19": ("연준 G.19 소비자신용 — 최신", "https://www.federalreserve.gov/releases/g19/"),
    "chargeoff": ("연준 대출 연체율·상각률 통계 — 최신", "https://www.federalreserve.gov/releases/chargeoff/"),
    "sloos": ("연준 고위대출담당자 설문(SLOOS) — 최신", "https://www.federalreserve.gov/data/sloos.htm"),
    "z1": ("연준 Z.1 금융계정 — 최신", "https://www.federalreserve.gov/releases/z1/"),
    "sofr": ("뉴욕연준 SOFR — 최신", "https://www.newyorkfed.org/markets/reference-rates/sofr"),
    "fima": ("뉴욕연준 FIMA 레포 창구", "https://www.newyorkfed.org/markets/fima-repo-facility"),
    "yield": ("미 재무부 일별 국채 금리 — 최신", "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_yield_curve"),
    "real_yield": ("미 재무부 일별 실질 금리(TIPS) — 최신", "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_real_yield_curve"),
    "buyback": ("미 재무부 바이백 결과 — 최신", "https://www.treasurydirect.gov/auctions/buybacks/"),
    "debt": ("미 재무부 Debt to the Penny — 최신", "https://fiscaldata.treasury.gov/datasets/debt-to-the-penny/"),
    "mts": ("미 재무부 월간 재정보고서(MTS) — 최신", "https://fiscaldata.treasury.gov/datasets/monthly-treasury-statement/"),
    "fdic_qbp": ("FDIC 분기 은행 보고서(QBP) — 최신", "https://www.fdic.gov/quarterly-banking-profile"),
    "adp": ("ADP 전미 고용보고서 — 최신", "https://adpemploymentreport.com/"),
    "jolts": ("BLS 구인·이직 보고서(JOLTS) — 최신", "https://www.bls.gov/news.release/jolts.nr0.htm"),
    "ercot_bz": ("ERCOT Batch Zero 심사 보고서 (2026-12-10)", "https://www.ercot.com/files/docs/2026/12/10/Batch_Zero_Verification_and_Audit_Report_2026-12-10-.pdf"),
    "claims": ("미 노동부 주간 실업수당 청구 — 최신", "https://www.dol.gov/ui/data.pdf"),
    "eia_elec": ("EIA 전력 월보 — 최신", "https://www.eia.gov/electricity/monthly/"),
    "cleveland": ("클리블랜드 연은 절사평균 CPI — 최신", "https://www.clevelandfed.org/indicators-and-data/median-cpi"),
    "mxp": ("BLS 수출입물가 보도자료 — 최신", "https://www.bls.gov/news.release/ximpim.nr0.htm"),
    "pmms": ("프레디맥 주간 모기지 금리(PMMS) — 최신", "https://www.freddiemac.com/pmms"),
    "case_shiller": ("S&P 케이스-실러 주택가격지수 — 최신", "https://www.spglobal.com/spdji/en/index-family/indicators/sp-corelogic-case-shiller/"),
    "census_c30": ("센서스 건설 지출 — 최신", "https://www.census.gov/construction/c30/current/index.html"),
    "fred_hy": ("ICE BofA 하이일드 OAS (FRED) — 최신", "https://fred.stlouisfed.org/series/BAMLH0A0HYM2"),
    "fred_sahm": ("Sahm 규칙 실시간 지표 (FRED) — 최신", "https://fred.stlouisfed.org/series/SAHMREALTIME"),
    "fred_bei": ("10년 기대인플레이션 BEI (FRED) — 최신", "https://fred.stlouisfed.org/series/T10YIE"),
    "twse_bfi": ("대만증권거래소 3대 법인 매매 금액 — 최신", "https://www.twse.com.tw/zh/trading/foreign/bfi82u.html"),
    "twse_index": ("대만증권거래소 시장 거래 정보(가권) — 최신", "https://www.twse.com.tw/zh/trading/historical/fmtqik.html"),
    "cbc_stats": ("대만 중앙은행 통계 데이터베이스", "https://cpx.cbc.gov.tw/"),
    "ecos": ("한국은행 경제통계시스템(ECOS)", "https://ecos.bok.or.kr/"),
    "fisis": ("금융감독원 금융통계정보시스템(FISIS)", "https://fisis.fss.or.kr/"),
    "krx": ("한국거래소 정보데이터시스템", "https://data.krx.co.kr/"),
    "kr_debt": ("e-나라지표 국가채무 — 최신", "https://www.index.go.kr/unity/potal/main/EachDtlPageDetail.do?idx_cd=1106"),
    "motir_press": ("산업통상부 보도자료(월초 수출입동향)", "https://www.motir.go.kr/kor/article/ATCL3f49a5a8c"),
    "dmo": ("영국 국채관리청(DMO) 발행·시세", "https://www.dmo.gov.uk/"),
    "ons_cal": ("영국 통계청 발표 일정", "https://www.ons.gov.uk/releasecalendar"),
    "estat": ("일본 e-Stat 정부통계", "https://www.e-stat.go.jp/en"),
    "jp_cpi": ("일본 총무성 통계국 CPI", "https://www.stat.go.jp/english/data/cpi/index.html"),
    "jp_gdp": ("일본 내각부 GDP 속보", "https://www.esri.cao.go.jp/en/sna/sokuhou/sokuhou_top.html"),
    "pboc_news": ("중국 인민은행 발표", "http://www.pbc.gov.cn/goutongjiaoliu/113456/113469/index.html"),
    "pboc_lpr": ("중국 인민은행 LPR 공고", "http://www.pbc.gov.cn/zhengcehuobisi/125207/125213/125440/index.html"),
    "pboc_stats": ("중국 인민은행 통계", "http://www.pbc.gov.cn/diaochatongjisi/116219/index.html"),
    "safe": ("중국 외환관리국 외환보유액", "https://www.safe.gov.cn/safe/whcb/index.html"),
    "cfets": ("중국 외환거래센터(CFETS) 기준환율·LPR", "https://www.chinamoney.com.cn/chinese/bklpr/"),
    "hkex_connect": ("HKEX 후강퉁·선강퉁 통계", "https://www.hkex.com.hk/Mutual-Market/Stock-Connect/Statistics/Historical-Daily"),
    "rbi_gold_rule": ("RBI 금·은 담보대출 지침(2025) — LTV 상한", "https://www.rbi.org.in/Scripts/BS_ViewMasDirections.aspx?id=12859"),
    "rbi_sectoral": ("RBI 업종별 은행신용 (금 장신구 담보대출 포함) — 최신", "https://www.rbi.org.in/Scripts/Data_Sectoral_Deployment.aspx"),
    "ust_fx": ("미 재무부 환율보고서", "https://home.treasury.gov/policy-issues/international/exchange-rate-policies"),
}

BLS_LINKS = {
    "cpi": ("BLS 소비자물가지수(CPI) 보도자료 — 최신", "https://www.bls.gov/news.release/cpi.nr0.htm"),
    "jobs": ("BLS 고용상황(Employment Situation) 보도자료 — 최신", "https://www.bls.gov/news.release/empsit.nr0.htm"),
}

# card -> (official sources, English query, Korean query, headline must match)
# official source: "fed" | "bea:<release-name regex>" | "treasury:<kind,...>" | "bls:<key>"
CARDS: dict[str, tuple[tuple[str, ...], str, str, str]] = {
    "effr": (("fed", _FED_HILL, _FED_TALK), "Federal Reserve interest rate decision FOMC", "연준 기준금리 FOMC", r"fed|fomc|rate|연준|금리"),
    "fedwatch": (("fed", _FED_HILL, _FED_TALK), "Fed rate cut hike odds FOMC", "연준 금리 인상 인하 전망", r"fed|fomc|rate|연준|금리"),
    "real_policy_rate": (("fed", _FED_HILL, _FED_TALK), "Federal Reserve real interest rate policy", "연준 실질금리", r"fed|rate|연준|금리"),
    "fed_total_assets": (("fed",), "Federal Reserve balance sheet quantitative tightening", "연준 대차대조표 양적긴축", r"balance sheet|qt|quantitative|대차대조표|양적긴축|QT"),
    "fed_ust_holdings": (("fed",), "Federal Reserve Treasury holdings SOMA", "연준 국채 보유 SOMA", r"treasur|soma|balance sheet|국채|대차대조표"),
    "fed_ust_ops": (("fed",), "Federal Reserve Treasury purchases runoff", "연준 국채 매입 축소", r"treasur|purchase|runoff|qt|국채|매입"),
    "bank_reserves": (("fed", _FED_SFOS, "link:rmp"), "bank reserves Federal Reserve", "지급준비금 연준", r"reserve|지준|지급준비"),
    "on_rrp": (("fed",), "Fed reverse repo facility usage", "역레포 연준", r"reverse repo|rrp|역레포"),
    "srf_usage": (("fed", _FED_SFOS), "Fed standing repo facility", "상설레포 연준", r"standing repo|srf|repo|레포"),
    "qra_issuance": (("treasury:refunding,issuance",), "Treasury quarterly refunding", "미 재무부 분기 국채 발행계획", r"refunding|treasury|국채|재무부"),
    "ust_auction_demand": (("treasury:issuance,refunding",), "Treasury auction demand bid to cover", "미국 국채 입찰 수요", r"auction|treasury|입찰|국채"),
    "ust_debt_wam": (("treasury:refunding",), "Treasury bills share debt maturity", "미 재무부 단기채 비중", r"bill|maturit|treasury|단기채|국채"),
    "tga": (("treasury:refunding",), "Treasury General Account cash balance", "미 재무부 일반계정 TGA", r"general account|tga|cash|재무부"),
    "gdp": (("bea:^GDP",), "US GDP BEA estimate", "미국 GDP 성장률", r"gdp|growth|성장"),
    "gdpnow": (("bea:^GDP",), "Atlanta Fed GDPNow", "애틀랜타 연은 GDPNow", r"gdp|성장"),
    "pce_yoy": (("bea:Personal Income and Outlays",), "PCE inflation BEA personal income", "미국 PCE 물가", r"pce|inflation|spending|물가"),
    "core_pce_yoy": (("bea:Personal Income and Outlays",), "core PCE inflation", "미국 근원 PCE", r"pce|inflation|물가"),
    "cpi_yoy": (("bls:cpi",), "US CPI inflation report", "미국 소비자물가 CPI", r"cpi|inflation|consumer price|물가"),
    "core_cpi_yoy": (("bls:cpi",), "US core CPI inflation", "미국 근원 CPI", r"cpi|inflation|물가"),
    "nfp": (("bls:jobs",), "US nonfarm payrolls jobs report", "미국 비농업 고용", r"payroll|jobs|employment|고용"),
    "unemployment": (("bls:jobs",), "US unemployment rate jobs report", "미국 실업률", r"unemployment|jobless|jobs|실업"),
    # liquidity
    "net_liquidity": (("fed", "link:h41"), "Fed liquidity reserves TGA reverse repo", "연준 유동성 지준 TGA", r"liquidity|reserve|tga|repo|유동성|지준"),
    "hedge_fund_ust": (("link:z1",), "hedge funds Treasury basis trade", "헤지펀드 국채 베이시스 트레이드", r"hedge fund|basis trade|헤지펀드|베이시스"),
    "fima_repo": (("link:fima",), "Fed FIMA repo facility foreign central banks dollars", "연준 FIMA 레포 달러", r"fima|repo|dollar|레포|달러"),
    "m2_vs_2019": (("link:h6",), "US M2 money supply", "미국 M2 통화량", r"m2|money supply|통화량"),
    "m2_yoy": (("link:h6",), "US M2 money supply growth", "미국 M2 증가율", r"m2|money supply|통화량"),
    "ust_buybacks": (("treasury:buyback", "link:buyback"), "Treasury buyback", "미 재무부 국채 바이백", r"buyback|바이백|환매"),
    "npl_noncurrent": (("link:fdic_qbp",), "FDIC banks noncurrent loans", "미국 은행 부실채권 FDIC", r"fdic|noncurrent|bank|loan|부실|은행"),
    "delinq_all": (("link:chargeoff",), "US bank loan delinquency charge-offs", "미국 은행 대출 연체율", r"delinquen|charge-off|loan|연체|상각"),
    # rates
    "sofr": (("link:sofr", "fed"), "SOFR secured overnight financing rate", "SOFR 금리", r"sofr|repo|funding|레포"),
    "sofr_iorb": (("link:sofr", "fed"), "SOFR IORB spread repo funding pressure", "SOFR 지준부리 레포 금리", r"sofr|ioer|iorb|repo|funding|레포"),
    "bond_3m": (("link:yield",), "Treasury bill yields", "미국 단기국채 금리", r"bill|treasur|yield|국채|금리"),
    "bond_2y": (("link:yield",), "2-year Treasury yield", "미국 2년물 국채 금리", r"2-year|two-year|treasur|yield|2년물"),
    "bond_10y": (("link:yield",), "10-year Treasury yield", "미국 10년물 국채 금리", r"10-year|ten-year|treasur|yield|10년물"),
    "tips_10y": (("link:real_yield",), "TIPS real yields", "미국 실질금리 TIPS", r"tips|real yield|실질금리"),
    "spread_10y3m": (("link:yield",), "yield curve inversion 10-year 3-month", "미국 장단기 금리차 역전", r"yield curve|inver|spread|커브|금리차|역전"),
    "spread_10y2y": (("link:yield",), "yield curve 2s10s steepening", "미국 장단기 금리차 2년 10년", r"yield curve|2s10s|steep|spread|커브|금리차"),
    "sovereign_debt": (("link:debt", "treasury:refunding"), "US national debt", "미국 국가부채", r"debt|deficit|부채|적자"),
    "sovereign_interest": (("link:mts",), "US interest costs on federal debt", "미국 국채 이자 비용", r"interest|debt|이자|부채"),
    "hy_oas": (("link:fred_hy",), "high yield bond spreads junk", "하이일드 채권 스프레드", r"high.yield|junk|spread|credit|하이일드|스프레드"),
    "sovereign_ratings": ((), "US credit rating Moody's S&P Fitch", "미국 신용등급", r"rating|moody|fitch|s&p|신용등급"),
    # fx / equity
    "dxy": ((), "dollar index DXY", "달러인덱스", r"dollar|dxy|달러"),
    "eurusd": ((), "euro dollar EUR/USD", "유로 달러 환율", r"euro|eur|유로"),
    "usdjpy": ((), "dollar yen USD/JPY", "엔달러 환율", r"yen|jpy|엔"),
    "spx": ((), "S&P 500 stocks", "S&P500 지수", r"s&p|stocks|wall street|증시|S&P"),
    "ndx": ((), "Nasdaq 100 tech stocks", "나스닥 지수", r"nasdaq|tech|나스닥"),
    "rut": ((), "Russell 2000 small caps", "러셀2000 소형주", r"russell|small.cap|러셀|소형주"),
    "vix": ((), "VIX volatility index", "VIX 변동성 지수", r"vix|volatil|변동성|공포"),
    # growth
    "electricity_generation": (("link:eia_elec",), "US electricity demand power generation data centers", "미국 전력 수요 발전량", r"electric|power|grid|전력|발전"),
    "sahm": (("link:fred_sahm", "bls:jobs"), "Sahm rule recession indicator", "샴의 법칙 경기침체", r"sahm|recession|샴|침체"),
    "initial_claims": (("link:claims",), "US initial jobless claims", "미국 신규 실업수당 청구", r"jobless|claims|실업수당"),
    "adp_private": (("link:adp",), "ADP private payrolls employment report", "ADP 민간고용", r"adp|payroll|jobs|hiring|고용"),
    "job_openings": (("link:jolts",), "US job openings JOLTS", "미국 구인 건수 JOLTS", r"jolts|job openings|labor market|구인"),
    "quits_rate": (("link:jolts",), "US quits rate JOLTS", "미국 퇴직률 JOLTS", r"jolts|quits|job openings|퇴직|구인"),
    "wage_yoy": (("bls:jobs",), "US average hourly earnings wage growth", "미국 시간당 임금", r"wage|earnings|임금"),
    "participation": (("bls:jobs",), "US labor force participation rate", "미국 경제활동참가율", r"participation|labor force|참가율|고용"),
    "u6": (("bls:jobs",), "US unemployment underemployment U-6", "미국 실업률 고용", r"unemploy|jobless|jobs|실업|고용"),
    "continuing_claims": (("link:claims",), "US continuing jobless claims", "미국 계속 실업수당 청구", r"jobless|claims|실업수당"),
    "ercot_large_load": (("link:ercot_bz",), "ERCOT Batch Zero data center large load", "텍사스 ERCOT 데이터센터 전력", r"ercot|data center|large load|데이터센터|전력망"),
    "auto_loans": (("link:g19",), "US auto loans consumer credit", "미국 자동차 대출", r"auto loan|car loan|consumer credit|자동차 대출|소비자신용"),
    "ip_semis": (("link:g17",), "US semiconductor production chips factory output", "미국 반도체 생산", r"semiconductor|chip|industrial production|반도체|산업생산"),
    "cu_manufacturing": (("link:g17",), "US capacity utilization manufacturing output", "미국 제조업 가동률", r"capacity utilization|manufactur|industrial production|가동률|제조업"),
    # inflation
    "trimmed_mean_cpi": (("link:cleveland", "bls:cpi"), "Cleveland Fed trimmed mean median CPI", "클리블랜드 연은 절사평균 CPI", r"trimmed|median|cpi|inflation|물가"),
    "export_price_yoy": (("link:mxp",), "US export prices", "미국 수출물가", r"export price|import price|수출물가"),
    "import_price_yoy": (("link:mxp",), "US import prices tariffs", "미국 수입물가", r"import price|수입물가"),
    "bei_10y": (("link:fred_bei",), "breakeven inflation expectations TIPS", "기대인플레이션 BEI", r"breakeven|inflation expectation|기대인플레"),
    # real estate
    "mortgage_30y": (("link:pmms",), "30-year mortgage rate Freddie Mac", "미국 모기지 금리", r"mortgage|모기지"),
    "mortgage_spread": (("link:pmms",), "mortgage rate spread Treasury MBS", "모기지 금리 스프레드 MBS", r"mortgage|mbs|spread|모기지"),
    "home_price_yoy": (("link:case_shiller",), "Case-Shiller US home prices", "미국 집값 케이스실러", r"home price|house price|case-shiller|집값|주택가격"),
    "price_to_rent": (("link:case_shiller",), "US home prices rents affordability", "미국 집값 임대료", r"home price|rent|afford|집값|임대료"),
    "bank_cre_loans": (("link:h8",), "commercial real estate loans banks", "상업용 부동산 대출 은행", r"commercial real estate|cre|office|상업용 부동산"),
    "sloos_cre": (("link:sloos",), "senior loan officer survey lending standards commercial real estate", "연준 대출 태도 설문 상업용 부동산", r"loan officer|lending standard|cre|commercial real estate|대출"),
    "sloos_mortgage_demand": (("link:sloos",), "mortgage demand loan officer survey", "주택담보대출 수요", r"mortgage|loan officer|demand|주택담보|모기지"),
    "industrial_capex": (("link:census_c30", "bea:^GDP"), "data center construction spending capex", "데이터센터 건설 투자", r"data center|construction|capex|factory|데이터센터|설비투자|건설"),
}

# Taiwan. "cbc:<pattern>" keeps central-bank releases whose title matches; every press headline must name Taiwan.
TW_CARDS: dict[str, tuple[tuple[str, ...], str, str, str]] = {
    "usdtwd": (("cbc:匯率|外匯|新臺幣|新台幣",), "Taiwan dollar exchange rate central bank", "대만달러 환율", r"dollar|currency|TWD|forex|환율|대만달러"),
    "fx_reserves": (("cbc:外匯存底|外匯",), "Taiwan foreign exchange reserves", "대만 외환보유액", r"reserve|외환보유"),
    "cbc_discount": (("cbc:理監事|貨幣政策|利率|重貼現",), "Taiwan central bank interest rate decision", "대만 중앙은행 기준금리", r"rate|central bank|금리|중앙은행|중앙銀"),
    "m2_yoy": (("cbc:貨幣|M2|準備|存款", "link:cbc_stats"), "Taiwan money supply central bank liquidity", "대만 통화량 유동성", r"money|liquidity|M2|통화|유동성|central bank"),
    "m2_vs_2019": (("cbc:貨幣|M2|準備|存款", "link:cbc_stats"), "Taiwan money supply central bank liquidity", "대만 통화량 유동성", r"money|liquidity|M2|통화|유동성|central bank"),
    "bond_10y": (("cbc:公債|利率", "link:cbc_stats"), "Taiwan government bond yield", "대만 국채 금리", r"bond|yield|국채|금리"),
    "cpi_yoy": (("cbc:物價|通膨", "link:cbc_stats"), "Taiwan inflation consumer prices", "대만 소비자물가", r"inflation|consumer price|CPI|물가"),
    "current_account": (("cbc:國際收支|經常帳", "link:cbc_stats"), "Taiwan current account surplus", "대만 경상수지", r"current account|surplus|경상수지|흑자"),
    "export_tw": (("cbc:國際收支|經常帳", "link:cbc_stats"), "Taiwan exports AI servers chips", "대만 수출", r"export|shipment|수출"),
    "taiex": (("link:twse_index",), "Taiwan stocks TAIEX", "대만 증시 가권지수", r"stock|share|TAIEX|index|증시|지수|주가"),
    "fii_flow_tw": (("link:twse_bfi",), "foreign investors Taiwan stocks net selling buying", "외국인 대만 증시 순매도 순매수", r"foreign|investor|outflow|inflow|외국인|순매"),
    "pmi_mfg_tw": (("cier",), "Taiwan manufacturing PMI", "대만 제조업 PMI", r"PMI|manufactur|factory|제조업"),
}
TW_MARK = re.compile(r"Taiwan|TAIEX|TWSE|TSMC|대만|타이완|臺灣|台灣", re.I)
# Korea. "<feed>:<pattern>" keeps that feed's items whose title matches; a feed with no pattern keeps every item.
_FISIS = ("link:fisis",)
_RATE = r"bond|yield|국고채|국채|금리"
_DELINQ = r"delinquen|연체"
KR_CARDS: dict[str, tuple[tuple[str, ...], str, str, str]] = {
    "bok_base_rate": (("bok_mpc:통화정책|금융통화위원회", "bok_outlook:", "bok_speech:통화|물가|경제|금리|정책|기념사|취임사"), "Bank of Korea interest rate decision", "한국은행 기준금리 금통위", r"rate|Bank of Korea|BOK|기준금리|금통위"),
    "us_kr_rate_gap": (("bok_mpc:통화정책|금융통화위원회",), "Korea US interest rate gap", "한미 금리차", r"rate|gap|금리차|금리"),
    "bok_total_assets": (("bok_mpc:통화정책|금융안정|통화신용", "link:ecos"), "Bank of Korea liquidity supply", "한국은행 유동성 공급", r"liquidity|repo|유동성|RP|한은|한국은행"),
    "m2_yoy": (("bok:통화 및 유동성",), "South Korea money supply", "광의통화 M2 통화량", r"M2|money|통화|유동성"),
    "m2_vs_2019": (("bok:통화 및 유동성",), "South Korea money supply", "광의통화 M2 통화량", r"M2|money|통화|유동성"),
    "household_credit": (("bok:가계신용|가계부채",), "South Korea household debt", "가계부채 가계대출", r"household|debt|loan|가계"),
    "household_credit_yoy": (("bok:가계신용|가계부채",), "South Korea household debt", "가계부채 가계대출", r"household|debt|loan|가계"),
    "bond_10y": (("bok_mpc:통화정책", "link:ecos"), "South Korea government bond yield", "국고채 10년 금리", _RATE),
    "ktb_3y": (("bok_mpc:통화정책", "link:ecos"), "South Korea government bond yield", "국고채 3년 금리", _RATE),
    "corp_spread_aa": (("bok:가중평균금리", "link:ecos"), "Korea corporate bond spreads", "회사채 스프레드", r"corporate bond|credit|spread|회사채|크레딧|스프레드"),
    "cp_spread": (("bok:가중평균금리", "link:ecos"), "Korea commercial paper short-term funding", "CP 금리 단기자금시장", r"CP|commercial paper|단기자금|기업어음"),
    "gdp": (("bok:국내총생산|국민소득", "bok_outlook:"), "South Korea GDP growth", "한국 경제성장률 GDP", r"GDP|growth|성장"),
    "gdp_yoy": (("bok:국내총생산|국민소득", "bok_outlook:"), "South Korea GDP growth", "한국 경제성장률 GDP", r"GDP|growth|성장"),
    "gdp_qoq": (("bok:국내총생산|국민소득", "bok_outlook:"), "South Korea GDP growth", "한국 경제성장률 GDP", r"GDP|growth|성장"),
    "cpi_yoy": (("mods:소비자물가", "moef:물가", "bok_etc:물가", "bok_outlook:"), "South Korea inflation consumer prices", "소비자물가 상승률", r"inflation|consumer price|CPI|물가"),
    "core_cpi_yoy": (("mods:소비자물가", "moef:물가", "bok_etc:물가", "bok_outlook:"), "South Korea core inflation", "근원물가 소비자물가", r"inflation|consumer price|CPI|물가"),
    "employment_change": (("mods:고용동향",), "South Korea jobs employment", "취업자 고용동향", r"job|employ|취업자|고용"),
    "unemployment": (("mods:고용동향",), "South Korea unemployment rate", "실업률 고용동향", r"unemploy|jobless|job|실업|고용"),
    "employment_rate": (("mods:고용동향",), "South Korea employment rate", "고용률 고용동향", r"employ|job|고용|취업"),
    "direct_investment": (("bok:국제수지",), "South Korea direct investment in United States", "해외직접투자 대미투자", r"invest|투자"),
    "ip_yoy": (("mods:산업활동",), "South Korea industrial output", "산업활동동향 생산", r"industrial|output|production|산업활동|생산"),
    "ccsi": (("bok:소비자동향",), "South Korea consumer sentiment", "소비자심리지수", r"consumer|sentiment|소비자심리|CCSI|심리"),
    "bsi": (("bok:기업경기",), "South Korea business sentiment", "기업경기실사지수 BSI", r"business|sentiment|BSI|기업경기|기업심리|경기"),
    "export_krw": (("motir:수출입|수출 동향|수출동향|ICT|무역수지", "link:motir_press"), "South Korea exports", "한국 수출입동향", r"export|trade|수출"),
    "semi_export_krw": (("motir:반도체|ICT|수출입", "link:motir_press"), "South Korea chip exports semiconductors", "반도체 수출", r"chip|semiconductor|반도체"),
    "current_account": (("bok:국제수지",), "South Korea current account surplus", "경상수지", r"current account|surplus|경상수지"),
    "fx_reserves": (("bok_etc:외환보유액", "moef:외환보유|외환시장|외환|환율", "link:ecos"), "South Korea foreign exchange reserves", "외환보유액", r"reserve|외환보유"),
    "fx_intervention": (("moef:외환|외국환|환율",), "Korean won intervention", "외환당국 환율 시장안정", r"intervention|won|개입|외환당국|환율"),
    "usdkrw": (("moef:외환|외국환|환율",), "Korean won dollar exchange rate", "원달러 환율", r"won|KRW|환율|원화"),
    "us_fx_watch": (("link:ust_fx",), "Treasury currency report monitoring list Korea", "미 재무부 환율 관찰대상국", r"monitoring list|currency|관찰대상|환율보고서"),
    "sovereign_cds_5y": ((), "South Korea CDS premium", "한국 CDS 프리미엄", r"CDS|credit default|부도"),
    "sovereign_ratings": (("moef:신용등급",), "South Korea sovereign credit rating", "한국 국가신용등급", r"rating|신용등급"),
    "sovereign_debt": (("moef:국가채무|재정|예산", "link:kr_debt"), "South Korea national debt fiscal", "국가채무 재정적자", r"debt|fiscal|deficit|국가채무|나랏빚|재정|적자"),
    "sovereign_interest": (("moef:국고채|국채",), "South Korea government bond issuance", "국고채 발행 이자", r"interest|bond|이자|국채|국고채"),
    "kospi": (("link:krx",), "KOSPI Seoul stocks", "코스피 지수", r"KOSPI|stock|shares|코스피|증시"),
    "kosdaq": (("link:krx",), "KOSDAQ", "코스닥 지수", r"KOSDAQ|코스닥"),
    "foreign_equity_kr": (("link:krx",), "foreign investors Korean stocks", "외국인 순매수 코스피", r"foreign|외국인"),
    "vkospi": (("link:krx",), "VKOSPI volatility Korea", "VKOSPI 변동성", r"VKOSPI|volatil|변동성|공포"),
    "electricity_generation": ((), "South Korea electricity demand power", "전력 수요 발전량", r"electric|power|전력|발전"),
    "pf_loan_balance": (_FISIS, "Korea real estate project financing PF", "부동산 PF 대출", r"PF|project financ|부동산"),
    "pf_delinquency": (_FISIS, "Korea real estate project financing PF loans", "부동산 PF 연체율", r"PF|project financ|부동산"),
    "npl_ratio": (_FISIS, "Korea banks bad loans", "은행 부실채권비율", r"NPL|bad loan|non-performing|부실채권|고정이하"),
    "npl_amount": (_FISIS, "Korea banks bad loans", "은행 부실채권", r"NPL|bad loan|non-performing|부실채권|고정이하"),
    "loss_absorption": (_FISIS, "Korea banks loan loss reserves", "은행 대손충당금", r"provision|reserve|loss|충당금|부실"),
    "delinq_all": (_FISIS, "Korea bank loan delinquency", "은행 대출 연체율", _DELINQ),
    "early_delinq": (_FISIS, "Korea bank loan delinquency", "은행 신규연체율", _DELINQ),
    "delinq_monthly": (_FISIS, "Korea bank loan delinquency", "은행 대출 연체율", _DELINQ),
    "sb_delinq": (_FISIS, "Korea savings banks delinquency", "저축은행 연체율", r"savings bank|저축은행"),
    "card_delinq": (_FISIS, "Korea credit card delinquency", "카드사 연체율", r"card|카드"),
    "capital_delinq": (_FISIS, "Korea capital companies delinquency", "캐피탈 연체율", r"capital|캐피탈|여전사"),
    "kr_corporate_credit_risk": (("link:fisis",), "Korea corporate restructuring credit risk", "기업 신용위험평가 구조조정", r"credit risk|restructur|신용위험|구조조정|부실징후"),
}
KR_MARK_EN = re.compile(r"Korea|Seoul|KOSPI|KOSDAQ|\bBOK\b|\bwon\b", re.I)
KR_MARK_KO = re.compile(r"한국|국내|韓|한은|우리나라|코스피|코스닥|원화|원/달러|원·달러|원달러|정부|금통위|기재부|재경부|금감원|금융위")
FOREIGN_KO = re.compile(r"미국|美|중국|中|일본|日|유로|대만|독일|영국|프랑스|인도|베트남|필리핀|태국|인니|인도네시아|호주|캐나다|러시아|브라질|멕시코|튀르키예|연준|\bFed\b|\bU\.?S\.?\b|America|China|Japan|Euro", re.I)
KR_FOREIGN_OK = {"us_kr_rate_gap", "us_fx_watch"}


def kr_keep(card: str, lang: str, title: str) -> bool:
    """English headlines must name Korea; Korean ones must not be about another country unless they also name Korea."""
    if lang == "en":
        return bool(KR_MARK_EN.search(title))
    return card in KR_FOREIGN_OK or bool(KR_MARK_KO.search(title)) or not FOREIGN_KO.search(title)

# ---- UK, Japan, China. Same shape as the others; every press headline must name the country (like Taiwan's).
_R = r"yield|bond|gilt|JGB|rate|금리|국채|国债|利率"
_FX = r"currency|exchange rate|환율|외환"
_SOV = (r"debt|deficit|fiscal|borrow|budget|rating|interest|부채|국가채무|재정|적자|신용등급|이자")
_BOE_MPC = "boe_news:Monetary Policy Summary|[Bb]ank [Rr]ate|Monetary Policy Committee|MPC"
_BOE_MPR = "boe_pub:Monetary Policy Report"
_BOE_TALK = "boe_speech:[Ii]nflation|[Mm]onetary|[Ee]conom|[Ii]nterest rate|[Oo]utlook"  # topic, not speaker
_BOE_BS = "boe_pub:Weekly Report"
_BOE_APF = "boe_news:Asset Purchase Facility|APF|[Gg]ilt|[Qq]uantitative|[Rr]epo|[Ll]iquidity"
_ONS_CPI = "ons:^Consumer price inflation"
_ONS_GDP = "ons:^GDP"
_ONS_LAB = "ons:^Labour market overview|^Average weekly earnings|^Vacancies and jobs|^Employment in the UK"
_HMT_FISC = "hmt:[Bb]udget|[Ff]iscal|[Dd]ebt|[Bb]orrowing|[Ss]pending|[Gg]ilt|[Rr]emit"
_GB_EN = "UK"
GB_CARDS: dict[str, tuple[tuple[str, ...], str, str, str]] = {
    "bank_rate": ((_BOE_MPC, _BOE_MPR, _BOE_TALK), "Bank of England interest rate decision", "영란은행 기준금리", r"rate|Bank of England|BoE|금리|영란은행"),
    "sonia": ((_BOE_MPC, _BOE_TALK), "Bank of England interest rate SONIA", "영란은행 금리", r"rate|SONIA|Bank of England|BoE|금리|영란은행"),
    "bond_2y": ((_BOE_MPC, "link:dmo"), "UK gilt yields", "영국 국채 금리", _R),
    "bond_10y": ((_BOE_MPC, _HMT_FISC, "link:dmo"), "UK 10-year gilt yield", "영국 국채 10년 금리", _R),
    "bond_30y": ((_HMT_FISC, "link:dmo"), "UK 30-year gilt yield", "영국 국채 30년 금리", _R),
    "spread_10y2y": ((_BOE_MPC, "link:dmo"), "UK gilt yield curve", "영국 국채 금리 장단기", _R),
    "gilt_bund_10y": ((_BOE_MPC, "link:dmo"), "UK gilt Bund spread", "영국 독일 국채 금리차", r"gilt|bund|spread|yield|국채|금리차"),
    "boe_gilt_ops": ((_BOE_APF, _BOE_BS), "Bank of England gilt sales quantitative tightening", "영란은행 국채 매각 양적긴축", r"gilt|QT|quantitative|sale|국채|양적긴축"),
    "boe_total_assets": ((_BOE_BS, _BOE_APF), "Bank of England balance sheet", "영란은행 대차대조표", r"balance sheet|QT|quantitative|gilt|대차대조표|양적긴축"),
    "apf_balance": ((_BOE_APF, _BOE_BS), "Bank of England Asset Purchase Facility", "영란은행 자산매입기구 APF", r"APF|asset purchase|QT|gilt|양적긴축|국채"),
    "boe_emergency_facility": ((_BOE_APF, _BOE_BS), "Bank of England repo liquidity facility", "영란은행 유동성 지원", r"repo|liquidity|facility|유동성|레포"),
    "m4_vs_2019": (("boe_stats:Money and Credit",), "UK money supply lending Bank of England", "영국 통화량 대출", r"money|M4|lending|credit|mortgage|통화|대출"),
    "m4_yoy": (("boe_stats:Money and Credit",), "UK money supply lending Bank of England", "영국 통화량 대출", r"money|M4|lending|credit|mortgage|통화|대출"),
    "gdp_yoy": ((_ONS_GDP, "link:ons_cal",), "UK GDP growth ONS", "영국 GDP 성장률", r"GDP|growth|economy|recession|성장|경제|침체"),
    "gdp_qoq": ((_ONS_GDP, "link:ons_cal",), "UK GDP growth ONS", "영국 GDP 성장률", r"GDP|growth|economy|recession|성장|경제|침체"),
    "gdp": ((_ONS_GDP, "link:ons_cal",), "UK economy GDP", "영국 경제 GDP", r"GDP|growth|economy|성장|경제"),
    "ism_mfg": (("ons:^Index of [Pp]roduction|[Mm]anufactur", "link:ons_cal"), "UK manufacturing PMI", "영국 제조업 PMI", r"PMI|manufactur|factory|industr|제조업"),
    "ism_services": (("ons:^Index of [Ss]ervices", "link:ons_cal"), "UK services PMI", "영국 서비스업 PMI", r"PMI|services|서비스"),
    "unemployment": ((_ONS_LAB, "link:ons_cal",), "UK unemployment rate ONS", "영국 실업률", r"unemploy|jobless|labour|employment|실업|고용"),
    "inactivity_rate": ((_ONS_LAB, "link:ons_cal",), "UK economic inactivity labour market", "영국 경제활동 고용", r"inactiv|labour|employment|workers|고용|경제활동"),
    "awe_incl_bonus": ((_ONS_LAB, "link:ons_cal",), "UK wage growth ONS", "영국 임금 상승률", r"wage|pay|earnings|임금"),
    "awe_ex_bonus": ((_ONS_LAB, "link:ons_cal",), "UK wage growth ONS", "영국 임금 상승률", r"wage|pay|earnings|임금"),
    "cpi_yoy": ((_ONS_CPI, "link:ons_cal", _BOE_MPC), "UK inflation CPI ONS", "영국 소비자물가", r"inflation|CPI|price|물가"),
    "core_cpi_yoy": ((_ONS_CPI, "link:ons_cal",), "UK core inflation", "영국 근원 물가", r"inflation|CPI|price|물가"),
    "services_cpi": ((_ONS_CPI, "link:ons_cal", _BOE_MPC), "UK services inflation", "영국 서비스 물가", r"inflation|services|CPI|price|물가"),
    "rpi_yoy": ((_ONS_CPI, "link:ons_cal",), "UK RPI retail price inflation", "영국 소매물가 RPI", r"RPI|inflation|price|물가"),
    "current_account": (("ons:^Balance of payments|^UK trade", "link:ons_cal"), "UK current account deficit trade", "영국 경상수지 무역", r"current account|trade|deficit|경상수지|무역"),
    "gbpusd": (("boe_stats:International Reserves",), "British pound dollar sterling", "영국 파운드 환율", r"pound|sterling|GBP|파운드"),
    "eurgbp": (("boe_stats:International Reserves",), "sterling euro pound", "파운드 유로 환율", r"pound|sterling|GBP|euro|파운드"),
    "gbp_reer": (("boe_stats:International Reserves",), "sterling trade-weighted pound", "영국 파운드 가치", r"pound|sterling|GBP|파운드"),
    "ftse100": ((), "FTSE 100 London stocks", "영국 FTSE 증시", r"FTSE|stocks|shares|market|증시|주가"),
    "ftse250": ((), "FTSE 250 UK midcap stocks", "영국 FTSE 증시", r"FTSE|stocks|shares|market|증시|주가"),
    "us_fx_watch": (("link:ust_fx",), "Treasury currency report United Kingdom", "미 재무부 환율보고서 영국", r"currency|monitoring|환율|관찰"),
    "sovereign_cds_5y": ((), "UK credit default swaps gilts risk", "영국 국채 위험 CDS", r"CDS|credit default|risk|위험"),
    "sovereign_ratings": ((_HMT_FISC,), "UK sovereign credit rating", "영국 국가신용등급", r"rating|moody|fitch|s&p|신용등급"),
    "sovereign_debt": ((_HMT_FISC, "ons:^Public sector finances"), "UK public sector borrowing debt", "영국 재정 국가부채", _SOV),
    "sovereign_interest": ((_HMT_FISC, "ons:^Public sector finances"), "UK debt interest costs gilts", "영국 국채 이자 비용", _SOV),
    "electricity_generation": ((), "UK electricity demand power grid", "영국 전력 수요", r"electric|power|grid|energy|전력|발전"),
}
GB_MARK = re.compile(r"\bUK\b|U\.K\.|Britain|British|England|\bBoE\b|sterling|\bpound\b|\bgilts?\b|FTSE|London|Reeves|영국|英", re.I)

_BOJ_MP = "boj:Statement on Monetary Policy|Monetary Policy Meeting|Summary of Opinions|Outlook for Economic Activity|Minutes|[Ss]peech|[Pp]olicy [Rr]ate|[Mm]onetary [Pp]olicy"
_BOJ_JGB = "boj:Japanese Government Bonds|Outright Purchases|JGB|Bond Market Survey|Market Operations"
_BOJ_BS = "boj:Bank of Japan Accounts|Monetary Base|Current Account Balances"
_BOJ_ETF = "boj:ETF|Exchange-Traded Funds|J-REIT"
_MOF_JGB = "mof_jp:JGB|Treasury Discount|Government Debt|Interest Rate"
_MOF_FX = "mof_jp:Foreign Exchange|Intervention|Reserve|Finance Ministerial"
_JP_CPI = "boj:Core CPI|Price Index"
JP_CARDS: dict[str, tuple[tuple[str, ...], str, str, str]] = {
    "call_rate": ((_BOJ_MP,), "Bank of Japan interest rate decision", "일본은행 기준금리", r"rate|BOJ|Bank of Japan|금리|일은|일본은행"),
    "bond_2y": ((_BOJ_MP, _MOF_JGB), "Japan government bond yields", "일본 국채 금리", _R),
    "bond_10y": ((_BOJ_MP, _MOF_JGB, _BOJ_JGB), "Japan 10-year JGB yield", "일본 10년 국채 금리", _R),
    "bond_30y": ((_MOF_JGB, _BOJ_JGB), "Japan super-long JGB 30-year yield", "일본 30년 국채 금리", _R),
    "spread_10y2y": ((_BOJ_MP, _MOF_JGB), "Japan JGB yield curve", "일본 국채 장단기 금리", _R),
    "spread_30y10y": ((_MOF_JGB, _BOJ_JGB), "Japan super-long JGB yields", "일본 초장기 국채 금리", _R),
    "boj_jgb_purchase_target": ((_BOJ_JGB, _BOJ_MP), "Bank of Japan JGB purchases taper", "일본은행 국채 매입 축소", r"JGB|bond|purchase|taper|국채|매입"),
    "boj_jgb_purchase_actual": ((_BOJ_JGB,), "Bank of Japan JGB purchases", "일본은행 국채 매입", r"JGB|bond|purchase|taper|국채|매입"),
    "boj_jgb_ops": ((_BOJ_JGB,), "Bank of Japan bond market operations", "일본은행 국채 매입", r"JGB|bond|purchase|operation|국채|매입"),
    "boj_jgb_share": ((_BOJ_JGB,), "Bank of Japan JGB holdings", "일본은행 국채 보유", r"JGB|bond|holding|국채|보유"),
    "boj_total_assets": ((_BOJ_BS, _BOJ_MP), "Bank of Japan balance sheet", "일본은행 대차대조표", r"balance sheet|asset|JGB|대차대조표|자산"),
    "boj_assets_gdp": ((_BOJ_BS,), "Bank of Japan balance sheet", "일본은행 대차대조표", r"balance sheet|asset|JGB|대차대조표|자산"),
    "boj_assets_yoy": ((_BOJ_BS,), "Bank of Japan balance sheet", "일본은행 대차대조표", r"balance sheet|asset|JGB|대차대조표|자산"),
    "boj_etf": ((_BOJ_ETF, _BOJ_MP), "Bank of Japan ETF holdings sale", "일본은행 ETF 매각", r"ETF|equit|stock|주식"),
    "boj_etf_share": ((_BOJ_ETF,), "Bank of Japan ETF holdings sale", "일본은행 ETF 매각", r"ETF|equit|stock|주식"),
    "boj_etf_holdings": ((_BOJ_ETF,), "Bank of Japan ETF holdings sale", "일본은행 ETF 매각", r"ETF|equit|stock|주식"),
    "boj_jreit": ((_BOJ_ETF,), "Bank of Japan J-REIT holdings", "일본은행 리츠", r"REIT|리츠"),
    "m2_vs_2019": ((_BOJ_BS, "boj:Money Stock"), "Japan money supply", "일본 통화량", r"money|M2|liquidity|통화|유동성"),
    "usdjpy": ((_MOF_FX,), "yen dollar exchange rate", "엔달러 환율", r"yen|JPY|currency|엔|환율"),
    "yen_imm_net": ((_MOF_FX,), "yen speculators positions CFTC", "엔화 투기 포지션", r"yen|JPY|position|엔"),
    "fx_reserves": ((_MOF_FX,), "Japan foreign exchange reserves", "일본 외환보유액", r"reserve|외환보유"),
    "fx_intervention": ((_MOF_FX,), "Japan yen intervention Ministry of Finance", "일본 외환 개입 엔화", r"interven|yen|개입|엔"),
    "foreign_equity_flow": (("mof_jp:International Transactions in Securities",), "foreign investors Japanese stocks flows", "외국인 일본 주식 매매", r"foreign|investor|flow|외국인|매수|매도"),
    "us_fx_watch": (("link:ust_fx",), "Treasury currency report Japan", "미 재무부 환율보고서 일본", r"currency|monitoring|환율|관찰"),
    "nikkei": ((), "Nikkei 225 Tokyo stocks", "닛케이 일본 증시", r"Nikkei|stocks|shares|증시|주가|닛케이"),
    "topix": ((), "TOPIX Tokyo stocks", "토픽스 일본 증시", r"TOPIX|stocks|shares|증시|주가|토픽스"),
    "nikkei_vi": ((), "Nikkei volatility Japan stocks", "닛케이 변동성", r"volatil|Nikkei|변동성|닛케이"),
    "gdp_yoy": (("link:jp_gdp",), "Japan GDP growth", "일본 GDP 성장률", r"GDP|growth|economy|성장|경제"),
    "gdp_qoq": (("link:jp_gdp",), "Japan GDP growth", "일본 GDP 성장률", r"GDP|growth|economy|성장|경제"),
    "gdp": (("link:jp_gdp",), "Japan economy GDP", "일본 경제 GDP", r"GDP|growth|economy|성장|경제"),
    "gdp_gap": (("boj:Output Gap|Outlook for Economic Activity", "link:jp_gdp"), "Japan output gap", "일본 GDP 갭", r"output gap|GDP|gap|갭|성장"),
    "capex_gdp_ratio": (("mof_jp:Financial Statements Statistics|Corporations",), "Japan capital spending corporate", "일본 설비투자", r"capex|capital spending|investment|설비투자|투자"),
    "net_funding_demand": (("mof_jp:Financial Statements Statistics|Corporations", "boj:Flow of Funds"), "Japan corporate funding borrowing", "일본 기업 자금", r"funding|borrow|loan|자금|대출"),
    "ism_mfg": (("boj:Tankan",), "Japan manufacturing PMI Tankan", "일본 제조업 PMI 단칸", r"PMI|Tankan|manufactur|factory|제조업|단칸"),
    "pmi_services_jp": (("boj:Tankan|Services Producer Price",), "Japan services PMI", "일본 서비스업 PMI", r"PMI|services|서비스"),
    "shunto_wage": (("boj:[Ww]age",), "Japan shunto wage talks Rengo", "일본 춘투 임금", r"shunto|wage|pay|Rengo|춘투|임금|렌고"),
    "real_wage_yoy": ((), "Japan real wages", "일본 실질임금", r"wage|pay|임금"),
    "job_applicant_ratio": ((), "Japan jobs to applicants ratio", "일본 유효구인배율 고용", r"job|labor|employment|unemploy|구인|고용|실업"),
    "core_cpi_jp": ((_JP_CPI, "link:jp_cpi", _BOJ_MP), "Japan core inflation CPI", "일본 근원 소비자물가", r"inflation|CPI|price|물가"),
    "core_core_cpi": ((_JP_CPI, "link:jp_cpi"), "Japan core-core inflation", "일본 근원 물가", r"inflation|CPI|price|물가"),
    "tokyo_cpi": (("link:jp_cpi",), "Tokyo CPI inflation", "도쿄 소비자물가", r"Tokyo|inflation|CPI|price|도쿄|물가"),
    "cgpi": (("boj:Corporate Goods Price|Producer Price",), "Japan wholesale producer prices", "일본 기업물가", r"wholesale|producer|price|CGPI|PPI|물가"),
    "current_account": (("mof_jp:Balance of Payments|Current Account",), "Japan current account surplus", "일본 경상수지", r"current account|surplus|trade|경상수지|무역"),
    "sovereign_cds_5y": ((), "Japan credit default swaps", "일본 국채 위험 CDS", r"CDS|credit default|risk|위험"),
    "sovereign_ratings": ((_MOF_JGB,), "Japan sovereign credit rating", "일본 국가신용등급", r"rating|moody|fitch|s&p|신용등급"),
    "sovereign_debt": ((_MOF_JGB, "mof_jp:Budget|Fiscal|Debt"), "Japan government debt fiscal", "일본 국가부채 재정", _SOV),
    "sovereign_interest": ((_MOF_JGB,), "Japan debt servicing costs interest", "일본 국채 이자 비용", _SOV),
    "electricity_generation": ((), "Japan electricity demand power", "일본 전력 수요", r"electric|power|grid|nuclear|전력|발전|원전"),
    "npl_ratio": ((), "Japan banks bad loans", "일본 은행 부실채권", r"NPL|bad loan|non-performing|부실"),
    "npl_amount": ((), "Japan banks bad loans", "일본 은행 부실채권", r"NPL|bad loan|non-performing|부실"),
}
JP_MARK = re.compile(r"Japan|Japanese|\bBOJ\b|\byen\b|Nikkei|TOPIX|\bJGBs?\b|Tokyo|Takaichi|Ueda|일본|日|일은|엔화|엔저|엔고|닛케이|도쿄|우에다|다카이치", re.I)

_NBS = lambda rx: f"nbs:{rx}"
_PBOC = ("link:pboc_news",)
CN_CARDS: dict[str, tuple[tuple[str, ...], str, str, str]] = {
    "lpr_1y": (("link:pboc_lpr", "link:cfets"), "China loan prime rate LPR", "중국 대출우대금리 LPR", r"LPR|loan prime|rate|금리"),
    "lpr_5y": (("link:pboc_lpr", "link:cfets"), "China loan prime rate LPR", "중국 대출우대금리 LPR", r"LPR|loan prime|rate|금리"),
    "rrr": (_PBOC, "China reserve requirement ratio cut PBOC", "중국 지급준비율 인하", r"RRR|reserve requirement|지준|지급준비"),
    "omo_net": (_PBOC, "PBOC liquidity injection reverse repo", "인민은행 유동성 공급 역레포", r"liquidity|repo|inject|MLF|유동성|역레포"),
    "pboc_total_assets": (("link:pboc_stats",), "PBOC balance sheet", "중국 인민은행 대차대조표", r"balance sheet|asset|PBOC|대차대조표|인민은행"),
    "m2_vs_2019": (("link:pboc_stats",), "China M2 money supply", "중국 통화량 M2", r"M2|money|liquidity|통화|유동성"),
    "m2_yoy": (("link:pboc_stats",), "China M2 money supply", "중국 통화량 M2", r"M2|money|liquidity|통화|유동성"),
    "m1_yoy": (("link:pboc_stats",), "China M1 money supply", "중국 M1 통화량", r"M1|money|통화"),
    "m1_m2_spread": (("link:pboc_stats",), "China M1 M2 gap", "중국 M1 M2", r"M1|M2|money|통화"),
    "tsf_yoy": (("link:pboc_stats",), "China total social financing new loans", "중국 사회융자총량 신규대출", r"financing|TSF|loan|credit|융자|대출"),
    "bond_10y": (_PBOC, "China 10-year government bond yield", "중국 국채 10년 금리", _R),
    "us_chn_10y_spread": (_PBOC, "China US yield gap", "미중 금리차", r"yield|spread|gap|금리차|금리"),
    "lgfv_spread": ((), "China LGFV local government financing debt", "중국 지방정부 융자기구 LGFV", r"LGFV|local government|debt|지방정부|부채"),
    "cn_hy_prop_spread": ((_NBS("房地产"),), "China property developers bonds default", "중국 부동산 개발사 채권", r"property|developer|bond|default|부동산|디폴트"),
    "usdcny": (("link:cfets", "link:safe"), "Chinese yuan dollar exchange rate", "위안달러 환율", r"yuan|renminbi|RMB|CNY|위안"),
    "usdcnh": (("link:cfets",), "offshore yuan", "역외 위안화", r"yuan|CNH|offshore|위안"),
    "pboc_fixing": (("link:cfets",), "PBOC yuan fixing midpoint", "위안화 기준환율 고시", r"fixing|midpoint|yuan|기준환율|위안"),
    "cfets_rmb": (("link:cfets",), "yuan basket CFETS", "위안화 통화바스켓", r"CFETS|basket|yuan|위안"),
    "fx_reserves": (("link:safe",), "China foreign exchange reserves", "중국 외환보유액", r"reserve|외환보유"),
    "sse_composite": ((), "Shanghai Composite China stocks", "상하이종합지수 중국 증시", r"Shanghai|stocks|shares|증시|주가|상하이"),
    "csi300": ((), "CSI 300 China stocks", "CSI300 중국 증시", r"CSI|stocks|shares|증시|주가"),
    "hscei": ((), "Hang Seng China Enterprises Index", "항셍 H지수", r"Hang Seng|HSCEI|stocks|H지수|항셍|홍콩"),
    "northbound_flow": (("link:hkex_connect",), "northbound Stock Connect foreign flows China", "북향자금 중국 증시 외국인", r"northbound|Connect|foreign|flow|북향|외국인"),
    "southbound_flow": (("link:hkex_connect",), "southbound Stock Connect Hong Kong mainland investors", "남향자금 홍콩 증시", r"southbound|Connect|mainland|flow|남향|본토"),
    "gdp_yoy": ((_NBS("国内生产总值|经济运行"),), "China GDP growth", "중국 GDP 성장률", r"GDP|growth|economy|성장|경제"),
    "li_keqiang": ((_NBS("工业|能源|经济运行"),), "China industrial output power rail freight", "중국 산업생산 전력", r"industrial|output|power|freight|산업|생산|전력"),
    "nbs_pmi": ((_NBS("采购经理指数"),), "China official PMI NBS", "중국 제조업 PMI", r"PMI|manufactur|factory|제조업"),
    "caixin_pmi": ((_NBS("采购经理指数"),), "Caixin China PMI", "차이신 PMI", r"PMI|Caixin|manufactur|차이신|제조업"),
    "cpi_yoy": ((_NBS("居民消费价格"),), "China consumer prices CPI deflation", "중국 소비자물가", r"CPI|inflation|deflation|price|물가|디플레"),
    "ppi_yoy": ((_NBS("工业生产者"),), "China producer prices PPI", "중국 생산자물가", r"PPI|producer|price|deflation|물가|디플레"),
    "new_home_price": ((_NBS("商品住宅销售价格"),), "China new home prices", "중국 신규 주택가격", r"home|house|property|housing|주택|집값|부동산"),
    "property_fai": ((_NBS("房地产|固定资产投资"),), "China property investment", "중국 부동산 투자", r"property|real estate|investment|부동산|투자"),
    "youth_unemployment": ((_NBS("就业|失业|国民经济运行"),), "China youth unemployment", "중국 청년 실업률", r"unemploy|jobless|youth|실업|청년"),
    "current_account": (("link:safe",), "China current account surplus", "중국 경상수지", r"current account|surplus|trade|경상수지|무역"),
    "cn_trade_balance": ((), "China exports trade surplus customs", "중국 수출 무역수지", r"export|import|trade|surplus|수출|무역"),
    "us_fx_watch": (("link:ust_fx",), "Treasury currency report China", "미 재무부 환율보고서 중국", r"currency|monitoring|manipulat|환율|관찰|조작"),
    "sovereign_cds_5y": ((), "China credit default swaps", "중국 CDS", r"CDS|credit default|risk|위험"),
    "sovereign_ratings": ((), "China sovereign credit rating", "중국 국가신용등급", r"rating|moody|fitch|s&p|신용등급"),
    "sovereign_debt": ((), "China government debt special bonds", "중국 정부 부채 특별국채", _SOV + r"|special bond|특별국채"),
    "sovereign_interest": ((), "China government bond issuance", "중국 국채 발행", _SOV + r"|bond|국채"),
    "electricity_generation": ((_NBS("能源生产"),), "China power generation electricity", "중국 발전량 전력", r"electric|power|generation|전력|발전"),
    "npl_ratio": ((), "China banks bad loans", "중국 은행 부실채권", r"NPL|bad loan|non-performing|부실"),
    "npl_amount": ((), "China banks bad loans", "중국 은행 부실채권", r"NPL|bad loan|non-performing|부실"),
    "npl_coverage": ((), "China banks provisions bad loans", "중국 은행 대손충당금", r"NPL|provision|bad loan|충당금|부실"),
    "npl_net_to_capital": ((), "China banks bad loans capital", "중국 은행 부실채권 자본", r"NPL|bad loan|capital|부실|자본"),
    "bank_roa": ((), "China banks profitability net interest margin", "중국 은행 수익성", r"profit|margin|NIM|bank|수익|이익|순이자"),
    "bank_roe": ((), "China banks profitability", "중국 은행 수익성", r"profit|margin|NIM|bank|수익|이익"),
    "bank_interest_share": ((), "China banks net interest margin", "중국 은행 순이자마진", r"margin|NIM|interest|순이자|마진"),
}
CN_MARK = re.compile(r"China|Chinese|\bPBOC\b|People's Bank|yuan|renminbi|\bRMB\b|Beijing|Shanghai|Shenzhen|Hang Seng|Hong Kong|\bCSI\b|Caixin|중국|中|위안|인민은행|상하이|선전|홍콩|항셍|차이신", re.I)

# India: only the gold cards for now (wire_ind_gold.py). RBI's feeds hold ten posts; history is kept.
_RBI_GOLD = ("rbi_press:[Gg]old|Sectoral Deployment", "rbi_notif:[Gg]old", "link:rbi_gold_rule", "link:rbi_sectoral")
_GOLD_NEED = r"gold|금"
IN_CARDS: dict[str, tuple[tuple[str, ...], str, str, str]] = {
    "gold_inr": (_RBI_GOLD, "India gold price demand", "인도 금값 금 수요", _GOLD_NEED),
    "gold_drawdown": (_RBI_GOLD, "India gold price fall gold loans", "인도 금값 하락", _GOLD_NEED),
    "gold_loan_ltv": (_RBI_GOLD, "India gold loan LTV RBI", "인도 금담보대출", _GOLD_NEED),
}
IN_MARK = re.compile(r"India|Indian|\bRBI\b|rupee|Muthoot|Manappuram|인도|루피", re.I)


SOURCE_KO = {"fed": "연준", "fed_other": "연준", "fed_speech": "연준 연설", "fed_testimony": "연준 의회 증언", "bea": "BEA", "cbc": "대만 중앙은행", "cier": "중화경제연구원",
             "bok_mpc": "한국은행", "bok": "한국은행", "bok_outlook": "한국은행 경제전망", "bok_speech": "한국은행 연설", "bok_etc": "한국은행", "mods": "국가데이터처", "moef": "재정경제부", "motir": "산업통상부",
             "boe_news": "영란은행", "boe_pub": "영란은행", "boe_speech": "영란은행 연설", "boe_stats": "영란은행 통계",
             "ons": "영국 통계청", "hmt": "영국 재무부", "boj": "일본은행", "mof_jp": "일본 재무성", "nbs": "중국 국가통계국", "rbi_press": "인도 중앙은행(RBI)", "rbi_notif": "인도 중앙은행(RBI)"}


# ---- Europe: France, Germany, Italy, Spain (euro area), Sweden, Poland, Switzerland -----------------------------
# The euro four share the ECB and Eurostat (euro-indicator releases cover every member); each adds what its own
# central bank and statistics office publish as a feed. Banque de France, INSEE, Destatis and NBP have no usable
# feed (none found, or refused to automated readers): linked, never fetched.
_EST = "https://ec.europa.eu/eurostat/en/search?p_p_id=estatsearchportlet_WAR_estatsearchportlet&p_p_lifecycle=2&p_p_state=maximized&p_p_mode=view&p_p_resource_id=atom&_estatsearchportlet_WAR_estatsearchportlet_collection=CAT_PREREL"
FEEDS.update({
    "ecb": "https://www.ecb.europa.eu/rss/press.html",                 # press releases, speeches, press conferences
    "ecb_stat": "https://www.ecb.europa.eu/rss/statpress.html",
    "estat": _EST,                                                      # euro indicators, ~1 week of releases
    "buba_auct": "https://www.bundesbank.de/service/rss/en/633306/feed.rss",   # Federal securities auctions
    "bdi": "http://www.bancaditalia.it/util/index.rss.html?lingua=en",
    "istat": "https://www.istat.it/en/feed/",
    "bde": "https://www.bde.es/wbe/en/inicio/rss/rss-noticias/",
    "bde_stat": "https://www.bde.es/wbe/en/inicio/rss/rss-estadisticas/",
    "riks": "https://www.riksbank.se/en-gb/rss/press-releases/",
    "riks_speech": "https://www.riksbank.se/en-gb/rss/speeches/",
    "scb": "https://www.scb.se/feed/statistiknyheter",                 # Swedish titles
    "gus": "https://stat.gov.pl/rss/en/3/3.xml",
    "snb": "https://www.snb.ch/public/rss/en/pressrel",
    "snb_mopo": "https://www.snb.ch/public/rss/en/mopo",
    "snb_data": "https://www.snb.ch/public/rss/en/news",
})
SOURCE_KO.update({"ecb": "ECB", "ecb_stat": "ECB 통계", "estat": "Eurostat", "buba_auct": "분데스방크 국채 입찰",
                  "bdi": "이탈리아 중앙은행", "istat": "이탈리아 통계청", "bde": "스페인 중앙은행", "bde_stat": "스페인 중앙은행 통계",
                  "riks": "릭스방크", "riks_speech": "릭스방크 연설", "scb": "스웨덴 통계청", "gus": "폴란드 통계청",
                  "snb": "스위스 중앙은행", "snb_mopo": "스위스 중앙은행", "snb_data": "스위스 중앙은행 통계"})
SOURCE_CAP.update({"ECB": 3, "릭스방크 연설": 2})
NOISE.update({"bdi": re.compile(r"reference rates|homage|libri|Toniolo|conference|seminar|workshop|exhibition", re.I),
              "buba_auct": re.compile(r"ESM|Treasury discount|Bills", re.I),
              # the Governing Council's non-rate decisions (supervision, banknotes, governance): not policy
              "ecb": re.compile(r"in addition to decisions setting interest rates", re.I)})
LINKS.update({
    "ecb_mopo": ("ECB 통화정책 결정 — 최신", "https://www.ecb.europa.eu/press/govcdec/mopo/html/index.en.html"),
    "euro_ind": ("Eurostat 유로 지표 발표", "https://ec.europa.eu/eurostat/web/euro-indicators"),
    "bdf": ("프랑스 중앙은행(Banque de France)", "https://www.banque-france.fr/en"),
    "insee": ("프랑스 통계청(INSEE) 주요 지표", "https://www.insee.fr/en/accueil"),
    "destatis": ("독일 연방통계청(Destatis) 보도자료", "https://www.destatis.de/EN/Press/_node.html"),
    "ine_es": ("스페인 통계청(INE) 보도자료", "https://www.ine.es/en/prensa/prensa_en.htm"),
    "nbp": ("폴란드 중앙은행(NBP) 통화정책위원회 결정", "https://nbp.pl/en/monetary-policy/mpc-decisions/"),
    "snb_mopo_page": ("스위스 중앙은행 통화정책 결정", "https://www.snb.ch/en/the-snb/mandates-goals/monetary-policy/decisions"),
    "ecb_fx": ("ECB 유로 기준환율 — 최신", "https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html"),
    "it_auctions": ("이탈리아 재무부 국채(BTP) 입찰 결과", "https://www.dt.mef.gov.it/en/debito_pubblico/emissioni_titoli_di_stato_interni/risultati_aste/"),
    "bdi_stats": ("이탈리아 중앙은행 통계", "https://www.bancaditalia.it/statistiche/index.html?com.dotmarketing.htmlpage.language=1"),
    "bdi_housing": ("이탈리아 중앙은행 주택시장 설문", "https://www.bancaditalia.it/pubblicazioni/sondaggio-abitazioni/index.html?com.dotmarketing.htmlpage.language=1"),
    "istat_house": ("이탈리아 통계청 주택가격", "https://www.istat.it/en/archivio/house+prices"),
    "borsa_mib": ("보르사 이탈리아나 FTSE MIB", "https://www.borsaitaliana.it/borsa/indici/indici-in-continua/dettaglio.html?indexCode=FTSEMIB&lang=en"),
    "pl_debt": ("폴란드 재무부 국가부채·국채", "https://www.gov.pl/web/finance/public-debt"),
    "nbp_rates": ("폴란드 중앙은행(NBP) 환율 고시", "https://nbp.pl/en/statistic-and-financial-reporting/rates/"),
    # Sovereign ratings: no agency publishes a free feed, so each debt office's own ratings table.
    "aft_ratings": ("프랑스 국채청(AFT) 국가신용등급", "https://www.aft.gouv.fr/en/frances-credit-ratings"),
    "dfa_ratings": ("독일 재정청(Finanzagentur) 국가신용등급", "https://www.deutsche-finanzagentur.de/en/federal-funding/government-as-issuer/ratings"),
    "tesoro_ratings": ("스페인 국고청 국가신용등급", "https://www.tesoro.es/en/deuda-publica/calificacion-crediticia"),
    "riks_ratings": ("스웨덴 국채청(Riksgälden) 국가신용등급", "https://www.riksgalden.se/en/our-operations/central-government-borrowing/sweden-as-an-issuer/rating/"),
    "pl_ratings": ("폴란드 재무부 발표(신용등급 결정 포함)", "https://www.gov.pl/web/finance/news"),
    "msci_poland": ("MSCI Poland 지수", "https://www.msci.com/indexes/index/961600/msci-poland-index"),
})

_ECB_MP = "ecb:[Mm]onetary policy|press conference|[Ii]nterest rates|[Ii]nflation|[Ee]conomic [Bb]ulletin|[Oo]utlook"
_ECB_ACCT = "ecb_stat:^Meeting of \\d"     # the account of the last Governing Council meeting, ~4 weeks after it
_ECB_MONEY = "ecb_stat:Monetary developments|bank interest rate|[Ll]ending"
_ECB_BOP = "ecb_stat:[Bb]alance of payments|[Cc]urrent account"
_EST = {"gdp": "estat:GDP", "unemp": "estat:[Uu]nemployment", "ip": "estat:[Ii]ndustrial production",
        "hicp": "estat:[Ii]nflation|HICP|[Aa]nnual inflation", "house": "estat:[Hh]ouse prices",
        "debt": "estat:[Gg]overnment (debt|deficit)|[Dd]eficit", "trade": "estat:[Tt]rade|[Cc]urrent account",
        "esi": "estat:[Ss]entiment|[Cc]onfidence|[Rr]etail"}
_EU_NEED = {
    "rate": r"rate|ECB|central bank|금리|중앙은행", "bond": r"bond|yield|spread|국채|금리|스프레드",
    "fx": r"euro|currency|exchange|krona|zloty|franc|환율|유로|크로나|즐로티|프랑", "equity": r"stock|shares|index|market|증시|주가|지수",
    "gdp": r"GDP|growth|economy|recession|성장|경제|침체", "unemp": r"unemploy|jobless|labour|labor|employment|실업|고용",
    "ip": r"industr|factory|manufactur|output|산업|제조업|생산", "esi": r"sentiment|confidence|survey|PMI|심리|신뢰|체감",
    "house": r"house|home|property|housing|real estate|주택|부동산|집값", "cpi": r"inflation|CPI|HICP|price|물가",
    "debt": _SOV, "rating": r"rating|Moody|Fitch|S&P|신용등급", "credit": r"loan|lending|credit|mortgage|대출|신용",
    "ca": r"current account|trade|export|surplus|deficit|경상수지|무역|수출", "t2": r"TARGET|Target2|balance|잔액",
}
# card -> (topic, (en subject, ko subject), sources that every country of that kind gets)
_EURO_CARDS = {
    "deposit_facility": ("rate", ("ECB interest rate decision", "ECB 금리"), (_ECB_MP, _ECB_ACCT, "link:ecb_mopo")),
    "target2_balance": ("t2", ("TARGET2 balance", "TARGET2 잔액"), (_ECB_MP, _ECB_ACCT)),
    "hh_loans_yoy": ("credit", ("household lending mortgages", "가계대출"), (_ECB_MONEY,)),
    "eurusd": ("fx", ("euro dollar exchange rate", "유로 달러 환율"), (_ECB_MP, "link:ecb_fx")),
    "bond_10y": ("bond", ("10-year bond yield", "국채 10년 금리"), (_ECB_MP, _ECB_ACCT)),
    "spread_vs_bund": ("bond", ("bond spread Bund", "독일 국채 금리차"), (_ECB_MP, _ECB_ACCT)),
    "sovereign_debt": ("debt", ("public debt deficit budget", "국가부채 재정적자"), (_EST["debt"],)),
    "sovereign_ratings": ("rating", ("sovereign credit rating", "국가신용등급"), ()),
    "current_account": ("ca", ("current account trade balance", "경상수지 무역"), (_ECB_BOP, _EST["trade"])),
    "gdp_qoq": ("gdp", ("GDP growth economy", "GDP 성장률"), (_EST["gdp"],)),
    "gdp_yoy": ("gdp", ("GDP growth economy", "GDP 성장률"), (_EST["gdp"],)),
    "unemployment": ("unemp", ("unemployment rate", "실업률"), (_EST["unemp"],)),
    "ip_yoy": ("ip", ("industrial production", "산업생산"), (_EST["ip"],)),
    "esi": ("esi", ("economic sentiment business confidence", "경기 심리"), (_EST["esi"],)),
    "house_price_yoy": ("house", ("house prices", "집값 주택가격"), (_EST["house"],)),
    "hicp_yoy": ("cpi", ("inflation", "물가 인플레이션"), (_EST["hicp"], _ECB_MP)),
    "core_hicp_yoy": ("cpi", ("core inflation", "근원 물가"), (_EST["hicp"],)),
}
_EU_COUNTRY = {   # iso: (en name, ko name, headline mark, extra sources by card ("*" = every card), equity card, en index)
    "FRA": ("France", "프랑스", r"France|French|Paris|CAC|OAT|Banque de France|프랑스|佛|파리",
            {"*": ("link:insee",), "deposit_facility": ("link:bdf",), "bond_10y": ("link:bdf",),
             "sovereign_ratings": ("link:aft_ratings",)}, "cac40", "CAC 40"),
    "DEU": ("Germany", "독일", r"German|Germany|Berlin|Bundesbank|\bBunds?\b|DAX|독일|獨|베를린|분데스",
            {"*": ("link:destatis",), "bond_10y": ("buba_auct:Federal (bonds|notes)|Bund",),
             "sovereign_ratings": ("link:dfa_ratings",)}, "dax40", "DAX"),
    "ITA": ("Italy", "이탈리아", r"Ital|Rome|Banca d'Italia|BTP|FTSE MIB|Meloni|이탈리아|伊|로마",
            {"*": (), "deposit_facility": ("bdi:[Ee]conomic [Bb]ulletin|[Ss]peech|[Gg]overnor",),
             "sovereign_debt": ("bdi:[Pp]ublic finance|[Dd]ebt",), "hh_loans_yoy": ("bdi:[Bb]anks and money|[Ll]oans|[Cc]redit",),
             "gdp_qoq": ("istat:GDP|[Qq]uarterly national",), "gdp_yoy": ("istat:GDP|[Qq]uarterly national",),
             "unemployment": ("istat:[Ee]mploy|[Uu]nemploy",), "ip_yoy": ("istat:[Ii]ndustrial production",),
             "esi": ("istat:[Cc]onfidence|[Rr]etail trade",), "hicp_yoy": ("istat:[Cc]onsumer prices|[Ii]nflation",),
             "core_hicp_yoy": ("istat:[Cc]onsumer prices|[Ii]nflation",),
             "current_account": ("istat:[Ff]oreign trade|[Ee]xtra",),
             "bond_10y": ("link:it_auctions",), "spread_vs_bund": ("link:it_auctions",),
             "target2_balance": ("link:bdi_stats",), "house_price_yoy": ("istat:[Hh]ouse prices", "link:istat_house", "link:bdi_housing"),
             "_eq": ("link:borsa_mib",)}, "ftse_mib", "FTSE MIB"),
    "ESP": ("Spain", "스페인", r"Spain|Spanish|Madrid|Banco de España|IBEX|Sánchez|스페인|西|마드리드",
            {"*": ("link:ine_es",), "deposit_facility": ("bde:[Ee]conomic [Bb]ulletin|[Pp]rojections|[Gg]overnor|[Ff]inancial [Ss]tability",),
             "hh_loans_yoy": ("bde_stat:[Ll]oan|[Cc]redit|[Ii]nterest rate",), "sovereign_debt": ("bde_stat:[Dd]ebt|[Pp]ublic",),
             "house_price_yoy": ("bde_stat:[Hh]ous|[Rr]eal estate",),
             "sovereign_ratings": ("link:tesoro_ratings",)}, "ibex35", "IBEX 35"),
}
_NONEURO = {   # Sweden and Poland: own central bank and currency; Eurostat still harmonises their HICP, jobs and output
    "SWE": ("Sweden", "스웨덴", r"Swed|Stockholm|Riksbank|krona|kronor|OMX|스웨덴|瑞典|스톡홀름|릭스방크|크로나",
            "riksbank_rate", ("riks:[Pp]olicy rate|[Mm]inutes|[Mm]onetary [Pp]olicy", "riks_speech:[Ii]nflation|[Mm]onetary|[Ee]conom|[Pp]olicy"),
            ("usdsek", "eursek"), "omxs30", "OMX Stockholm 30",
            {"gdp_qoq": "scb:BNP", "gdp_yoy": "scb:BNP", "unemployment": "scb:[Aa]rbetslös|[Ss]ysselsätt|AKU",
             "ip_yoy": "scb:[Ii]ndustri|[Pp]roduktion", "hicp_yoy": "scb:KPI|[Ii]nflation", "core_hicp_yoy": "scb:KPI|[Ii]nflation",
             "house_price_yoy": "scb:[Bb]ostad|[Ff]astighetspris", "current_account": "scb:[Bb]ytesbalans|[Hh]andel|[Ee]xport",
             "household_credit_gdp": "riks:[Ff]inancial [Ss]tability|[Hh]ousehold", "private_credit_gdp": "riks:[Ff]inancial [Ss]tability",
             "sovereign_ratings": "link:riks_ratings"}),
    "POL": ("Poland", "폴란드", r"Poland|Polish|Warsaw|\bNBP\b|zloty|złoty|WIG|폴란드|波蘭|바르샤바|즐로티",
            "nbp_ref_rate", ("link:nbp",), ("usdpln", "eurpln"), "msci_poland", "Poland WIG",
            {"gdp_qoq": "gus:[Gg]ross domestic product|GDP", "gdp_yoy": "gus:[Gg]ross domestic product|GDP",
             "unemployment": "gus:[Uu]nemploy|[Ee]mploy|[Ll]abour", "ip_yoy": "gus:[Ii]ndustr|[Pp]roduction",
             "hicp_yoy": "gus:[Cc]onsumer price|[Pp]rice indices", "core_hicp_yoy": "gus:[Cc]onsumer price",
             "house_price_yoy": "gus:[Dd]welling|[Hh]ous", "esi": "gus:[Bb]usiness tendency|[Cc]onsumer tendency",
             "bond_10y": "link:pl_debt", "spread_vs_bund": "link:pl_debt", "sovereign_debt": ("link:pl_debt",),
             "household_credit_gdp": "link:nbp", "private_credit_gdp": "link:nbp", "_fx": "link:nbp_rates",
             "sovereign_ratings": "link:pl_ratings", "_eq": "link:msci_poland"}),
}
EU_MARKS: dict[str, re.Pattern] = {}
EU_CARDS: dict[str, dict] = {}


def _as_tuple(x) -> tuple:
    return () if x is None else (x,) if isinstance(x, str) else tuple(x)


def _entry(topic: str, en: str, ko: str, name_en: str, name_ko: str, srcs: tuple) -> tuple:
    return (tuple(dict.fromkeys(srcs)), f"{name_en} {en}", f"{name_ko} {ko}", _EU_NEED[topic])


for _iso, (_en, _ko, _mark, _extra, _eq, _idx) in _EU_COUNTRY.items():
    EU_MARKS[_iso] = re.compile(_mark, re.I)
    _m = {c: _entry(t, q[0], q[1], _en, _ko, base + _extra.get(c, ()) + _extra["*"]) for c, (t, q, base) in _EURO_CARDS.items()}
    _m[_eq] = _entry("equity", "stocks", "증시", _en, _ko, _extra.get("_eq", ()))
    _m[_eq] = (_m[_eq][0], f"{_idx} stocks", f"{_ko} 증시", _m[_eq][3])
    EU_CARDS[_iso] = _m

for _iso, (_en, _ko, _mark, _rate, _cb, _fx, _eq, _idx, _stat) in _NONEURO.items():
    EU_MARKS[_iso] = re.compile(_mark, re.I)
    _m = {}
    for c, (t, q, base) in _EURO_CARDS.items():
        if c in ("deposit_facility", "target2_balance", "hh_loans_yoy", "eurusd"):
            continue
        estat = tuple(s for s in base if s.startswith("estat:"))
        _m[c] = _entry(t, q[0], q[1], _en, _ko, estat + _as_tuple(_stat.get(c)))
    _m[_rate] = _entry("rate", "central bank interest rate decision", "기준금리", _en, _ko, _cb)
    for c in ("household_credit_gdp", "private_credit_gdp"):
        _m[c] = _entry("credit", "household debt lending", "가계부채 대출", _en, _ko, _as_tuple(_stat.get(c)))
    for c in _fx:
        _m[c] = _entry("fx", "currency exchange rate", "환율", _en, _ko, _cb[:1] + _as_tuple(_stat.get("_fx")))
    _m[_eq] = (_as_tuple(_stat.get("_eq")), f"{_idx} stocks", f"{_ko} 증시", _EU_NEED["equity"])
    EU_CARDS[_iso] = _m

_SNB = ("snb_mopo:[Mm]onetary policy assessment|[Qq]uarterly [Bb]ulletin", "snb:[Mm]onetary|[Ii]nterest|[Pp]olicy rate", "link:snb_mopo_page")
_SNB_BS = "snb_data:[Bb]alance sheet|[Mm]onetary policy data|[Ss]ight deposits|[Ff]oreign currency"
_CH = ("Switzerland Swiss", "스위스")
EU_MARKS["CHE"] = re.compile(r"Swiss|Switzerland|\bSNB\b|franc|Zurich|Bern|SMI|UBS|스위스|瑞士|프랑|취리히", re.I)
EU_CARDS["CHE"] = {
    "snb_policy_rate": (_SNB, "Swiss National Bank interest rate decision", "스위스 중앙은행 금리", _EU_NEED["rate"]),
    "fx_intervention": (_SNB + (_SNB_BS,), "Swiss National Bank franc intervention", "스위스 프랑 개입", r"interven|franc|currency|SNB|개입|프랑"),
    "sight_deposits": ((_SNB_BS,), "Swiss National Bank sight deposits", "스위스 중앙은행 요구불예금", r"sight deposit|SNB|franc|interven|예금|개입"),
    "snb_total_assets": ((_SNB_BS, "snb:[Rr]esults|[Aa]nnual"), "Swiss National Bank balance sheet profit", "스위스 중앙은행 대차대조표", r"balance sheet|profit|loss|reserves|SNB|대차대조표|손실|이익"),
    "snb_fx_reserves": ((_SNB_BS,), "Swiss National Bank foreign currency reserves", "스위스 외환보유액", r"reserve|foreign currency|SNB|외환보유액"),
    "m3_yoy": ((_SNB_BS,), "Swiss money supply", "스위스 통화량", r"money|M3|credit|통화|대출"),
    "m3_vs_2019": ((_SNB_BS,), "Swiss money supply", "스위스 통화량", r"money|M3|credit|통화|대출"),
    "bond_10y": (("snb:[Cc]onfederation bonds",), "Swiss Confederation bond yield", "스위스 국채 금리", _EU_NEED["bond"]),
    "ch_bund_10y_spread": (("snb:[Cc]onfederation bonds",), "Swiss bond yield Bund spread", "스위스 독일 국채 금리차", _EU_NEED["bond"]),
    "eurchf": (_SNB[:1], "Swiss franc euro", "스위스 프랑 유로 환율", _EU_NEED["fx"]),
    "usdchf": (_SNB[:1], "Swiss franc dollar", "스위스 프랑 달러 환율", _EU_NEED["fx"]),
    "chf_reer": (_SNB[:1], "Swiss franc strength", "스위스 프랑 강세", _EU_NEED["fx"]),
    "smi": ((), "Swiss stocks SMI", "스위스 증시", _EU_NEED["equity"]),
    "swiss_banks": ((), "Swiss banks UBS", "스위스 은행 UBS", r"bank|UBS|capital|은행|자본"),
    "gdp_yoy": (("snb:[Bb]usiness cycle",), "Swiss economy GDP", "스위스 GDP 성장률", _EU_NEED["gdp"]),
    "gdp_qoq": (("snb:[Bb]usiness cycle",), "Swiss economy GDP", "스위스 GDP 성장률", _EU_NEED["gdp"]),
    "gdp": ((), "Swiss economy GDP", "스위스 경제", _EU_NEED["gdp"]),
    "cpi_yoy": (_SNB[:1], "Swiss inflation", "스위스 물가", _EU_NEED["cpi"]),
    "kof_barometer": ((), "KOF economic barometer Switzerland", "스위스 경기 KOF", r"KOF|barometer|economy|경기"),
    "procure_pmi": ((), "Swiss manufacturing PMI", "스위스 제조업 PMI", r"PMI|manufactur|industr|제조업"),
    "current_account": ((), "Swiss current account trade", "스위스 경상수지 무역", _EU_NEED["ca"]),
    "us_fx_watch": (("link:ust_fx",), "Treasury currency report Switzerland", "미 재무부 환율보고서 스위스", r"currency|monitoring|manipulat|환율|관찰"),
    "sovereign_cds_5y": ((), "Swiss credit risk", "스위스 국가 위험", r"CDS|credit|risk|위험"),
    "sovereign_ratings": ((), "Switzerland credit rating", "스위스 신용등급", _EU_NEED["rating"]),
    "sovereign_debt": ((), "Swiss federal debt budget", "스위스 재정 부채", _SOV),
    "sovereign_interest": ((), "Swiss federal debt interest", "스위스 국채 이자", _SOV),
    "electricity_generation": ((), "Swiss electricity power", "스위스 전력", r"electric|power|energy|전력|발전"),
}


# Subjects every country has: the headline must also say it is about the US.
GENERIC = {"cpi_yoy", "core_cpi_yoy", "gdp", "gdpnow", "pce_yoy", "core_pce_yoy", "nfp", "unemployment",
           "m2_vs_2019", "m2_yoy", "bond_3m", "bond_2y", "bond_10y", "spread_10y3m", "spread_10y2y", "sovereign_debt",
           "sovereign_interest", "sovereign_ratings", "initial_claims", "electricity_generation", "auto_loans", "ip_semis",
           "cu_manufacturing", "trimmed_mean_cpi", "export_price_yoy", "import_price_yoy", "mortgage_30y", "home_price_yoy",
           "price_to_rent", "bank_cre_loans", "industrial_capex", "npl_noncurrent", "delinq_all"}
US_MARK = re.compile(r"\bU\.?S\.?\b|\bUS\b|America|\bFed\b|Federal Reserve|\bBLS\b|\bBEA\b|미국|美|연준", re.I)

EXCLUDE = re.compile(r"bitcoin|crypto|\bcoin\b|token|비트코인|코인|horoscope|lottery", re.I)


def _curl(url: str, timeout: int = 30, post: bool = False) -> str:
    proc = subprocess.run(["curl", "-sS", "-L", "-m", str(timeout), "-A", "Mozilla/5.0", *(["-X", "POST"] if post else []), url],
                          capture_output=True, check=False)
    if proc.returncode != 0 or not proc.stdout:
        raise RuntimeError(f"{url}: curl rc={proc.returncode}")
    return proc.stdout.decode("utf-8", "replace")


def _field(item: str, tag: str) -> str:
    m = re.search(rf"<{tag}[^>]*>(.*?)</{tag}>", item, re.S)
    return _html.unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", m.group(1))).strip() if m else ""


def _date(pub: str) -> str | None:
    """RFC 822 dates, and the plain forms Korean feeds use: '2026-12-04 00:00', '2026-12-04', '202612021119'."""
    try:
        return parsedate_to_datetime(pub).date().isoformat()
    except (TypeError, ValueError):
        pass
    m = re.match(r"\s*(\d{4})-?(\d{2})-?(\d{2})", pub or "")
    return f"{m.group(1)}-{m.group(2)}-{m.group(3)}" if m else None


def parse_rss(xml: str, source: str) -> list[dict[str, Any]]:
    """Items of an RSS 2.0 feed; `name` is the item's name attribute where a feed uses one (BEA)."""
    out = []
    for body in re.findall(r"<entry>(.*?)</entry>", xml, re.S):     # Atom (gov.uk)
        link = re.search(r'<link[^>]*href="([^"]+)"', body)
        title = _field(body, "title")
        if title and link:
            out.append({"title": title, "url": link.group(1), "source": source,
                        "published_at": _date(_field(body, "updated")), "name": None})
    for attrs, body in re.findall(r"<item([^>]*)>(.*?)</item>", xml, re.S):
        title, link = _field(body, "title"), _field(body, "link")
        if not title or not link:
            continue
        src = _field(body, "source") or source
        if source == "google" and title.endswith(f" - {src}"):
            title = title[: -len(src) - 3].strip()
        name = re.search(r'name="([^"]*)"', attrs)
        day = _date(_field(body, "pubDate")) or _date(_field(body, "dc:date"))
        lead = re.match(r"(\d{4}-\d{2}-\d{2}) - (.+)", title, re.S)   # SNB: no pubDate, the day leads the title
        if lead:
            day, title = day or lead.group(1), lead.group(2).strip()
        out.append({"title": title, "url": link, "source": src, "published_at": day,
                    "name": name.group(1) if name else None})
    return out


def official_for(card: str, feeds: dict[str, list[dict[str, Any]]], treasury: list[dict[str, Any]],
                 cards: dict | None = None) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for src in (cards or CARDS)[card][0]:
        kind, _, arg = src.partition(":")
        if kind in SOURCE_KO and kind != "bea":       # a feed, filtered by title when the source names a pattern
            rx = re.compile(arg) if arg else None
            noise = NOISE.get(kind)
            out += [{**x, "source": SOURCE_KO[kind]} for x in feeds.get(kind, [])
                    if (not rx or rx.search(x["title"])) and not (noise and noise.search(x["title"]))]
        elif kind == "bea":
            rx = re.compile(arg)
            out += [{**x, "source": "BEA"} for x in feeds.get("bea", []) if x.get("name") and rx.search(x["name"])]
        elif kind == "treasury":
            kinds = set(arg.split(","))
            out += [{"title": x["title"], "url": x["url"], "source": "미 재무부", "published_at": x.get("date")}
                    for x in treasury if x.get("kind") in kinds]
        elif kind == "bls":
            title, url = BLS_LINKS[arg]
            out.append({"title": title, "url": url, "source": "BLS", "published_at": None, "static": True})
        elif kind == "link":
            title, url = LINKS[arg]
            out.append({"title": title, "url": url, "source": "공식", "published_at": None, "static": True})
    dated = sorted([x for x in out if x.get("published_at")], key=lambda x: x["published_at"], reverse=True)
    seen: dict[str, int] = {}
    capped = []
    for x in dated:                                   # talk stays beside the decisions, never instead of them
        seen[x["source"]] = seen.get(x["source"], 0) + 1
        if seen[x["source"]] <= SOURCE_CAP.get(x["source"], KEEP_OFFICIAL):
            capped.append(x)
    dated = capped
    static = [x for x in out if not x.get("published_at")]
    return [{k: v for k, v in x.items() if k != "name"} for x in static + dated][:KEEP_OFFICIAL]


def admits(card: str, item: dict[str, Any], cards: dict | None = None) -> bool:
    """Would this card take the item today? Its source must still be one the card reads, through the same title
    filter and noise rule -- so a kept item leaves the card as soon as its source or filter does."""
    for src in (cards or CARDS)[card][0]:
        kind, _, arg = src.partition(":")
        if kind in SOURCE_KO and SOURCE_KO[kind] == item.get("source"):
            noise = NOISE.get(kind)
            if (not arg or re.search(arg, item.get("title", ""))) and not (noise and noise.search(item.get("title", ""))):
                return True
    return False


def with_previous(new: list[dict[str, Any]], old: list[dict[str, Any]] | None,
                  keep: Callable[[dict[str, Any]], bool] | None = None) -> list[dict[str, Any]]:
    """Keep a card's earlier dated items: the Korean ministries' feeds hold only ~10 posts, so a monthly release
    (수출입동향, 산업활동동향) would leave the feed -- and the card -- within days. Newest first, capped as usual.
    keep: which earlier items the card still admits (see admits)."""
    static = [x for x in new if not x.get("published_at")]
    dated = {x["url"]: x for x in (old or []) if x.get("published_at") and (keep is None or keep(x))}
    dated.update({x["url"]: x for x in new if x.get("published_at")})
    keep = sorted(dated.values(), key=lambda x: x["published_at"], reverse=True)[:max(KEEP_OFFICIAL - len(static), 0)]
    return static + keep


# Documents that set policy or supply, as opposed to news about them. The rule is what the document does, not who
# speaks or how widely it was covered: (1) it decides rates, the balance sheet or Treasury issuance, or is the formal
# advice behind that decision, and (2) it comes out on a published schedule. (source, label, title pattern).
KEY_DOCS = [
    ("연준", "FOMC 성명", re.compile(r"issues FOMC statement", re.I)),
    ("연준", "점도표·전망", re.compile(r"release economic projections", re.I)),
    ("연준", "FOMC 의사록", re.compile(r"^Minutes of the Federal Open Market Committee", re.I)),
    ("연준", "준비금 설문(SFOS)", re.compile(r"survey of senior financial officers", re.I)),
    ("미 재무부", "발행계획 성명", re.compile(r"^Quarterly Refunding Statement", re.I)),
    ("미 재무부", "차입 추정", re.compile(r"Marketable Borrowing Estimates", re.I)),
    ("미 재무부", "TBAC 보고서", re.compile(r"^Report to the Secretary.*Borrowing Advisory Committee", re.I)),
    ("미 재무부", "TBAC 의사록", re.compile(r"^Minutes of the Meeting of the Treasury Borrowing Advisory", re.I)),
    ("미 재무부", "바이백 규모", re.compile(r"(Increased|Decreased|Changes?).*Buyback", re.I)),
]
KEY_DAYS = 100          # one quarter: until the next refunding or the next survey takes its place


def with_key_docs(items: list[dict[str, Any]], today: date) -> list[dict[str, Any]]:
    """Mark the newest document of each KEY_DOCS type and put those first; the rest keep their order."""
    cutoff = (today - timedelta(days=KEY_DAYS)).isoformat()
    items = [{k: v for k, v in x.items() if k != "key_ko"} for x in items]
    taken: set[str] = set()
    for x in sorted((x for x in items if x.get("published_at")), key=lambda x: x["published_at"], reverse=True):
        for source, label, rx in KEY_DOCS:
            if x["source"] == source and label not in taken and x["published_at"] >= cutoff and rx.search(x["title"]):
                x["key_ko"] = label
                taken.add(label)
                break
    return [x for x in items if x.get("key_ko")] + [x for x in items if not x.get("key_ko")]


def _norm(t: str) -> str:
    return re.sub(r"[\W_]+", "", t).lower()[:40]


def press_for(card: str, google: Callable[[str, str], list[dict[str, Any]]], today: date,
              cards: dict | None = None, mark: re.Pattern | Callable[[str, str, str], bool] | None = None
              ) -> list[dict[str, Any]]:
    """mark: a pattern every headline must match (Taiwan's cards), or a test (card, lang, title) -> keep (Korea's);
    with none, US_MARK for the GENERIC cards."""
    test = mark if callable(mark) and not isinstance(mark, re.Pattern) else None
    _, en, ko, need = (cards or CARDS)[card]
    rx = re.compile(need, re.I)
    cutoff = (today - timedelta(days=PRESS_DAYS)).isoformat()
    seen, picked = set(), []
    for lang, q in (("en", en), ("ko", ko)):
        kept = 0
        for x in sorted(google(lang, q), key=lambda x: x.get("published_at") or "", reverse=True):
            k = _norm(x["title"])
            if (k in seen or kept >= KEEP_PRESS // 2 + 1 or not rx.search(x["title"]) or EXCLUDE.search(x["title"])
                    or EXCLUDE.search(x.get("source") or "")
                    or (mark is None and card in GENERIC and not US_MARK.search(x["title"]))
                    or (test is not None and not test(card, lang, x["title"]))
                    or (isinstance(mark, re.Pattern) and not mark.search(x["title"])) or (x.get("published_at") or "") < cutoff):
                continue
            seen.add(k)
            picked.append({k2: v for k2, v in x.items() if k2 != "name"} | {"lang": lang})
            kept += 1
    return sorted(picked, key=lambda x: x.get("published_at") or "", reverse=True)[:KEEP_PRESS]


def fetch_feeds(keys: tuple[str, ...] = ("fed", "bea")) -> tuple[dict[str, list[dict[str, Any]]], list[str]]:
    feeds, errors = {}, []
    for key, url in ((k, FEEDS[k]) for k in keys):
        try:
            feeds[key] = parse_rss(_curl(url, post=key in POST_FEEDS), key)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{key}: {exc}")
    return feeds, errors


def treasury_items() -> list[dict[str, Any]]:
    return json.loads(TREASURY_STORE.read_text(encoding="utf-8")).get("items", []) if TREASURY_STORE.exists() else []


def google_reader(pause: float = 1.0) -> Callable[[str, str], list[dict[str, Any]]]:
    def read(lang: str, q: str) -> list[dict[str, Any]]:
        time.sleep(pause)                                 # a few dozen queries a day; keep them spaced
        return parse_rss(_curl(GNEWS.format(q=quote(q), loc=LOC[lang])), "google")
    return read


def apply(country: dict, official: dict[str, list], press: dict[str, list]) -> list[str]:
    changed = []
    for ind in country.get("indicators") or []:
        cid = ind.get("id")
        for key, src in (("news_official", official), ("news_press", press)):
            if cid in src and ind.get(key) != src[cid]:
                ind[key] = src[cid]
                changed.append(f"{cid}.{key}")
    return changed
