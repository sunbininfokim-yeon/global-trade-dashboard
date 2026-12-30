export const regions = {
  eu: ['EU 공통', 'EUR-Lex'],
  de: ['독일', 'Gesetze im Internet'],
  fr: ['프랑스', 'Légifrance'],
  pl: ['폴란드', 'ELI Polska'],
  uk: ['영국', 'legislation.gov.uk'],
};

export const sectors = {
  energy: ['에너지', '석탄 · 석유 · 가스 · 전력'],
  environment: ['환경', '배출권 · 산업 배출 · 화학물질'],
  metals: ['금속', '알루미늄 · 구리 · 아연'],
  steel: ['철강', '열연 · 강관 · 철스크랩'],
  renewables: ['신재생', '태양광 · 풍력 · 재생전력'],
  cement: ['시멘트', '클링커 · 시멘트 · 레미콘'],
};

const industrial = ['energy', 'environment', 'metals', 'steel', 'cement'];
const scope = {
  energy: '연소 설비의 연료 종류와 총 정격 열입력',
  environment: '사업장의 배출 활동과 허가·모니터링 범위',
  metals: '알루미늄 제련과 비철금속 가공 설비의 공정·규모',
  steel: '선철·조강 생산 및 철강 가공 설비의 처리 용량',
  cement: '클링커 소성로의 형식과 일일 생산능력',
};
function law(sectors, title, reference, note, url) {
  return { sectors, title, reference, note, url };
}
function eu(sectors, title, reference, note, celex) {
  return { ...law(sectors, title, reference, note,
    'https://eur-lex.europa.eu/legal-content/EN/ALL/?uri=CELEX:' + celex), celex };
}

// The notes are review prompts. Only the official consolidated-text links are resolved dynamically.
export const laws = {
  eu: [
    eu(['energy', 'environment'], '메탄 배출 규정', '2024/1787 · 제27–29조',
      '석탄·원유·천연가스 수입자의 생산지 정보 보고와 계약일별 측정·보고·검증 요건', '32024R1787'),
    eu(['energy', 'metals', 'steel'], '대러 수입 제재', '833/2014 · 제3g·3i조', {
      energy: '석탄 CN 2701의 러시아 원산·수출 여부와 경유 증빙을 부속서 XXI에서 확인',
      metals: '알루미늄 CN 7601·7604, 구리·아연의 부속서 XXI 등재 여부와 계약별 예외',
      steel: '철강은 부속서 XVII와 제3국 가공 시 투입재 원산지, 철스크랩은 부속서 XXI 확인',
    }, '32014R0833'),
    eu(['energy', 'renewables'], '전력시장 규정', '2019/943 · 제3조', '전력 도매시장 참여와 국경 간 거래, 재생전력의 시장 접근 원칙', '32019R0943'),
    eu(['metals', 'steel', 'cement', 'environment', 'energy'], '탄소국경조정제도 · CBAM', '2023/956 · 부속서 I·II', {
      energy: '전력 수입은 대상에 포함되며 석탄 자체는 제외됩니다. 발전·제조 과정에서 발생한 배출은 별도로 검토합니다.',
      environment: '수입 품목의 CN 코드와 내재배출 산정 범위, 원산지별 예외',
      metals: '알루미늄 괴·봉·프로파일의 CN 코드와 직접배출량. 구리·아연은 품목별로 구분',
      steel: '열연·냉연·강관·볼트 등 대상 제품과 제외되는 철스크랩 CN 7204 구분',
      cement: '클링커와 시멘트의 직접·간접 배출량, 완제품 레미콘과의 구분',
    }, '32023R0956'),
    eu(['metals'], '핵심원자재법 · CRMA', '2024/1252 · 부속서 I·II',
      '보크사이트·알루미나·알루미늄과 구리의 전략·핵심 원자재 목록 및 기업별 의무 확인', '32024R1252'),
    eu(industrial, 'EU 배출권거래제 · ETS', '2003/87/EC · 부속서 I', scope, '32003L0087'),
    eu(industrial, '산업배출지침 · IED', '2010/75/EU · 부속서 I',
      '시설별 허가 대상과 생산능력 기준, 최적가용기법에 따른 배출 조건', '32010L0075'),
    eu(['environment', 'cement'], '화학물질 등록·제한 · REACH', '1907/2006 · 부속서 V·XVII',
      '등록 면제 근거와 시멘트·혼합물의 수용성 6가 크롬 제한', '32006R1907'),
    eu(['renewables'], '재생에너지 지침 · RED', '2018/2001 · 제3·15–17조',
      '재생에너지 목표, 태양광·풍력 등 발전시설의 인허가 절차와 회원국 이행법', '32018L2001'),
  ],
  de: [
    law(['energy'], '석탄발전 종료법', 'KVBG · § 4', '경탄·갈탄 발전설비의 감축 목표 및 종료 일정', 'https://www.gesetze-im-internet.de/kvbg/__4.html'),
    law(['energy', 'renewables'], '에너지산업법', 'EnWG', '전력·가스·수소 공급망의 운영과 접속 조건', 'https://www.gesetze-im-internet.de/enwg_2005/'),
    law(['renewables'], '재생에너지법', 'EEG · § 19', '재생전력 생산자의 시장 프리미엄과 매입 보상 청구 요건', 'https://www.gesetze-im-internet.de/eeg_2014/__19.html'),
    law(industrial, '온실가스 배출권거래법', 'TEHG · 부속서', scope, 'https://www.gesetze-im-internet.de/tehg_2025/anhang.html'),
    law(industrial, '인허가 대상 시설 · 4. BImSchV', '부속서 1', {
      energy: '제1.1호 연소 설비: 정격 열입력 50MW 이상 구간과 절차 유형',
      environment: '시설별 정식·간이 허가 절차와 산업배출지침 대상 표시(E). 2026년 11월 개정본 기준',
      metals: '비철금속 용해·주조 설비의 1일 처리능력. 납·카드뮴은 별도 기준',
      steel: '제3.2호 선철·조강 생산 설비의 시간당 처리능력과 허가 절차',
      cement: '제2.3호 클링커 생산: 회전로 1일 500톤, 그 밖의 소성로 1일 50톤 이상 구간',
    }, 'https://www.gesetze-im-internet.de/bimschv_4_2026/BJNR1600B0026.html'),
    law(['energy', 'environment'], '연료 배출권거래법 · BEHG', 'BEHG · § 2·7',
      'EU ETS와 별도인 국가 제도. 석탄 등 부속서 1 연료를 공급하는 자의 배출량 보고와 EU ETS 설비의 이중 부담 조정', 'https://www.gesetze-im-internet.de/behg/__7.html'),
    law(['energy', 'environment'], '대형 연소시설 배출기준 · 13. BImSchV', '§ 1', '정격 열입력 50MW 이상 연소·가스터빈·엔진 설비의 배출 기준과 적용 제외 시설',
      'https://www.gesetze-im-internet.de/bimschv_13_2021/__1.html'),
    law(['energy'], '열병합발전법 · KWKG', '§ 6', '열병합발전 전력의 할증금 지급 요건. 2026년 12월 31일을 넘겨 가동하는 신규 설비는 별도 조건 확인',
      'https://www.gesetze-im-internet.de/kwkg_2016/__6.html'),
    law(industrial, '에너지효율법 · EnEfG', '§ 8·16', '최근 3년 평균 에너지 소비가 연 7.5GWh를 넘으면 에너지·환경경영시스템 구축, 2.5GWh를 넘으면 폐열 회피·활용 의무',
      'https://www.gesetze-im-internet.de/enefg/__8.html'),
    law(['metals', 'steel', 'cement'], '에너지세법 · 공정용 연료 환급', 'EnergieStG · § 51', {
      metals: '금속 생산·가공 공정에 쓴 연료의 에너지세 환급 요건과 신청 자격',
      steel: '금속 생산·가공과 화학적 환원 공정에 쓴 연료의 에너지세 환급 요건',
      cement: '시멘트·석회 등의 건조·소성 공정에 쓴 연료의 에너지세 환급 요건',
    }, 'https://www.gesetze-im-internet.de/energiestg/__51.html'),
    law(['environment', 'metals', 'steel'], '순환경제법 · KrWG', '§ 5·53·54', {
      environment: '폐기물 지위 종료 요건과 수집·운반·거래·중개업자의 신고 또는 허가',
      metals: '비철금속 스크랩의 폐기물 지위 종료 여부와 거래·중개업자의 신고 또는 허가',
      steel: '철스크랩의 폐기물 지위 종료 여부와 거래·중개업자의 신고 또는 허가',
    }, 'https://www.gesetze-im-internet.de/krwg/__54.html'),
    law(['environment', 'cement'], '폐기물 소각·혼소 기준 · 17. BImSchV', '부속서 3 제2호', '폐기물 연료를 함께 쓰는 시멘트 클링커·석회 소성 시설의 배출 한도',
      'https://www.gesetze-im-internet.de/bimschv_17_2013/anlage_3.html'),
    law(['energy', 'cement'], '이산화탄소 저장·운송법 · KSpTG', '§ 4·33', {
      energy: '이산화탄소 배관의 계획확정 절차. 일부 석탄발전에서 나온 이산화탄소는 배관·저장소 접속 거부 대상(§ 33)',
      cement: '이산화탄소 배관의 계획확정 절차와 배관·저장소 접속 요건',
    }, 'https://www.gesetze-im-internet.de/kspg/__4.html'),
    law(['renewables'], '해상풍력법 · WindSeeG', '§ 14', '해상풍력 부지별 입찰 방식과 낙찰자 결정 절차', 'https://www.gesetze-im-internet.de/windseeg/__14.html'),
    law(['renewables'], '육상풍력 부지법 · WindBG', '§ 3·6b', '주별 풍력 부지 목표(2027·2032년)와 가속구역의 인허가 간소화(§ 6b). 종전 § 6 특례는 적용 기한 확인', 'https://www.gesetze-im-internet.de/windbg/BJNR135310022.html'),
  ],
  fr: [
    law(['energy'], '에너지 정책 목표', '에너지법전 · L100-1 이하', '화석에너지 소비 감축과 공급 안정, 전원 구성 목표', 'https://www.legifrance.gouv.fr/codes/section_lc/LEGITEXT000023983208/LEGISCTA000023985174/'),
    law(['renewables'], '재생전력 지원', '에너지법전 · L314-1 이하', '재생전력 구매 의무 및 지원 대상 발전설비', 'https://www.legifrance.gouv.fr/codes/section_lc/LEGITEXT000023983208/LEGISCTA000023986396/'),
    law(industrial, '온실가스 배출쿼터', '환경법전 · L229-5 이하', '배출권 대상 시설과 사업자 의무를 확인하고 해당 활동의 EU ETS 기준과 대조합니다.', 'https://www.legifrance.gouv.fr/codes/section_lc/LEGITEXT000006074220/LEGISCTA000006176492/'),
    law(industrial, '환경보호 분류시설 · ICPE', '환경법전 · L511-1 이하', '공장·저장시설의 위험과 환경 영향에 따른 분류 및 허가 경로', 'https://www.legifrance.gouv.fr/codes/id/LEGISCTA000006159272'),
    law(['energy'], '화석연료 발전 배출상한', '에너지법전 · L311-5-3 · D311-7-2',
      '발전량 1MWh당 0.55톤을 넘게 배출하는 본토 화력설비의 연간 상한. 2025년부터 설비용량 1MW당 0.7킬로톤', 'https://www.legifrance.gouv.fr/codes/section_lc/LEGITEXT000023983208/LEGISCTA000023986318/'),
    law(industrial, '에너지 소비세 · Accise', '소비세법전(CIBS) · L312-1 이하', {
      energy: '연료·전력 유형별 과세 대상과 세율. 석탄은 용도와 과세 구분 확인',
      environment: '연료·전력 유형별 과세 대상과 EU ETS 시설의 감면세율(L312-75)',
      metals: '전력 다소비 산업의 전력 감면세율(L312-65)과 EU ETS 시설의 연료 감면세율(L312-75)',
      steel: '전력 다소비 산업의 전력 감면세율(L312-65)과 EU ETS 시설의 석탄·가스 감면세율(L312-75)',
      cement: 'EU ETS 에너지 다소비 시설의 석탄·가스 감면세율(L312-75)과 적용 조건',
    }, 'https://www.legifrance.gouv.fr/codes/section_lc/LEGITEXT000044595989/LEGISCTA000044598327/'),
    law([...industrial, 'renewables'], '분류시설 목록 · ICPE 품목표', '환경법전 · R511-9 부속서', {
      energy: '제3110호 정격 열입력 50MW 이상 연소 설비, 제3120–3140호 정유·코크스·석탄 가스화',
      environment: '산업배출지침 대상인 제3000번대와 시설별 허가(A)·등록(E)·신고(D) 구분',
      metals: '제3250호 비철금속 제련·용해, 제2713호 비위험 금속 스크랩 집하·선별(면적 기준)',
      steel: '제3220호 시간당 2.5톤 초과 선철·조강, 제3230호 압연·도금, 제2713호 비위험 금속 스크랩',
      renewables: '제2980호 육상풍력: 마스트와 나셀 높이 50m 이상이면 허가 대상',
      cement: '제3310호 클링커 생산: 회전로 1일 500톤, 그 밖의 소성로 1일 50톤 초과',
    }, 'https://www.legifrance.gouv.fr/codes/section_lc/LEGITEXT000006074220/LEGISCTA000006176945/'),
    law(industrial, '기업 에너지 감사', '에너지법전 · L233-1', '연평균 최종에너지 소비 23.6GWh 이상은 에너지경영시스템, 2.75GWh 이상은 4년 주기 에너지 감사',
      'https://www.legifrance.gouv.fr/codes/id/LEGISCTA000027718472/'),
    law(['energy'], '에너지절약 인증서 · CEE', '에너지법전 · L221-1 이하', '차량연료·난방유·전력·가스 공급자의 에너지 절감 의무와 판매량 기준',
      'https://www.legifrance.gouv.fr/codes/section_lc/LEGITEXT000023983208/LEGISCTA000023986206/'),
    law(['environment', 'metals', 'steel'], '폐기물 지위 종료·거래', '환경법전 · L541-4-3·L541-8', {
      environment: '재활용·회수 후 폐기물 지위가 끝나는 요건과 수집·운반·거래·중개업자의 허가 또는 신고',
      metals: '비철금속 스크랩의 폐기물 지위 종료 여부와 거래·중개업자의 허가 또는 신고',
      steel: '철스크랩의 폐기물 지위 종료 여부와 거래·중개업자의 허가 또는 신고',
    }, 'https://www.legifrance.gouv.fr/codes/section_lc/LEGITEXT000006074220/LEGISCTA000006176615/'),
    law(['renewables'], '재생에너지 가속구역', '에너지법전 · L141-5-3', '육상 재생에너지 설비의 가속구역 지정 원칙과 지방자치단체 절차',
      'https://www.legifrance.gouv.fr/codes/section_lc/LEGITEXT000023983208/LEGISCTA000031069405/'),
    law(['renewables'], '건물·주차장 태양광 의무', '건축주거법전 · L171-4', '대상 건물의 지붕과 500㎡를 넘는 부속 옥외주차장의 재생에너지 설비 또는 녹화 의무',
      'https://www.legifrance.gouv.fr/codes/section_lc/LEGITEXT000006074096/LEGISCTA000041569810/'),
    law(['cement'], '신축건물 환경성능 · RE2020', '건축주거법전 · R172-4', '신축 건물의 전과정 탄소배출 상한. 시멘트·레미콘은 제품별 환경정보와 대상 건물 용도 확인',
      'https://www.legifrance.gouv.fr/codes/section_lc/LEGITEXT000006074096/LEGISCTA000043819399/'),
  ],
  pl: [
    law(['energy'], '에너지법', 'Dz.U. 1997 poz. 348', '연료·전력 공급 사업의 허가와 계통 접속 조건', 'https://eli.gov.pl/api/acts/DU/1997/348/text/U/D19970348Lj.pdf'),
    law(['renewables'], '재생에너지원법', 'Dz.U. 2015 poz. 478', '재생전력 생산과 지원 제도 및 경매 참여 조건', 'https://eli.gov.pl/api/acts/DU/2015/478/text/U/D20150478Lj.pdf'),
    law(industrial, '온실가스 배출권거래법', 'Dz.U. 2015 poz. 1223', scope, 'https://eli.gov.pl/api/acts/DU/2015/1223/text/U/D20151223Lj.pdf'),
  ],
  uk: [
    law(['energy', 'environment'], '에너지법', 'Energy Act 2023', '에너지 공급 안정과 수소 생산, 탄소 포집·운송·저장 사업의 허가 체계', 'https://www.legislation.gov.uk/ukpga/2023/52/contents'),
    law(['renewables'], '저탄소 발전 차액계약 · CfD', 'Energy Act 2013 · Part 2 Ch. 2', '저탄소 전력 생산자의 차액계약 근거와 참여 조건', 'https://www.legislation.gov.uk/ukpga/2013/32/part/2/chapter/2'),
    law(industrial, '영국 배출권거래제 · UK ETS', 'SI 2020/1265 · Schedule 2', scope, 'https://www.legislation.gov.uk/uksi/2020/1265/schedule/2'),
  ],
};
