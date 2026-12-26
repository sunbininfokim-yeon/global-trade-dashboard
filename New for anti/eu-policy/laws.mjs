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
  ],
  fr: [
    law(['energy'], '에너지 정책 목표', '에너지법전 · L100-1 이하', '화석에너지 소비 감축과 공급 안정, 전원 구성 목표', 'https://www.legifrance.gouv.fr/codes/section_lc/LEGITEXT000023983208/LEGISCTA000023985174/'),
    law(['renewables'], '재생전력 지원', '에너지법전 · L314-1 이하', '재생전력 구매 의무 및 지원 대상 발전설비', 'https://www.legifrance.gouv.fr/codes/section_lc/LEGITEXT000023983208/LEGISCTA000023986396/'),
    law(industrial, '온실가스 배출쿼터', '환경법전 · L229-5 이하', '배출권 대상 시설과 사업자 의무를 확인하고 해당 활동의 EU ETS 기준과 대조합니다.', 'https://www.legifrance.gouv.fr/codes/section_lc/LEGITEXT000006074220/LEGISCTA000006176492/'),
    law(industrial, '환경보호 분류시설 · ICPE', '환경법전 · L511-1 이하', '공장·저장시설의 위험과 환경 영향에 따른 분류 및 허가 경로', 'https://www.legifrance.gouv.fr/codes/id/LEGISCTA000006159272'),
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
