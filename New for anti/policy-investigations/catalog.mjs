// Reviewed public-source snapshot. A deadline never changes an official stage.
export const CHECKED_ON='2026-12-02';
export const INDEX_CHECKED_ON='2026-12-03';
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
// History is a coverage bucket, never a declaration that an action has ended.
// Null dates for petitions are deliberate: presence in the index is not initiation.
const historical=({id,title,economies,sectors,initiated,updated,url,status,summary,finding,action,investigation:steps,measures,events,documents,aliases=[],dockets=[]})=>({
 id,title,economies,sectors,initiated,updated,url,status,summary,finding,action,
 group:'history',checkedOn:INDEX_CHECKED_ON,aliases,dockets,investigation:steps,measures,events,documents,deadlines:[],
 limits:['과거 개시 사건은 종결 사건과 같은 뜻이 아닙니다. 수록 이력 이후 최신 변경과 현재 적용 여부는 별도 확인 대상입니다.']
});
const currency=topic('section-301-vietnam-currency'),timber=topic('section-301-vietnam-timber');
const currencyNotice='https://ustr.gov/sites/default/files/files/Press/Releases/Vietnam_Currency_301_Notice_FRN.pdf';
const timberAgreement='https://ustr.gov/about-us/policy-offices/press-office/press-releases/2021/october/ustr-announces-agreement-between-united-states-and-vietnam-resolve-timber-section-301-investigation';
const dst=topic('section-301-digital-services-taxes');
const aircraft='https://ustr.gov/issue-areas/enforcement/section-301-investigations/section-301-large-civil-aircraft';
const technology='https://ustr.gov/issue-areas/enforcement/section-301-investigations/section-301-china';
const beef='https://ustr.gov/issue-areas/enforcement/section-301-investigations/section-301-eu-beef';
const techInvestigation=technology+'/investigation';
const techInitiation='https://ustr.gov/sites/default/files/enforcement/301Investigations/FRN%20China301.pdf';
INVESTIGATIONS.push(
 historical({id:'vietnam-currency',title:'베트남 통화 가치평가',economies:'베트남',sectors:['환율','외환','통화'],initiated:'2020-10-02',updated:'2021-07-28',url:currency,status:'과거 합의·감시 공고 확인',aliases:['Vietnam Currency'],dockets:['USTR-2020-0037'],
  summary:'베트남의 통화 가치평가와 외환시장 개입에 관한 조사 이력입니다.',finding:'2021년 1월 행위 판정과 7월 합의에 따른 조치 결정·감시 공고를 확인했습니다.',action:'2021년 공고 당시 추가 조치는 적절하지 않다고 결정하고 이행 감시를 규정했습니다. 현재 상태로 자동 연장해 해석하지 않습니다.',
  investigation:[step('조사 개시','confirmed',currency,'2020-10-02'),step('행위 판정','confirmed',currencyNotice,'2021-01-15')],measures:[step('조치 불요·이행 감시 공고','confirmed',currencyNotice,'2021-07-28'),step('현재 후속 상태','unknown',null)],events:[event('2020-10-02','조사 개시',currency),event('2021-07-28','합의에 따른 조치 결정·감시 공고',currencyNotice)],documents:[doc('조사·보고서 이력',currency,'2021-07-28'),doc('조치 결정·지속 감시 공고',currencyNotice,'2021-07-28')]}),
 historical({id:'vietnam-timber',title:'베트남 불법 목재 수입·사용',economies:'베트남',sectors:['목재','임업','환경','공급망'],initiated:'2020-10-02',updated:'2021-10-01',url:timber,status:'과거 합의·이행 감시 확인',aliases:['Vietnam Timber'],
  summary:'불법 벌채·거래 목재의 베트남 수입·사용에 관한 조사와 합의 이력입니다.',finding:'2021년 10월 합의가 조사 사안에 만족스러운 해결책을 제공한다는 USTR 발표를 확인했습니다.',action:'당시 무역조치 불요와 합의 이행 감시를 발표했습니다. 이후 변경은 별도 확인 대상입니다.',
  investigation:[step('조사 개시','confirmed',timber,'2020-10-02'),step('해결 합의 발표','confirmed',timberAgreement,'2021-10-01')],measures:[step('당시 조치 불요·감시','confirmed',timberAgreement,'2021-10-01'),step('현재 후속 상태','unknown',null)],events:[event('2020-10-02','조사 개시',timber),event('2021-10-01','목재 합의 발표',timberAgreement)],documents:[doc('개시·공청회·합의 원문',timber,'2021-10-01'),doc('합의·이행 감시 발표',timberAgreement,'2021-10-01')]}),
 historical({id:'digital-services-taxes',title:'디지털서비스세 · 11개 관할',economies:'프랑스·오스트리아·인도·이탈리아·스페인·영국·튀르키예·브라질·체코·EU·인도네시아',sectors:['디지털','서비스','조세'],initiated:'2019-07-10',updated:'2021-11-26',url:dst,status:'과거 국가별 종료·감시 이력',aliases:['Digital Services Taxes','DST','Turkey'],
  summary:'2019년 프랑스 및 2020년 다른 관할의 디지털서비스세 조사·조치 이력입니다.',finding:'공식 페이지에 관할별 판정·조치와 일부 조사 종료, 2021년 11월 조치 종료·추가 감시 공고가 수록돼 있습니다.',action:'국가별 조사 종료와 조치 종료를 구분합니다. 이 기록만으로 현재 모든 관할의 규제가 종료됐다고 판단하지 않습니다.',
  investigation:[step('목록상 최초 개시','confirmed',INDEX_URL,'2019-07-10'),step('다른 관할 조사 개시','confirmed',dst,'2020-06-05'),step('일부 조사 종료 기록','confirmed',dst,'2021-03-31')],measures:[step('국가별 조치 공고','confirmed',dst,'2021-06-07'),step('조치 종료·감시 이력','confirmed',dst,'2021-11-26'),step('현재 국가별 상태','unknown',null)],events:[event('2019-07-10','목록상 최초 개시 · 프랑스 개시 공고는 7월 16일',INDEX_URL),event('2020-06-05','다른 관할 조사 개시 공고',dst),event('2021-11-26','인도 조치 종료·추가 감시 공고',dst)],documents:[doc('관할별 개시·판정·종료·감시 공고 목록',dst,'2021-11-26')]}),
 historical({id:'eu-large-civil-aircraft',title:'EU 대형 민간항공기 보조금',economies:'EU·영국',sectors:['항공기','보조금','WTO'],initiated:'2019-04-12',updated:'2021-07-09',url:aircraft,status:'과거 조치·유예 이력',aliases:['Large Civil Aircraft','Airbus','에어버스'],
  summary:'대형 민간항공기 보조금 분쟁의 WTO 권리 집행 관련 301조 사건입니다.',finding:'개시·공청회·판정 및 조치 변경, 2021년 유예 공고 이력을 확인했습니다.',action:'2021년 유예 공고가 존재한다는 이력입니다. 현재까지 유예가 유지되는지는 별도 후속 공고 확인이 필요합니다.',
  investigation:[step('조사 개시 공고','confirmed',aircraft,'2019-04-12'),step('판정·조치 공고','confirmed',aircraft,'2019-10-09')],measures:[step('유예 공고 이력','confirmed',aircraft,'2021-07-09'),step('현재 유예·조치 상태','unknown',null)],events:[event('2019-04-12','조사 개시 공고',aircraft),event('2021-07-09','조치 유예 공고',aircraft)],documents:[doc('개시·조치·변경·유예 공고 목록',aircraft,'2021-07-09')]}),
 historical({id:'china-technology-transfer',title:'중국 기술이전·지식재산·혁신',economies:'중국',sectors:['기술이전','지식재산권','혁신','관세'],initiated:'2017-08-18',updated:'2018-11-20',url:technology,status:'과거 개시 · 관세·제외 절차 연결',aliases:['China Technology Transfer','Intellectual Property','Innovation'],dockets:['USTR-2017-0016'],
  summary:'중국 기술이전·지식재산권·혁신 정책 관련 조사와 후속 관세·제외 절차를 찾는 사건입니다.',finding:'개시 공고 본문은 2017-08-18 개시를 명시하며 목록의 8월 24일은 공고 발행일입니다. 2018년 보고서·추가 보고서와 후속 관세·제외절차 목록을 확인했습니다.',action:'과거 개시로 분류해도 현재 관세가 폐지됐다는 뜻이 아닙니다. 최신 HTS·관세·제외 기간은 연결된 후속 자료에서 별도 확인해야 합니다.',
  investigation:[step('조사 개시','confirmed',techInitiation,'2017-08-18'),step('보고서 게시','confirmed',techInvestigation,'2018-03-22')],measures:[step('판정·조치안 공고 이력','confirmed',techInvestigation,'2018-04-06'),step('현재 개별 품목 적용','unknown',null)],events:[event('2017-08-18','조사 개시 · 공고 발행 8월 24일',techInitiation),event('2018-03-22','조사 보고서 게시',techInvestigation),event('2018-11-20','추가 보고서 게시',techInvestigation)],documents:[doc('조사 개시 공고',techInitiation,'2017-08-24'),doc('보고서·추가 보고서 목록',techInvestigation,'2018-11-20'),doc('후속 관세조치·제외절차 목록','https://ustr.gov/issue-areas/enforcement/section-301-investigations/tariff-actions',null)]}),
 historical({id:'eu-beef',title:'EU 쇠고기 분쟁',economies:'EU',sectors:['쇠고기','축산','농업','WTO'],initiated:'1999-03-25',updated:'2019-12-13',url:beef,status:'과거 조치 재개하지 않기로 결정',aliases:['EU Beef'],
  summary:'EU 쇠고기 분쟁과 관련된 조치 재개 검토 이력입니다.',finding:'공식 목록의 1999년 개시 및 2016~2017년 재개 검토, 2019년 재개하지 않는다는 결정 공고를 확인했습니다.',action:'2019년 당시의 불재개 결정 이력입니다. 모든 쇠고기 관세·검역 규제의 면제를 의미하지 않습니다.',
  investigation:[step('공식 목록상 개시','confirmed',INDEX_URL,'1999-03-25'),step('조치 재개 의견수렴','confirmed',beef,'2016-12-28')],measures:[step('불재개 결정 공고','confirmed',beef,'2019-12-13'),step('현재 별도 규제','unknown',null)],events:[event('1999-03-25','공식 목록상 개시',INDEX_URL),event('2019-12-13','조치 재개하지 않는다는 결정',beef)],documents:[doc('재개 검토·불재개 결정 공고 목록',beef,'2019-12-13')]})
);
for (const [id,title,economies,slug,withdrawn,aliases] of [
 ['korea-coupang-petition','한국 쿠팡 관련 청원','한국','section-301-koreas-acts-policies-and-practices-concerning-coupang-petition',false,['Korea','Coupang']],
 ['mexico-seasonal-produce-petition','멕시코 계절성·부패성 농산물 청원','멕시코','section-301-seasonal-and-perishable-agricultural-products-petition',false,['Mexico','Seasonal','Perishable Agricultural Products']],
 ['china-fentanyl-petition','중국 불법 펜타닐 청원','중국','section-301-china-illicit-fentanyl-petition',true,['China Illicit Fentanyl']]
]) {
 const url=topic(slug);
 INVESTIGATIONS.push({id,title,economies,sectors:id.startsWith('korea')?['전자상거래','디지털']:id.startsWith('mexico')?['농업','신선식품']:['펜타닐','화학'],aliases,
  group:'petitions',status:withdrawn?'공식 목록상 철회':'청원 자료 · 조사 개시 미확인',checkedOn:INDEX_CHECKED_ON,initiated:null,updated:null,url,dockets:[],deadlines:[],
  summary:`${economies} 관련 301조 청원 자료입니다. 청원과 USTR의 조사 개시는 서로 다릅니다.`,
  finding:withdrawn?'공식 사건 목록은 이 항목을 철회로 표시하며 개별 페이지는 청원·첨부자료를 제공합니다.':'공식 페이지는 청원·첨부자료를 제공합니다. 이 자료의 존재만으로 조사 개시를 확정하지 않습니다.',
  action:'청원인의 주장은 USTR의 행위 판정이 아닙니다. 확정 관세나 현재 진행 중 조사로 합산하지 않습니다.',
  investigation:[step(withdrawn?'목록상 철회 표기':'청원 자료 수록','confirmed',withdrawn?INDEX_URL:url),step('조사 개시','unknown',null)],measures:[step('판정·조치','unknown',null)],events:[],documents:[doc('공식 청원·첨부자료',url,null),...(withdrawn?[doc('철회 표기 · 공식 사건 목록',INDEX_URL,null)]:[])],
  limits:['개시일·제출일·철회일을 확인하지 못해 비워 둡니다. 확인일을 사건 발생일로 사용하지 않습니다.']});
}
export function listInvestigations(filter='tracking'){
  return INVESTIGATIONS.filter(c=>filter==='all'||(filter==='measures'?['action','suspended'].includes(c.group):c.group===filter)).sort((a,b)=>(b.updated||'').localeCompare(a.updated||'')||a.id.localeCompare(b.id));
}
const normalize=value=>String(value??'').normalize('NFKC').toLocaleLowerCase();
export function matchesQuery(c,query=''){
 const terms=normalize(query).split(/[\s,，]+/).filter(Boolean);
 const fields=[c.id,c.title,c.economies,c.summary,c.status,c.finding,c.action,...c.sectors,...c.dockets,...(c.aliases||[]),...(c.countries||[]).map(x=>x.name)];
 const text=normalize(fields.join(' '));
 return terms.every(term=>text.includes(term));
}
export function investigation(id){return INVESTIGATIONS.find(c=>c.id===id)||null;}
export function upcoming(c,asOf=CHECKED_ON){return c.deadlines.filter(d=>d.date>=asOf).sort((a,b)=>a.date.localeCompare(b.date));}
