// Country notice data reviewed against the published GovInfo editions.
export const capacityPublished = '2026-12-03';
export const capacityIssue = 'https://www.govinfo.gov/app/details/FR-2026-12-03';
export const govInfoPdf = (published, number) =>
  `https://www.govinfo.gov/content/pkg/FR-${published}/pdf/${number}.pdf`;
export const capacitySchedule = {
  commentsBy: '2027-01-05',
  hearingRequestsBy: '2027-01-05',
  hearingStarts: '2027-01-25',
};

const existing301 = '기존 301조 관세 공제';
const mfnAnd301 = 'MFN 및 기존 301조 관세 공제';
const secondRate = (rate) => `협의·약속이 불충분할 경우 최대 ${rate}% · ${existing301}`;
const agreementRate = (rate) => `조사 쟁점에 대응하는 협정 등에 합의할 경우 ${rate}% 적용도 검토`;

// Numbers and docket roles are from DATES and ADDRESSES. The final column records
// conflicting hearing-request instructions observed in section VIII.
const capacityRows = {
  말레이시아: [24542, '0735', `최대 18% · ${existing301}`, secondRate(25)],
  EU: [24543, '0730', `15% · ${mfnAnd301}`, `${secondRate(20)}. 해당 조정의 2028-12-01 종료도 제안`],
  인도네시아: [24544, '0732', `최대 18% · ${existing301}`, secondRate(25)],
  베트남: [24545, '0740', `최대 35% · ${existing301}`, agreementRate(20), true],
  싱가포르: [24546, '0736', `최대 20% · ${existing301}`, agreementRate(10), true],
  스위스: [24547, '0737', `최대 15% · ${mfnAnd301}`, secondRate(20)],
  방글라데시: [24548, '0727', `최대 18% · ${existing301}`, secondRate(20)],
  중국: [24549, '0278', '부속서 밖 품목 최대 20%에서 강제노동 301조 관세 공제 · 부속서 A 최대 10% · 부속서 B 일부 예외', '협의가 쟁점을 충분히 해소하지 못할 경우 전 품목 최대 40%에서 강제노동 301조 관세 공제 검토'],
  인도: [24550, '0731', `최대 25% · ${existing301}`, agreementRate(17)],
  일본: [24551, '0733', `최대 15% · ${mfnAnd301}`, secondRate(20), true],
  태국: [24554, '0739', `최대 18% · ${existing301}`, secondRate(25)],
  한국: [24555, '0734', `최대 15% · ${mfnAnd301}`, secondRate(25)],
  대만: [24558, '0738', `최대 15% · ${mfnAnd301}`, secondRate(25)],
  캄보디아: [24559, '0729', `최대 18% · ${existing301}`, secondRate(25), true],
};

export function capacityNotice(name) {
  const row = capacityRows[name];
  if (!row) return null;
  const [serial, commentSuffix, proposal, alternative, conflictingHearingDocket] = row;
  const number = `2026-${serial}`;
  const commentDocket = `USTR-2026-${commentSuffix}`;
  return {
    number, date: capacityPublished,
    url: `https://www.govinfo.gov/content/pkg/FR-${capacityPublished}/html/${number}.htm`,
    pdf: govInfoPdf(capacityPublished, number),
    proposal, alternative,
    exemptions: name === '중국'
      ? '기본안의 부속서 B에 열거된 품목 · 대안의 범위는 V절 확인'
      : '조치안 기준 · 232조 관세 적용 대상 중 공고에 명시된 일부 품목, 정보자료·기부품·휴대 수하물, 부속서 품목, 일부 응집 철광석·정광',
    commentDocket, hearingDocket: 'USTR-2026-0741',
    conflictingHearingDocket: conflictingHearingDocket ? commentDocket : null,
    schedule: capacitySchedule,
  };
}

export const forcedLaborAction = 'https://www.govinfo.gov/content/pkg/FR-2026-07-28/html/2026-15181.htm';
export const forcedLaborEffective = '2026-07-24';

// Section II.B of FR 2026-15181. Annex II Part A and Annex I apply to all rows.
const forcedRateGroups = [
  ['additional', 10, '아르헨티나 방글라데시 캄보디아 캐나다 에콰도르 엘살바도르 과테말라 온두라스 인도 인도네시아 요르단 말레이시아 멕시코 파키스탄 스리랑카 영국 트리니다드토바고'],
  ['mfn-total', 10, 'EU 대만'],
  ['mfn-total', 12.5, '일본 한국 스위스'],
  ['additional', 12.5, '알제리 앙골라 호주 바하마 바레인 브라질 칠레 중국 콜롬비아 코스타리카 도미니카공화국 이집트 가이아나 홍콩 이라크 이스라엘 카자흐스탄 쿠웨이트 리비아 모로코 뉴질랜드 니카라과 나이지리아 노르웨이 오만 페루 필리핀 카타르 러시아 사우디아라비아 싱가포르 남아프리카공화국 태국 튀르키예 아랍에미리트 우루과이 베네수엘라 베트남'],
];
const extraAnnexes = {
  영국: 'B', EU: 'C', 스위스: 'D', 말레이시아: 'E', 캄보디아: 'F', 과테말라: 'G·O',
  엘살바도르: 'H·O', 아르헨티나: 'I', 방글라데시: 'J', 대만: 'K', 인도네시아: 'L',
  에콰도르: 'M', 요르단: 'N·O',
};
const textileTrq = new Set(['방글라데시', '캄보디아', '인도네시아', '말레이시아']);
export const forcedLaborCountries = forcedRateGroups.flatMap(([method, rate, names]) =>
  names.split(' ').map(name => ({
    name,
    state: method === 'mfn-total' ? `MFN과 합산 ${rate}% 기준` : `추가관세 ${rate}%`,
    date: forcedLaborEffective,
    tariff: { method, rate, annexes: ['A', ...(extraAnnexes[name] || '').split('·').filter(Boolean)], textileTrq: textileTrq.has(name) },
  })),
).sort((a, b) => a.name.localeCompare(b.name, 'ko'));
