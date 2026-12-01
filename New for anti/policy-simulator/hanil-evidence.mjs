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
  dotpReview: {...source('미국 Commerce · 2026-15800 · 행정재심 신청 기회', 'https://www.govinfo.gov/content/pkg/FR-2026-08-04/html/2026-15800.htm'),published:'2026-08-04',
    http_status:200,sha256:'7b4aae2033a2f0c1d346f1150cfc109c8296dd1203b0a1edfe95feca3f75d90b'},
  indiaPlasticizers: {...source('인도 DGTR · DOTP·DEHCH 양자 세이프가드 공식 사건 목록', 'https://dgtr.gov.in/en/safe-guard-investigation-india/bilateral-safeguard-investigation-concerning-imports-nonphthalate'),
    http_status:200,sha256:'17346efec71c3cfd36ad12a0d8fbb16f735982c3a2e5d83074ba6be33ea75d7d'},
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
    references:[], missing:['생산자·수출자 법인과 실제 원산지','SAP 성분·형태와 명령 서술 범위','한일 거래의 사건·적용일·예치율']},
  {id:'plasticizers', family:'chemicals', label:'가소제 · 취급 확인', profile:'hanil-international', source:HANIL_SOURCES.quarterly,
    scope:'가소제는 물질군입니다. 제품명·CAS·조성·혼합비를 먼저 확인하세요. DOTP·DINP·DEHP·DEHCH를 동일 물질로 취급하지 않습니다.',
    note:'가소제 취급 사업은 2026-11-16 분기보고서 공식 원문에서 확인했습니다. 한일의 세부 물질은 미확인입니다. 미국 자료는 한국산 DOTP의 범위·재심 신청 안내이며, 인도 자료는 한국산 DOTP·DEHCH의 양자 세이프가드입니다. 가소제 전체나 한일의 세율·단계를 확정하지 않습니다.',
    references:[
      {market:'USA',origin:'KOR',kind:'관련 AD 범위 대조 · 현행 세율 확인 예정',source:HANIL_SOURCES.dotp},
      {market:'USA',origin:'KOR',kind:'재심 신청 기회 공고 · 개시·판정 아님',stage:'review_opportunity',case_id:'A-580-889',por_start:'2025-08-01',por_end:'2026-07-31',source:HANIL_SOURCES.dotpReview,
        note:'2026-08-04 공고에 한국산 DOTP와 대상 POR가 수록돼 있습니다. 신청 기한 경과만으로 재심 개시·완료나 기업별 세율 변경을 판단하지 않습니다.'},
      {market:'IND',origin:'KOR',kind:'양자 세이프가드 · AD 아님',stage:'final_findings_listed',case_id:'22/01/2025-DGTR',source:HANIL_SOURCES.indiaPlasticizers,
        note:'공식 사건 목록에서 2026-05-27 최종조사결과 게시를 확인했습니다. 이번 대조는 목록 확인까지이며 최종결과 본문의 권고 내용·재무부 부과 고시·현행 적용은 미확인입니다.'},
    ], missing:['제품명·CAS·조성·생산자·원산지','실제 물질의 AD 범위·법인별 현행 세율','인도 최종결과 본문·부과 고시와 거래 적용']},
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
const esc = v => String(v ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const link = s => `<a href="${esc(s.url)}" target="_blank" rel="noopener noreferrer">${esc(s.title)} ↗</a>`;
const referenceMarkup = r => {
  const origin = ({KOR:'한국',RUS:'러시아'})[r.origin] || r.origin;
  return `<div data-hanil-related-reference class="ts-help"><p>관련 수입시장 ${esc(r.market)}${origin ? ` · 대상 원산지 ${esc(origin)}` : ''} · ${esc(r.kind)}<br>${link(r.source)}${r.source.published ? ` · 공고일 ${esc(r.source.published)}` : ''}</p>${r.por_start ? `<p>대상 거래기간 ${esc(r.por_start)} ~ ${esc(r.por_end)}</p>` : ''}${r.note ? `<p>${esc(r.note)}</p>` : ''}</div>`;
};
export function hanilEvidenceMarkup(product) {
  const p=HANIL_PRODUCTS.find(p=>p.id===product);
  if(!p)return '';
  const firm=HANIL_COMPANIES.find(c=>c.id===p.profile);
  return `<section class="ts-company-public" data-hanil-evidence="${esc(product)}"><h3>${esc(firm.name)} · ${esc(p.label)}</h3><p class="ts-help">${firm.role==='trader'?'무역 취급':'제조 제품'} · ${p.source.status==='secondary_only'?'공시 전재 확인 · 원문 확인 예정':'공식 자료 확인'} · 확인 ${esc(p.source.checked_on)}</p><p>${esc(p.note)}</p><p class="ts-help">${esc(p.scope)}</p><p class="ts-help">${link(p.source)}</p>${p.references.map(referenceMarkup).join('')}<details><summary>추가 확인사항</summary><ul>${p.missing.map(m=>`<li>${esc(m)}</li>`).join('')}</ul></details><p class="ts-help">기업별 예치율·현행 총 관세 미확정 · 0% 또는 규제 없음의 의미가 아닙니다. 관련 자료만으로 계산값·AD 단계가 바뀌지 않습니다.</p></section>`;
}
