// Gazette of India, No. 40/2026-Customs, Table 233A/B and proviso, pp. 4–5.
export const INDIA_SAFEGUARD = {
  url: 'https://egazette.gov.in/WriteReadData/2026/278901.pdf#page=4',
  title: '인도 재무부 · 40/2026-Customs · 관보 4~5쪽',
  published: '2026-12-17',
  verified_on: '2026-12-27',
  sha256: 'fe746c0f87299a9fab2756a9d3d620a01b99e81ccb9c7943b1234c909f3aed2a',
  codes: ['29171390', '29172000', '29173200', '29173300', '29173920', '29173930', '29173950', '29173990'],
  products: ['DOTP', 'DEHCH'],
  periods: [
    { row: '233A', from: '2026-12-18', to: '2027-12-17', pct: '7.50' },
    { row: '233B', from: '2027-12-18', to: '2028-12-17', pct: '5.625' },
  ],
};

function amount(input, label, min = 0, max = 1e9) {
  const value = String(input ?? '').trim();
  if (!/^\d+(?:\.\d{1,6})?$/.test(value) || Number(value) < min || Number(value) > max) {
    throw new Error(`${label}에 ${min}~${max} 범위의 숫자를 입력하세요. 소수점은 6자리까지 가능합니다.`);
  }
  return Number(value);
}

export function plasticizerDuty({ origin, market, product, code, entry, value, confirmed }) {
  if (origin !== 'KOR' || market !== 'IND') throw new Error('한국산을 인도로 수입하는 거래를 선택하세요.');
  if (!INDIA_SAFEGUARD.products.includes(product) || !INDIA_SAFEGUARD.codes.includes(code)) {
    throw new Error('고시 대상 물질과 인도 8자리 세번을 확인하세요.');
  }
  if (confirmed !== true) throw new Error('한국산 원산지와 한·인도 CEPA 적용 요건을 확인하세요.');
  if (!/^\d{4}-\d{2}-\d{2}$/.test(entry) || !Number.isFinite(Date.parse(entry)) || new Date(entry).toISOString().slice(0, 10) !== entry) {
    throw new Error('유효한 통관 기준일을 입력하세요.');
  }
  const period = INDIA_SAFEGUARD.periods.find(p => p.from <= entry && entry <= p.to);
  if (!period) throw new Error('고시 적용 기간 밖입니다. 해당 날짜의 별도 고시를 확인하세요.');
  const raw = String(value ?? '').trim();
  if (!/^\d{1,14}(?:\.\d{1,2})?$/.test(raw) || Number(raw) <= 0) throw new Error('과세가격을 0보다 큰 금액으로 입력하세요. 소수점은 두 자리까지 가능합니다.');
  const [whole, fraction = ''] = raw.split('.');
  const cents = BigInt(whole) * 100n + BigInt(fraction.padEnd(2, '0'));
  const duties = INDIA_SAFEGUARD.periods.map(p => {
    const [integer, decimal] = p.pct.split('.');
    const thousandths = BigInt(integer + decimal.padEnd(3, '0'));
    const duty = (cents * thousandths + 50000n) / 100000n;
    return { ...p, amount: Number(duty) / 100 };
  });
  return { current: duties.find(p => p.row === period.row), duties };
}

export const COAL_TYPES = {
  bituminous: '유연탄 · 역청탄 (HS 2701.12)',
  anthracite: '무연탄 (HS 2701.11)',
};
export const COAL_MARKETS = { KOR: '한국', USA: '미국', EU: '유럽연합' };
export const COAL_COUNTRIES = {
  AUS: '호주', IDN: '인도네시아', VNM: '베트남', ZAF: '남아공', CHN: '중국',
  CAN: '캐나다', USA: '미국', COL: '콜롬비아', RUS: '러시아', PRK: '북한', OTHER: '기타',
};

export function coalScreen({ grade, origin, exportedFrom, market }) {
  if (!Object.hasOwn(COAL_TYPES, grade) || !Object.hasOwn(COAL_MARKETS, market) ||
      !Object.hasOwn(COAL_COUNTRIES, origin) || !Object.hasOwn(COAL_COUNTRIES, exportedFrom)) {
    throw new Error('탄종, 채굴 원산지, 수출국과 수입시장을 모두 선택하세요.');
  }
  if (origin === 'PRK' || exportedFrom === 'PRK') {
    return { hold: true, source: 'un', message: '북한산 또는 북한 발송 석탄 · 유엔 조달 금지 검토. 나진항 경유 등 예외는 별도 증빙과 사전 통보 요건 확인이 필요합니다.' };
  }
  if (origin === 'RUS' && market === 'USA') {
    return { hold: true, source: 'us', message: '러시아산 석탄의 미국 수입 금지 · 미 대통령령 14066호' };
  }
  if (market === 'EU' && (origin === 'RUS' || exportedFrom === 'RUS')) {
    return { hold: true, source: 'eu', message: '러시아 원산지 또는 러시아에서 수출한 석탄의 EU 수입 금지 · 규정 833/2014 제3i조 및 부속서 XXI' };
  }
  return { hold: false, message: '원가 비교용 가정 · 거래 상대방, 선박, 경유지와 수입국 요건은 별도 확인이 필요합니다.' };
}

// Both quotes use as-received net calorific value. 1 t × 1 kcal/kg = 0.001 Gcal.
export function coalQuote(input) {
  const screening = coalScreen(input);
  if (screening.hold) return screening;
  const fob = amount(input.fob, 'FOB 단가', 0.01, 1000000);
  const freight = amount(input.freight, '해상운임·보험료', 0, 1000000);
  const fees = amount(input.fees, '제세·기타 비용', 0, 1000000);
  const heat = amount(input.heat, '인수 기준 순발열량', 1, 10000);
  let excise = 0;
  if (input.koreanExcise === true) {
    if (input.market !== 'KOR' || input.grade !== 'bituminous') throw new Error('한국 유연탄 거래에만 법정 기본세율을 비교할 수 있습니다.');
    const fx = amount(input.krwPerUsd, '적용 환율 (원/USD)', 1, 100000);
    excise = 46000 / fx;
  }
  const delivered = fob + freight + fees + excise;
  return { ...screening, delivered, excise, costPerGcal: delivered * 1000 / heat };
}

export function propyleneImpact(input) {
  const before = amount(input.base, '기준 프로필렌 가격', 0.01, 1000000);
  const after = amount(input.scenario, '비교 프로필렌 가격', 0.01, 1000000);
  const oldRate = amount(input.baseRate, '기준 관세율', 0, 1000);
  const newRate = amount(input.scenarioRate, '비교 관세율', 0, 1000);
  const usage = amount(input.usage, '완제품 톤당 프로필렌 환산 투입량', 0.000001, 100);
  const volume = amount(input.volume, '완제품 생산량', 0.000001, 1e8);
  const oldCost = before * (1 + oldRate / 100) * usage;
  const newCost = after * (1 + newRate / 100) * usage;
  const change = newCost - oldCost;
  return { oldCost, newCost, change, totalChange: change * volume };
}
