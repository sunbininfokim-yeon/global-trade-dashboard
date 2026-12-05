import {capacityNotice, capacityPublished, capacityIssue, capacitySchedule, forcedLaborAction as forcedAction, forcedLaborEffective, forcedLaborCountries, govInfoPdf} from './country-notices.mjs?v=2';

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
const excessPublicInspection='https://www.federalregister.gov/public-inspection/2026/12/02';
// USTR case page pairs each 2026-11-25 report with its proposed action.
const capacityCountries = [
  ["중국", "https://ustr.gov/sites/default/files/files/Press/Releases/2026/SECP%20301%20China%20report.pdf", "https://ustr.gov/sites/default/files/files/Press/Releases/2026/China%20FRN.pdf"],
  ["EU", "https://ustr.gov/sites/default/files/files/Press/Releases/2026/USTR%20Report%20in%20Section%20301%20Investigation%20of%20Structural%20Excess%20Capacity%20and%20Production%20in%20the%20EU.pdf", "https://ustr.gov/sites/default/files/files/Press/Releases/EU%20FRN.pdf"],
  ["싱가포르", "https://ustr.gov/sites/default/files/files/Press/Releases/2026/Singapore_Section%20301_Structural%20Excess%20Capacity%20and%20Production.pdf", "https://ustr.gov/sites/default/files/files/Press/Releases/2026/Singapore%20FRN%20Signed%2011.2025.pdf"],
  ["스위스", "https://ustr.gov/sites/default/files/files/Press/Releases/2026/Switzerland%20Report.pdf", "https://ustr.gov/sites/default/files/files/Press/Releases/Switzerland%20FRN.pdf"],
  ["노르웨이"],
  ["인도네시아", "https://ustr.gov/sites/default/files/files/Press/Releases/2026/301%20SECP%20Report%20Indonesia%20Final.pdf", "https://ustr.gov/sites/default/files/files/Press/Releases/Indonesia%20FRN.pdf"],
  ["말레이시아", "https://ustr.gov/sites/default/files/files/Press/Releases/2026/301SECP%20Report%20Malaysia%2011.25.2026.pdf", "https://ustr.gov/sites/default/files/files/Press/Releases/2026/Malaysia%20FRN.pdf"],
  ["캄보디아", "https://ustr.gov/sites/default/files/files/Press/Releases/2026/USTR%20Report%20in%20the%20Section%20301%20Investigation%20Acts%20Policies%20and%20Practices%20of%20Cambodia%20Relating%20to%20Structural%20Excess%20Capacity%20and%20Production%20in%20Manufacturing%20Sectors.pdf", "https://ustr.gov/sites/default/files/files/Press/Releases/Cambodia%20FRN.pdf"],
  ["태국", "https://ustr.gov/sites/default/files/files/Press/Releases/2026/Thailand%20Report%20Full.pdf", "https://ustr.gov/sites/default/files/files/Press/Releases/2026/Thailand%20FRN.pdf"],
  ["한국", "https://ustr.gov/sites/default/files/files/Press/Releases/2026/301%20SECP%20Korea%20Report%2011.25.2026.pdf", "https://ustr.gov/sites/default/files/files/Press/Releases/Korea%20FRN.pdf"],
  ["베트남", "https://ustr.gov/sites/default/files/files/Press/Releases/2026/301%20SECP%20Report%20Vietnam%20Final.pdf", "https://ustr.gov/sites/default/files/files/Press/Releases/2026/Vietnam%20FRN%20Final%20Signed.pdf"],
  ["대만", "https://ustr.gov/sites/default/files/files/Press/Releases/2026/Taiwan%20301%20Report.pdf", "https://ustr.gov/sites/default/files/files/Press/Releases/2026/Taiwan%20FRN.pdf"],
  ["방글라데시", "https://ustr.gov/sites/default/files/files/Press/Releases/2026/Bangladesh%20Report.pdf", "https://ustr.gov/sites/default/files/files/Press/Releases/2026/Bangladesh%20FRN.pdf"],
  ["멕시코"],
  ["일본", "https://ustr.gov/sites/default/files/files/Press/Releases/2026/Japan_Section%20301_Structural%20Excess%20Capacity%20and%20Production.pdf", "https://ustr.gov/sites/default/files/files/Press/Releases/Japan%20FRN.pdf"],
  ["인도", "https://ustr.gov/sites/default/files/files/Press/Releases/2026/USTR%20Report%20Sec.%20301%20Investigation%20Acts%20Policies%20Practices%20INDIA%20relating%20to%20Struc%20Excess%20Cap%20and%20Prod%20in%20Mfr%20Sectors.pdf", "https://ustr.gov/sites/default/files/files/Press/Releases/2026/India%20FRN.pdf"],
].map(([name, report, proposal]) => {
  const filing = capacityNotice(name);
  return {
    name,
    state: filing ? '조치안 관보 발행' : '판정 미확인',
    report,
    proposal,
    filing,
  };
});
const korea = capacityCountries.find(country => country.name === '한국').filing.url;
const chinaCapacity = capacityCountries.find(country => country.name === '중국').filing.url;
const release='https://www.ustr.gov/about/policy-offices/press-office/press-releases/2026/november/ustr-makes-determinations-and-proposes-actions-14-section-301-investigations-relating-structural';
const brazil=topic('section-301-brazils-acts-policies-and-practices-related-digital-trade-and-electronic-payment');
const brazilAction='https://www.govinfo.gov/content/pkg/FR-2026-07-20/html/2026-14542.htm';
const brazilProposal='https://ustr.gov/sites/default/files/files/Press/Releases/2026/Brazil%20301%20Modification%20FRN.pdf';
const brazilModificationNotice='https://www.govinfo.gov/content/pkg/FR-2026-11-30/html/2026-24231.htm';
const forced=topic('section-301-failure-impose-and-effectively-enforce-prohibition-importation-goods-produced-forced');
const forcedPdf = govInfoPdf('2026-07-28', '2026-15181');
const ships=topic('section-301-china-targeting-maritime-logistics-and-shipbuilding-sectors-dominance');
const shipsSuspensionProposal='https://www.govinfo.gov/content/pkg/FR-2026-10-26/html/2026-21755.htm';
const shipsSuspend='https://www.govinfo.gov/content/pkg/FR-2026-11-10/html/2026-22867.htm';
const semis=topic('section-301-chinas-targeting-semiconductor-industry-dominance');
const semisAction='https://www.govinfo.gov/content/pkg/FR-2025-12-29/html/2025-23912.htm';
const nicaragua=topic('section-301-nicaragua-labor-rights-human-rights-and-rule-law');
const nicAction='https://www.govinfo.gov/content/pkg/FR-2025-12-29/html/2025-23892.htm';
const germany=topic('section-301-germanys-persistent-underpayment-innovative-pharmaceutical-products');
const vietnam=topic('section-301-investigation-vietnams-acts-policies-and-practices-related-intellectual-property');
const vietnamExtension='https://www.govinfo.gov/content/pkg/FR-2026-11-10/html/2026-22868.htm';
const phase=topic('section-301-chinas-implementation-commitments-under-phase-one-agreement');
const phaseAgreement='https://ustr.gov/phase-one';
export const INVESTIGATIONS=[
 {id:'structural-excess-capacity',title:'제조업 구조적 과잉생산',economies:'한국·중국·EU·일본 등 16개 경제체',sectors:['제조업','자동차','반도체','석유화학'],group:'tracking',status:'조치안 관보 발행 · 의견수렴',updated:capacityPublished,initiated:'2026-03-11',
  summary:'산업정책·금융지원 등이 제조업의 구조적 과잉생산을 유발하고 미국 통상에 부담을 주는지 조사한 사건군입니다.',
  finding:'14개 경제체에 대한 행위 판정과 국가별 조치안 발표를 확인했습니다. 멕시코·노르웨이는 같은 발표에서 판정하지 않았다고 명시했습니다.',
  action:'한국 조치안은 최혜국(MFN) 세율과 기존 301조 관세를 공제해 최대 15%를 검토합니다. 협의·기존 약속이 불충분하다고 판단할 경우 검토하는 대안은 기존 301조 관세를 공제한 최대 25%입니다. 232조가 적용되는 일부 품목과 부속서 품목에 대한 예외안이 있으며, 최종 세율과 발효일은 미확인입니다.',url:excess,
  dockets:['USTR-2026-0067','USTR-2026-0068'],
  investigation:[step('조사 개시','confirmed',excess,'2026-03-11'),step('조사 공청회','confirmed',excess,'2026-05-05'),step('행위 판정 · 14/16','partial',release,'2026-11-25')],
  measures:[step('국가별 조치안','confirmed',excess,'2026-11-25'),step('14개 조치안 관보 발행','confirmed',capacityIssue,capacityPublished),step('조치안 공청회 시작','scheduled',korea,capacitySchedule.hearingStarts),step('최종 조치','unknown',null),step('발효','unknown',null)],
  events:[event('2026-03-11','16개 경제체 조사 개시',excess),event('2026-05-05','5월 5~8일 조사 공청회',excess),event('2026-11-25','14개 경제체 행위 판정·조치안 발표',release),event('2026-12-02','14개 조치안 연방관보 사전 공개',excessPublicInspection),event(capacityPublished,'14개 조치안 연방관보 발행',capacityIssue)],
  deadlines:[{date:capacitySchedule.commentsBy,label:'14개 경제체 조치안 의견 제출·공청회 참가 신청 기한',source:capacityIssue},{date:capacitySchedule.hearingStarts,label:'조치안 공청회 시작 예정 · 오전 10시 미국 동부시간',source:capacityIssue}],
  countries:capacityCountries,countryContext:'14개 조치안 발행 · 경제체별 제안 내용과 의견 제출 도켓',checkedOn:'2026-12-04',
  pdfWatch:capacityCountries.filter(country=>['한국','중국','일본','베트남'].includes(country.name)).map(country=>country.filing.pdf),
  documents:[doc('공식 사건 목록·국가별 보고서·조치안',excess,'2026-11-25'),doc('14개 경제체 판정 발표',release,'2026-11-25'),doc('14개 조치안 · 12월 3일 연방관보 발행본',capacityIssue,capacityPublished),doc('2026-24555 · 한국 조치안과 품목 부속서',korea,capacityPublished)],
  limits:['공통 날짜는 국가별 모든 절차의 완료를 뜻하지 않습니다. 국가별 조치안·일정·부속서 확인이 필요합니다.','공청회 참가 신청과 의견 제출은 서로 다른 도켓입니다.','확정 세율이나 시행 관세로 계산기에 자동 반영하지 않습니다.']},
 {id:'brazil-trade-practices',title:'브라질 디지털·통상 관행',economies:'브라질',sectors:['디지털','전자결제','지식재산권','에탄올','설탕','항공기'],group:'tracking',status:'기존 조치 변경안 의견수렴',updated:'2026-11-30',checkedOn:INDEX_CHECKED_ON,initiated:'2025-07-15',url:brazil,
  summary:'디지털 무역·전자결제·관세·지식재산권·에탄올 시장 접근·불법 산림훼손 등 브라질의 관행을 다루는 사건입니다.',
  finding:'7월 공고는 부속서 예외를 제외한 브라질산 대상품에 25% 추가관세를 규정했고, 적용일은 7월 22일입니다.',action:'11월 변경안은 고율 구간으로 수입되는 대상 설탕에 원산지 공통 종량세를 제안합니다. 브라질산 대상 설탕에는 기존 25%를 대체하는 구조입니다. 브라질산 완성 항공기의 기존 예외에는 10% 종가세 적용을 제안했습니다. 변경안의 최종 확정·시행은 미확인입니다.',dockets:['USTR-2026-0628','USTR-2026-0629'],
  investigation:[step('조사 개시','confirmed',brazil,'2025-07-15'),step('행위 판정','confirmed',brazilAction,'2026-06-01')],
  measures:[step('기존 조치 공고','confirmed',brazilAction,'2026-07-20'),step('기존 조치 적용일','confirmed',brazilAction,'2026-07-22'),step('변경안 발표','confirmed',brazilProposal,'2026-11-25'),step('변경안 공청회','scheduled',brazilModificationNotice,'2027-01-14'),step('변경 최종 확정','unknown',null)],
  events:[event('2025-07-15','조사 개시',brazil),event('2026-06-01','행위 판정',brazilAction),event('2026-07-20','기존 조치 연방관보 발행 · 2026-14542',brazilAction),event('2026-07-22','기존 조치 통관 적용',brazilAction),event('2026-11-25','설탕·완성 항공기 관련 변경안 발표',brazilProposal),event('2026-11-27','공고상 의견 접수 개시일',brazilModificationNotice),event('2026-11-30','변경안 연방관보 발행 · 2026-24231',brazilModificationNotice)],
  deadlines:[{date:'2026-12-07',label:'변경안 공청회 참가 신청 기한',source:brazilModificationNotice},{date:'2026-12-30',label:'변경안 서면의견 기한',source:brazilModificationNotice},{date:'2027-01-14',label:'변경안 공청회 예정 · 필요시 다음 날 계속',source:brazilModificationNotice}],
  documents:[doc('공식 사건 목록',brazil,'2026-11-25'),doc('2026-14542 · 기존 조치 및 예외 부속서',brazilAction,'2026-07-20'),doc('USTR 변경안 발표 자료',brazilProposal,'2026-11-25'),doc('2026-24231 · 연방관보 변경안·일정·부속서',brazilModificationNotice,'2026-11-30')],limits:['설탕의 종량세와 항공기의 종가세는 단위가 다릅니다. 이 화면은 세액을 계산하지 않습니다.']},
 {id:'germany-pharmaceuticals',title:'독일 혁신 의약품 보상',economies:'독일',sectors:['의약품','보건'],group:'tracking',status:'공청회 확인 · 후속 판정 미확인',updated:'2026-09-22',initiated:'2026-06-18',url:germany,
  summary:'혁신 의약품에 대한 독일의 보상·가격 정책이 미국 통상에 미치는 영향을 조사하는 사건입니다.',finding:'공식 목록에서 조사 개시와 9월 공청회 기록을 확인했습니다.',action:'검토한 사건 페이지에서 이후 최종 판정·조치를 확정하지 못했습니다.',dockets:[],
  investigation:[step('조사 개시','confirmed',germany,'2026-06-18'),step('공청회 기록','confirmed',germany,'2026-09-22'),step('행위 판정','unknown',null)],measures:[step('조치안','unknown',null),step('최종 조치','unknown',null)],
  events:[event('2026-06-18','조사 개시 공고',germany),event('2026-09-22','공청회 속기록·패널 일정',germany)],deadlines:[],documents:[doc('조사 개시·공청회 기록·의견 도켓',germany,'2026-09-22')],limits:['공청회 기록 확인은 최종 판정이나 관세 부과 확인과 다릅니다.']},
 {id:'vietnam-ip',title:'베트남 지식재산권 보호·집행',economies:'베트남',sectors:['지식재산권','디지털','제조업'],group:'tracking',status:'조사 기간 연장 · 후속 판정 미확인',updated:'2026-11-10',initiated:'2026-05-29',url:vietnam,checkedOn:'2026-12-04',
  summary:'베트남의 지식재산권 보호·집행 관련 법·정책·관행을 다루는 조사입니다.',finding:'USTR은 쟁점이 복잡하다는 이유로 조사 기간을 3개월 연장했습니다. 연장 효력일은 11월 3일이고 연방관보 발행일은 11월 10일입니다.',action:'공고상 행위 판정과 조치 여부의 결정 기한은 2027년 2월 28일입니다.',dockets:[],
  investigation:[step('조사 개시','confirmed',vietnam,'2026-05-29'),step('조사 기간 연장','confirmed',vietnamExtension,'2026-11-03'),step('행위 판정','unknown',null)],
  measures:[step('조치안','unknown',null),step('최종 조치','unknown',null)],
  events:[event('2026-05-29','조사 개시·의견 도켓 공개',vietnam),event('2026-11-03','조사 연장 효력',vietnamExtension),event('2026-11-10','조사 연장 공고 발행',vietnamExtension)],
  deadlines:[{date:'2027-02-28',label:'행위 판정·조치 여부 결정 기한',source:vietnamExtension}],
  documents:[doc('개시 공고·의견 도켓',vietnam,'2026-05-29'),doc('2026-22868 · 조사 연장 결정',vietnamExtension,'2026-11-10')],limits:['공고가 정한 결정 기한 이후에는 후속 판정과 조치 여부를 확인해야 합니다.']},
 {id:'china-phase-one',title:'중국 1단계 무역합의 이행',economies:'중국',sectors:['합의 이행','시장 접근','지식재산권'],group:'tracking',status:'공청회 기록 · 최신 결과 재확인 필요',updated:'2025-12-16',initiated:'2025-10-24',url:phase,
  aliases:['Phase One','트럼프 1기 합의'],checkedOn:INDEX_CHECKED_ON,
  summary:'2020년 1월 서명한 미·중 1단계 무역합의 약속의 중국 이행 여부를 조사하는 사건입니다.',finding:'공식 조사 목록은 2025-10-24 개시, 개별 페이지는 10월 28일 개시 공고와 12월 공청회 기록을 제공합니다.',action:'현재 확인한 사건 페이지에 근거한 이력입니다. 최근 결과는 재확인이 필요합니다.',dockets:[],
  investigation:[step('조사 개시','confirmed',INDEX_URL,'2025-10-24'),step('공청회 기록','confirmed',phase,'2025-12-16'),step('최신 행위 판정','unknown',null)],measures:[step('후속 조치','unknown',null)],events:[event('2025-10-24','조사 개시 · 공고 게시 10월 28일',phase),event('2025-12-16','공청회 기록',phase)],deadlines:[],documents:[doc('2020년 미·중 1단계 무역합의 원문',phaseAgreement,'2020-01-15'),doc('개시 공고·공청회 기록',phase,'2025-12-16')],limits:['오래된 개시·공청회 기록을 현재 조사 진행 확정으로 소개하지 않습니다.']},
 {id:'forced-labor-import-ban',title:'강제노동 상품 수입금지 제도',economies:'한국·중국·EU 등 60개 경제체',sectors:['강제노동','공급망','섬유','제조업'],group:'action',status:'조치 공고·발효 확인',updated:'2026-07-28',initiated:'2026-03-12',url:forced,
  summary:'각 경제체가 강제노동 생산품의 수입금지를 도입하고 효과적으로 집행하는지에 관한 사건군입니다.',finding:'60개 조사에 대한 행위 판정과 조치 공고를 확인했습니다.',action:'2026-07-28 공고의 국가별 적용 방식은 추가관세 또는 MFN 세율과의 차액입니다. 통관 적용일은 2026-07-24 미국 동부시간이며, 부속서 품목과 특정 수송 중 화물에는 예외가 있습니다.',dockets:['USTR-2026-0265','USTR-2026-0266'],
  investigation:[step('조사 개시','confirmed',forced,'2026-03-12'),step('행위 판정','confirmed',forcedAction,'2026-06-02')],measures:[step('조치 공고','confirmed',forcedAction,'2026-07-28'),step('통관 적용일','confirmed',forcedAction,forcedLaborEffective)],events:[event('2026-03-12','60개 조사 개시',forced),event('2026-06-02','행위 판정·조치안',forced),event('2026-07-28','조치 공고 · 적용일 7월 24일과 구분',forcedAction)],
  countries:forcedLaborCountries,countryContext:'7월 28일 공고 기준 · 경제체별 적용 방식과 품목 예외',checkedOn:'2026-12-04',tariffSource:forcedAction,
  tariffPdf:forcedPdf,pdfWatch:[forcedPdf],
  deadlines:[],documents:[doc('공식 사건 목록',forced,'2026-07-28'),doc('2026-15181 · 조치·적용일·국가별 부속서',forcedAction,'2026-07-28')],limits:['UFLPA에 따른 개별 화물 억류 여부는 CBP 자료에서 확인합니다.','발행일, 통관 적용일, 품목 예외와 후속 변경은 각각 원문을 확인하세요.']},
 {id:'china-semiconductors',title:'중국 반도체 산업 지배 전략',economies:'중국',sectors:['반도체','자동차','전력','방산'],group:'action',status:'조치 결정 · 후속 세율 발표 예정',updated:'2025-12-29',initiated:'2024-12-23',url:semis,
  summary:'중국의 반도체 산업 지배 전략과 관련된 비시장 관행 및 미국 산업 영향을 조사한 사건입니다.',finding:'행위 판정과 조치 공고를 확인했습니다.',action:'이 사건 조치는 2025-12-23 발효로 공고됐습니다. 2027-06-23 이후 세율 변경과 사전 발표가 예정돼 있으며 다른 반도체 관세와 구분합니다.',dockets:['USTR-2024-0024'],
  investigation:[step('조사 개시','confirmed',semis,'2024-12-23'),step('공청회','confirmed',semis,'2025-03-11'),step('행위 판정','confirmed',semisAction,'2025-12-29')],measures:[step('조치 공고','confirmed',semisAction,'2025-12-29'),step('조치 발효일','confirmed',semisAction,'2025-12-23'),step('후속 세율 변경','scheduled',semisAction,'2027-06-23')],events:[event('2024-12-23','조사 개시',semis),event('2025-12-29','조치 공고',semisAction)],deadlines:[{date:'2027-06-23',label:'공고상 후속 세율 변경 예정 · 변경 최소 30일 전 발표 확인 필요',source:semisAction}],documents:[doc('공식 사건 목록',semis,'2025-12-29'),doc('2025-23912 · 조치·발효·후속 일정',semisAction,'2025-12-29')],limits:['이 사건의 최초 세율만으로 중국산 반도체의 총 관세가 0%라고 판단하지 않습니다.']},
 {id:'nicaragua-rights',title:'니카라과 노동·인권·법치',economies:'니카라과',sectors:['노동권','인권','법치','제조업'],group:'action',status:'시행 공고 · 단계적 변경 일정',updated:'2025-12-29',initiated:'2024-12-10',url:nicaragua,
  summary:'니카라과의 노동권·인권·법치 관련 관행을 다루는 조사입니다.',finding:'조치 결정 및 시행 공고를 확인했습니다.',action:'2026-01-01 시행 및 이후 연도별 변경 일정이 공고됐습니다. CAFTA-DR 원산지 기준을 충족하지 않는 대상 제품 범위를 확인해야 합니다.',dockets:[],
  investigation:[step('조사 개시','confirmed',nicaragua,'2024-12-10'),step('판정·조치 의견수렴','confirmed',nicaragua,'2025-10-23')],measures:[step('시행 공고','confirmed',nicAction,'2025-12-29'),step('시행일','confirmed',nicAction,'2026-01-01'),step('다음 연도 변경','scheduled',nicAction,'2027-01-01')],events:[event('2024-12-10','조사 개시',nicaragua),event('2025-12-29','시행 공고',nicAction)],deadlines:[{date:'2027-01-01',label:'공고된 단계적 세율 변경 예정 · 최신 변경 여부 확인 필요',source:nicAction}],documents:[doc('공식 사건 목록',nicaragua,'2025-12-29'),doc('2025-23892 · 시행·단계별 일정',nicAction,'2025-12-29')],limits:['국가 전체의 모든 제품에 같은 관세를 부여하지 않습니다.']},
 {id:'china-maritime',title:'중국 해운·물류·조선 지배 전략',economies:'중국',sectors:['조선','해운','물류','항만장비'],group:'suspended',status:'조치 추가 유예',updated:'2026-11-10',initiated:'2024-04-17',url:ships,
  summary:'중국의 해운·물류·조선 산업 지배 전략과 관련된 법·정책·관행을 조사한 사건입니다.',finding:'행위 판정 이후 조치와 변경·유예 공고가 이어졌습니다.',action:'공고는 2026-11-09부터 2027-01-09 오후 11:59 미국 동부시간까지 추가 유예를 규정합니다. 만료 이후 상태는 후속 공고로 확인해야 합니다.',dockets:['USTR-2026-0694'],
  investigation:[step('조사 개시','confirmed',ships,'2024-04-17'),step('행위 판정','confirmed',ships,'2025-01-16')],measures:[step('조치 결정','confirmed',ships,'2025-04-17'),step('추가 유예','suspended',shipsSuspend,'2026-11-09'),step('유예 이후 상태','unknown',null)],events:[event('2024-04-17','조사 개시',ships),event('2025-01-16','행위 판정·보고서',ships),event('2026-10-26','추가 유예 제안·의견수렴 공고',shipsSuspensionProposal),event('2026-11-10','추가 유예 공고 · 적용일 11월 9일',shipsSuspend)],
  deadlines:[{date:'2026-10-30',label:'추가 유예안 의견 제출 기한 · 17:00 미국 동부시간',source:shipsSuspensionProposal},{date:'2027-01-09',label:'추가 유예 마지막 날 · 23:59 미국 동부시간까지 · 재개·연장은 별도 확인',source:shipsSuspend}],
  documents:[doc('공식 사건 목록',ships,'2026-11-06'),doc('2026-21755 · 추가 유예안 의견수렴',shipsSuspensionProposal,'2026-10-26'),doc('2026-22867 · 추가 유예 공고',shipsSuspend,'2026-11-10')],limits:['유예는 조사 판정의 취소나 영구 폐지가 아닙니다.']},
];
// History is a coverage bucket, never a declaration that an action has ended.
// Null dates for petitions are deliberate: presence in the index is not initiation.
const historical=record=>({
 group:'history',checkedOn:INDEX_CHECKED_ON,aliases:[],dockets:[],deadlines:[], ...record,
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
const techFirstAction='https://www.govinfo.gov/content/pkg/FR-2018-06-20/html/2018-13248.htm';
const techFourYearReport='https://ustr.gov/about-us/policy-offices/press-office/press-releases/2024/may/us-trade-representative-katherine-tai-take-further-action-china-tariffs-after-releasing-statutory';
const techFourYearAction='https://www.govinfo.gov/content/pkg/FR-2024-09-18/html/2024-21217.htm';
const techExclusionExtension='https://www.govinfo.gov/content/pkg/FR-2026-11-10/html/2026-22925.htm';
const techTariffLists='https://ustr.gov/issue-areas/enforcement/section-301-investigations/tariff-actions';
const aircraftAction='https://www.govinfo.gov/content/pkg/FR-2019-10-09/html/2019-22056.htm';
const aircraftSuspension='https://www.govinfo.gov/content/pkg/FR-2021-07-09/html/2021-14550.htm';
const franceDstFinding='https://www.govinfo.gov/content/pkg/FR-2019-12-06/html/2019-26325.htm';
const franceDstAction='https://ustr.gov/sites/default/files/enforcement/301Investigations/France_Digital_Services_Tax_Notice_July_2020.pdf';
const franceDstSuspension='https://ustr.gov/about-us/policy-offices/press-office/press-releases/2021/january/suspension-tariff-action-france-digital-services-tax-investigation';
const dstInitiation='https://ustr.gov/about-us/policy-offices/press-office/press-releases/2021/june/ustr-announces-and-immediately-suspends-tariffs-section-301-digital-services-taxes-investigations';
const dstInvestigationTermination='https://www.govinfo.gov/content/pkg/FR-2021-03-31/html/2021-06612.htm';
const dstTermination='https://www.govinfo.gov/content/pkg/FR-2021-11-18/html/2021-25199.htm';
const dstTurkeyTermination='https://www.govinfo.gov/content/pkg/FR-2021-12-01/html/2021-26116.htm';
const dstIndiaTermination='https://www.govinfo.gov/content/pkg/FR-2021-12-02/html/2021-26198.htm';
const dstCountries = [
  ...['프랑스','오스트리아','이탈리아','스페인','영국'].map(name =>
    ({name,state:'미국 301조 조치 종료',date:'2021-11-18',source:dstTermination})),
  {name:'튀르키예',state:'미국 301조 조치 종료',date:'2021-11-28',source:dstTurkeyTermination},
  {name:'인도',state:'미국 301조 조치 종료',date:'2021-11-28',source:dstIndiaTermination},
  ...['브라질','체코','EU','인도네시아'].map(name =>
    ({name,state:'미국 301조 조사 종료',date:'2021-03-26',source:dstInvestigationTermination})),
];
const vietnamInitiation='https://ustr.gov/about-us/policy-offices/press-office/press-releases/2020/october/ustr-initiates-vietnam-section-301-investigation';
INVESTIGATIONS.push(
 historical({id:'vietnam-currency',title:'베트남 통화 가치평가',economies:'베트남',sectors:['환율','외환','통화'],initiated:'2020-10-02',updated:'2021-07-28',url:currency,status:'과거 합의·감시 공고 확인',aliases:['Vietnam Currency'],dockets:['USTR-2020-0037'],
  summary:'베트남의 통화 가치평가와 외환시장 개입에 관한 조사 이력입니다.',finding:'2021년 1월 행위 판정과 7월 합의에 따른 조치 결정·감시 공고를 확인했습니다.',action:'2021년 공고 당시 추가 조치는 적절하지 않다고 결정하고 이행 감시를 규정했습니다. 현재 상태로 자동 연장해 해석하지 않습니다.',
  investigation:[step('조사 개시','confirmed',currency,'2020-10-02'),step('행위 판정','confirmed',currencyNotice,'2021-01-15')],measures:[step('조치 불요·이행 감시 공고','confirmed',currencyNotice,'2021-07-28'),step('현재 후속 상태','unknown',null)],events:[event('2020-10-02','조사 개시',vietnamInitiation),
    event('2021-01-15','통화 평가 관행에 대한 행위 판정',currencyNotice),
    event('2021-07-19','미 재무부와 베트남 중앙은행 합의 발표',currencyNotice),
    event('2021-07-28','합의에 따른 조치 결정·감시 공고',currencyNotice)],documents:[doc('조사·보고서 이력',currency,'2021-07-28'),doc('조치 결정·지속 감시 공고',currencyNotice,'2021-07-28')]}),
 historical({id:'vietnam-timber',title:'베트남 불법 목재 수입·사용',economies:'베트남',sectors:['목재','임업','환경','공급망'],initiated:'2020-10-02',updated:'2021-10-01',url:timber,status:'과거 합의·이행 감시 확인',aliases:['Vietnam Timber'],
  summary:'불법 벌채·거래 목재의 베트남 수입·사용에 관한 조사와 합의 이력입니다.',finding:'2021년 10월 합의가 조사 사안에 만족스러운 해결책을 제공한다는 USTR 발표를 확인했습니다.',action:'당시 무역조치 불요와 합의 이행 감시를 발표했습니다. 이후 변경은 별도 확인 대상입니다.',
  investigation:[step('조사 개시','confirmed',timber,'2020-10-02'),step('해결 합의 발표','confirmed',timberAgreement,'2021-10-01')],measures:[step('당시 조치 불요·감시','confirmed',timberAgreement,'2021-10-01'),step('현재 후속 상태','unknown',null)],events:[event('2020-10-02','조사 개시',vietnamInitiation),
    event('2021-10-01','불법 목재 대응 합의·이행 감시 발표',timberAgreement)],documents:[doc('개시·공청회·합의 원문',timber,'2021-10-01'),doc('합의·이행 감시 발표',timberAgreement,'2021-10-01')]}),
 historical({id:'digital-services-taxes',title:'디지털서비스세 · 11개 관할',economies:'프랑스·오스트리아·인도·이탈리아·스페인·영국·튀르키예·브라질·체코·EU·인도네시아',sectors:['디지털','서비스','조세'],initiated:'2019-07-10',updated:'2021-12-02',url:dst,status:'과거 국가별 종료·감시 이력',aliases:['Digital Services Taxes','DST','Turkey','디지털 서비스세'],dockets:['USTR-2019-0009'],
  summary:'2019년 프랑스 및 2020년 다른 관할의 디지털서비스세 조사·조치 이력입니다.',finding:'브라질·체코·EU·인도네시아는 조사 기간에 세금을 채택하거나 시행하지 않아 2021년 3월 조사가 종료됐습니다.',action:'프랑스와 나머지 6개국은 유예했던 미국 추가관세 조치를 2021년 11월 종료했습니다. 관할별 디지털서비스세의 현행 여부는 별도 확인 대상입니다.',
  countries:dstCountries,countryContext:'미국 301조 조사 또는 조치가 종료된 날 · 2021년 공고 기준',
  investigation:[
    step('프랑스 최초 개시', 'confirmed', INDEX_URL, '2019-07-10'),
    step('프랑스 행위 판정 공고', 'confirmed', franceDstFinding, '2019-12-06'),
    step('나머지 10개 관할 조사 개시', 'confirmed', dstInitiation, '2020-06-02'),
    step('4개 관할 조사 종료', 'confirmed', dstInvestigationTermination, '2021-03-26'),
  ],
  measures:[
    step('프랑스 조치 공고', 'confirmed', franceDstAction, '2020-07-16'),
    step('프랑스 조치 유예 발표', 'confirmed', franceDstSuspension, '2021-01-07'),
    step('6개국 추가관세 발표 및 즉시 유예', 'confirmed', dstInitiation, '2021-06-02'),
    step('프랑스 등 5개국 조치 종료·감시', 'confirmed', dstTermination, '2021-11-18'),
    step('튀르키예·인도 조치 종료', 'confirmed', dstIndiaTermination, '2021-11-28'),
    step('현재 국가별 상태', 'unknown', null),
  ],
  events:[
    event('2019-07-10', '프랑스 조사 개시 · 공고 발행 7월 16일', INDEX_URL),
    event('2019-12-06', '프랑스 행위 판정·조치안 공고', franceDstFinding),
    event('2020-06-02', '나머지 10개 관할 조사 개시 · 공고 발행 6월 5일', dstInitiation),
    event('2020-07-16', '프랑스 조치 공고', franceDstAction),
    event('2021-01-07', '프랑스 조치 유예 발표', franceDstSuspension),
    event('2021-03-26', '브라질·체코·EU·인도네시아 조사 종료 · 공고 발행 3월 31일', dstInvestigationTermination),
    event('2021-06-02', '오스트리아 등 6개국 추가관세 발표 및 즉시 유예', dstInitiation),
    event('2021-11-18', '프랑스 등 5개국 조치 종료·감시 공고', dstTermination),
    event('2021-12-01', '튀르키예 조치 종료 관보 발행 · 종료일 11월 28일', dstTurkeyTermination),
    event('2021-12-02', '인도 조치 종료 관보 발행 · 종료일 11월 28일', dstIndiaTermination),
  ],
  documents:[
    doc('관할별 개시·판정·조치 목록', dst, '2021-11-26'),
    doc('2019-26325 · 프랑스 판정·조치안', franceDstFinding, '2019-12-06'),
    doc('프랑스 조치 공고', franceDstAction, '2020-07-16'),
    doc('2021-06612 · 4개 관할 조사 종료', dstInvestigationTermination, '2021-03-31'),
    doc('2021-25199 · 프랑스 등 조치 종료·감시', dstTermination, '2021-11-18'),
    doc('2021-26116 · 튀르키예 조치 종료·감시', dstTurkeyTermination, '2021-12-01'),
    doc('2021-26198 · 인도 조치 종료·감시', dstIndiaTermination, '2021-12-02'),
  ]}),
 historical({id:'eu-large-civil-aircraft',title:'EU 대형 민간항공기 보조금',economies:'EU·영국',sectors:['항공기','보조금','WTO'],initiated:'2019-04-12',updated:'2021-07-09',url:aircraft,status:'과거 조치·유예 이력',aliases:['Large Civil Aircraft','Airbus','에어버스'],dockets:['USTR-2019-0003'],
  summary:'대형 민간항공기 보조금 분쟁의 WTO 권리 집행 관련 301조 사건입니다.',finding:'개시·공청회·판정 및 조치 변경, 2021년 유예 공고 이력을 확인했습니다.',action:'2021년 유예 공고가 존재한다는 이력입니다. 현재까지 유예가 유지되는지는 별도 후속 공고 확인이 필요합니다.',
  investigation:[
    step('조사 개시 공고', 'confirmed', aircraft, '2019-04-12'),
    step('판정·조치 공고', 'confirmed', aircraftAction, '2019-10-09'),
  ],
  measures:[
    step('추가 관세 발효 이력', 'confirmed', aircraftAction, '2019-10-18'),
    step('5년 유예 공고 이력', 'confirmed', aircraftSuspension, '2021-07-09'),
    step('현재 유예·조치 상태', 'unknown', null),
  ],
  events:[
    event('2019-04-12', '조사 개시 공고', aircraft),
    event('2019-10-09', '판정·조치 연방관보 발행', aircraftAction),
    event('2019-10-18', '추가 관세 발효', aircraftAction),
    event('2021-07-04', '영국산 대상품 5년 유예 적용', aircraftSuspension),
    event('2021-07-09', '5년 유예 연방관보 발행', aircraftSuspension),
    event('2021-07-11', 'EU 회원국산 대상품 5년 유예 적용', aircraftSuspension),
  ],
  documents:[
    doc('개시·조치·변경·유예 공고 목록', aircraft, '2021-07-09'),
    doc('2019-22056 · 판정·조치 공고', aircraftAction, '2019-10-09'),
    doc('2021-14550 · EU·영국 유예 공고', aircraftSuspension, '2021-07-09'),
  ]}),
 historical({id:'china-technology-transfer',title:'중국 기술이전·지식재산·혁신',economies:'중국',sectors:['기술이전','지식재산권','혁신','관세'],initiated:'2017-08-18',updated:'2026-11-10',url:technology,status:'과거 개시 · 개별 관세 제외 178건 연장 공고',aliases:['China Technology Transfer','Intellectual Property','Innovation'],dockets:['USTR-2017-0016'],
  summary:'중국 기술이전·지식재산권·혁신 정책 관련 조사와 후속 관세·제외 절차를 찾는 사건입니다.',finding:'개시 공고 본문은 2017-08-18 개시를 명시하며 목록의 8월 24일은 공고 발행일입니다. 2018년 판정과 관세 발효, 2024년 4년 검토 결과에 따른 조치 변경 공고를 확인했습니다.',action:'2026년 11월 공고는 301조 추가관세 제외 178건을 2027년 1월 9일 미국 동부시간까지 연장했습니다. 대상은 부속서의 10자리 HTSUS 코드와 상품 설명을 모두 충족하는 제품입니다. 과거 개시는 관세가 폐지됐다는 뜻이 아닙니다.',
  deadlines:[{date:'2027-01-09',label:'관세 제외 178건 마지막 날 · 부속서의 통관 시각과 추가 연장 확인',source:techExclusionExtension}],
  investigation:[
    step('조사 개시', 'confirmed', techInitiation, '2017-08-18'),
    step('보고서 게시', 'confirmed', techInvestigation, '2018-03-22'),
    step('판정·조치안 공고', 'confirmed', techInvestigation, '2018-04-06'),
  ],
  measures:[
    step('첫 관세 목록 발효', 'confirmed', techFirstAction, '2018-07-06'),
    step('4년 재검토 결과 공개', 'confirmed', techFourYearReport, '2024-05-14'),
    step('4년 검토에 따른 변경 공고', 'confirmed', techFourYearAction, '2024-09-18'),
    step('관세 제외 178건 연장 공고', 'confirmed', techExclusionExtension, '2026-11-10'),
    step('현재 개별 품목 적용', 'unknown', null),
  ],
  events:[
    event('2017-08-18', '조사 개시 · 공고 발행 8월 24일', techInitiation),
    event('2018-03-22', '조사 보고서 게시', techInvestigation),
    event('2018-06-20', '첫 관세 목록(List 1) 연방관보 발행', techFirstAction),
    event('2018-07-06', '첫 관세 목록(List 1) 발효', techFirstAction),
    event('2018-11-20', '추가 보고서 게시', techInvestigation),
    event('2024-05-14', '법정 4년 재검토 결과 공개', techFourYearReport),
    event('2024-09-18', '4년 검토에 따른 변경 연방관보 발행 · 2024-21217', techFourYearAction),
    event('2026-11-10', '관세 제외 178건 연장 관보 발행·적용 · 2026-22925', techExclusionExtension),
  ],
  documents:[
    doc('조사 개시 공고', techInitiation, '2017-08-24'),
    doc('보고서·추가 보고서 목록', techInvestigation, '2018-11-20'),
    doc('2018-13248 · 최초 관세 목록', techFirstAction, '2018-06-20'),
    doc('4년 검토 결과·보고서', techFourYearReport, '2024-05-14'),
    doc('2024-21217 · 4년 검토 조치 변경', techFourYearAction, '2024-09-18'),
    doc('2026-22925 · 178건 관세 제외 연장·부속서', techExclusionExtension, '2026-11-10'),
    doc('후속 관세조치·제외절차 목록', techTariffLists, null),
  ]}),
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
export const INITIATION_PERIODS = [
  { id: 'all', label: '개시 시기 전체' },
  { id: 'since-2017', label: '트럼프 1기 이후 (2017~)', from: '2017-01-20' },
  { id: 'trump-1', label: '트럼프 1기 개시', from: '2017-01-20', before: '2021-01-20' },
  { id: 'biden', label: '바이든 시기 개시', from: '2021-01-20', before: '2025-01-20' },
  { id: 'trump-2', label: '트럼프 2기 개시', from: '2025-01-20' },
];

export function matchesPeriod({ initiated }, period) {
  const { from, before } = INITIATION_PERIODS.find(entry => entry.id === period) || INITIATION_PERIODS[0];
  if (!from) return true;
  return Boolean(initiated && initiated >= from && (!before || initiated < before));
}

const normalize = value => String(value ?? '').normalize('NFKC').toLowerCase().replace(/[‐‑‒–—−]/g, '-');
const noticeReference = /^(?:\d{4}-\d{5}|ustr-\d{4}-\d{4})$/;

export function searchInvestigation(c, query = '') {
  const terms = [...new Set(normalize(query).split(/[\s,]+/).filter(Boolean))];
  const countries = (c.countries || []).map(({ name, state, date, filing, source }) => ({
    name, state, date, filing, key: normalize(name),
    references: [
      filing?.number, filing?.commentDocket, filing?.hearingDocket,
      source?.match(/\/(\d{4}-\d{5})(?:[./]|$)/)?.[1],
    ].filter(Boolean).map(normalize),
  }));
  const fields = [
    c.id, c.title, c.economies, c.summary, c.status, c.finding, c.action, c.initiated,
    ...c.sectors, ...c.dockets, ...(c.aliases || []),
    ...c.events.flatMap(({ date, label }) => [date, label]),
    ...c.documents.map(({ label }) => label),
    ...countries.flatMap(({ name, state, date, filing, references }) =>
      [name, state, date, ...references, filing?.proposal, filing?.alternative]),
  ];
  const text = normalize(fields.join(' '));
  if (!terms.every(term => text.includes(term))) return { matches: false };

  const names = terms.filter(term => countries.some(country => country.key === term));
  const refs = terms.filter(term => noticeReference.test(term)
    && countries.some(country => country.references.includes(term)));
  const matched = countries.filter(country =>
    names.every(name => name === country.key) &&
    refs.every(ref => country.references.includes(ref)));
  if (refs.length && !matched.length) return { matches: false, countryNoticeMismatch: true };
  const country = (names.length || refs.length) && matched.length === 1 ? matched[0].name : undefined;
  return { matches: true, country };
}

export function matchesQuery(c, query = '') {
  return searchInvestigation(c, query).matches;
}
export function investigation(id){return INVESTIGATIONS.find(c=>c.id===id)||null;}

// These pairs are reviewed comparisons. A documented link is reserved for cases
// where an official source names the connection between the proceedings.
const caseComparisons = [
  {
    cases: ['structural-excess-capacity', 'forced-labor-import-ban'],
    kind: 'documented',
    economy: '중국',
    stages: ['과잉생산 조치안 · 의견수렴', '강제노동 최종 조치 · 통관 적용 공고'],
    reason: '중국 과잉생산 공고는 기본안의 부속서 밖 품목과 조건부 대안에서 강제노동 301조 관세를 공제하는 방식을 제안합니다. 부속서 A·B의 품목 범위와 강제노동 조치의 예외는 각 공고에서 확인할 수 있습니다.',
    source: chinaCapacity,
  },
  {
    cases: ['china-technology-transfer', 'china-phase-one'],
    kind: 'documented',
    reason: '2025년 이행 조사 개시 발표는 1단계 합의가 2017년 기술이전·지식재산 조사 쟁점 일부를 다뤘다고 명시합니다. 하나는 중국의 관행, 다른 하나는 합의 약속의 이행 여부를 조사합니다.',
    source: 'https://ustr.gov/about/policy-offices/press-office/press-releases/2025/october/ustr-initiates-section-301-investigation-chinas-implementation-phase-one-agreement',
  },
  {
    cases: ['structural-excess-capacity', 'china-technology-transfer'],
    kind: 'comparison',
    reason: '중국의 강제 기술이전·지식재산 침해 쟁점이 겹칩니다. 과잉생산 사건은 이 쟁점을 생산능력 확대에 영향을 주는 여러 관행 중 하나로 다룹니다.',
    source: release,
  },
  {
    cases: ['structural-excess-capacity', 'china-semiconductors'],
    kind: 'comparison',
    reason: '과잉생산 조사에서 중국 반도체가 관련 산업으로 언급됩니다. 별도 반도체 조사는 중국의 반도체 산업 지배 전략에 초점을 둡니다.',
    source: release,
  },
  {
    cases: ['structural-excess-capacity', 'china-maritime'],
    kind: 'comparison',
    reason: '중국 조선이 과잉생산 조사에 포함됩니다. 별도 조선 사건은 해운·물류까지 함께 다루며 조치 내용과 일정도 따로 확인해야 합니다.',
    source: release,
  },
  {
    cases: ['brazil-trade-practices', 'digital-services-taxes'],
    kind: 'comparison',
    reason: '디지털 시장 관련 301조 사례입니다. 브라질 통상 관행 사건에는 전자결제·시장 접근이 포함됩니다. 별도 디지털서비스세 사건은 조세 제도를 대상으로 합니다.',
    source: 'https://ustr.gov/about/policy-offices/press-office/press-releases/2026/july/ustr-section-301-action-brazils-unreasonable-acts-policies-and-practices',
  },
  {
    cases: ['brazil-trade-practices', 'vietnam-timber'],
    kind: 'comparison',
    reason: '산림 관련 관행을 다룬 301조 사례입니다. 브라질 사건의 불법 산림훼손과 베트남의 불법 목재 수입·사용은 서로 다른 조사 대상입니다.',
    source: timberAgreement,
  },
  {
    cases: ['china-technology-transfer', 'vietnam-ip'],
    kind: 'comparison',
    reason: '지식재산권 보호가 공통 쟁점입니다. 중국 사건은 기술이전 관행도 다루고, 베트남 사건은 지식재산권 보호·집행에 초점을 둡니다.',
    source: vietnam,
  },
];

export function relatedInvestigations(id) {
  return caseComparisons.filter(({ cases }) => cases.includes(id)).map(({ cases, kind, reason, source, economy, stages }) => ({
    case: investigation(cases.find(other => other !== id)),
    kind,
    reason,
    source,
    economy,
    stages,
  }));
}

const easternDate = new Intl.DateTimeFormat('en-US', {
  timeZone: 'America/New_York', year: 'numeric', month: '2-digit', day: '2-digit',
});

export function easternCalendarDay(now = new Date()) {
  const parts = Object.fromEntries(easternDate.formatToParts(now).map(({ type, value }) => [type, value]));
  return `${parts.year}-${parts.month}-${parts.day}`;
}

export function upcoming(c, asOf = easternCalendarDay()) {
  return c.deadlines.filter(d => d.date >= asOf).sort((a, b) => a.date.localeCompare(b.date));
}
