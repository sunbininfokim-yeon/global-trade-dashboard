// Company/product evidence only. No shipment origin, rate or AD stage inheritance.
export const HANIL_CHECKED_ON = '2026-12-01';
const source = (title, url, status = 'primary_text_checked') => ({title, url, status, checked_on: HANIL_CHECKED_ON});
export const HANIL_SOURCES = {
  cement: source('한일시멘트 · 회사개요·주요 제품', 'https://www.hanilcement.com/html/about/cg_01.html'),
  international: source('한일인터내셔널 · 자원상품 무역·물류 사업', 'https://www.hanilinternational.com/main.do'),
  annual: source('한일홀딩스 2025 사업보고서 · 영업현황·트레이딩 사업', 'https://kind.krx.co.kr/external/2026/03/18/002195/20260318010244/11011.htm'),
  quarterlyMirror: source('2026년 3분기 공시 전재 · 공식 원문 확인 예정', 'https://financialfilings.com/filings/hanil-holdings-coltd/interim-quarterly-report/2026/76313011/', 'secondary_only'),
  dotp: source('미국 Commerce · 한국산 DOTP A-580-889 · 2023-14934', 'https://www.govinfo.gov/content/pkg/FR-2023-07-14/html/2023-14934.htm'),
  coal: source('미국 OFAC FAQ 1018 · 러시아산 석탄 등의 미국 수입 금지', 'https://ofac.treasury.gov/faqs/1018'),
  cbam: source('EU 집행위원회 · CBAM 대상 부문·2026년 본 제도', 'https://taxation-customs.ec.europa.eu/carbon-border-adjustment-mechanism_en'),
};
export const HANIL_PRODUCTS = [
  {id:'cement', family:'building-materials', label:'시멘트', profile:'hanil-cement', source:HANIL_SOURCES.cement,
    scope:'시멘트 제조 제품군. 클링커·시멘트 종류·혼합성분·용도·원산지와 수입국별 분류를 확인하세요. 레미콘·레미탈에 일괄 확대하지 않습니다.',
    note:'제조 제품 확인 · 미국 기업별 AD 적용과 현행 세율은 확인 예정입니다. EU CBAM은 미국 AD와 다른 제도이며, EU 수입 시 실제 CN 코드·내재배출량·예외 조건을 별도로 대조해야 합니다.',
    references:[{market:'EU',kind:'탄소국경조정 · AD 아님',source:HANIL_SOURCES.cbam}], missing:['정확한 제품·규격 및 HTS/CN','수입국·원산지·생산자/수출자','미국 AD/CVD 대응 사건·현행 세율']},
  {id:'sap', industry_id:'hanil-sap', family:'chemicals', label:'SAP · 무역 취급', profile:'hanil-international', source:HANIL_SOURCES.annual,
    scope:'한일인터내셔널의 SAP 취급 사업. 고흡수성 수지의 성분·형태·생산자·실제 원산지는 거래별 확인 대상입니다.',
    note:'2025 사업보고서에서 SAP 신규 사업을 확인했습니다. 무역 취급은 제조사·수출자 동일성을 증명하지 않습니다. 기존 한국산 SAP A-580-914의 LG화학 참고율·절차는 이 회사에 상속하지 않습니다.',
    references:[], missing:['생산자·수출자 법인과 실제 원산지','SAP 성분·형태와 명령 서술 범위','한일 거래의 사건·적용일·예치율']},
  {id:'plasticizers', family:'chemicals', label:'가소제 · 물질 확인 예정', profile:'hanil-international', source:HANIL_SOURCES.quarterlyMirror,
    scope:'가소제는 물질군입니다. 제품명·CAS·조성·혼합비를 먼저 확인하세요. DOTP·DINP·DEHP·DEHCH를 동일 물질로 취급하지 않습니다.',
    note:'취급 사업은 2026년 3분기 공시 전재에서 확인했으며 공식 원문 대조는 확인 예정입니다. 한일의 세부 물질은 미확인입니다. 한국산 DOTP 관련 AD 공고는 범위 대조용이며 가소제 전체나 한일의 세율·단계를 확정하지 않습니다.',
    references:[{market:'USA',kind:'관련 AD 범위 대조 · 현행 세율 확인 예정',source:HANIL_SOURCES.dotp}], missing:['공식 분기보고서 원문 대조','제품명·CAS·조성·생산자·원산지','실제 물질의 AD 범위·법인별 현행 세율']},
  {id:'coal', family:'energy', label:'석탄 · 유연탄 등', profile:'hanil-international', source:HANIL_SOURCES.annual,
    scope:'석탄 자원 트레이딩. 유연탄 사업은 공시로 확인했으며 무연탄 등 개별 거래는 탄종·발열량·회분·황분·채굴 원산지·운송 경로 확인이 필요합니다.',
    note:'본사 소재지·선적국을 채굴 원산지로 사용하지 않습니다. OFAC 자료는 러시아산 석탄 등의 미국 수입 금지에 관한 것입니다. 모든 원산지의 석탄 금지나 한일의 제재 대상 지정을 의미하지 않습니다. 한국 수입 규제·미국 AD/CVD 적용은 별도 확인 예정입니다.',
    references:[{market:'USA',kind:'원산지 조건부 수입 금지 · AD 아님',source:HANIL_SOURCES.coal}], missing:['탄종·규격·채굴 원산지','수입국·거래상대·운송·결제 조건','제재·수입규제·AD/CVD의 거래별 적용']},
];
export const HANIL_COMPANIES = [
  {id:'hanil-cement',name:'한일시멘트',official_name:'한일시멘트 주식회사',role:'manufacturer',source:HANIL_SOURCES.cement,
    note:'시멘트 제조기업입니다. 한일홀딩스·한일인터내셔널과 별도 법인이며, 그룹의 SAP·석탄 트레이딩을 이 회사의 제조 제품으로 등록하지 않습니다.'},
  {id:'hanil-international',name:'한일인터내셔널',official_name:'한일인터내셔널 주식회사',role:'trader',source:HANIL_SOURCES.international,
    note:'자원·산업재 무역기업입니다. SAP·유연탄은 공식 공시 확인, 가소제 취급은 공시 전재의 공식 원문 확인 예정입니다. 제조사·실제 수출자·제품 원산지는 거래별로 확인해야 합니다.'},
];
export const HANIL_INDUSTRIES = HANIL_PRODUCTS.map(p=>({
  id:p.industry_id || p.id,family:p.family,label:p.label,product:p.id,description:p.source.status==='secondary_only'?'취급 후보 · 공시 원문·세부 물질 확인 예정':'제조·취급 근거 · 거래별 적용 확인',
  case_id:null,profiles:[p.profile],source:p.source.url,checked_on:p.source.checked_on,
  source_status:p.source.status,source_label:p.source.title,
}));
const esc = v => String(v ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const link = s => `<a href="${esc(s.url)}" target="_blank" rel="noopener noreferrer">${esc(s.title)} ↗</a>`;
export function hanilEvidenceMarkup(product) {
  const p=HANIL_PRODUCTS.find(p=>p.id===product);
  if(!p)return '';
  const firm=HANIL_COMPANIES.find(c=>c.id===p.profile);
  return `<section class="ts-company-public" data-hanil-evidence="${esc(product)}"><h3>${esc(firm.name)} · ${esc(p.label)}</h3><p class="ts-help">${firm.role==='trader'?'무역 취급':'제조 제품'} · ${p.source.status==='secondary_only'?'공시 전재 확인 · 원문 확인 예정':'공식 자료 확인'} · 확인 ${HANIL_CHECKED_ON}</p><p>${esc(p.note)}</p><p class="ts-help">${esc(p.scope)}</p><p class="ts-help">${link(p.source)}</p>${p.references.map(r=>`<p class="ts-help">관련 수입시장 ${esc(r.market)} · ${esc(r.kind)}<br>${link(r.source)}</p>`).join('')}<details><summary>추가 확인사항</summary><ul>${p.missing.map(m=>`<li>${esc(m)}</li>`).join('')}</ul></details><p class="ts-help">기업별 예치율·현행 총 관세 미확정 · 0% 또는 규제 없음의 의미가 아닙니다. 관련 자료만으로 계산값·AD 단계가 바뀌지 않습니다.</p></section>`;
}
