export const checkedOn = '2026-12-04';

export const cropNames = { rice: '쌀', corn: '옥수수', soy: '대두', wheat: '밀', cotton: '면화', sugar: '설탕' };

export const policyCategories = {
  domestic: '미국 생산자 지원',
  imports: '미국 수입 규정',
  exports: '미국산 수출·시장 접근',
  demand: '미국 내 원료 수요',
};

// USDA AES-138 tables 1, 3 and 5. Values are billion U.S. dollars.
export const tradeOutlook = {
  released: '2026-11-24',
  source: 'https://ers.usda.gov/publications/115690',
  report: 'https://ers.usda.gov/media/30437/aes-138.pdf',
  exports: [
    { label: '농산물 전체', actual: 181.2, forecast: 188.5 },
    { label: '대두', crops: ['soy'], actual: 19.025, forecast: 23.8 },
    { label: '옥수수', crops: ['corn'], actual: 19.540, forecast: 18.5 },
    { label: '밀', crops: ['wheat'], actual: 5.526, forecast: 6.1 },
    { label: '쌀', crops: ['rice'], actual: 1.773, forecast: 1.8 },
    { label: '면화', crops: ['cotton'], actual: 4.906, forecast: 5.6 },
  ],
  imports: [
    { label: '농산물 전체', actual: 204.5, forecast: 213.5 },
    { label: '곡물·사료', actual: 22.609, forecast: 23.4 },
    { label: '쇠고기·송아지고기', actual: 16.994, forecast: 18.4 },
    { label: '커피·커피 제품', actual: 13.055, forecast: 13.0 },
    { label: '설탕·열대산품', actual: 36.781, forecast: 37.4 },
  ],
};

export const agriculturePolicies = [
  {
    id: 'harvest-fuel-relief', date: '2026-11-30', category: 'domestic', crops: ['rice','corn','soy','wheat','cotton'],
    title: '수확기 연료비 지원 지급률', status: '지급률 발표 · 2027년 1월 신청 개시 예정',
    scope: '미국 · 옥수수·대두·밀·쌀·면화 등',
    summary: 'USDA가 2026년산 적격 재배면적 기준 일회성 지원 단가를 발표했습니다. 에이커당 옥수수 $11.70, 대두 $7.47, 밀 $5.31, 쌀 $52.56입니다.',
    sources: [
      { label: 'USDA 지급률 발표', url: 'https://www.fsa.usda.gov/news-events/news/11-30-2026/usda-announces-payment-rates-harvest-fuel-relief-program' },
      { label: 'FSA 신청·자격 안내', url: 'https://www.fsa.usda.gov/hfr' },
    ],
  },
  {
    id: 'sugar-modification', date: '2026-11-30', category: 'imports', crops: ['sugar'],
    title: '고율 구간 설탕 수입관세 변경안', status: '의견수렴 · 최종 조치 미확인',
    scope: '미국 수입 · 고율 구간의 사탕수수 원당·사탕무 원당·정제당',
    summary: '브라질 301조 사건에서 USTR은 고율 구간에 해당하는 일부 설탕 수입에 원산지 공통 종량세를 제안했습니다. 서면의견 기한은 2026년 12월 30일입니다.',
    casePath: '/policy/us/ustr/brazil-trade-practices',
    sources: [{ label: '연방관보 변경안과 품목 부속서', url: 'https://www.govinfo.gov/content/pkg/FR-2026-11-30/html/2026-24231.htm' }],
  },
  {
    id: 'china-ag-workgroup', date: '2026-11-25', category: 'exports',
    title: '미·중 농업 실무그룹 첫 회의', status: '회의 결과 공개',
    scope: '중국 시장 · 미국 농산물',
    summary: '미국 USTR과 중국 상무부는 농업 분야 현안에 대한 협의를 계속하기로 했습니다. 회의 결과문은 구체적인 구매량이나 새 관세 발효일을 제시하지 않았습니다.',
    sources: [{ label: 'USTR 공식 회의 결과', url: 'https://ustr.gov/about/policy-offices/press-office/press-releases/2026/november/readout-first-meeting-agricultural-working-group-under-framework-us-china-board-trade' }],
  },
  {
    id: 'arc-plc-enrollment', date: '2026-09-15', category: 'domestic', crops: ['rice','corn','soy','wheat','cotton'],
    title: 'ARC·PLC 작물 소득·가격 지원 신청', status: '작물연도별 신청 일정 공고',
    scope: '미국 · 쌀·옥수수·대두·밀·종실면화 등',
    summary: 'USDA는 2026년산 신청을 2026년 12월 11일까지, 2027년산 신청을 2027년 3월 15일까지 받는다고 공고했습니다. ARC는 농업 수입 감소, PLC는 가격이 기준보다 낮을 때를 지원하는 제도입니다.',
    sources: [
      { label: 'USDA 신청 일정 발표', url: 'https://www.fsa.usda.gov/news-events/news/09-15-2026/usda-announces-2026-2027-enrollment-key-price-revenue-safety-net' },
      { label: 'FSA 프로그램 기준', url: 'https://www.fsa.usda.gov/resources/income-support/arc-plc' },
    ],
  },
  {
    id: 'lean-beef-quota', date: '2026-08-31', category: 'imports',
    title: '저지방 쇠고기 트리밍 임시 수입쿼터', status: '공고상 적용기간 종료',
    scope: '미국 수입 · 공고에서 지정한 원산지와 HTSUS 품목',
    summary: '대통령 포고는 저율 관세 적용 물량을 30만 톤 확대했습니다. 공고상 적용은 2026년 9월 1일부터 물량 소진 시점 또는 11월 30일까지입니다.',
    sources: [{ label: '연방관보 포고와 적용 조건', url: 'https://www.govinfo.gov/content/pkg/FR-2026-08-31/html/2026-17842.htm' }],
  },
  {
    id: 'commodity-loans', date: '2026-07-08', category: 'domestic', crops: ['rice','corn','soy','wheat','cotton','sugar'],
    title: '농산물 마케팅 지원 대출 기준 변경', status: '2026년산부터 기준 인상',
    scope: '미국 · 밀·옥수수·대두·쌀·면화·설탕 등',
    summary: 'USDA는 2026년산부터 적격 품목의 대출 기준 인상과 2031년산까지의 제도 연장을 안내했습니다. 실제 대출 기준은 품목과 지역에 따라 달라집니다.',
    sources: [
      { label: 'USDA 제도 변경 발표', url: 'https://www.fsa.usda.gov/news-events/news/07-08-2026/usda-celebrates-one-year-anniversary-working-families-tax-cuts-act' },
      { label: 'USDA 품목별 대출 기준표', url: 'https://www.fsa.usda.gov/resources/price-support/commodity-loan-rates' },
    ],
  },
  {
    id: 'renewable-fuel-set-2', date: '2026-03-27', category: 'demand', crops: ['corn','soy'],
    title: 'EPA 재생연료 의무량 기준', status: '2026~2027년 최종 규칙 발표',
    scope: '미국 · 옥수수 에탄올·대두유 기반 연료와 관련된 원료 수요',
    summary: 'EPA가 재생연료와 바이오매스 기반 디젤 등의 의무량을 확정했습니다. 의무량은 연료 인증 단위로 공표되며, 특정 작물의 구매량은 실제 연료 생산과 원료 구성에 따라 달라집니다.',
    sources: [{ label: 'EPA 최종 규칙 및 의무량', url: 'https://www.epa.gov/renewable-fuel-standard/final-renewable-fuel-standards-2026-and-2027' }],
  },
  {
    id: 'bangladesh-market-access', date: '2026-02-09', category: 'exports', crops: ['wheat','soy','cotton'],
    title: '미·방글라데시 협정과 작물 구매 발표', status: '협정 서명·구매 계획 발표',
    scope: '방글라데시 시장 · 미국산 밀·대두 및 대두 제품·면화',
    summary: 'USTR은 상호무역협정 서명과 함께 농산물 구매 계획을 공개했습니다. 실제 수출 인도량과 품목별 적용 상태는 선적·이행 자료로 확인합니다.',
    sources: [
      { label: 'USTR 협정 서명 발표', url: 'https://ustr.gov/about/policy-offices/press-office/press-releases/2026/february/ambassador-greer-signs-united-states-bangladesh-agreement-reciprocal-trade' },
      { label: 'USTR 작물 구매계획 설명', url: 'https://ustr.gov/about/policy-offices/press-office/fact-sheets/2026/february/fact-sheet-united-states-and-bangladesh-reach-agreement-reciprocal-trade' },
    ],
  },
  {
    id: 'argentina-market-access', date: '2026-02-05', category: 'exports',
    title: '미·아르헨티나 협정의 농식품 시장 접근', status: '협정 서명',
    scope: '아르헨티나 시장 · 미국산 가금육·쇠고기·돼지고기·치즈 등',
    summary: '서명문은 농식품 비관세 장벽 협력과 일부 치즈·육류 명칭을 이유로 한 미국산 시장 접근 제한 금지를 규정합니다. 품목별 적용은 협정 조항과 이행 자료를 확인해야 합니다.',
    sources: [
      { label: 'USTR 협정 서명 발표', url: 'https://www.ustr.gov/about/policy-offices/press-office/press-releases/2026/february/ambassador-greer-signs-united-states-argentina-agreement-reciprocal-trade-and-investment' },
      { label: '협정문 제2.3조 농업', url: 'https://ustr.gov/sites/default/files/files/Press/Releases/2026/US%20Argentina%20ARTI%20English%20Final%20February%202026.pdf#page=2' },
    ],
  },
  {
    id: 'uk-beef-quota', date: '2025-12-31', category: 'imports',
    title: '영국산 쇠고기 전용 수입쿼터', status: '2026년 1월 1일 적용',
    scope: '미국 수입 · 영국산 대상 쇠고기',
    summary: 'USTR은 WTO 쇠고기 관세율 쿼터 배분을 변경해 영국에 연간 1만 3천 톤을 별도로 배정했습니다. 수치는 배정량입니다.',
    sources: [{ label: '연방관보 쿼터 배분 공고', url: 'https://www.govinfo.gov/app/details/FR-2025-12-31/2025-24120' }],
  },
  {
    id: 'farmer-bridge-payments', date: '2025-12-31', category: 'domestic', crops: ['rice','corn','soy','wheat','cotton'],
    title: 'Farmer Bridge Assistance 일회성 지원', status: '2026년 4월 17일 신청 마감',
    scope: '미국 · 옥수수·대두·밀·쌀·면화 등',
    summary: 'USDA가 2025년산 적격 재배면적에 대한 지원 단가를 발표했습니다. 에이커당 옥수수 $44.36, 대두 $30.88, 밀 $39.35, 쌀 $132.89입니다.',
    sources: [
      { label: 'USDA 지급률 발표', url: 'https://www.fsa.usda.gov/news-events/news/12-31-2025/usda-announces-commodity-payment-rates-farmer-bridge-assistance-program' },
      { label: 'FSA 지원 대상·신청 기간', url: 'https://www.fsa.usda.gov/resources/income-support/farmer-bridge-assistance-fba-program' },
    ],
  },
  {
    id: 'japan-rice', date: '2025-09-04', category: 'exports', crops: ['rice'],
    title: '미·일 합의의 미국산 쌀 구매 확대', status: '구매 확대 약속 발표',
    scope: '일본 시장 · 미국산 쌀',
    summary: '백악관은 일본이 미국산 쌀 구매 75% 확대의 이행을 앞당기기로 했다고 발표했습니다. 실제 구매량은 일본 입찰·통관 자료 확인 대상입니다.',
    sources: [{ label: '백악관 미·일 합의 발표', url: 'https://www.whitehouse.gov/fact-sheets/2025/09/fact-sheet-president-donald-j-trump-implements-a-historic-u-s-japan-framework-agreement/' }],
  },
];
