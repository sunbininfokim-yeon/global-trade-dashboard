"""Published flow figures per pipeline. Edit here, then run build_flows.py.

Only what actually moved, never capacity. Each value names what it measures:
many cover one destination or one owner's oil, not the whole line. The pages
could not be opened from the build environment; values were read from search
excerpts of these pages on 2027-01-01 and kept only where they agree with a
second source or with the line's capacity. Left out because no such figure was
found: Blue Stream, TANAP, Central Asia-China, ESPO, Sino-Myanmar, Dolphin,
GASBOL, ADCOP, Kirkuk-Ceyhan (unconfirmed press figures only), North Sea lines.

unit: bcm, mcm_d (million m3/day), MMcf_d, Mt, Mbbl (million barrels), bpd
"""
AS_OF = "2027-01-01"


def f(period, value, unit, source, url, note=None, approx=False):
    return {k: v for k, v in {"period": period, "value": value, "unit": unit, "source": source, "url": url, "note": note, "approx": approx or None}.items() if v is not None}


CER = ("캐나다 에너지규제청(CER)", "https://www.cer-rec.gc.ca/en/data-analysis/energy-markets/market-snapshots/2026/market-snapshot-oil-pipeline-throughputs-remained-high-in-2025.html")

ROUTES = {
    # gas
    "turkstream": f("2025", 18, "bcm", "로이터 집계(ENTSOG)", "https://www.gasprocessingnews.com/news/2025/12/russias-pipeline-gas-exports-to-europe-fall-44-to-lowest-in-decades/",
                    "유럽행만. 튀르키예행은 빠짐. S&P Global 집계는 16.8 bcm", True),
    "power-of-siberia": f("2025", 38.8, "bcm", "가스프롬(인테르팍스)", "https://interfax.com/newsroom/top-stories/115552/", "중국 인도량"),
    "tap": f("2025", 11.43, "bcm", "TAP ESG 보고서", "https://www.tap-ag.com/sustainability/esg-reports/$31563/$31564/2025%20ESG%20Report%20vf.pdf"),
    "south-caucasus": f("2025", 63.7, "mcm_d", "bp 아제르바이잔(Report.az)", "https://report.az/en/energy/south-caucasus-pipeline-posts-71m-in-operating-costs-in-2025", "수출분 하루 평균"),
    "transmed": f("2025", 20.1, "bcm", "Agenzia Nova 추정", "https://www.agenzianova.com/en/news/Exclusive-gas-flows-from-Algeria-to-Italy-slightly-down-via-pipeline--but-LNG-growth/", "알제리→이탈리아. 예비치", True),
    "greenstream": f("2025", 105, "MMcf_d", "MEES", "https://www.mees.com/2026/1/16/oil-gas/libya-gas-exports-fall-to-22-year-low/a8ef8230-f2e2-11f0-a93a-418710887809", "리비아→이탈리아 하루 평균", True),
    # oil
    "cpc": f("2025", 70.52, "Mt", "CPC(타스)", "https://tass.com/economy/2092233", "노보로시스크 터미널 선적량"),
    "btc": f("2025", 206.4, "Mbbl", "BOTAŞ(ABC.AZ)", "https://abc.az/en/news/194433/in-2025-2064-million-barrels-pumped-via-btc-pipeline"),
    "kazakhstan-china": f("2025", 19.5, "Mt", "카즈트란스오일", "https://kaztransoil.kz/en/press_centre/news/5629-kaztransoils-consolidated-crude-oil-transportation-volume-in-2025-totaled-47033-million-tonnes",
                          "카자흐스탄–중국 파이프라인사 전체 계통. 러시아산 통과분 포함"),
    "tal": f("2025", 41.6, "Mt", "SIOT-TAL(아드리아 항만 뉴스)", "https://www.adriaports.com/en/?p=39720", "트리에스테 하역량"),
    "sumed": f("2025", 365, "Mbbl", "Egypt Oil & Gas", "https://egyptoil-gas.com/reports/from-transit-to-storage-and-trade-egypt%CA%BCs-evolving-role-in-regional-oil-logistics/", None, True),
    "druzhba-south": f("2025", 9.7, "Mt", "ExPro(우크라인스카 프라우다)", "https://www.pravda.com.ua/eng/news/2026/02/02/8019065/", "러시아산의 우크라이나 통과분. 슬로바키아 4.9, 헝가리 4.35"),
    "druzhba-north": f("2025", 2.1, "Mt", "카즈무나이가스(인테르팍스)", "https://interfax.com/newsroom/top-stories/115643/", "독일로 간 카자흐스탄산만. 2026년 5월부터 중단"),
    "keystone": f("2025", 585_000, "bpd", *CER),
    "enbridge-mainline": f("2025", 3_100_000, "bpd", "엔브리지", "https://www.enbridge.com/media-center/news/details?id=123871&lang=en", "메인라인 전체"),
    "trans-alaska": f("2025", 462_821, "bpd", "알리에스카", "https://alyeska-pipe.com/historic-throughput/"),
    "east-west-saudi": f("2026-10-06", 5_800_000, "bpd", "사우디 에너지장관(알자지라)", "https://www.aljazeera.com/economy/2026/10/6/saudi-arabia-says-east-west-pipeline-pumping-5-8-million-bpd", "특정일 값. 연평균이 아님"),
}
# Rows GEM draws no line for: the figure shows in the country list.
ROWS = {i: f("2025", 761_000, "bpd", *CER, "기존 관과 확장관 합계") for i in ("P0032", "P0033")}

# Pipeline gas between two countries, all lines together.
BORDERS = [
    {"from": "CAN", "to": "USA", **f("2025", 8600, "MMcf_d", "미국 에너지정보청(EIA)", "https://www.eia.gov/todayinenergy/detail.php?id=67924")},
    {"from": "USA", "to": "MEX", **f("2025", 6600, "MMcf_d", "미국 에너지정보청(EIA)", "https://www.eia.gov/dnav/ng/ng_move_expc_s1_a.htm")},
    {"from": "USA", "to": "CAN", **f("2025", 2800, "MMcf_d", "미국 에너지정보청(EIA)", "https://www.eia.gov/todayinenergy/detail.php?id=67924")},
    {"from": "RUS", "to": "TUR", **f("2025", 21.16, "bcm", "튀르키예 EPDK(타스)", "https://tass.com/economy/2086607", "블루스트림과 튀르크스트림 합계")},
]

# ENTSOG metering points the daily gas job already reads (gas_storage_v1.json,
# europe_supply), where one point carries exactly one of our routes.
DAILY = {
    "medgaz": ("ES", "Almería", "알메리아(스페인) 인입"),
    "transmed": ("IT", "Mazara del Vallo", "마차라델발로(이탈리아) 인입"),
    "franpipe": ("FR", "Dunkerque", "덩케르크(프랑스) 인입"),
    "baltic-pipe": ("PL", "Faxe", "팍세에서 폴란드로 들어온 양"),
}
