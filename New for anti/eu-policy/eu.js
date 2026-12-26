import { showRecent, loadPrices, tariffLookup } from './updates.mjs?v=4';
import { startSearch } from './search.mjs?v=6';
import { renderDirectory, route } from './directory.mjs?v=5';

(() => {
  const tabs = document.querySelectorAll('.modes a');
  const productSelect = document.querySelector('#product-select');
  const routeSelect = document.querySelector('#route-select');
  const mass = document.querySelector('#mass');
  const coalOrigin = document.querySelector('#coal-origin');
  const packaging = document.querySelector('#packaging');
  const regulationList = document.querySelector('#regulation-list');
  const chromium = document.querySelector('#chromium');
  const sapProducer = document.querySelector('#sap-producer');
  const sapPrice = document.querySelector('#sap-price');
  const euroFormat = new Intl.NumberFormat('ko-KR', { style: 'currency', currency: 'EUR' });
  let sapRates = {};
  const chosenByGroup = new Map();
  const estimate = document.querySelector('#cbam-estimate');
  const estimateResult = document.querySelector('#cbam-estimate-result');
  const quarter = document.querySelector('#import-quarter');
  const estimateInputs = [...estimate.querySelectorAll('input')];
  const quarterPrices = { q1: 75.36, q2: 75.28, q3: 82.32 };
  const quantityFormat = new Intl.NumberFormat('ko-KR', { maximumFractionDigits: 3 });
  const caseSelect = document.querySelector('#case-select');
  const caseNote = document.querySelector('#case-note');
  let activeGroup;
  let pendingCase;
  let exampleMass = false;
  let selectedRule = '';

  const shipRoute = document.querySelector('#ship-route');
  const shipGt = document.querySelector('#ship-gt');
  const shipEmissions = document.querySelector('#ship-emissions');
  const allowancePrice = document.querySelector('#allowance-price');
  const etsResult = document.querySelector('#ets-result');
  const customsEstimate = document.querySelector('#customs-estimate');
  const customsValue = document.querySelector('#customs-value');
  const customsRate = document.querySelector('#customs-rate');
  const customsResult = document.querySelector('#customs-result');
  const rulePicker = document.querySelector('#regulation-options');
  const relatedProducts = document.querySelector('#related-products');
  const ruleProducts = {
    cbam: [
      ['steel', '7208'], ['steel', '7306'], ['steel', '7318'], ['steel', '7204'],
      ['cement', '2523 29 00'], ['metals', '7601'], ['metals', '7604'], ['minerals', '2505 10 00'],
    ],
    reach: [['cement', '2523 29 00'], ['chemicals', '3812 20'], ['chemicals', 'ex 3906 90 90 · TARIC 3906909017']],
    clp: [['chemicals', '3812 20'], ['minerals', '2505 10 00']],
    cpr: [['concrete', '3824 50 10'], ['minerals', '2505 90 00'], ['chemicals', '3824 40 00']],
    sanctions: [['fuel', '2701 12'], ['fuel', '2701 11'], ['metals', '7601'], ['metals', '7604'], ['metals', '7403 11 00'], ['metals', '7901'], ['steel', '7204']],
    methane: [['fuel', '2701 12'], ['fuel', '2701 11']],
    sap: [['chemicals', 'ex 3906 90 90 · TARIC 3906909017']],
    ppwr: [['cement', '2523 29 00'], ['chemicals', 'ex 3906 90 90 · TARIC 3906909017']],
    pellets: [['chemicals', 'ex 3906 90 90 · TARIC 3906909017']],
    customs: [['fuel', '2701 11'], ['metals', '7601'], ['steel', '7208'], ['cement', '2523 29 00'], ['metals', '7403 11 00'], ['metals', '7901'], ['minerals', '2505 10 00']],
    silica: [['minerals', '2505 10 00'], ['minerals', '2505 90 00']],
  };
  const shippingProducts = [['shipping', '벌크선'], ['shipping', '일반화물선']];

  const tradeCases = {
    shipping: {
      group: 'shipping', code: '벌크선', voyageExample: true,
      note: '가정: 10,000 GT 벌크선, 비EU–EU 항해 배출량 200 tCO₂e, 배출권 매입가 €80입니다.',
    },
    coal: {
      group: 'fuel', code: '2701 12', route: 'import',
      note: '먼저 채굴 원산지와 선적·경유 항만을 확인합니다. 이어서 제재와 REACH 등록 면제 근거를 확인합니다.',
    },
    kiln: {
      group: 'fuel', code: '2713 11 / 2713 12', route: 'kiln',
      note: '석유코크스는 먼저 소성로 연료 사용량과 연소 배출 자료를 확인합니다. EU에 신고하는 제품은 시멘트 또는 클링커입니다.',
    },
    cement: {
      group: 'cement', code: '2523 29 00', compare: true,
      note: '가정: 2026년 3분기 포틀랜드 시멘트 1,000 t 선적, 수입자 연간 대상 물량 1,500 t. 기준안과 비교안의 가상 배출 강도 및 무상할당 조정값을 불러왔습니다.',
    },
    concrete: {
      group: 'concrete', code: '3824 50 10', chromium: '2.1',
      note: '가정: 타설 가능한 레미콘 완제품의 수용성 Cr(VI) 시험값이 건조 시멘트 기준 2.1 mg/kg입니다.',
    },
    pce: {
      group: 'chemicals', code: '3824 40 00',
      note: '가정: 콘크리트용 조제 감수제를 수입합니다. 성분별 등록 범위와 실제 배합 용도에 맞는 성능서류가 우선입니다.',
    },
    sap: {
      group: 'chemicals', code: 'ex 3906 90 90 · TARIC 3906909017', sapPrice: '100000',
      note: '가정: 반덤핑 대상 한국산 SAP의 관세 전 EU 국경 인도가격은 €100,000입니다. 제조사와 유효 송장 조건을 선택해 관세를 비교하세요.',
    },
  };

  const kilnReview = {
    cbam: 'EU 수입 품목은 시멘트 또는 클링커입니다. 석탄이나 석유코크스를 국내 소성로에서 태우며 생긴 배출은 클링커의 직접배출에 포함됩니다. 시멘트의 내재배출을 계산할 때 적용 규칙에 따라 클링커 배출을 반영합니다.',
    reach: 'EU 시장에 공급하는 시멘트 또는 시멘트 함유 혼합물은 REACH 제47항의 수용성 Cr(VI) 제한을 확인합니다.',
    checklist: ['공장별 연료 종류·사용량·순발열량과 배출계수 산정 근거', '클링커 생산량과 탄산염 분해 배출, 전력 사용량, 시멘트의 클링커 함량', 'EU 수입자에게 제공할 공장별 내재배출 자료 및 제품별 Cr(VI) 성적서'],
    sources: ['cbam', 'cbamEmissions', 'chromium'],
  };

  function fillCheck(input, resultId, limit, within, above) {
    const result = document.getElementById(resultId);
    if (input.validity.badInput || !input.validity.valid) {
      result.textContent = '0 이상의 유효한 값을 입력하세요.';
    } else if (input.value) {
      result.textContent = input.valueAsNumber > limit ? above : within;
    } else {
      result.textContent = '';
    }
  }

  function showMassCheck() {
    fillCheck(
      mass, 'mass-result', 50,
      '50 t 이하 · 현재 입력은 중량 면제 범위입니다. 연간 누적 물량을 계속 확인하세요.',
      '50 t 초과 · 기준을 넘긴 물량을 포함해 해당 연도의 대상 수입분 전체에 신고·인증서 의무가 적용됩니다.',
    );
    showCbamEstimate();
    renderRegulations();
  }

  mass.addEventListener('input', () => {
    exampleMass = false;
    showMassCheck();
  });
  chromium.addEventListener('input', () => fillCheck(
    chromium, 'chromium-result', 2,
    '2 mg/kg 이하 · 입력한 시험값은 제47항 농도 기준 이내입니다.',
    '2 mg/kg 초과 · 제47항 농도 기준을 넘었습니다. 폐쇄·완전 자동화 공정 예외가 적용되는지 별도로 확인하세요.',
  ));

  function showSapDuty() {
    const result = document.querySelector('#sap-result');
    const rate = sapRates[sapProducer.value];
    if (sapPrice.validity.badInput || !sapPrice.validity.valid) {
      result.textContent = '0 이상의 유효한 금액을 입력하세요.';
    } else if (Number.isFinite(rate) && sapPrice.value) {
      const amount = euroFormat.format(sapPrice.valueAsNumber * (rate / 100));
      result.textContent = '반덤핑관세 예시 ' + amount + ' · 적용 세율 ' + rate + '%';
    } else {
      result.textContent = '';
    }
  }

  sapProducer.addEventListener('change', showSapDuty);
  sapPrice.addEventListener('input', showSapDuty);

  function showCbamEstimate() {
    estimateResult.replaceChildren();
    if (!estimateInputs.some((input) => input.value || input.validity.badInput)) return;
    if ([mass, ...estimateInputs].some((input) => !input.validity.valid)) {
      estimateResult.textContent = '0 이상의 유효한 숫자를 입력하세요.';
      return;
    }
    if (!mass.value) {
      estimateResult.textContent = '수입자 연간 대상 순중량을 먼저 입력하세요.';
      return;
    }

    const [shipment, baseEmissions, baseAllocation, comparisonEmissions, comparisonAllocation] = estimateInputs;
    const quantity = shipment.valueAsNumber;
    if (quantity > mass.valueAsNumber) {
      estimateResult.textContent = '이 선적분은 수입자의 연간 대상 순중량에 포함되어야 합니다.';
      return;
    }
    if (mass.valueAsNumber <= 50) {
      estimateResult.textContent = '입력한 연간 합계는 50 t 이하입니다. 중량 면제로 이 선적의 인증서 부담은 €0입니다.';
      return;
    }
    if (!shipment.value || !baseEmissions.value || !baseAllocation.value) {
      estimateResult.textContent = '선적 순중량과 기준안의 내재배출 강도·무상할당 조정값을 입력하세요.';
      return;
    }

    const price = quarterPrices[quarter.value];
    const baseline = Math.max(0, baseEmissions.valueAsNumber - baseAllocation.valueAsNumber) * quantity;
    const compare = Math.max(0, comparisonEmissions.valueAsNumber - comparisonAllocation.valueAsNumber) * quantity;
    const hasComparison = comparisonEmissions.value && comparisonAllocation.value;
    const results = [baseline, ...(hasComparison ? [compare] : [])];
    if (results.some((total) => !Number.isFinite(total) || (price && !Number.isFinite(total * price)))) {
      estimateResult.textContent = '입력한 값의 곱이 계산 범위를 초과합니다.';
      return;
    }

    const format = (value) => quantityFormat.format(value) + ' tCO₂e 상당' +
      (price ? ' · ' + euroFormat.format(value * price) : '');
    const lines = ['기준안 ' + format(baseline)];
    if (hasComparison) {
      const difference = Math.abs(baseline - compare);
      const direction = compare < baseline ? '감소' : compare > baseline ? '증가' : '변화 없음';
      lines.push('비교안 ' + format(compare), '기준안 대비 ' + format(difference) + ' · ' + direction);
    } else if (comparisonEmissions.value || comparisonAllocation.value) {
      lines.push('비교안은 강도와 무상할당 조정값을 모두 입력해야 계산됩니다.');
    }
    if (quarter.value === 'q4' && !price) lines.push('4분기 공식 가격을 확인하지 못했습니다. 인증서 상당량을 표시합니다.');
    else if (!price) lines.push('비용을 계산하려면 수입 분기를 선택하세요.');
    for (const line of lines) {
      const node = document.createElement('p');
      node.textContent = line;
      estimateResult.append(node);
    }
  }

  estimate.addEventListener('input', showCbamEstimate);

  function activeProduct() {
    const product = euProducts[activeGroup].items[Number(productSelect.value)];
    const kiln = activeGroup === 'fuel' && routeSelect.value === 'kiln';
    return { product, kiln, review: kiln ? kilnReview : product };
  }

  function grossTonnage() {
    return shipGt.value && shipGt.validity.valid ? shipGt.valueAsNumber : null;
  }

  function showEtsEstimate() {
    etsResult.textContent = '';
    if (activeGroup !== 'shipping') return;
    const status = shipScope(shipRoute.value, grossTonnage(), 5000);
    if (status === 'none') {
      etsResult.textContent = '이 선박·항로에는 해운 EU ETS 배출권 납부가 해당하지 않습니다.';
      return;
    }
    if (status === 'check') {
      etsResult.textContent = '유효한 총톤수(GT)를 입력하세요.';
      return;
    }
    if (!shipEmissions.validity.valid || !allowancePrice.validity.valid) {
      etsResult.textContent = '0 이상의 유효한 배출량과 가격을 입력하세요.';
      return;
    }
    if (!shipEmissions.value) return;
    const count = shipEmissions.valueAsNumber * maritimeRouteShares[shipRoute.value];
    const cost = count * allowancePrice.valueAsNumber;
    if (allowancePrice.value && !Number.isFinite(cost)) {
      etsResult.textContent = '입력한 값의 곱이 계산 범위를 초과합니다.';
      return;
    }
    const basis = '배출권 ' + quantityFormat.format(count) + ' EUA 상당';
    etsResult.textContent = allowancePrice.value
      ? basis + ' · 매입비 추정 ' + euroFormat.format(cost)
      : basis + ' · 매입가를 입력하면 비용을 계산합니다.';
  }

  function showCustomsEstimate() {
    customsResult.textContent = '';
    if (!customsValue.validity.valid || !customsRate.validity.valid) {
      customsResult.textContent = '0 이상의 유효한 과세가격과 세율을 입력하세요.';
      return;
    }
    if (!customsValue.value || !customsRate.value) return;
    const amount = customsValue.valueAsNumber * (customsRate.valueAsNumber / 100);
    customsResult.textContent = Number.isFinite(amount)
      ? '일반 수입관세 예시 ' + euroFormat.format(amount)
      : '입력한 값의 곱이 계산 범위를 초과합니다.';
  }

  customsEstimate.addEventListener('input', showCustomsEstimate);

  function showRelevantCalculators(review) {
    const showAll = !selectedRule;
    const showCbam = review.mass && (showAll || selectedRule === 'cbam');
    document.querySelector('#mass-check').hidden = !showCbam;
    estimate.hidden = !showCbam;
    document.querySelector('#chromium-check').hidden = !review.chromium || !(showAll || selectedRule === 'reach');
    document.querySelector('#sap-duty').hidden = !review.sapDuty || !(showAll || selectedRule === 'sap');
    document.querySelector('#ets-estimate').hidden = !review.shipping || !(showAll || selectedRule === 'ets');
    customsEstimate.hidden = review.shipping || selectedRule !== 'customs';
  }

  function renderRegulations() {
    const { product, kiln, review } = activeProduct();
    const annualMass = mass.value && mass.validity.valid ? mass.valueAsNumber : null;
    const rules = review.shipping ? shippingRegulations(product, shipRoute.value, grossTonnage())
      : productRegulations(product, review, { annualMass, kiln, origin: coalOrigin.value, packaging: packaging.value });
    const visible = selectedRule ? rules.filter((rule) => rule.key === selectedRule) : rules;
    showRelevantCalculators(review);
    if (!visible.length) {
      const note = document.createElement('div');
      note.textContent = '선택한 상품·서비스의 이 규제는 개별 검토 항목이 없습니다. 위 관련 상품을 선택하거나 전체 규제를 보세요.';
      regulationList.replaceChildren(note);
      return;
    }
    regulationList.replaceChildren(...visible.map((rule) => {
      const row = document.createElement('div');
      row.className = 'regulation-row';
      const title = document.createElement('dt');
      title.textContent = rule.title;
      const badge = document.createElement('span');
      badge.className = 'regulation-status';
      badge.dataset.status = rule.status;
      badge.textContent = regulationLabels[rule.status];
      title.append(badge);
      const detail = document.createElement('dd');
      const explanation = document.createElement('p');
      explanation.textContent = rule.text;
      if (rule.id) explanation.id = rule.id;
      detail.append(explanation);
      if (rule.extra) {
        const extra = document.createElement('p');
        extra.textContent = rule.extra;
        detail.append(extra);
      }
      const source = document.createElement('a');
      source.href = rule.source;
      source.target = '_blank';
      source.rel = 'noreferrer';
      source.textContent = '공식 근거 ↗';
      source.setAttribute('aria-label', rule.title + ' 공식 근거');
      detail.append(source);
      if (rule.secondarySource) {
        const secondary = source.cloneNode();
        secondary.href = rule.secondarySource;
        secondary.textContent = rule.secondaryLabel || 'TARIC 조회 ↗';
        secondary.setAttribute('aria-label', rule.title + ' ' + secondary.textContent);
        detail.append(secondary);
      }
      row.append(title, detail);
      return row;
    }));
  }

  function renderProduct() {
    const { product, kiln, review } = activeProduct();
    document.querySelector('#product-code').textContent = (product.codeType || 'CN') + ' ' + product.code;
    document.querySelector('#product-name').textContent = product.name;
    const showOrigin = !kiln && isSanctionsProduct(product);
    if (exampleMass) {
      mass.value = '';
      document.getElementById('mass-result').textContent = '';
      exampleMass = false;
    }
    document.querySelector('#coal-origin-field').hidden = !showOrigin;
    coalOrigin.value = '';
    document.querySelector('#packaging-field').hidden = review.shipping === true;
    document.querySelector('#shipping-fields').hidden = !review.shipping;
    renderRegulations();
    showEtsEstimate();
    customsValue.value = '';
    resetTariff(product);
    showCustomsEstimate();

    estimate.open = false;
    for (const input of estimateInputs) input.value = '';
    quarter.value = '';
    estimateResult.replaceChildren();
    chromium.value = '';
    document.querySelector('#chromium-result').textContent = '';
    document.querySelector('#checklist').replaceChildren(...review.checklist.map((text) => {
      const item = document.createElement('li');
      item.textContent = text;
      return item;
    }));
    document.querySelector('#sources').replaceChildren(...review.sources.map((key) => {
      const [label, url] = euSources[key];
      const link = document.createElement('a');
      link.textContent = label + ' ↗';
      link.href = url;
      link.target = '_blank';
      link.rel = 'noreferrer';
      return link;
    }));
  }

  function renderGroup() {
    const hash = location.hash.slice(1);
    const view = route(hash);
    renderDirectory(view);
    showRecent(view);
    if (!Object.hasOwn(euProducts, hash)) {
      setRule('');
      routeSelect.value = 'import';
    }
    activeGroup = view.group;
    if (!activeGroup) return;
    for (const tab of tabs) {
      if (tab.hash === '#' + activeGroup) tab.setAttribute('aria-current', 'page');
      else tab.removeAttribute('aria-current');
    }
    const group = euProducts[activeGroup];
    const selectedCase = pendingCase?.group === activeGroup ? pendingCase : undefined;
    pendingCase = undefined;
    caseNote.hidden = !selectedCase?.note;
    caseNote.textContent = selectedCase?.note ?? '';
    if (selectedCase) {
      const index = group.items.findIndex((product) => product.code === selectedCase.code);
      chosenByGroup.set(activeGroup, String(index));
      if (selectedCase.route) routeSelect.value = selectedCase.route;
      if (selectedCase.note) {
        packaging.value = '';
        coalOrigin.value = '';
      }
    }
    document.querySelector('#group-context').textContent = group.context;
    document.querySelector('#fuel-route').hidden = activeGroup !== 'fuel';
    productSelect.replaceChildren(...group.items.map((product, index) => new Option(product.name, index)));
    productSelect.value = chosenByGroup.get(activeGroup) ?? '0';
    renderProduct();
    if (selectedCase?.compare) {
      exampleMass = true;
      mass.value = '1500';
      quarter.value = 'q3';
      const example = ['1000', '0.83', '0.68', '0.75', '0.68'];
      estimateInputs.forEach((input, index) => { input.value = example[index]; });
      estimate.open = true;
      showMassCheck();
    }
    if (selectedCase?.chromium) {
      chromium.value = selectedCase.chromium;
      chromium.dispatchEvent(new Event('input'));
    }
    if (selectedCase?.voyageExample) {
      shipRoute.value = 'extra';
      shipGt.value = '10000';
      shipEmissions.value = '200';
      allowancePrice.value = '80';
      renderRegulations();
      showEtsEstimate();
    }
    if (selectedCase?.sapPrice) {
      sapPrice.value = selectedCase.sapPrice;
      sapProducer.value = '';
      showSapDuty();
    }
  }

  function openSelection(selection) {
    pendingCase = selection;
    const target = '#' + selection.group;
    if (location.hash === target) renderGroup();
    else location.hash = target;
  }

  function setRule(rule) {
    selectedRule = rule;
    for (const button of rulePicker.querySelectorAll('button[data-rule]')) {
      button.setAttribute('aria-pressed', button.dataset.rule === rule);
    }
    const entries = maritimeRules.has(rule) ? shippingProducts : ruleProducts[rule] || [];
    relatedProducts.hidden = entries.length === 0;
    relatedProducts.replaceChildren(...entries.map(([group, code]) => {
      const product = euProducts[group].items.find((item) => item.code === code);
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = product.name;
      button.addEventListener('click', () => openSelection({ group, code, route: group === 'fuel' ? 'import' : undefined }));
      return button;
    }));
  }

  for (const tab of tabs) tab.addEventListener('click', () => {
    setRule('');
    if (tab.hash === location.hash) renderRegulations();
  });

  rulePicker.addEventListener('click', (event) => {
    const button = event.target.closest('button[data-rule]');
    if (!button) return;
    const rule = button.dataset.rule;
    setRule(rule);
    if (maritimeRules.has(rule) && activeGroup !== 'shipping') {
      location.hash = '#shipping';
    } else if (rule === 'silica' && activeGroup !== 'minerals') {
      location.hash = '#minerals';
    } else {
      renderRegulations();
    }
  });

  caseSelect.addEventListener('change', () => {
    const selection = tradeCases[caseSelect.value];
    if (!selection) return;
    caseSelect.value = '';
    setRule('');
    openSelection(selection);
  });

  productSelect.addEventListener('change', () => {
    chosenByGroup.set(activeGroup, productSelect.value);
    caseNote.hidden = true;
    renderProduct();
  });
  coalOrigin.addEventListener('change', renderRegulations);
  packaging.addEventListener('change', renderRegulations);
  routeSelect.addEventListener('change', () => {
    caseNote.hidden = true;
    renderProduct();
  });
  shipGt.addEventListener('input', () => {
    renderRegulations();
    showEtsEstimate();
  });
  shipRoute.addEventListener('change', () => {
    renderRegulations();
    showEtsEstimate();
  });
  shipEmissions.addEventListener('input', showEtsEstimate);
  allowancePrice.addEventListener('input', showEtsEstimate);
  const resetTariff = tariffLookup(customsRate, showCustomsEstimate, rates => {
    sapRates = rates;
    showSapDuty();
  });
  loadPrices(quarter, quarterPrices, showCbamEstimate);
  window.addEventListener('hashchange', renderGroup);
  startSearch();
  renderGroup();
})();
