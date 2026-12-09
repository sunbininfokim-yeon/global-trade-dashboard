// Reviewed US notices. This catalog supplies evidence and discovery keys.
export const REMEDY_NOTICE_INDUSTRIES = [
  { id:'steel-nails', product:'steel-nails', family:'steel', profiles:[], label:'철강 못',
    description:'일부 철강 못 · 원산지별 일몰재심' },
  { id:'air-compressor', product:'air-compressor', family:'machinery', profiles:[], label:'공기압축기',
    description:'고정식·이동식 공기압축기 · 원산지별 AD·CVD 예비판정' },
];

const notice = (document_id, published, fields) => ({
  document_id, published, url:`https://www.govinfo.gov/content/pkg/FR-${published}/html/${document_id}.htm`, ...fields,
});

const nailsOrigins = {
  KOR:'A-580-874', MYS:'A-557-816', OMN:'A-523-808', TWN:'A-583-854', VNM:'A-552-818',
};
const nails = notice('2026-24462', '2026-12-03', {
  agency:'미국 국제무역위원회(USITC)', stage:'일몰재심 산업피해 재발 가능 판정',
  title:'일부 철강 못 · 2차 일몰재심',
  note:'USITC는 명령을 철회할 경우 미국 산업의 피해가 지속되거나 재발할 가능성이 있다고 판정했습니다. 결정일은 2026-11-20입니다. 기업별 예치율이나 상무부의 명령 유지 공고는 별도 확인 대상입니다.',
});
const nailsAD = notice('2026-18088', '2026-09-03', {
  agency:'미국 상무부', stage:'AD 일몰재심 최종결과', title:'일부 철강 못 · 덤핑 재발 가능 판정',
  note:'한국 등 5개 원산지의 AD 명령을 철회하면 덤핑이 지속되거나 재발할 가능성이 있다는 판정입니다. 일몰재심 수치는 별도 통관 예치율을 설정하지 않습니다.',
});
const nailsCVD = notice('2026-17898', '2026-09-02', {
  agency:'미국 상무부', stage:'CVD 일몰재심 최종결과', title:'베트남산 일부 철강 못 · 보조금 재발 가능 판정',
  case_ids:['C-552-819'], note:'CVD 명령을 철회하면 상계 대상 보조금이 지속되거나 재발할 가능성이 있다는 판정입니다.',
});
const compressorRows = [
  ['CHN','A-570-232','2026-24455','공고상 예비 AD 예치율은 표에 명시된 생산자·수출자 조합 140.91%, 중국 단일세율 211.15%입니다. 중대상황 예비 긍정, 최종판정 연기와 잠정조치 기간 연장을 공고했습니다.'],
  ['MYS','A-557-836','2026-24456','공고는 예비 AD 마진으로 표의 기재 대상 116.17%, 기타 101.46%를 발표하고 CBP에 해당 예비 마진 수준의 예치를 지시합니다. 중대상황도 예비 긍정입니다.'],
  ['VNM','A-552-856','2026-24457','공고상 예비 AD 예치율은 표에 명시된 생산자·수출자 조합 89.37%, 베트남 단일세율 140.39%입니다. 중대상황 일부 예비 긍정, 최종판정 연기와 잠정조치 기간 연장을 공고했습니다.'],
];
const compressorAD = Object.fromEntries(compressorRows.map(([country, caseId, id, note]) => [
  country, notice(id, '2026-12-03', {
    agency:'미국 상무부', stage:'반덤핑 예비 긍정판정 · 예치 지시',
    title:'고정식·이동식 공기압축기', case_ids:[caseId], note,
    context:'대상 사양과 품목 예외는 공고 부속서 I을 확인하세요. 일반 통관 기준일은 12월 3일이며 중대상황 인용 범위의 거래는 소급 대상이 될 수 있습니다. 개별 적용과 CBP 지침은 별도 확인이 필요합니다.',
  }),
]));
const compressorCVDRows = [
  ['CHN','C-570-233','2026-20165','FNA (Zhejiang) 및 기타 3.84%, 공고에 명시된 나머지 기업 112.29%입니다.'],
  ['MYS','C-557-837','2026-20166','공고에 명시된 기업과 기타 모두 92.86%입니다.'],
  ['VNM','C-552-857','2026-20164','공고에 명시된 기업 74.39%, 기타 37.20%입니다. Hybest-Vietnam은 0.35% 미소율로 이 공고의 정산 보류 대상에서 제외됐습니다.'],
];
const compressorCVD = Object.fromEntries(compressorCVDRows.map(([country, caseId, id, note]) => [
  country, notice(id, '2026-10-01', {
    agency:'미국 상무부', stage:'상계관세 예비 긍정판정 · 예치 지시',
    title:'고정식·이동식 공기압축기', case_ids:[caseId], note,
    context:'10월 1일 공표 기준 잠정 보조금율입니다. 최종판정은 같은 원산지의 AD 최종판정 일정과 연계됩니다. 거래 적용은 생산자·수출자 조합과 CBP 지침에 따릅니다.',
  }),
]));

const followups = [
  notice('2026-18788', '2026-09-15', {
    product:'octg', country:'KOR', agency:'미국 상무부', stage:'CVD 행정재심 최종결과 · 일부 철회',
    title:'한국산 유정용 강관 · 2023년 상계관세 행정재심', case_ids:['C-580-913'],
    note:'세아제강 최종 보조금율은 0.12% 미소율이며, 이 공고는 대상 거래의 9월 15일 이후 CVD 예치를 0%로 지시합니다. 현대스틸파이프 재심은 철회됐으며 한국산 OCTG AD 예치와 별개입니다.',
  }),
  notice('2026-21530', '2026-10-22', {
    product:'octg', country:'KOR', agency:'미국 상무부', stage:'일몰재심 후 AD 명령 유지',
    title:'한국산 유정용 강관 · 반덤핑 명령 유지', case_ids:['A-580-870'],
    note:'명령 유지 발효일은 2026-09-29입니다. 이 다국가 공고의 CVD 명령 유지는 인도·튀르키예에 해당하며, 한국산에 대한 새 예치율을 공표한 문서는 아닙니다.',
  }),
  notice('2026-22629', '2026-11-05', {
    product:'octg', country:'KOR', agency:'미국 상무부', stage:'별도 AD 행정재심 개시',
    title:'한국산 유정용 강관 · 2025~2026 반덤핑 행정재심 개시', case_ids:['A-580-870'],
    note:'재심 기간은 2025-09-01~2026-08-31입니다. 공고에 대상 기업이 열거되어 있으며 아직 이 재심의 마진을 공표하지 않았습니다.',
  }),
  notice('2026-23258', '2026-11-16', {
    product:'octg', country:'KOR', agency:'미국 상무부', stage:'행정재심 최종 마진 정정',
    title:'한국산 유정용 강관 · 2023~2024 최종 공고 정정', case_ids:['A-580-870'],
    note:'9월 24일 공고 2026-19529의 최종 마진 중 넥스틸은 29.18%, 비선정 기업은 19.49%로 정정됐습니다. 회사별 현금예치 지침 적용은 확인이 필요합니다.',
  }),
  notice('2026-24453', '2026-12-03', {
    product:'hot-rolled', country:'JPN', agency:'미국 상무부', stage:'별도 행정재심 개시',
    title:'일본산 열연강판 · 2025~2026 행정재심 개시', case_ids:['A-588-874'],
    note:'재심 기간은 2025-10-01~2026-09-30입니다. 앞선 2023~2024 최종 공고의 본문 불일치와 예치율 보류는 별도 사안입니다.',
  }),
];

export function reviewedRemedyNotices(product, country) {
  if (product === 'steel-nails' && Object.hasOwn(nailsOrigins,country)) {
    const caseId = nailsOrigins[country];
    const ad = { ...nailsAD, case_ids:[caseId] };
    return country === 'VNM'
      ? [{ ...nails, case_ids:[caseId, 'C-552-819'] }, ad, nailsCVD]
      : [{ ...nails, case_ids:[caseId] }, ad];
  }
  if (product === 'air-compressor' && Object.hasOwn(compressorAD,country)) return [compressorAD[country], compressorCVD[country]];
  return followups.filter(item => item.product === product && item.country === country).sort((a,b) => b.published.localeCompare(a.published));
}

export const NEW_REMEDY_MONITOR_CASES = [
  {country:'KOR',case_id:'C-580-913',product:'octg',duty:'CVD'},
  ...Object.entries(nailsOrigins).map(([country,case_id]) => ({country,case_id,product:'steel-nails',duty:'AD'})),
  {country:'VNM',case_id:'C-552-819',product:'steel-nails',duty:'CVD'},
  ...compressorRows.map(([country,case_id]) => ({country,case_id,product:'air-compressor',duty:'AD'})),
  ...compressorCVDRows.map(([country,case_id]) => ({country,case_id,product:'air-compressor',duty:'CVD'})),
];
export const NEW_REMEDY_MONITOR_DOCUMENTS = Object.fromEntries(
  [nails, nailsAD, nailsCVD, ...Object.values(compressorAD), ...Object.values(compressorCVD), ...followups].map(item=>[item.document_id,item]),
);
