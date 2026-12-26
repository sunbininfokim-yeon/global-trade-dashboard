const regulationLabels = {
  applies: '해당',
  check: '조건 확인',
  none: '해당 없음',
};

const regulationSources = {
  customs: 'https://eur-lex.europa.eu/eli/reg/2013/952/oj/eng',
  clp: 'https://eur-lex.europa.eu/eli/reg/2008/1272',
  reach: 'https://eur-lex.europa.eu/eli/reg/2006/1907',
  packaging: 'https://eur-lex.europa.eu/eli/reg/2025/40/oj/eng',
  pellets: 'https://eur-lex.europa.eu/eli/reg/2025/2365/oj/eng',
};

function cbamDecision(review, annualMass, kiln) {
  if (kiln || review.mass) {
    const status = annualMass === null || kiln ? 'check' : annualMass > 50 ? 'applies' : 'none';
    const massNote = {
      applies: '연간 합계 50 t 초과로 중량 면제를 받을 수 없습니다. 규정상 면제 원산지 등은 별도 확인합니다. ',
      check: '',
      none: '이 품목은 부속서 I에 있지만 입력한 연간 합계 50 t 이하에서는 중량 면제가 적용됩니다. 연중 누적 물량을 계속 확인하세요. ',
    };
    return { status, text: massNote[status] + review.cbam };
  }
  return { status: 'none', text: review.cbam };
}

function isSanctionsProduct(product) {
  return product.coal || ['7601', '7604', '7403 11 00', '7901', '7204'].includes(product.code);
}

function importSanctions(product, kiln, origin) {
  if (kiln || !isSanctionsProduct(product)) {
    return {
      status: 'check',
      text: '이 거래는 석탄·비철금속·철스크랩의 개별 판정 범위 밖입니다. 수입품의 전체 CN 코드와 원산지를 TARIC에서 확인하세요. 철강은 제3g조와 부속서 XVII에 따라 투입재 원산지도 확인합니다.',
    };
  }
  const exception = product.code === '7601'
    ? ' CN 7601은 2025년 2월 25일 전 체결 계약과 필요한 부수계약의 이행에 대해 2026년 2월 26일~12월 31일 EU 전체 수입 한도 5만 t의 예외가 있습니다. 잔여 한도와 적용 요건을 확인하세요.'
    : '';
  const cases = {
    russia: {
      status: exception ? 'check' : 'applies',
      text: '러시아 원산 ' + product.name + '은 제3i조와 부속서 XXI의 구매·수입·이전 금지 대상입니다. 개별 예외는 별도 검토합니다.' + exception,
    },
    transit: { status: 'check', text: '러시아에서의 수출과 단순 경유를 구분하고 비러시아 원산지·소유자 증빙 및 선적 경로를 확인합니다.' + exception },
    other: { status: 'none', text: '입력한 원산지와 선적 경로에는 제3i조의 러시아 원산·수출 조건이 해당하지 않습니다. 다른 제재는 별도로 확인합니다.' },
  };
  return cases[origin] ?? { status: 'check', text: '원산지와 러시아 수출 여부를 선택하세요. 러시아 원산 또는 러시아에서 수출된 물품은 제3i조와 부속서 XXI를 확인합니다.' + exception };
}

function packagingDecision(packaging) {
  if (packaging === 'bulk') {
    return { status: 'none', text: '판매·운송 포장 없이 벌크 상태로 공급하는 거래에는 이 상품의 포장에 관한 의무가 해당하지 않습니다.' };
  }
  const instruction = '2026년 8월 12일부터 일반 적용됩니다. 백·드럼·팔레트 등 사용 포장의 요건과 책임 주체, 개별 의무의 적용일을 확인합니다.';
  return packaging === 'packed'
    ? { status: 'applies', text: '공급에 사용한 판매·운송 포장이 규제 범위에 듭니다. ' + instruction }
    : { status: 'check', text: '실제 판매·운송 포장 사용 여부를 확인하세요. ' + instruction };
}

function productRegulations(product, review, { annualMass, kiln, origin, packaging }) {
  const cbam = cbamDecision(review, annualMass, kiln);
  const sanctions = importSanctions(product, kiln, origin);
  const pack = packagingDecision(packaging);
  const construction = kiln || review.otherLabel === '건설제품 규정';
  const reachApplies = review.chromium || product.sapDuty;

  return [
    {
      key: 'cbam', title: 'CBAM · 탄소국경조정', ...cbam, id: 'cbam-text',
      source: euSources.cbam[1],
      secondarySource: euSources.cbamAmendment[1], secondaryLabel: '중량 기준 ↗',
    },
    {
      key: 'reach', title: 'REACH · 등록·허가·제한', status: reachApplies ? 'applies' : 'check', id: 'reach-text',
      text: review.reach, source: review.chromium ? euSources.chromium[1] : regulationSources.reach,
      extra: review.otherLabel === '가소화 완제품' ? review.other : '',
    },
    {
      key: 'clp', title: 'CLP · 유해성 분류·표지', status: review.clpNote ? 'check' : 'applies',
      text: review.clpNote || 'EU에서 판매하는 물질·혼합물은 시장 출시 전 유해성을 분류합니다. 분류 결과와 용도에 따라 표시·포장 요건과 REACH 안전보건자료(SDS) 제공 의무를 확인합니다.',
      source: regulationSources.clp,
    },
    {
      key: 'cpr', title: 'CPR · 건설제품 성능선언·CE', status: construction ? 'check' : 'none',
      text: kiln ? '건설용으로 EU에 공급하는 시멘트의 용도와 조화 기술사양을 확인합니다.'
        : construction ? review.other
          : '선택한 거래는 건설제품으로 EU 시장에 공급하는 용도가 아닙니다. 콘크리트용 혼화제는 별도 품목에서 확인할 수 있습니다.',
      source: euSources.cpr[1],
    },
    {
      key: 'sanctions', title: '대러 수입 제재 · 제3i조', ...sanctions,
      source: euSources.sanctions[1], secondarySource: euSources.taric[1],
    },
    {
      key: 'methane', title: '메탄 규정 · 수입자 보고', status: product.coal && !kiln ? 'check' : 'none',
      text: product.coal && !kiln
        ? 'EU 시장에 석탄을 공급하는 수입자는 제27조와 부속서 IX의 생산자 정보 및 연례 보고를 확인합니다. 계약 체결·갱신일에 따라 제28조의 측정·보고·검증 동등성 요건도 확인하세요.'
        : '선택한 EU 수입품은 제27조에서 정한 석탄·원유·천연가스에 해당하지 않습니다.',
      source: euSources.methane[1],
    },
    {
      key: 'sap', title: '한국산 SAP 반덤핑 · EU 2022/547', status: product.sapDuty ? 'applies' : 'none',
      text: product.sapDuty ? review.other
        : '이 조치는 규정이 정한 한국산 SAP에 한정됩니다. 품목과 원산지에 따른 다른 무역구제 조치는 TARIC에서 확인합니다.',
      source: euSources.sapDuty[1],
    },
    {
      key: 'ppwr', title: 'PPWR · 포장 및 포장폐기물', ...pack,
      source: regulationSources.packaging,
    },
    {
      key: 'pellets', title: '플라스틱 펠릿 유실 방지 · EU 2025/2365', status: product.sapDuty ? 'check' : 'none',
      text: product.sapDuty
        ? '과립·분말이라는 형태만으로 결정되지 않습니다. 플라스틱 제품 성형용으로 제조된 고분자 원료인지 확인합니다. 적용 대상이면 주요 의무는 2027년 12월 17일, 해상 컨테이너 관련 의무는 2028년 12월 17일부터 적용됩니다.'
        : '선택한 제품은 제시된 거래에서 플라스틱 제품 성형용 고분자 원료에 해당하지 않습니다.',
      source: regulationSources.pellets,
    },
    ...(product.silicaWork ? [{
      key: 'silica', title: '작업장 결정질 실리카 분진', status: 'check',
      text: 'EU 사업장에서 작업 과정 중 발생하는 호흡성 결정질 실리카 분진에 노출되는 경우 EU 지침의 8시간 기준 0.1 mg/m³와 회원국 이행 기준을 확인합니다.',
      source: euSources.silicaDust[1],
    }] : []),
    {
      key: 'customs', title: 'EU 관세법 · 수입신고', status: 'applies',
      text: 'EU 자유유통 반입 기준입니다. 신고일에 CN·TARIC, 원산지, 관세가격을 확인하고 품목·상대방·항로별 제재와 무역구제 조치를 조회합니다.',
      source: regulationSources.customs,
      secondarySource: euSources.taric[1],
    },
  ];
}

const maritimeRules = new Set(['ets', 'mrv', 'fueleu']);
const maritimeRouteShares = { extra: 0.5, intra: 1, port: 1, outside: 0 };

function shipScope(route, grossTonnage, minimum, exclusive = false) {
  if (route === 'outside') return 'none';
  if (grossTonnage === null) return 'check';
  return (exclusive ? grossTonnage > minimum : grossTonnage >= minimum) ? 'applies' : 'none';
}

function shippingRegulations(product, route, grossTonnage) {
  const etsStatus = shipScope(route, grossTonnage, 5000);
  const mrvMinimum = product.generalCargo ? 400 : 5000;
  const fuelStatus = shipScope(route, grossTonnage, 5000, true);
  const noCall = '선택한 항로는 EU 및 해당 규제 적용 항만의 기항이 없습니다.';

  return [
    {
      key: 'ets', title: '해운 EU ETS · 배출권', status: etsStatus,
      text: route === 'outside' ? noCall : '상업 화물선은 5,000 GT 이상이 기준입니다. 표준 항로에서 적용 배출 비율은 ' +
        (maritimeRouteShares[route] * 100) + '%입니다. 2026년 배출에는 CO₂·CH₄·N₂O가 포함되며, 적용분의 100%를 2027년에 이행합니다.',
      source: euSources.maritimeEts[1],
    },
    {
      key: 'mrv', title: '해운 MRV · 모니터링·보고·검증', status: shipScope(route, grossTonnage, mrvMinimum),
      text: route === 'outside' ? noCall : '선택 선종은 ' + mrvMinimum.toLocaleString('ko-KR') + ' GT 이상부터 대상입니다. 검증된 배출 보고와 항차별 모니터링이 필요합니다. 해운 ETS 배출권 계산과 적용 범위가 다를 수 있습니다.',
      source: euSources.maritimeMrv[1],
    },
    {
      key: 'fueleu', title: 'FuelEU Maritime · 연료 온실가스 집약도', status: fuelStatus,
      text: route === 'outside' ? noCall : '5,000 GT 초과 상업 화물선이 기준입니다. 2025~2029년의 연간 한도는 기준 대비 2% 감축입니다. 납부액은 검증된 연간 준수잔액과 이월·공동준수 등 조정 결과에 따라 달라집니다.',
      source: euSources.fuelEu[1],
    },
    {
      key: 'cbam', title: 'CBAM · 탄소국경조정', status: 'none',
      text: '해운 서비스 자체는 CBAM 대상 상품이 아닙니다. 적재 상품의 CBAM은 해당 상품의 CN 코드에서 확인합니다.',
      source: euSources.cbam[1],
    },
  ];
}
