export const stateCheckedOn = '2026-12-04';

export const stateNames = { AR: '아칸소', IA: '아이오와', KS: '캔자스', CA: '캘리포니아', TX: '텍사스' };

export const statePolicies = [
  {
    id: 'ar-rice-seed', state: 'AR', crops: ['rice'], title: '아칸소 벼 종자 인증 기준',
    product: '인증을 신청하는 벼 종자',
    applies: '주 일반 종자 인증 기준과 벼 전용 기준을 함께 적용합니다. 인증 대상 포장의 최근 2년 재배 이력과 인접 포장 격리 등 조건을 확인합니다.',
    status: '아칸소 행정규칙 2 CAR § 34-1101 이하에 수록',
    next: '인증 신청 전 해당 포장의 재배 이력과 검사 조건 확인',
    sources: [{ label: '아칸소 행정규칙 · 벼 종자 인증', url: 'https://webftp.blr.arkansas.gov/Home/FTPDocument?path=CAR%2FParts%2F2CARpt34.pdf#page=53' }],
  },
  {
    id: 'ar-irrigation-report', state: 'AR', crops: ['rice','corn','soy','wheat','cotton'], title: '아칸소 관개용 지하수 취수 신고',
    product: '벼 등 관개 작물을 재배하며 신고 대상 지하수를 취수하는 농가',
    applies: '최대 양수 능력이 하루 5만 갤런 미만인 우물 등은 예외입니다. 신고 대상 농가는 취수량, 작물, 관개 면적 등을 보고합니다.',
    status: '주 규칙상 전년도 수자원 연도 취수량을 매년 3월 1일까지 신고',
    next: '2027년 3월 1일 · 규정상 2025년 10월~2026년 9월 취수량 신고 기한', nextDate: '2027-03-01',
    sources: [
      { label: '아칸소 지하수 등록 규칙', url: 'https://webftp.blr.arkansas.gov/Home/FTPDocument?path=CAR%2FParts%2F15CARpt21.pdf#page=6' },
      { label: '아칸소 농업부 취수 등록 안내', url: 'https://www.agriculture.arkansas.gov/wp-content/uploads/10-27-22-Water-use-Reg-Fact-Sheet.pdf' },
    ],
  },
  {
    id: 'ia-cover-crop-insurance', state: 'IA', crops: ['corn','soy'], title: '아이오와 피복작물 재배지 보험료 할인',
    product: '옥수수·대두 등 작물 재배지의 적격 피복작물 면적',
    applies: '2026년 가을에 적격 피복작물을 심은 면적에 적용합니다. 지정된 주·연방 비용 분담 프로그램에 이미 등록한 면적은 제외됩니다.',
    status: '2027년 작물보험료 할인 · 적격 에이커당 5달러',
    next: '2027년 1월 22일 신청 마감', nextDate: '2027-01-22',
    sources: [{ label: '아이오와 농업부 신청 공고', url: 'https://iowaagriculture.gov/crop-insurance-discount-program-2026' }],
  },
  {
    id: 'ia-biofuel-grants', state: 'IA', crops: ['corn','soy'], title: '아이오와 E15·바이오디젤 시설 지원',
    product: '옥수수 에탄올·대두유 등 바이오연료 원료',
    applies: '아이오와 14개 카운티 연료 판매시설의 E15·바이오디젤 취급 설비 설치·개선 사업입니다.',
    status: '2026년 12월 3일 · 24개 프로젝트 지원 승인 발표',
    next: '프로젝트별 설비 설치·공급 개시 확인',
    sources: [{ label: '아이오와 농업부 시설 지원 발표', url: 'https://iowaagriculture.gov/news/secretary-naig-announces-more-1-million-24-e15-and-biodiesel-infrastructure-projects' }],
  },
  {
    id: 'ks-wheat-assessment', state: 'KS', crops: ['wheat'], title: '캔자스 밀 판매 부담금',
    product: '캔자스 상업 유통망으로 판매되는 밀',
    applies: '캔자스 법률은 밀 위원회가 판매 부담금을 정하도록 하며, 법정 상한은 부셸당 2센트입니다.',
    status: 'K.S.A. 2-3007에 부과 근거와 상한 규정',
    next: '거래에 적용되는 실제 부과율과 환급 조건 확인',
    sources: [{ label: '캔자스 주법 K.S.A. 2-3007', url: 'https://www.kslegislature.gov/b2025_26/laws/002_000_0000_chapter/002_030_0000_article/002_030_0007_section/002_030_0007_k/' }],
  },
  {
    id: 'ca-proposition-12', state: 'CA', title: 'Proposition 12 축산물 판매 기준',
    product: '대상 돼지고기·송아지고기·달걀',
    applies: '캘리포니아 내 상업 판매에 적용합니다. 다른 주에서 생산된 대상품도 캘리포니아에서 판매할 때 요건을 적용합니다.',
    status: '주 규정 시행. 2023년 연방대법원은 돼지고기 판매 기준에 대한 주간통상 조항 소송의 기각을 유지했습니다.',
    next: 'H.R. 7567 등 관련 연방 입법의 후속 조치 확인',
    sources: [
      { label: '캘리포니아 농식품부 시행 안내', url: 'https://www.cdfa.ca.gov/AHFSS/AnimalCare/' },
      { label: '연방대법원 판결 · 21-468', url: 'https://www.supremecourt.gov/opinions/22pdf/21-468_c0ne.pdf' },
    ],
    federal: {
      text: '2026년 4월 30일 하원 통과본 H.R. 7567 제12006조는 타주 사육 가축의 제품 판매에 자체 생산 기준을 요구하는 주·지방 규정을 제한하는 안입니다. 11월 30일 상원 농업위원회 발표는 양원 협의를 확인했습니다.',
      sources: [
        { label: 'H.R. 7567 하원 통과본', url: 'https://www.govinfo.gov/app/details/BILLS-119hr7567eh' },
        { label: '상원 농업위원회 협의 경과', url: 'https://www.agriculture.senate.gov/newsroom/rep/press/release/boozman-rallies-congress-to-finish-farm-bill-help-producers-weather-economic-turmoil' },
      ],
    },
  },
  {
    id: 'ca-groundwater', state: 'CA', title: 'Tule·Tulare Lake 유역 지하수 취수 신고',
    product: '해당 유역의 지하수를 사용하는 관개 농업 및 기타 취수자',
    applies: '두 유역의 대상 취수자는 취수량을 주 수자원위원회에 신고합니다. 예외와 신고 대상 기간은 유역별로 확인할 수 있습니다.',
    status: '대상 유역에 주 감독과 취수량 신고 의무 적용. Tulare Lake의 소송·집행 경과는 위원회가 별도로 공개합니다.',
    next: '2027년 2월 1일 취수량 보고 기한', nextDate: '2027-02-01',
    sources: [
      { label: '캘리포니아 수자원위원회 공고', url: 'https://www.waterboards.ca.gov/sgma/' },
      { label: 'Tulare Lake 유역 소송·신고 안내', url: 'https://www.waterboards.ca.gov/water_issues/programs/sgma/groundwater_basins/tulare_lake_subbasin_updates.html' },
    ],
  },
  {
    id: 'tx-cattle-entry', state: 'TX', title: '멕시코산 생우의 텍사스 반입 조건',
    product: '멕시코산 생우',
    applies: '2026년 8월 24일 이후 텍사스 밖 통관항으로 미국에 들어온 뒤 텍사스로 이동하는 생우에 적용합니다. 다른 주를 거쳐 이동한 경우도 포함합니다.',
    status: '텍사스 반입 전 허가, 공식 RFID, 전자 수의검사증명서(eCVI) 요건 적용',
    next: '이동 전 텍사스 반입 허가 및 USDA의 해당 통관항 운영 상태 확인',
    sources: [{ label: '텍사스 동물보건위원회 반입 명령·요건', url: 'https://www.tahc.texas.gov/regs/entry.html' }],
    federal: {
      text: 'USDA APHIS는 미국 국경을 통과할 때 적용되는 검역과 통관항 요건을 관리합니다. 텍사스는 통관 후 주에 들어오는 단계의 요건을 공표합니다.',
      sources: [{ label: 'USDA 멕시코산 생우 검역·통관항', url: 'https://www.aphis.usda.gov/live-animal-import/cattle-bison-germplasm/mexico' }],
    },
  },
];

export const stateTrade = {
  documentation: 'https://www.ers.usda.gov/data-products/state-agricultural-trade-data/documentation',
  production: {
    period: '2025년 1~12월',
    source: 'https://www.ers.usda.gov/media/5420/csv-comma-separated-values-format-of-all-data.csv?v=38465',
    // ERS cash receipts estimates. Source unit is million U.S. dollars.
    rows: [
      { state: 'CA', product: '농산물 전체', millions: 26120.8593 },
      { state: 'CA', product: '견과류', millions: 10009.20855 },
      { state: 'CA', product: '쌀', crops: ['rice'], millions: 515.6309653 },
      { state: 'TX', product: '농산물 전체', millions: 6828.925096 },
      { state: 'TX', product: '면화', crops: ['cotton'], millions: 1344.778123 },
      { state: 'TX', product: '쇠고기·송아지고기', millions: 1094.001862 },
      { state: 'AR', product: '쌀', crops: ['rice'], millions: 806.1781878 },
      { state: 'AR', product: '대두', crops: ['soy'], millions: 600.2842471 },
      { state: 'IA', product: '옥수수', crops: ['corn'], millions: 3074.460405 },
      { state: 'IA', product: '대두', crops: ['soy'], millions: 2165.009494 },
      { state: 'KS', product: '밀', crops: ['wheat'], millions: 953.7681584 },
    ],
  },
  shipments: {
    period: '2026 미국 회계연도 3분기 (4~6월)',
    exports: 'https://www.ers.usda.gov/media/5422/top-5-us-agricultural-export-commodities-by-state-fiscal-year.csv?v=64425',
    imports: 'https://www.ers.usda.gov/media/5424/top-5-us-agricultural-import-commodities-by-state-fiscal-year.csv?v=25896',
    // ERS Census-based trade, fiscal quarter 3 only. No fiscal-year subtotal rows.
    rows: [
      { state: 'CA', product: '견과류', direction: '수출', partner: '인도', dollars: 357153735 },
      { state: 'CA', product: '신선 채소', direction: '수입', partner: '멕시코', dollars: 452231804 },
      { state: 'TX', product: '쇠고기·쇠고기 제품', direction: '수출', partner: '한국', dollars: 139716116 },
      { state: 'TX', product: '쇠고기·쇠고기 제품', direction: '수입', partner: '멕시코', dollars: 175917022 },
      { state: 'AR', product: '쌀', crops: ['rice'], direction: '수출', partner: '콜롬비아', dollars: 17755274 },
      { state: 'IA', product: '옥수수', crops: ['corn'], direction: '수출', partner: '멕시코', dollars: 321840233 },
      { state: 'IA', product: '대두박', crops: ['soy'], direction: '수출', partner: '멕시코', dollars: 86421812 },
      { state: 'KS', product: '밀', crops: ['wheat'], direction: '수출', partner: '멕시코', dollars: 126504103 },
    ],
  },
};
