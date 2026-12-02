// Reviewed public-source snapshot. A deadline never changes an official stage.
export const CHECKED_ON='2026-12-02';
export const INDEX_URL='https://ustr.gov/issue-areas/enforcement/section-301-investigations';
const base='https://ustr.gov/trade-topics/enforcement/section-301-investigations/';
const doc=(label,url,date)=>({label,url,date});
const event=(date,label,source,state='confirmed')=>({date,label,source,state});
const step=(label,state,source,date=null)=>({label,state,source,date});
const topic=(slug)=>base+slug;
const excess=topic('section-301-structural-excess-capacity-and-production-manufacturing-sectors');
const korea='https://ustr.gov/sites/default/files/files/Press/Releases/2026/Korea%20FRN.pdf';
const release='https://www.ustr.gov/about/policy-offices/press-office/press-releases/2026/november/ustr-makes-determinations-and-proposes-actions-14-section-301-investigations-relating-structural';
const brazil=topic('section-301-brazils-acts-policies-and-practices-related-digital-trade-and-electronic-payment');
const brazilProposal='https://ustr.gov/sites/default/files/files/Press/Releases/2026/Brazil%20301%20Modification%20FRN.pdf';
const forced=topic('section-301-failure-impose-and-effectively-enforce-prohibition-importation-goods-produced-forced');
const forcedAction='https://www.govinfo.gov/content/pkg/FR-2026-07-28/html/2026-15181.htm';
const ships=topic('section-301-china-targeting-maritime-logistics-and-shipbuilding-sectors-dominance');
const shipsSuspend='https://ustr.gov/sites/default/files/files/Issue_Areas/Enforcement/Section%20301/USTR%20Section%20301%20Ships%20FRN%20Further%20Suspension.pdf';
const semis=topic('section-301-chinas-targeting-semiconductor-industry-dominance');
const semisAction='https://www.govinfo.gov/content/pkg/FR-2025-12-29/html/2025-23912.htm';
const nicaragua=topic('section-301-nicaragua-labor-rights-human-rights-and-rule-law');
const nicAction='https://www.govinfo.gov/content/pkg/FR-2025-12-29/html/2025-23892.htm';
const germany=topic('section-301-germanys-persistent-underpayment-innovative-pharmaceutical-products');
const vietnam=topic('section-301-investigation-vietnams-acts-policies-and-practices-related-intellectual-property');
const phase=topic('section-301-chinas-implementation-commitments-under-phase-one-agreement');
export const INVESTIGATIONS=[
 {id:'structural-excess-capacity',title:'제조업 구조적 과잉생산',economies:'한국·중국·EU·일본 등 16개 경제체',sectors:['제조업','자동차','반도체','석유화학'],group:'tracking',status:'판정·조치안 의견수렴',updated:'2026-11-25',initiated:'2026-03-11',
  summary:'산업정책·금융지원 등이 제조업의 구조적 과잉생산을 유발하고 미국 통상에 부담을 주는지 조사한 사건군입니다.',
  finding:'14개 경제체에 대한 행위 판정과 국가별 조치안 발표를 확인했습니다. 멕시코·노르웨이는 같은 발표에서 판정하지 않았다고 명시했습니다.',
  action:'한국 공고의 관세는 의견수렴 중인 제안입니다. 기존 관세 공제·품목 예외·최종 조치·시행일을 별도로 대조해야 합니다.',url:excess,
  dockets:['USTR-2026-0067','USTR-2026-0068','USTR-2026-0734','USTR-2026-0741'],
  investigation:[step('조사 개시','confirmed',excess,'2026-03-11'),step('조사 공청회','confirmed',excess,'2026-05-05'),step('행위 판정 · 14/16','partial',release,'2026-11-25')],
  measures:[step('국가별 조치안','confirmed',excess,'2026-11-25'),step('한국 조치안 공청회','scheduled',korea,'2027-01-25'),step('최종 조치','unknown',null),step('발효','unknown',null)],
  events:[event('2026-03-11','16개 경제체 조사 개시',excess),event('2026-05-05','5월 5~8일 조사 공청회',excess),event('2026-11-25','14개 경제체 행위 판정·조치안 발표',release)],
  deadlines:[{date:'2027-01-05',label:'한국 조치안 의견 제출·공청회 참가 신청 기한',source:korea},{date:'2027-01-25',label:'한국 조치안 공청회 예정 · 오전 10시 미국 동부시간',source:korea}],
  countries:['중국','EU','싱가포르','스위스','노르웨이','인도네시아','말레이시아','캄보디아','태국','한국','베트남','대만','방글라데시','멕시코','일본','인도'].map(name=>({name,state:['멕시코','노르웨이'].includes(name)?'판정 미확인':'판정·조치안 발표',source:release})),
  documents:[doc('공식 사건 목록·국가별 보고서·조치안',excess,'2026-11-25'),doc('14개 경제체 판정 발표',release,'2026-11-25'),doc('한국 조치안·일정·제외 품목 부속서',korea,'2026-11-25')],
  limits:['공통 날짜는 국가별 모든 절차의 완료를 뜻하지 않습니다. 국가별 조치안·일정·부속서 확인이 필요합니다.','공청회 참가 신청과 의견 제출은 서로 다른 도켓입니다.','확정 세율이나 시행 관세로 계산기에 자동 반영하지 않습니다.']},
 {id:'brazil-trade-practices',title:'브라질 디지털·통상 관행',economies:'브라질',sectors:['디지털','전자결제','지식재산권','에탄올','설탕','항공기'],group:'tracking',status:'기존 조치 변경안 의견수렴',updated:'2026-11-25',initiated:'2025-07-15',url:brazil,
  summary:'디지털 무역·전자결제·관세·지식재산권·에탄올 시장 접근·불법 산림훼손 등 브라질의 관행을 다루는 사건입니다.',
  finding:'기존 조치 이후 설탕·완성 항공기에 관한 변경안과 의견수렴 일정을 발표했습니다.',action:'새 변경안과 기존 조치를 구분합니다. 변경안은 최종 확정·시행 확인 전 단계입니다.',dockets:['USTR-2026-0628','USTR-2026-0629'],
  investigation:[step('조사 개시','confirmed',brazil,'2025-07-15'),step('행위 판정','confirmed',brazilProposal,'2026-06-01')],
  measures:[step('기존 조치 공고','confirmed',brazil,'2026-07-20'),step('변경안 발표','confirmed',brazilProposal,'2026-11-25'),step('변경안 공청회','scheduled',brazilProposal,'2027-01-14'),step('변경 최종 확정','unknown',null)],
  events:[event('2025-07-15','조사 개시',brazil),event('2026-07-20','기존 조치 공고',brazil),event('2026-11-25','설탕·완성 항공기 관련 변경안',brazilProposal)],
  deadlines:[{date:'2026-12-07',label:'변경안 공청회 참가 신청 기한',source:brazilProposal},{date:'2026-12-30',label:'변경안 서면의견 기한',source:brazilProposal},{date:'2027-01-14',label:'변경안 공청회 예정 · 필요시 다음 날 계속',source:brazilProposal}],
  documents:[doc('공식 사건 목록',brazil,'2026-11-25'),doc('변경안·일정·부속서',brazilProposal,'2026-11-25')],limits:['설탕의 종량세와 항공기의 종가세는 단위가 다릅니다. 이 화면은 세액을 계산하지 않습니다.']},
 {id:'germany-pharmaceuticals',title:'독일 혁신 의약품 보상',economies:'독일',sectors:['의약품','보건'],group:'tracking',status:'공청회 확인 · 후속 판정 미확인',updated:'2026-09-22',initiated:'2026-06-18',url:germany,
  summary:'혁신 의약품에 대한 독일의 보상·가격 정책이 미국 통상에 미치는 영향을 조사하는 사건입니다.',finding:'공식 목록에서 조사 개시와 9월 공청회 기록을 확인했습니다.',action:'검토한 사건 페이지에서 이후 최종 판정·조치를 확정하지 못했습니다.',dockets:[],
  investigation:[step('조사 개시','confirmed',germany,'2026-06-18'),step('공청회 기록','confirmed',germany,'2026-09-22'),step('행위 판정','unknown',null)],measures:[step('조치안','unknown',null),step('최종 조치','unknown',null)],
  events:[event('2026-06-18','조사 개시 공고',germany),event('2026-09-22','공청회 속기록·패널 일정',germany)],deadlines:[],documents:[doc('조사 개시·공청회 기록·의견 도켓',germany,'2026-09-22')],limits:['공청회 기록 확인은 최종 판정이나 관세 부과 확인과 다릅니다.']},
 {id:'vietnam-ip',title:'베트남 지식재산권 보호·집행',economies:'베트남',sectors:['지식재산권','디지털','제조업'],group:'tracking',status:'조사 개시 확인 · 후속 판정 미확인',updated:'2026-05-29',initiated:'2026-05-29',url:vietnam,
  summary:'베트남의 지식재산권 보호·집행 관련 법·정책·관행을 다루는 조사입니다.',finding:'공식 목록에서 개시 공고와 의견수렴 도켓을 확인했습니다.',action:'의견 기한이 지난 사실만으로 조사 완료·판정을 추정하지 않습니다.',dockets:[],
  investigation:[step('조사 개시','confirmed',vietnam,'2026-05-29'),step('의견 기한 공고','confirmed',vietnam,'2026-07-02'),step('행위 판정','unknown',null)],measures:[step('조치안','unknown',null),step('최종 조치','unknown',null)],events:[event('2026-05-29','조사 개시·의견 도켓 공개',vietnam)],deadlines:[],documents:[doc('개시 공고·의견 도켓',vietnam,'2026-05-29')],limits:['2026-07-02는 의견 제출 기한으로, 제출 완료나 조사 종결일이 아닙니다.']},
 {id:'china-phase-one',title:'중국 1단계 무역합의 이행',economies:'중국',sectors:['합의 이행','시장 접근','지식재산권'],group:'tracking',status:'공청회 기록 · 최신 결과 재확인 필요',updated:'2025-12-16',initiated:'2025-10-24',url:phase,
  summary:'미·중 1단계 무역합의 약속의 중국 이행 여부를 조사하는 사건입니다.',finding:'공식 조사 목록은 2025-10-24 개시, 개별 페이지는 10월 28일 개시 공고와 12월 공청회 기록을 제공합니다.',action:'현재 확인한 사건 페이지에 근거한 이력입니다. 최근 결과는 재확인이 필요합니다.',dockets:[],
  investigation:[step('조사 개시','confirmed',INDEX_URL,'2025-10-24'),step('공청회 기록','confirmed',phase,'2025-12-16'),step('최신 행위 판정','unknown',null)],measures:[step('후속 조치','unknown',null)],events:[event('2025-10-24','조사 개시 · 공고 게시 10월 28일',phase),event('2025-12-16','공청회 기록',phase)],deadlines:[],documents:[doc('개시 공고·공청회 기록',phase,'2025-12-16')],limits:['오래된 개시·공청회 기록을 현재 조사 진행 확정으로 소개하지 않습니다.']},
 {id:'forced-labor-import-ban',title:'강제노동 상품 수입금지 제도',economies:'한국·중국·EU 등 60개 경제체',sectors:['강제노동','공급망','섬유','제조업'],group:'action',status:'조치 공고·발효 확인',updated:'2026-07-28',initiated:'2026-03-12',url:forced,
  summary:'각 경제체가 강제노동 생산품의 수입금지를 도입하고 효과적으로 집행하는지에 관한 사건군입니다.',finding:'60개 조사에 대한 행위 판정과 조치 공고를 확인했습니다.',action:'공고는 2026-07-24 미국 동부시간 통관 적용을 규정합니다. 국가별 조건·면제·수송 중 예외는 원문 확인 대상입니다.',dockets:['USTR-2026-0265','USTR-2026-0266'],
  investigation:[step('조사 개시','confirmed',forced,'2026-03-12'),step('행위 판정','confirmed',forcedAction,'2026-06-02')],measures:[step('조치 공고','confirmed',forcedAction,'2026-07-28'),step('통관 적용일','confirmed',forcedAction,'2026-07-24')],events:[event('2026-03-12','60개 조사 개시',forced),event('2026-06-02','행위 판정·조치안',forced),event('2026-07-28','조치 공고 · 적용일 7월 24일과 구분',forcedAction)],deadlines:[],documents:[doc('공식 사건 목록',forced,'2026-07-28'),doc('2026-15181 · 조치·적용일·국가별 부속서',forcedAction,'2026-07-28')],limits:['UFLPA나 CBP의 개별 화물 억류 판정과 다른 USTR 301조 사건입니다.','발행일·발효일·면제·국가별 세율을 분리해야 합니다.']},
 {id:'china-semiconductors',title:'중국 반도체 산업 지배 전략',economies:'중국',sectors:['반도체','자동차','전력','방산'],group:'action',status:'조치 결정 · 후속 세율 발표 예정',updated:'2025-12-29',initiated:'2024-12-23',url:semis,
  summary:'중국의 반도체 산업 지배 전략과 관련된 비시장 관행 및 미국 산업 영향을 조사한 사건입니다.',finding:'행위 판정과 조치 공고를 확인했습니다.',action:'이 사건 조치는 2025-12-23 발효로 공고됐습니다. 2027-06-23 이후 세율 변경과 사전 발표가 예정돼 있으며 다른 반도체 관세와 구분합니다.',dockets:['USTR-2024-0024'],
  investigation:[step('조사 개시','confirmed',semis,'2024-12-23'),step('공청회','confirmed',semis,'2025-03-11'),step('행위 판정','confirmed',semisAction,'2025-12-29')],measures:[step('조치 공고','confirmed',semisAction,'2025-12-29'),step('조치 발효일','confirmed',semisAction,'2025-12-23'),step('후속 세율 변경','scheduled',semisAction,'2027-06-23')],events:[event('2024-12-23','조사 개시',semis),event('2025-12-29','조치 공고',semisAction)],deadlines:[{date:'2027-06-23',label:'공고상 후속 세율 변경 예정 · 변경 최소 30일 전 발표 확인 필요',source:semisAction}],documents:[doc('공식 사건 목록',semis,'2025-12-29'),doc('2025-23912 · 조치·발효·후속 일정',semisAction,'2025-12-29')],limits:['이 사건의 최초 세율만으로 중국산 반도체의 총 관세가 0%라고 판단하지 않습니다.']},
 {id:'nicaragua-rights',title:'니카라과 노동·인권·법치',economies:'니카라과',sectors:['노동권','인권','법치','제조업'],group:'action',status:'시행 공고 · 단계적 변경 일정',updated:'2025-12-29',initiated:'2024-12-10',url:nicaragua,
  summary:'니카라과의 노동권·인권·법치 관련 관행을 다루는 조사입니다.',finding:'조치 결정 및 시행 공고를 확인했습니다.',action:'2026-01-01 시행 및 이후 연도별 변경 일정이 공고됐습니다. CAFTA-DR 원산지 기준을 충족하지 않는 대상 제품 범위를 확인해야 합니다.',dockets:[],
  investigation:[step('조사 개시','confirmed',nicaragua,'2024-12-10'),step('판정·조치 의견수렴','confirmed',nicaragua,'2025-10-23')],measures:[step('시행 공고','confirmed',nicAction,'2025-12-29'),step('시행일','confirmed',nicAction,'2026-01-01'),step('다음 연도 변경','scheduled',nicAction,'2027-01-01')],events:[event('2024-12-10','조사 개시',nicaragua),event('2025-12-29','시행 공고',nicAction)],deadlines:[{date:'2027-01-01',label:'공고된 단계적 세율 변경 예정 · 최신 변경 여부 확인 필요',source:nicAction}],documents:[doc('공식 사건 목록',nicaragua,'2025-12-29'),doc('2025-23892 · 시행·단계별 일정',nicAction,'2025-12-29')],limits:['국가 전체의 모든 제품에 같은 관세를 부여하지 않습니다.']},
 {id:'china-maritime',title:'중국 해운·물류·조선 지배 전략',economies:'중국',sectors:['조선','해운','물류','항만장비'],group:'suspended',status:'조치 추가 유예',updated:'2026-11-10',initiated:'2024-04-17',url:ships,
  summary:'중국의 해운·물류·조선 산업 지배 전략과 관련된 법·정책·관행을 조사한 사건입니다.',finding:'행위 판정 이후 조치와 변경·유예 공고가 이어졌습니다.',action:'공고는 2026-11-09부터 2027-01-09 오후 11:59 미국 동부시간까지 추가 유예를 규정합니다. 만료 이후 상태는 후속 공고로 확인해야 합니다.',dockets:[],
  investigation:[step('조사 개시','confirmed',ships,'2024-04-17'),step('행위 판정','confirmed',ships,'2025-01-16')],measures:[step('조치 결정','confirmed',ships,'2025-04-17'),step('추가 유예','suspended',shipsSuspend,'2026-11-09'),step('유예 이후 상태','unknown',null)],events:[event('2024-04-17','조사 개시',ships),event('2025-01-16','행위 판정·보고서',ships),event('2026-11-10','추가 유예 공고 · 적용일 11월 9일',shipsSuspend)],deadlines:[{date:'2027-01-10',label:'유예 종료 경계 · 1월 9일 23:59 미국 동부시간까지 · 재개·연장은 별도 확인',source:shipsSuspend}],documents:[doc('공식 사건 목록',ships,'2026-11-06'),doc('추가 유예 공고',shipsSuspend,'2026-11-10')],limits:['유예는 조사 판정의 취소나 영구 폐지가 아닙니다.']},
];
export function listInvestigations(filter='tracking'){
  return INVESTIGATIONS.filter(c=>filter==='all'||(filter==='measures'?c.group!=='tracking':c.group==='tracking')).sort((a,b)=>b.updated.localeCompare(a.updated)||a.id.localeCompare(b.id));
}
export function investigation(id){return INVESTIGATIONS.find(c=>c.id===id)||null;}
export function upcoming(c,asOf=CHECKED_ON){return c.deadlines.filter(d=>d.date>=asOf).sort((a,b)=>a.date.localeCompare(b.date));}
