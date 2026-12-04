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
