import { AD_CATALOG } from './antidumping-catalog.mjs';
import { reviewProgress } from './antidumping-guide.mjs';
import { INDIA_SAFEGUARD, plasticizerDuty, propyleneImpact, coalQuote, coalScreen, COAL_TYPES, COAL_COUNTRIES, COAL_MARKETS } from './materials-model.mjs';

const products = { plasticizers:'가소제', sap:'SAP', propylene:'프로필렌', bituminous:'유연탄', anthracite:'무연탄' };
const numeric = (key, label, options = 'min="0" step="any"') => `<label>${label}<input type="number" inputmode="decimal" name="${key}" required ${options}></label>`;
const select = (key, label, values) => `<label>${label}<select name="${key}" required><option value="">선택</option>${Object.entries(values).map(([k,v])=>`<option value="${k}">${v}</option>`).join('')}</select></label>`;
const source = (url, label) => `<a href="${url}" target="_blank" rel="noopener noreferrer">${label} ↗</a>`;
const money = n => n.toLocaleString('en-US', {minimumFractionDigits:2, maximumFractionDigits:2});

const action = label => `<div class="ts-actions"><button class="ts-primary" type="submit">${label}</button><button type="button" data-material-example>예시 입력</button></div>`;
const sapCase = 'A-580-914';

function indiaPanel() {
  const rule = INDIA_SAFEGUARD;
  return {
    title:'한국산 가소제의 인도 수입',
    intro:'한·인도 CEPA 양자 세이프가드에 따른 기본관세를 통관일별로 비교합니다.',
    fields:`<div class="ts-fields">
      ${select('origin','제품 원산지',{KOR:'한국',other:'기타·미확인'})}
      ${select('market','수입국',{IND:'인도',other:'기타·미확인'})}
      ${select('product','가소제 종류',{ DOTP:'DOTP', DEHCH:'DEHCH',other:'그 외·미확인' })}
      ${select('code','인도 세번 (8자리)',Object.fromEntries([...rule.codes.map(code=>[code,code]),['other','그 외·미확인']]))}
      <label>관세 적용 기준일<input name="entry" type="date" required></label>
      ${numeric('value','수입 과세가격 (INR)','min="0.01" step="0.01"')}
    </div>
    <label class="ts-confirm"><input name="confirmed" type="checkbox" required><span>한국산 원산지 증빙과 CEPA 특혜 적용 요건, 제품 규격을 확인했습니다.</span></label>
    ${action('기본관세 계산')}
    <p class="ts-help">예시 입력은 가상 거래입니다. 기본관세만 비교하며 수입 부가세·부가금 등은 별도입니다.</p>`,
    evidence:`<h2>연차별 기본관세율</h2><p>고시 ${rule.published} · 한국산 DOTP 및 DEHCH</p>
      ${rule.periods.map(row=>`<div class="ts-material-period"><span>${row.from} ~ ${row.to}</span><strong>${row.pct}%</strong></div>`).join('')}
      <p>인도 재무부가 CEPA 특혜표에 233A와 233B를 추가했습니다. 해당 기간에 기존 특혜율을 대체합니다. 고시 변경·철회 시 통관일 기준으로 다시 확인해야 합니다.</p>
      ${source(rule.url,rule.title)}`,
  };
}

function sapPanel() {
  const c = AD_CATALOG.cases.find(row=>row.case_id === sapCase);
  const review = reviewProgress(sapCase,'sap-2024-25','lg-chem');
  const latest = c.segments.find(s=>s.document_id===review.events.at(-1).source);
  const prior = c.segments.findLast(s=>s.stage==='final' && s.cash_deposit_effective);
  const firm = c.companies.find(x=>x.id==='lg-chem');
  const margin = segment => segment.rates.find(row=>row.company_id===firm.id).margin_pct;
  const row = (segment, label) => {
    const doc=AD_CATALOG.documents[segment.document_id];
    return `<p class="ts-help">${segment.por_start} ~ ${segment.por_end}</p>
      <div class="ts-material-period"><span>${doc.published} · ${label}</span><strong>${margin(segment)}%</strong></div>
      ${source(doc.url,doc.document_id)}`;
  };
  return {
    title:'한국산 고흡수성 수지의 미국 재심',
    intro:`${firm.official_name} · ${c.case_id} · 미국 상무부 행정재심`,
    fields:`<h2>생산자별 공표 마진</h2>${row(latest,'예비')}${row(prior,'직전 최종')}
      <div class="ts-actions"><button type="button" class="ts-primary" data-material-ad>LG화학 재심 이력 보기</button><button type="button" data-material-open="propylene">프로필렌 원가 비교</button></div>`,
    evidence:`<h2>통관 시 확인할 사항</h2><p>${review.events.at(-1).note}</p>
      <p>직전 재심의 최종결과에 따른 LG화학 현금예치 참고율은 ${prior.cash_deposit_effective}부터 ${prior.rates.find(r=>r.company_id===firm.id).deposit_rate_pct}%입니다. 최신 통관 지침과 생산자·수출자 조합을 확인해야 합니다.</p>
      <p>가교 폴리아크릴산나트륨의 건조중량 기준 조성과 혼합 여부를 먼저 확인하세요. 원명령은 최종 체질 뒤 다른 물질과 섞인 제품의 총 SAP 비중이 건조중량의 50% 미만일 때 해당 혼합물을 제외합니다.</p>
      <p>한일인터내셔널 등 거래사를 거치는 경우 생산자와 실제 수출자의 법인명, 원산지, 성분과 형태를 명령 범위와 대조하세요.</p>
      ${source('https://www.govinfo.gov/content/pkg/FR-2022-12-20/html/2022-27520.htm','미국 상무부 · SAP 원명령 및 적용 범위')}`,
  };
}

function indiaResults(data) {
  const result=plasticizerDuty(data);
  return `<h2>예상 기본관세 · ${data.entry}</h2><p>${data.product} · ${data.code} · 한국 → 인도</p>
    <div class="ts-material-period"><span>${result.current.row} · ${result.current.pct}%</span><strong>₹${money(result.current.amount)}</strong></div>
    <p class="ts-help">같은 과세가격으로 비교한 기간별 금액</p>
    ${result.duties.map(p=>`<div class="ts-material-period"><span>${p.from}부터 · ${p.pct}%</span><b>₹${money(p.amount)}</b></div>`).join('')}
    <p>1년 차와 2년 차 기본관세 차액은 <b>₹${money(result.duties[0].amount-result.duties[1].amount)}</b>입니다.</p>`;
}

function propylenePanel() {
  return {
    title:'프로필렌 가격과 SAP 원료비',
    intro:'프로필렌 → 아크릴산 → SAP 경로에서 원료가격과 관세 변화가 제조원가에 미치는 영향입니다.',
    fields:`<div class="ts-fields">
      ${numeric('base','기준 과세가격 (USD/톤)')}
      ${numeric('scenario','비교 과세가격 (USD/톤)')}
      ${numeric('baseRate','기준 관세율 (%)')}
      ${numeric('scenarioRate','비교 관세율 (%)')}
      ${numeric('usage','SAP 1톤당 프로필렌 환산 투입량 (톤)')}
      ${numeric('volume','SAP 생산량 (톤)')}
    </div>
    <p class="ts-help">동일한 도착지와 가격 조건을 사용하세요. 실제 수율과 손실을 반영한 환산 투입량을 입력합니다. 표시 단위는 미터톤입니다.</p>
    ${action('원가 변화 계산')}`,
    evidence:`<h2>프로필렌 수입 조건</h2>
      <p>프로필렌(프로펜) HS 2901.22 · 미국 세번 2901.22.00</p>
      <p>중국산을 미국으로 수입할 때는 미국 국제무역위원회 자료에서 연결한 301조 코드 9903.88.03을 확인하세요. 통관일의 추가관세와 면제 조건을 대조해 합산 종가세율을 입력합니다.</p>
      <p>관세는 수입하는 프로필렌 가격에만 반영합니다. 가공비와 다른 원료비를 고정한 비용 비교입니다.</p>
      ${source('https://hts.usitc.gov/search?query=2901.22','미국 관세표')}
      · ${source('https://ustr.gov/issue-areas/enforcement/section-301-investigations/search','USTR 301조 품목 조회')}
      · ${source('https://blog.lgchem.com/2017/01/16_diaper/','LG화학 SAP 생산 공정')}`,
  };
}

function propyleneResults(data) {
  const r=propyleneImpact(data);
  return `<h2>SAP 생산 원료비 증감</h2>
    <div class="ts-material-period"><span>SAP 1톤당</span><strong>${money(r.change)} USD</strong></div>
    <div class="ts-material-period"><span>입력 생산량 전체</span><strong>${money(r.totalChange)} USD</strong></div>
    <p>기준 ${money(r.oldCost)} → 비교 ${money(r.newCost)} USD/톤</p>
    <p class="ts-help">프로필렌 과세가격 × (1 + 관세율 ÷ 100) × 환산 투입량으로 계산합니다. 음수는 원가 절감입니다.</p>`;
}

const coalSources = {
  us:['https://ofac.treasury.gov/faqs/1018','미국 재무부 · 러시아산 수입 규제'],
  eu:['https://finance.ec.europa.eu/document/download/6851f7e0-acf7-4275-8626-d18d3fc15bb9_en?filename=faqs-sanctions-russia-imports-purchase-goods_en.pdf','EU 집행위 · 제3i조 석탄 수입 제한'],
  un:['https://main.un.org/securitycouncil/en/s/res/2371-%282017%29','유엔 안보리 결의 2371호 제8항'],
};

function coalPanel(grade) {
  const quotes = ['A','B'].map(key=>`<fieldset><legend>조달안 ${key}</legend><div class="ts-fields">
    ${select(key+'Origin',key+' 채굴 원산지',COAL_COUNTRIES)}
    ${select(key+'Export',key+' 수출국',COAL_COUNTRIES)}
    <p class="ts-wide ts-help" data-coal-alert="${key}"></p>
    ${numeric(key+'Fob',key+' 본선 인도 가격 (USD/톤)')}
    ${numeric(key+'Freight',key+' 해상운임·보험 (USD/톤)')}
    ${numeric(key+'Fees',key+' 관세·하역·내륙비 등 (USD/톤)')}
    ${numeric(key+'Heat',key+' 인수 기준 순발열량 (kcal/kg)')}
    </div></fieldset>`).join('');
  return {
    title:`${COAL_TYPES[grade]} 조달 비교`,
    intro:'같은 탄종의 두 견적을 도착원가와 열량당 비용으로 비교합니다.',
    fields:`${select('market','공통 수입시장', COAL_MARKETS)}
      ${grade==='bituminous' ? `<div data-coal-kr hidden>
        <label class="ts-confirm"><input type="checkbox" name="koreanExcise"><span>한국 유연탄 개별소비세 기본세율 반영 · 두 견적 공통</span></label>
        <label>적용 환율 (원/USD)<input type="number" name="krwPerUsd" step="any" min="1" disabled></label>
        <p class="ts-help">개별소비세법 제1조의 46원/kg 가정입니다. 적용 용도와 면세·탄력세율을 확인하고 아래 기타 비용에서 해당 세금을 빼세요.</p>
      </div>` : ''}
      ${quotes}${action('조달 원가 비교')}
      <p class="ts-help">예시는 가상 견적입니다. 운임에 포함된 비용은 중복 입력하지 마세요. 실제 비용이 없는 항목은 0을 입력하세요.</p>`,
    evidence:`<h2>원산지와 수출국 검토</h2>
      ${grade==='bituminous' ? '<p>한국 유연탄의 법정 기본세율은 톤당 46,000원입니다. 실제 적용세액이 다르면 기타 비용에 직접 입력하세요. '+source('https://www.law.go.kr/lsLinkCommonInfo.do?lsJoLnkSeq=1032975501','개별소비세법 제1조')+'</p>' : ''}
      <p>미국은 러시아산 석탄 수입을 금지합니다. EU는 러시아산이거나 러시아에서 수출한 석탄의 수입을 제한합니다. 북한산 또는 북한 발송 물량은 유엔 제재와 예외 조건을 확인해야 합니다.</p>
      <p>한국 수입은 거래 상대방·선박·결제와 원산지 증빙을 별도로 확인하세요. 이 화면은 제재 위험이 감지된 경로의 비용 비교를 보류합니다.</p>
      <p>성형하지 않은 석탄의 분류 예시입니다. 아역청탄·기타 석탄과 성형탄은 분류가 다를 수 있습니다. 코크스용 탄은 회분·황분과 강도 요건도 확인하세요.</p>
      ${source('https://unipass.customs.go.kr/clip/hsinfosrch/openULS0201007Q.do?cntyCd=KR&searchVal=2701110000','관세청 석탄 품목분류')}
      · ${Object.values(coalSources).map(([url,title])=>source(url,title)).join(' · ')}`,
  };
}

const quoteInputs = (data, key) => ({
  grade:data.grade, market:data.market, origin:data[key+'Origin'], exportedFrom:data[key+'Export'],
  koreanExcise:data.koreanExcise === 'on', krwPerUsd:data.krwPerUsd,
  fob:data[key+'Fob'], freight:data[key+'Freight'], fees:data[key+'Fees'], heat:data[key+'Heat'],
});
function coalResults(data) {
  const [a,b]=['A','B'].map(key=>coalQuote(quoteInputs(data,key)));
  if (a.hold || b.hold) return '<p class="ts-unverified">비교 보류 · 해당 조달안의 수입 제한을 먼저 확인하세요.</p>';
  const difference=b.costPerGcal - a.costPerGcal;
  return `<h2>${COAL_MARKETS[data.market]} 도착 기준</h2>
    <div class="ts-scroll"><table><thead><tr><th>조달안</th><th>USD/톤</th><th>USD/Gcal</th></tr></thead>
      <tbody>${[a,b].map((v,i)=>`<tr><th>${i?'B':'A'} · ${COAL_COUNTRIES[i?data.BOrigin:data.AOrigin]}</th><td>${money(v.delivered)}</td><td>${money(v.costPerGcal)}</td></tr>`).join('')}</tbody></table></div>
    ${data.koreanExcise==='on' ? `<p>조달안별 개별소비세 반영액 <b>${money(a.excise)} USD/톤</b> · 적용 환율 ${money(Number(data.krwPerUsd))}원/USD</p>` : ''}
    <p>같은 열량 기준 B − A <strong>${money(difference)} USD/Gcal</strong></p>
    <p class="ts-help">도착원가 = 본선 인도 가격 + 해상운임·보험 + 관세 등 기타 비용 + 선택한 개별소비세. 도착원가를 순발열량(kcal/kg) ÷ 1,000으로 나눕니다. 회분·황분·사용 설비와 계약상 품질 조건도 확인하세요.</p>`;
}

const examples = {
  plasticizers:{origin:'KOR', market:'IND', product:'DOTP', code:'29173920', entry:'2026-12-18', value:'1000000'},
  propylene:{base:900, scenario:950, baseRate:0, scenarioRate:5, usage:0.6, volume:1000},
  coal:{market:'KOR', AOrigin:'AUS', AExport:'AUS', AFob:90, AFreight:20, AFees:10, AHeat:6000,
    BOrigin:'IDN', BExport:'IDN', BFob:80, BFreight:13, BFees:7, BHeat:4500},
};

const panels = {
  plasticizers: indiaPanel, sap: sapPanel, propylene: propylenePanel,
  bituminous: coalPanel, anthracite: coalPanel,
};
export function materialsMarkup(key='plasticizers') {
  if (!Object.hasOwn(panels,key)) throw new Error('지원 품목을 선택하세요.');
  const panel=panels[key](key);
  return `<section class="ts-materials" aria-label="품목별 통상">
    <div class="ts-material-menu" aria-label="거래 품목">${Object.entries(products).map(([id,label])=>
      `<button type="button" data-material-open="${id}" aria-pressed="${key===id}">${label}</button>`).join('')}</div>
    <header class="ts-intro"><div><h1>${panel.title}</h1><p>${panel.intro}</p></div></header>
    <div class="ts-layout">
      <form class="ts-editor" data-material-form="${key}">${panel.fields}</form>
      <div class="ts-results">
        <div data-material-results role="status" aria-live="polite"></div>
        <section class="ts-result-block">${panel.evidence}</section>
      </div>
    </div>
  </section>`;
}

export function mountMaterials(root, openSAP) {
  const controller=new AbortController(), options={signal:controller.signal};
  const form=root.querySelector('[data-material-form]');
  const key=form.dataset.materialForm;
  const result=root.querySelector('[data-material-results]');
  const values=()=>({...Object.fromEntries(new FormData(form)), grade:key, confirmed:form.elements.namedItem('confirmed')?.checked});
  const krPanel = form.querySelector('[data-coal-kr]');
  function refresh(event) {
    if (key==='plasticizers' && ['origin','market','product','code'].includes(event?.target.name)) {
      form.elements.namedItem('confirmed').checked=false;
    }
    if (krPanel) {
      krPanel.hidden = form.elements.namedItem('market').value !== 'KOR';
      const useExcise=form.elements.namedItem('koreanExcise');
      const fx=form.elements.namedItem('krwPerUsd');
      if (krPanel.hidden) useExcise.checked=false;
      fx.required=useExcise.checked;
      fx.disabled=!useExcise.checked;
      if (fx.disabled) fx.value='';
    }
    result.replaceChildren();
    if (!Object.hasOwn(COAL_TYPES,key)) return;
    const data=values();
    for (const side of ['A','B']) {
      const info=form.querySelector(`[data-coal-alert="${side}"]`);
      const input=quoteInputs(data,side);
      info.replaceChildren();
      if (!input.origin || !input.exportedFrom || !input.market) continue;
      const check=coalScreen(input);
      info.classList.toggle('ts-unverified',check.hold);
      info.textContent=check.message;
      if (check.hold) info.insertAdjacentHTML('beforeend', ' '+source(...coalSources[check.source]));
    }
  }
  form.addEventListener('input',refresh,options);
  form.addEventListener('change',refresh,options);
  form.addEventListener('click',event=>{
    if (event.target.closest('[data-material-ad]')) {
      openSAP({case_id:sapCase,company_id:'lg-chem'});
      return;
    }
    if (!event.target.closest('[data-material-example]')) return;
    const example=examples[key] || examples.coal;
    for (const [name,value] of Object.entries(example)) form.elements.namedItem(name).value=value;
    if (key==='plasticizers') form.elements.namedItem('confirmed').checked=false;
    if (krPanel) form.elements.namedItem('koreanExcise').checked=false;
    refresh();
    result.textContent='가상 예시를 넣었습니다. 거래 조건을 확인한 뒤 계산하세요.';
  },options);
  form.addEventListener('submit',event=>{
    event.preventDefault();
    const data=values();
    try {
      const calculate = key==='plasticizers' ? indiaResults : key==='propylene' ? propyleneResults : coalResults;
      result.innerHTML=`<section class="ts-result-block">${calculate(data)}</section>`;
    } catch (err) {
      result.textContent=err.message;
    }
    const top=result.getBoundingClientRect().top;
    if (top < 0 || top > window.innerHeight - 80) result.scrollIntoView({block:'start'});
  },options);
  return ()=>controller.abort();
}
