import { INDIA_SAFEGUARD } from './materials-model.mjs';
import { AD_CATALOG } from './antidumping-catalog.mjs';

// Company/product evidence only. No shipment origin, rate or AD stage inheritance.
export const HANIL_CHECKED_ON = '2026-12-01';
const source = (title, url, status = 'primary_text_checked') => ({title, url, status, checked_on: HANIL_CHECKED_ON});
export const HANIL_SOURCES = {
  cement: source('한일시멘트 · 회사개요·주요 제품', 'https://www.hanilcement.com/html/about/cg_01.html'),
  international: source('한일인터내셔널 · 자원상품 무역·물류 사업', 'https://www.hanilinternational.com/main.do'),
  annual: source('한일홀딩스 2025 사업보고서 · 영업현황·트레이딩 사업', 'https://kind.krx.co.kr/external/2026/03/18/002195/20260318010244/11011.htm'),
  quarterly: {...source('한일홀딩스 · 2026-11-16 분기보고서 · 사업의 내용', 'https://dart.fss.or.kr/report/viewer.do?rcpNo=20261116001680&dcmNo=11661193&eleId=9&offset=10762&length=169187&dtd=dart4.xsd'),
    filing_url:'https://dart.fss.or.kr/dsaf001/main.do?rcpNo=20261116001680',published:'2026-11-16',
    http_status:200,sha256:'95aab0e43cad7de16e8b03c6ec19f8f4aeda2c5d31dd61354d90bb5158ab71bf'},
  quarterlyMirror: source('2026년 3분기 공시 전재 · 보조 자료(공식 원문 별도 확보)', 'https://financialfilings.com/filings/hanil-holdings-coltd/interim-quarterly-report/2026/76313011/', 'secondary_only'),
  dotp: source('미국 Commerce · 한국산 DOTP A-580-889 · 2023-14934', 'https://www.govinfo.gov/content/pkg/FR-2023-07-14/html/2023-14934.htm'),
  dotpSuccessor:{...source('미국 Commerce · 2023-20127 · 애경 법인 승계 최종결과','https://www.govinfo.gov/content/pkg/FR-2023-09-18/html/2023-20127.htm'),checked_on:'2026-12-02',published:'2023-09-18',http_status:200,sha256:'b82e505fb175aa36f26ce014e98eda2324fefe7f6912514cc66dbb1eb6fbdbbf'},
  dotpRescission:{...source('미국 Commerce · 2025-01750 · 해당 POR 재심 철회','https://www.govinfo.gov/content/pkg/FR-2025-01-27/html/2025-01750.htm'),checked_on:'2026-12-02',published:'2025-01-27',http_status:200,sha256:'0059989c3b50d0892a7ac4d21f32606ea2649672afb46f7969e17aee90f7161b'},
  dotpReview: {...source('미국 Commerce · 2026-15800 · 행정재심 신청 기회', 'https://www.govinfo.gov/content/pkg/FR-2026-08-04/html/2026-15800.htm'),published:'2026-08-04',
    http_status:200,sha256:'7b4aae2033a2f0c1d346f1150cfc109c8296dd1203b0a1edfe95feca3f75d90b'},
  indiaPlasticizers: {...source('인도 DGTR · DOTP·DEHCH 양자 세이프가드 공식 사건 목록', 'https://dgtr.gov.in/en/safe-guard-investigation-india/bilateral-safeguard-investigation-concerning-imports-nonphthalate'),
    http_status:200,sha256:'17346efec71c3cfd36ad12a0d8fbb16f735982c3a2e5d83074ba6be33ea75d7d'},
  indiaFinal:{...source('인도 DGTR · DOTP·DEHCH 최종조사결과 · 결론·권고 pp.60~62','https://dgtr.gov.in/sites/default/files/2026-05/DOTP%20NCV%20FF%20%282%29.pdf'),checked_on:'2026-12-02',published:'2026-05-27',http_status:200,sha256:'ba16edd73244252fe93bada9c00197471f14e697adce73f0444acf714d7debe8'},
  indiaCustoms: {...source(INDIA_SAFEGUARD.title, INDIA_SAFEGUARD.url), published:INDIA_SAFEGUARD.published,
    checked_on:INDIA_SAFEGUARD.verified_on, http_status:200, sha256:INDIA_SAFEGUARD.sha256},
  sapReview: {...source('미국 상무부 · 한국산 SAP · LG화학 예비결과', AD_CATALOG.documents['2026-25837'].url),
    checked_on:AD_CATALOG.documents['2026-25837'].verified_on, published:AD_CATALOG.documents['2026-25837'].published},
  coal: source('미국 OFAC FAQ 1018 · 러시아산 석탄 등의 미국 수입 금지', 'https://ofac.treasury.gov/faqs/1018'),
  cbam: source('EU 집행위원회 · CBAM 대상 부문·2026년 본 제도', 'https://taxation-customs.ec.europa.eu/carbon-border-adjustment-mechanism_en'),
};
export const HANIL_PRODUCTS = [
  {id:'cement', family:'building-materials', label:'시멘트', profile:'hanil-cement', source:HANIL_SOURCES.cement,
    scope:'시멘트 제조 제품군. 클링커·시멘트 종류·혼합성분·용도·원산지와 수입국별 분류를 확인하세요. 레미콘·레미탈에 일괄 확대하지 않습니다.',
    note:'제조 제품 확인 · 미국 기업별 AD 적용과 현행 세율은 확인 예정입니다. EU CBAM은 미국 AD와 다른 제도이며, EU 수입 시 실제 CN 코드·내재배출량·예외 조건을 별도로 대조해야 합니다.',
    references:[{market:'EU',kind:'탄소국경조정 · AD 아님',source:HANIL_SOURCES.cbam}], missing:['정확한 제품·규격 및 HTS/CN','수입국·원산지·생산자/수출자','미국 AD/CVD 대응 사건·현행 세율']},
  {id:'sap', industry_id:'hanil-sap', family:'chemicals', label:'고흡수성 수지 · SAP · 무역 취급', profile:'hanil-international', source:HANIL_SOURCES.quarterly,
    scope:'한일인터내셔널의 SAP 취급 사업. 고흡수성 수지의 성분·형태·생산자·실제 원산지는 거래별 확인 대상입니다.',
    note:'2025 사업보고서의 SAP 사업을 2026-11-16 분기보고서에서 다시 확인했습니다. 무역 취급은 제조사·수출자 동일성을 증명하지 않습니다. 기존 한국산 SAP A-580-914의 LG화학 참고율·절차는 이 회사에 상속하지 않습니다.',
    references:[{market:'USA',origin:'KOR',kind:'LG화학 생산자별 행정재심 · 거래 법인 대조',source:HANIL_SOURCES.sapReview,
      note:'미국향 한국산 특정 SAP의 LG화학 예비결과입니다. 거래 서류에서 생산자와 수출자 조합을 확인하세요.'}],
    missing:['생산자·수출자 법인과 실제 원산지','SAP 성분·형태와 명령 서술 범위','한일 거래의 사건·적용일·예치율']},
  {id:'plasticizers', family:'chemicals', label:'가소제 · 취급 확인', profile:'hanil-international', source:HANIL_SOURCES.quarterly,
    scope:'가소제는 물질군입니다. 제품명·CAS·조성·혼합비를 먼저 확인하세요. DOTP·DINP·DEHP·DEHCH를 동일 물질로 취급하지 않습니다.',
    note:'가소제 취급 사업은 2026-11-16 분기보고서 공식 원문에서 확인했습니다. 한일의 세부 물질은 미확인입니다. 미국 자료는 한국산 DOTP의 범위·법인 승계·재심 이력이며, 인도 자료는 한국산 DOTP·DEHCH의 양자 세이프가드입니다. 가소제 전체나 한일의 세율·단계를 확정하지 않습니다.',
    references:[
      {market:'USA',origin:'KOR',kind:'관련 AD 범위 대조 · 현행 세율 확인 예정',source:HANIL_SOURCES.dotp},
      {market:'USA',origin:'KOR',kind:'법인 승계 최종결과 · 한일 적용 아님',stage:'successor_final',case_id:'A-580-889',source:HANIL_SOURCES.dotpSuccessor,
        note:'애경케미칼의 애경유화 승계를 인정한 공고입니다. 승계 법인에 종전 예치율을 적용하는 근거이며 한일이나 다른 생산자에 적용할 수 없습니다. 이 공고에 없는 현행 숫자 세율은 채우지 않습니다.'},
      {market:'USA',origin:'KOR',kind:'해당 기간 재심 철회 · AD 명령 철회 아님',stage:'review_rescinded',case_id:'A-580-889',por_start:'2023-08-01',por_end:'2024-07-31',source:HANIL_SOURCES.dotpRescission,
        note:'모든 재심 신청이 취하되어 해당 POR 재심을 철회한 공고입니다. AD 명령 자체의 폐지·0% 판정이나 새로운 기업별 마진 산정이 아닙니다.'},
      {market:'USA',origin:'KOR',kind:'재심 신청 기회 공고 · 개시·판정 아님',stage:'review_opportunity',case_id:'A-580-889',por_start:'2025-08-01',por_end:'2026-07-31',source:HANIL_SOURCES.dotpReview,
        note:'2026-08-04 공고에 한국산 DOTP와 대상 POR가 수록돼 있습니다. 신청 기한 경과만으로 재심 개시·완료나 기업별 세율 변경을 판단하지 않습니다.'},
      {market:'IND',origin:'KOR',kind:'양자 세이프가드 · 기본관세 시행',stage:'customs_notification',case_id:'22/01/2025-DGTR',source:HANIL_SOURCES.indiaCustoms,
        note:INDIA_SAFEGUARD.periods.map(p=>`${p.from} ~ ${p.to} · ${p.pct}%`).join(' / ') + '. 한국산 DOTP·DEHCH의 CEPA 기본관세입니다. 인도 세번과 물질, 원산지 요건을 확인하세요.'},
      {market:'IND',origin:'KOR',kind:'양자 세이프가드 · AD 아님 · 조사기관 최종 권고',stage:'final_recommendation_verified',case_id:'22/01/2025-DGTR',source:HANIL_SOURCES.indiaFinal,
        note:'권고 146~147항의 100%·75%는 기준세율에 곱하는 비율이며 추가 관세율 100%·75%를 뜻하지 않습니다. 통관일별 기본관세는 인도 재무부 고시 40/2026-Customs를 따릅니다.'},
    ], missing:['제품명·CAS·조성·생산자·원산지','실제 물질의 AD 범위·법인별 현행 세율','인도 세번과 CEPA 원산지 증빙']},
  {id:'coal', family:'energy', label:'석탄 · 유연탄·무연탄', profile:'hanil-international', source:HANIL_SOURCES.quarterly,
    scope:'석탄 자원 트레이딩. 유연탄·무연탄 취급은 공식 분기보고서로 확인했습니다. 개별 거래의 탄종·발열량·회분·황분·채굴 원산지·운송 경로는 별도 확인이 필요합니다.',
    note:'본사 소재지·선적국을 채굴 원산지로 사용하지 않습니다. OFAC 자료는 러시아산 석탄 등의 미국 수입 금지에 관한 것입니다. 모든 원산지의 석탄 금지나 한일의 제재 대상 지정을 의미하지 않습니다. 한국 수입 규제·미국 AD/CVD 적용은 별도 확인 예정입니다.',
    references:[{market:'USA',origin:'RUS',kind:'원산지 조건부 수입 금지 · AD 아님',source:HANIL_SOURCES.coal}], missing:['탄종·규격·채굴 원산지','수입국·거래상대·운송·결제 조건','제재·수입규제·AD/CVD의 거래별 적용']},
];
export const HANIL_COMPANIES = [
  {id:'hanil-cement',name:'한일시멘트',official_name:'한일시멘트 주식회사',role:'manufacturer',source:HANIL_SOURCES.cement,
    note:'시멘트 제조기업입니다. 한일홀딩스·한일인터내셔널과 별도 법인이며, 그룹의 SAP·석탄 트레이딩을 이 회사의 제조 제품으로 등록하지 않습니다.'},
  {id:'hanil-international',name:'한일인터내셔널',official_name:'한일인터내셔널 주식회사',role:'trader',source:HANIL_SOURCES.international,
    note:'자원·산업재 무역기업입니다. SAP·가소제·유연탄·무연탄 취급을 공식 분기보고서에서 확인했습니다. 제조사·실제 수출자·제품 원산지는 거래별로 확인해야 합니다.'},
];
export const HANIL_INDUSTRIES = HANIL_PRODUCTS.map(p=>({
  id:p.industry_id || p.id,family:p.family,label:p.label,product:p.id,description:p.source.status==='secondary_only'?'취급 후보 · 공시 원문·세부 물질 확인 예정':'제조·취급 근거 · 거래별 적용 확인',
  case_id:null,profiles:[p.profile],source:p.source.url,checked_on:p.source.checked_on,
  source_status:p.source.status,source_label:p.source.title,
}));
export const HANIL_TRADE_ROUTES={unspecified:'거래 방향 미선택',korea_import:'한국 수입',us_export:'미국향 수출',india_export:'인도향 수출',third_country:'삼국간 거래'};
export const HANIL_TRADE_MARKETS={USA:'미국',IND:'인도',EU:'EU',OTHER:'기타 수입국'};
export const newHanilTradeContext=()=>({route:'unspecified',market:''});
export function updateHanilTradeContext(context,field,value){
  if(field==='route' && Object.hasOwn(HANIL_TRADE_ROUTES,value))return {route:value,market:''};
  if(field==='market' && context.route==='third_country' && (value==='' || Object.hasOwn(HANIL_TRADE_MARKETS,value)))return {...context,market:value};
  throw new Error('거래 방향과 수입국을 목록에서 선택하세요.');
}
export function hanilDestination(context){
  if(context?.route==='india_export')return 'IND';
  if(context?.route==='korea_import')return 'KOR';
  if(context?.route==='us_export')return 'USA';
  return context?.route==='third_country' && Object.hasOwn(HANIL_TRADE_MARKETS,context.market) ? context.market : null;
}
export function assertHanilUSCalculation(profile,product,context){
  const p=HANIL_PRODUCTS.find(p=>p.id===product);
  if(p && (p.profile===profile || context.route!=='unspecified') && hanilDestination(context)!=='USA')throw new Error('기업 손익은 미국 수입 거래 기준입니다. 인도 가소제 기본관세와 석탄 도착원가는 품목별 통상에서 계산하세요.');
}
const esc = v => String(v ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const link = s => `<a href="${esc(s.url)}" target="_blank" rel="noopener noreferrer">${esc(s.title)} ↗</a>`;
const referenceMarkup = r => {
  const origin = ({KOR:'한국',RUS:'러시아'})[r.origin] || r.origin;
  return `<div data-hanil-related-reference class="ts-help"><p>관련 수입시장 ${esc(r.market)}${origin ? ` · 대상 원산지 ${esc(origin)}` : ''} · ${esc(r.kind)}<br>${link(r.source)}${r.source.published ? ` · 공고일 ${esc(r.source.published)}` : ''}</p>${r.por_start ? `<p>대상 거래기간 ${esc(r.por_start)} ~ ${esc(r.por_end)}</p>` : ''}${r.note ? `<p>${esc(r.note)}</p>` : ''}</div>`;
};
export function hanilEvidenceMarkup(product,trade=newHanilTradeContext()) {
  const p=HANIL_PRODUCTS.find(p=>p.id===product);
  if(!p)return '';
  const firm=HANIL_COMPANIES.find(c=>c.id===p.profile);
  const market=hanilDestination(trade),all=trade.route==='unspecified';
  const refs=all?p.references:p.references.filter(r=>r.market===market);
  const opt=(items,value)=>Object.entries(items).map(([key,label])=>`<option value="${esc(key)}"${key===value?' selected':''}>${esc(label)}</option>`).join('');
  const tools = {
    plasticizers: ['plasticizers','인도 기본관세 비교'],
    sap: ['sap','LG화학 SAP 재심 보기'],
    coal: ['bituminous','유연탄 조달 비교'],
  };
  const shortcuts = [];
  if (tools[product] && (all || (product==='coal' && ['USA','EU','KOR'].includes(market)) ||
      (product==='sap' && market==='USA') || (product==='plasticizers' && market==='IND'))) {
    shortcuts.push(tools[product]);
    if (product==='coal') shortcuts.push(['anthracite','무연탄 조달 비교']);
  }
  const actions = shortcuts.map(([key,label])=>`<button type="button" data-material-open="${key}">${label}</button>`).join('');
  const controls=`<div data-hanil-trade><label>자료를 대조할 거래 방향<select data-hanil-route aria-label="한일 거래 방향">${opt(HANIL_TRADE_ROUTES,trade.route)}</select></label>${trade.route==='third_country'?`<label>실제 수입국<select data-hanil-market aria-label="삼국간 거래 수입국">${opt({'':'수입국 선택',...HANIL_TRADE_MARKETS},trade.market)}</select></label>`:''}<p class="ts-help">${all?'거래 방향 미선택 · 아래는 전체 참고자료입니다.':market?`선택 수입시장 ${esc(market==='KOR'?'한국':HANIL_TRADE_MARKETS[market])} · 해당 시장 자료만 표시합니다.`:'삼국간 거래의 실제 수입국을 선택하세요.'} 본사·선적국과 제품 원산지는 별개입니다. 원산지·제품 범위·법인 조건은 거래별로 확인해야 합니다. 기업 손익 계산은 미국 수입 거래만 지원합니다.</p></div>`;
  return `<section class="ts-company-public" data-hanil-evidence="${esc(product)}"><h3>${esc(firm.name)} · ${esc(p.label)}</h3>${controls}${actions ? `<div class="ts-actions">${actions}</div>` : ''}<p class="ts-help">${firm.role==='trader'?'무역 취급':'제조 제품'} · ${p.source.status==='secondary_only'?'공시 전재 확인 · 원문 확인 예정':'공식 자료 확인'} · 취급 근거 확인 ${esc(p.source.checked_on)}</p><p>${esc(p.note)}</p><p class="ts-help">${esc(p.scope)}</p><p class="ts-help">${link(p.source)}</p>${refs.length?refs.map(referenceMarkup).join(''):`<p class="ts-unverified" data-hanil-market-gap>${market?'선택 수입시장의 규제 자료 미수록 · 규제 없음이나 0%를 뜻하지 않습니다.':'현재 조건의 자료 미선별 · 거래 방향과 수입국 확인 필요'}</p>`}<details><summary>추가 확인사항</summary><ul>${p.missing.map(m=>`<li>${esc(m)}</li>`).join('')}</ul></details><p class="ts-help">거래별 예치율·총 관세는 통관 서류와 적용 지침으로 확인하세요.</p></section>`;
}
