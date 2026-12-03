// Public-source snapshot. Source dates are publication dates; observation periods
// and effective dates are carried separately because these feeds use different clocks.
export const faoRice = {
  prices: {
    released: '2026-11-12',
    month: '2026년 10월',
    index: 112.3,
    monthChangePct: 1.6,
    drivers: 'FAO는 일부 수출국의 수확 지연, 기상 악화와 생산비 상승을 가격 압력으로 지목했습니다.',
    source: 'https://www.fao.org/giews/food-prices/international-prices/detail/en/c/1760840/',
    series: 'https://www.fao.org/markets-and-trade/commodities/rice/fao-rice-price-update',
  },
  balance: {
    released: '2026-11-06',
    source: 'https://www.fao.org/worldfoodsituation/csdb',
    rows: [
      { label: '세계 생산 · 2026년', quantity: 552.0, yearChangePct: -2.5 },
      { label: '세계 이용 · 2026/27', quantity: 558.8, yearChangePct: 0.6 },
      { label: '세계 기말재고 · 2027년 작기 말', quantity: 216.5 },
      { label: '세계 교역 · 2027년', quantity: 61.6, yearChangePct: 2.9 },
    ],
  },
};

export const usRiceTrade = {
  released: '2026-11-13',
  source: 'https://www.ers.usda.gov/publications/115674',
  report: 'https://ers.usda.gov/media/30366/rcs-26j.pdf',
  marketYear: '2026/27 유통연도 (2026년 8월~2027년 7월)',
  forecast: [
    { label: '수입 전망', value: '49.8백만 cwt', change: '직전 발표와 동일' },
    { label: '수출 전망', value: '78.0백만 cwt', change: '직전 발표와 동일 · 전년보다 약 3% 감소 전망' },
  ],
  reported: [
    {
      label: '미국 수입 실적',
      period: '2026년 8~9월',
      value: '7.4백만 cwt',
      detail: '전년 같은 기간보다 약 13% 증가 · USDA ERS가 인용한 Census 기준',
    },
    {
      label: '미국 수출 계약·선적 합계',
      period: '2026년 10월 22일 종료 주까지',
      value: '33백만 cwt',
      detail: 'USDA 수출판매 집계 · 미선적 판매 계약 포함 · 실제 선적량은 별도 집계',
    },
    {
      label: '실제 선적 사례 · 미국 → 케냐',
      period: '2026년 8월',
      value: '28,420톤',
      detail: 'Food for Peace 사업 선적 · 제품 실중량',
    },
  ],
};

export const usRicePolicy = [
  {
    date: '2026-04-08',
    category: '미국 생산자 지원',
    status: '2026년산 대출 기준 발표',
    title: '쌀 마케팅 지원 대출 기준 변경',
    effect: '연방법 119-21은 2026~2031년산 장립종·중립종 벼의 전국 대출 기준을 cwt당 7.70달러로 정했습니다. 2026년산 장립종은 일부 주에 다른 기준이 적용되며, 창고 보관분은 정미 결과에 따라 산정합니다.',
    url: 'https://www.fsa.usda.gov/news-events/news/04-08-2026/usda-announces-2026-marketing-assistance-loan-rates-wheat-feed-grains',
    supporting: 'https://www.govinfo.gov/content/pkg/PLAW-119publ21/html/PLAW-119publ21.htm',
    supportingLabel: '연방법 119-21',
  },
  {
    date: '2025-12-31',
    category: '미국 생산자 지원',
    status: '일회성 지원 지급률 발표',
    title: 'Farmer Bridge Assistance 쌀 지급률',
    effect: 'USDA는 적격 쌀 재배면적에 대해 에이커당 132.89달러를 발표했습니다. 지급 대상과 신청 자격은 FSA 프로그램 기준을 따릅니다.',
    url: 'https://www.fsa.usda.gov/news-events/news/12-31-2025/usda-announces-commodity-payment-rates-farmer-bridge-assistance-program',
  },
  {
    date: '2025-09-04',
    category: '미국산 수출 시장 접근',
    status: '구매 확대 내용 발표',
    title: '미·일 합의의 미국산 쌀 구매 확대',
    effect: '백악관은 일본이 미국산 쌀 구매를 75% 늘리는 방안의 이행을 앞당기기로 했다고 발표했습니다. 실제 구매량은 일본의 입찰·통관 자료와 대조해야 합니다.',
    url: 'https://www.whitehouse.gov/fact-sheets/2025/09/fact-sheet-president-donald-j-trump-implements-a-historic-u-s-japan-framework-agreement/',
    supporting: 'https://www.whitehouse.gov/presidential-actions/2025/09/implementing-the-united-states-japan-agreement/',
    supportingLabel: '미·일 합의 이행 행정명령',
  },
];
