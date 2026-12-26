const euSources = {
  sandStandard: ['EU 관보 · 콘크리트용 골재 EN 12620', 'https://eur-lex.europa.eu/legal-content/EN/TXT/PDF/?uri=OJ%3AC%3A2017%3A435%3AFULL#page=67'],
  silicaDust: ['EU 작업장 결정질 실리카 분진', 'https://eur-lex.europa.eu/eli/dir/2017/2398/oj/eng'],
  cbamSteel: ['EU 집행위 · 철강 CBAM 실무 지침', 'https://taxation-customs.ec.europa.eu/document/download/3eb64513-8255-4c71-875a-bd0a8c7ff772_en?filename=Guidance+No.+5d+-+Sector-specific+guidance+document+on+iron+and+steel.pdf'],
  cbamAluminium: ['CBAM 부속서 I·II · 알루미늄', 'https://eur-lex.europa.eu/eli/reg/2023/956/2025-10-20/eng'],
  maritimeEts: ['EU 집행위 · 해운 EU ETS 적용범위', 'https://climate.ec.europa.eu/areas-action/transport-decarbonisation/reducing-emissions-shipping-sector/faq-maritime-transport-eu-emissions-trading-system-ets_en'],
  maritimeMrv: ['EU 관보 · 해운 MRV 개정', 'https://eur-lex.europa.eu/eli/reg/2023/957/oj/eng'],
  fuelEu: ['EU 관보 · FuelEU Maritime', 'https://eur-lex.europa.eu/eli/reg/2023/1805/oj/eng'],
  cn: ['EU 2026년 품목분류표', 'https://eur-lex.europa.eu/eli/reg_impl/2025/1926/oj/eng'],
  mortarCn: ['EU 품목분류 해설 · 모르타르', 'https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX%3A52019XC0329%2802%29'],
  cbam: ['CBAM 부속서 I · 대상 품목', 'https://eur-lex.europa.eu/eli/reg/2023/956/2025-10-20/eng/pdf#page=45'],
  cbamAmendment: ['CBAM 개정 · 중량 면제 및 일정', 'https://eur-lex.europa.eu/eli/reg/2025/2083/oj/eng'],
  cbamEmissions: ['EU 시멘트 내재배출량 산정', 'https://eur-lex.europa.eu/eli/reg_impl/2025/2547/oj/eng'],
  carbonDeduction: ['EU 역외 탄소가격 공제 요건', 'https://taxation-customs.ec.europa.eu/news/cbam-commission-adopts-rules-recognition-carbon-prices-paid-non-eu-countries-2026-11-16_en'],
  cbamDefaults: ['EU 기본 배출계수 정정', 'https://eur-lex.europa.eu/eli/reg_impl/2026/1740/oj/eng'],
  reach: ['ECHA · 등록 면제 및 수입자 의무', 'https://echa.europa.eu/en-GB/web/guest/support/getting-started/enquiry-on-reach-and-clp'],
  chromium: ['REACH 부속서 XVII 제47항', 'https://eur-lex.europa.eu/eli/reg/2009/552/oj/eng'],
  methane: ['EU 에너지 부문 메탄 규정 · 제27–29조', 'https://eur-lex.europa.eu/eli/reg/2024/1787/oj/eng'],
  sanctions: ['EU 대러 제재 · 제3i조 및 부속서 XXI', 'https://eur-lex.europa.eu/legal-content/EN/ALL/?uri=CELEX:32014R0833'],
  taric: ['EU TARIC · 원산지별 조치 조회', 'https://ec.europa.eu/taxation_customs/dds2/taric/taric_consultation.jsp?Lang=en'],
  cpr: ['EU 건설제품 · 성능선언 및 CE 요건', 'https://single-market-economy.ec.europa.eu/sectors/construction/construction-products-regulation-cpr/ce-marking-and-declaration-performance-and-conformity_en'],
  concreteCn: ['체코 통계청 · 레미콘 CN 3824 50 10', 'https://apl2.czso.cz/iSMS/en/cispol.jsp?ciselid=1123269&kodcis=5585'],
  concreteStandards: ['EU JRC · 콘크리트 EN 206 적용 범위', 'https://publications.jrc.ec.europa.eu/repository/bitstream/JRC145969/JRC145969_01.pdf#page=70'],
  admixtureCn: ['EU 품목분류 해설 · 시멘트·콘크리트용 조제 첨가제', 'https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX%3A52019XC0329%2802%29'],
  admixtureStandard: ['EU 관보 · 콘크리트 혼화제 EN 934-2', 'https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A52017XC1215%2806%29'],
  phthalates: ['EU 관보 · 프탈레이트 제51항 제한', 'https://eur-lex.europa.eu/eli/reg/2018/2005/oj/eng'],
  authorisation: ['ECHA · REACH 부속서 XIV 허가목록', 'https://echa.europa.eu/authorisation-list'],
  microplastics: ['EU 관보 · 합성 고분자 미립자 제78항', 'https://eur-lex.europa.eu/eli/reg/2023/2055/oj/eng'],
  polymerRegistration: ['REACH 제6조 · 단량체 등의 등록', 'https://eur-lex.europa.eu/eli/reg/2006/1907/oj/eng/pdf#page=63'],
  sapDuty: ['EU 관보 · 한국산 SAP 확정 반덤핑관세', 'https://eur-lex.europa.eu/eli/reg_impl/2022/547/oj/eng'],
  sapExpiry: ['EU 관보 · SAP 일몰 예정 공고', 'https://eur-lex.europa.eu/eli/C/2026/3616/oj/eng'],
  sapCase: ['EU 집행위 · SAP 사건 AD681', 'https://tron.trade.ec.europa.eu/investigations/case-view?caseId=2516'],
};

const coalReview = {
  coal: true,
  cbam: 'CN 2701 석탄 자체를 EU로 수입하는 거래는 2026년 CBAM 대상 품목 목록에 들어 있지 않습니다.',
  reach: '화학적으로 변형되지 않은 석탄은 REACH 부속서 V 제7항에 따라 등록 면제에 해당할 수 있습니다. 제품의 가공 여부와 유해성 분류·안전보건자료(SDS) 제공 조건을 확인합니다.',
  otherLabel: '원산지·제재',
  other: 'CN 2701 석탄이 러시아 원산이거나 러시아에서 수출되는 경우 EU 규정 833/2014 제3i조의 구매·수입·이전 금지 범위를 확인합니다. 제3국 원산으로 러시아를 경유하는 거래는 출항 전 증빙을 갖춰 적용 조항을 별도 검토합니다.',
  checklist: ['수입 계약일·갱신일 및 생산자별 메탄 배출 측정·보고·검증 자료', '채굴 원산지 증빙, 선하증권·선적 및 경유 항만, 공급자·소유자 정보', '발열량·휘발분·회분 등 품질성적서 및 제품의 가공 이력', 'EU 수입자와 전체 CN 코드, 제재 조항 및 SDS 필요 여부 확인'],
  sources: ['cn', 'cbam', 'reach', 'sanctions', 'methane', 'taric'],
};

const cementReview = {
  cbam: '면제 원산지 등 별도 예외가 없는 EU 수입을 가정합니다. 중량 기준 초과 시 승인된 CBAM 신고인이 2026년 수입분을 2027년 9월 30일까지 신고하고 인증서를 제출합니다.',
  reach: '시멘트 및 시멘트 함유 혼합물은 수화 후 수용성 Cr(VI)가 건조 시멘트 기준 2 mg/kg을 초과하면 시장 출시·사용이 제한됩니다. 수입 혼합물의 성분별 등록 상태와 CLP 분류·표지, SDS 요건도 확인합니다.',
  otherLabel: '건설제품 규정',
  other: '건설용 제품으로 판매하는 경우 제품·용도에 적용되는 EU 관보 인용 조화 기술사양 또는 유럽기술평가를 확인합니다. 해당 경로의 성능선언과 CE 표시 요건을 수입자와 확인합니다.',
  checklist: ['수입신고 CN 코드, 비특혜 원산지, 출하별 순중량', '공장별 직접·간접 배출량, 클링커 함량과 해당 전구물질의 생산시설·배출 자료 또는 적용 기본값', '한국 등 생산국에서 실제 낸 탄소가격을 공제 신청할 때 필요한 납부·감면 증빙', '수용성 Cr(VI) 시험성적서, SDS·표지, 해당 시 성능선언'],
  sources: ['cbam', 'cbamAmendment', 'cbamEmissions', 'cbamDefaults', 'carbonDeduction', 'chromium', 'reach', 'cpr'],
  mass: true,
  chromium: true,
};

const concreteReview = {
  ...cementReview,
  cbam: '해당 CN으로 신고되는 완제품에는 CBAM이 직접 적용되지 않습니다. EU 현지 배합을 위해 시멘트나 클링커를 따로 수입하면 그 수입품은 해당 CN으로 CBAM을 확인합니다.',
  other: '레미콘은 납품국의 콘크리트 규정과 EN 206 적용 범위를 확인합니다. CE 표시는 해당 제품에 적용되는 EU 관보 인용 조화 기술사양 또는 유럽기술평가를 확인한 뒤 판단합니다.',
  checklist: ['배합표와 납품 상태, 전체 CN 코드, 납품 회원국·현장 용도', '수용성 Cr(VI) 성적서와 시험값의 기준 중량, 혼화제별 SDS 및 등록·CLP 상태', '현지 배합에 따로 수입되는 시멘트가 있다면 공급시설·순중량·내재배출 자료'],
  sources: ['concreteCn', 'cbam', 'chromium', 'reach', 'cpr', 'concreteStandards'],
  mass: false,
};

const sandReview = {
  cbam: '해당 천연 모래의 CN 2505는 CBAM 부속서 I에 포함되지 않습니다. 이 조항에 따른 CBAM 인증서 부담은 없습니다.',
  reach: '자연에서 산출되고 화학적으로 변형되지 않은 광물이라면 REACH 부속서 V 제7항에 따른 등록 면제를 확인합니다. 처리 공정과 혼합물 여부를 대조합니다.',
  otherLabel: '건설제품 규정',
  other: '콘크리트용 골재로 EU 시장에 공급하는 경우 EN 12620 적용 범위와 성능선언·CE 표시 경로를 확인합니다.',
  silicaWork: true,
  checklist: ['채취 원산지, 입도·광물 조성, 세척·가공 이력과 전체 CN 코드', '건설 골재 용도와 해당 시 성능선언, 분진 노출 자료 및 안전보건자료'],
  sources: ['cn', 'cbam', 'reach', 'sandStandard', 'cpr', 'silicaDust'],
};

const metalReview = {
  reach: '금속 형태와 순도·합금 조성에 따라 수입 물질의 REACH 등록 범위와 CLP 분류를 확인합니다. 제품 성형 상태와 실제 EU 사용 용도를 확인합니다.',
  checklist: ['제련소·제조사, 비특혜 원산지, 전체 CN 코드, 순중량과 성분 성적서', '공급망 등록 범위와 SDS 해당 여부, 신고일의 관세·제재·무역구제 조치'],
  sources: ['cn', 'cbam', 'reach', 'taric'],
};

const steelReview = {
  ...metalReview,
  codeType: 'CN 호',
  mass: true,
  cbam: 'CBAM 부속서 I 대상 철강입니다. 2026년에는 부속서 II에 따라 직접 내재배출을 산정하며, 해당 전구물질의 내재배출도 산정 규칙에 따라 반영합니다. 비용 계산은 면제 원산지 등 별도 예외가 없는 EU 수입을 기준으로 합니다.',
  reach: '제품 형태에 따라 REACH에서 물질·혼합물 또는 완제품으로 보는지 확인합니다. 그에 따라 성분별 등록, 제한 및 공급망 정보 제공 요건을 대조하세요.',
  clpNote: '철강이 REACH상 완제품인지, 합금 등 물질·혼합물 형태로 공급되는지에 따라 CLP 분류·표지와 SDS 제공 여부를 확인합니다.',
  otherLabel: '건설제품 규정',
  other: '건설제품으로 유통하는 경우 제품·용도에 맞는 EU 조화 기술사양과 성능선언·CE 표시 경로를 확인합니다.',
  checklist: [...metalReview.checklist, '생산 경로, 생산시설별 직접 내재배출과 해당 전구물질 자료, 제품 톤당 무상할당 조정값과 수입 분기'],
  sources: [...metalReview.sources, 'cbamSteel', 'cbamAmendment', 'cbamEmissions', 'cbamDefaults'],
};

const aluminiumReview = {
  ...metalReview,
  mass: true,
  cbam: 'CBAM 부속서 I 대상입니다. 알루미늄은 부속서 II에 따라 직접 내재배출을 산정하며, 해당 공정에는 CO₂와 과불화탄소(PFC)가 포함됩니다.',
  checklist: [...metalReview.checklist, '원산지·수출국과 계약일, 제재 예외를 주장하는 경우 관련 증빙', '생산 경로와 공장별 직접 내재배출량, 제품 톤당 무상할당 조정값, 수입 분기'],
  sources: [...metalReview.sources, 'cbamAluminium', 'cbamEmissions', 'cbamAmendment'],
};

const shippingReview = {
  shipping: true,
  codeType: '운송 서비스 ·',
  checklist: ['선박 종류·총톤수·기항지, 선박별 모니터링 계획, 적용 배출량과 검증자료', '연료 인도서류·인증 자료, 검증된 연간 FuelEU 준수잔액과 선사 계약상 비용 부담 주체'],
  sources: ['maritimeEts', 'maritimeMrv', 'fuelEu'],
};

const euProducts = {
  fuel: {
    context: '유연탄·무연탄·석유코크스는 거래 건별 원산지와 선적 경로를 확인하세요.',
    items: [
      { ...coalReview, name: '유연탄', code: '2701 12', codeType: 'CN 소호 6자리' },
      { ...coalReview, name: '무연탄', code: '2701 11', codeType: 'CN 소호 6자리' },
      {
        name: '석유코크스 (Pet-Coke)', code: '2713 11 / 2713 12', codeType: 'CN 소호 6자리',
        cbam: '석유코크스 자체를 해당 CN으로 EU에 수입하는 거래는 2026년 CBAM 대상 품목 목록에 들어 있지 않습니다.',
        reach: '석유코크스의 물질 식별정보와 제조공정을 확인해 EU 수입자 또는 유일대리인의 등록 범위·면제 근거, CLP 분류 및 SDS 제공 조건을 확인합니다.',
        otherLabel: '원산지·제재',
        other: '석유코크스의 하위 품목과 원산지별 수입조치를 TARIC에서 대조합니다. 러시아 관련 원산지·수출·경유나 제재 대상 거래 상대방이 있다면 해당 품목에 적용되는 제재 조항을 출항 전에 확인합니다.',
        checklist: ['소성 여부, 제품 사양과 SDS, 해당 물질의 등록·면제 근거', '정유시설·원산지 증빙, 선하증권·선적 경로, 거래 상대방', '수입자가 확인한 전체 CN 코드와 TARIC상의 조치'],
        sources: ['cn', 'cbam', 'reach', 'taric'],
      },
    ],
  },
  cement: {
    context: '클링커는 시멘트의 중간재입니다. 시멘트 품종과 실제 EU 수입신고 코드에 맞춰 검토하세요.',
    items: [
      {
        ...cementReview, name: '시멘트 클링커', code: '2523 10 00', chromium: false,
        reach: '화학적으로 변형되지 않은 시멘트 클링커는 REACH 부속서 V 제10항에 따른 등록 면제를 확인할 수 있습니다. 이후 공급하는 제품이 시멘트 또는 시멘트 함유 혼합물이라면 제47항 Cr(VI) 제한을 확인합니다.',
        otherLabel: '생산 배출량',
        other: '클링커 직접배출에는 석회석 등 탄산염의 분해와 소성로 연료 연소가 포함됩니다. 해당 간접배출 산정을 위해 공장 전력 자료도 확보합니다.',
        checklist: ['수입신고 CN 코드, 비특혜 원산지, 출하별 순중량', '공장별 클링커 생산량, 탄산염 원료와 소성로 연료 사용량·배출 자료, 전력 사용량', '제공 가능한 검증 자료 또는 공식 기본값 적용 근거, 물질 식별·등록 면제 근거와 SDS 요건'],
        sources: ['cbam', 'cbamAmendment', 'cbamEmissions', 'cbamDefaults', 'reach', 'chromium'],
      },
      { ...cementReview, name: '기타 포틀랜드 시멘트', code: '2523 29 00' },
      { ...cementReview, name: '백색 포틀랜드 시멘트', code: '2523 21 00' },
      { ...cementReview, name: '알루미나 시멘트', code: '2523 30 00' },
      { ...cementReview, name: '기타 수경성 시멘트', code: '2523 90 00' },
    ],
  },
  concrete: {
    context: '반죽 상태의 레미콘과 용도별 건식 모르타르의 품목분류를 확인하세요.',
    items: [
      { ...concreteReview, name: '레미콘 · 타설 가능한 상태의 콘크리트', code: '3824 50 10' },
      {
        ...concreteReview, name: '일반 비내화성 건식 모르타르', code: '3824 50 90', codeType: 'CN 후보',
        other: '표시된 코드는 일반 비내화성 건식 모르타르의 분류 후보입니다. 접착제 등 특수 제품은 조성·용도에 따라 코드를 다시 확인하고, 해당 용도의 건설제품 성능선언·CE 요건을 대조합니다.',
        checklist: ['거래 제품의 정확한 명칭·배합·용도와 수입자 품목코드 확인', '시멘트 함유 여부와 수용성 Cr(VI) 시험성적서, 환원제 사용 시 포장 표시', '목적지 및 용도에 맞는 성능선언·CE 적용 근거'],
        sources: ['cn', 'mortarCn', 'cbam', 'chromium', 'reach', 'cpr'],
      },
    ],
  },
  chemicals: {
    context: '콘크리트용 감수제, 플라스틱용 가소제, 고흡수성 수지(SAP)의 거래 검토 사례입니다. 거래별 제조사·제품 사양과 공급 용도를 확인하세요.',
    items: [
      {
        name: '콘크리트용 고성능 감수제 · PCE계 혼화제', code: '3824 40 00', codeType: '조제 첨가제 CN 후보',
        cbam: '시멘트·모르타르·콘크리트용 조제 첨가제를 해당 CN으로 수입하는 경우 부속서 I 직접 적용 대상에 포함되지 않습니다.',
        reach: '조제 혼화제는 수입하는 성분별로 REACH 등록 적용 여부, CLP 분류·표지 및 SDS 요건을 확인합니다. 고분자 성분은 제6조 제3항의 단량체·기타 결합 물질 등록 요건을 확인합니다.',
        otherLabel: '건설제품 규정',
        other: '콘크리트용 혼화제에 해당하면 EN 934-2의 제품 범위와 성능선언·CE 표시 요건을 확인합니다.',
        checklist: ['용도, 고형분 함량과 성분별 식별정보, 공급사 등록 범위 및 SDS', '대상 용도에 맞는 감수 성능 자료와 적용되는 성능선언·CE 문서'],
        sources: ['admixtureCn', 'cbam', 'reach', 'polymerRegistration', 'admixtureStandard', 'cpr'],
      },
      {
        name: '플라스틱·고무용 가소제 · 프탈레이트 확인', code: '3812 20', codeType: '복합 가소제 CN 소호 후보',
        cbam: '다른 호에 별도 분류되지 않는 플라스틱·고무용 복합 가소제를 해당 소호로 수입하는 경우 CBAM 직접 적용 대상에 포함되지 않습니다.',
        reach: 'DEHP 등 허가목록 물질은 원료나 혼합물을 EU 내 해당 용도로 공급·사용할 때 부속서 XIV 허가의 용도·농도·예외를 확인합니다. 공급 형태와 실제 조성에 따라 규제가 달라집니다.',
        otherLabel: '가소화 완제품',
        other: 'DEHP·DBP·BBP·DIBP의 개별 또는 합산 농도가 가소화 재료 중량의 0.1% 이상인 완제품은 부속서 XVII 제51항의 시장 출시 제한과 용도별 예외를 확인합니다. 장난감·육아용품 사용에도 별도 조항이 적용됩니다.',
        checklist: ['CAS·EC 번호와 성분별 함량, EU 내 최종 용도, 성분 등록·허가 및 SDS 자료', '완제품 거래라면 가소화 재료별 시험성적서와 예외 근거', '순물질과 복합 조제품에 해당하는 실제 수입신고 CN 코드'],
        sources: ['cn', 'cbam', 'reach', 'authorisation', 'phthalates'],
      },
      {
        name: '고흡수성 수지 (SAP) · 한국산 가교 분말·과립', code: 'ex 3906 90 90 · TARIC 3906909017',
        cbam: '이 코드의 SAP 원료를 수입하는 경우 CBAM 직접 적용 대상에 포함되지 않습니다.',
        reach: '고분자 자체는 등록이 면제됩니다. 공급망에서 등록되지 않은 단량체·기타 결합 물질이 각각 고분자 중량의 2% 이상이고 연간 1톤 이상이면 제6조 제3항에 따라 해당 물질의 등록을 확인합니다. 분말·과립은 입도·구성·용해성으로 제78항의 미립자 해당 여부를 먼저 봅니다. 해당 미립자의 단독 공급 또는 원하는 특성을 위해 첨가한 혼합물 중 0.01% 이상인 경우 시장 출시 제한을 확인합니다. 산업현장 사용 예외에는 정보 제공·보고 요건이 따릅니다.',
        otherLabel: 'EU 반덤핑',
        other: '규정 제1조가 정한 물에 녹지 않는 한국산 백색 가교 SAP 분말·과립이 대상입니다. LG Chem Ltd. 제조분은 유효한 상업송장 조건 충족 시 13.4% (C766), 기타 또는 송장 조건 미충족 시 18.8% (C999)입니다. 일몰 예정일은 2027년 4월 7일이며 재심 개시 여부에 따라 달라질 수 있습니다.',
        checklist: ['제품 입도·외관·수용성 및 조성, 원산지·제조 법인, TARIC 추가코드, 규정 문구를 갖춘 상업송장', '단량체별 함량·연간 수입량 및 등록 근거, 제78항 적용 또는 예외와 용도에 맞는 사용·폐기 지침', '기저귀 등 완제품 거래는 신고할 완제품의 형태와 용도별 적용 요건 별도 확인'],
        sources: ['sapDuty', 'sapExpiry', 'sapCase', 'taric', 'cbam', 'polymerRegistration', 'microplastics'],
        sapDuty: true,
      },
    ],
  },
  minerals: {
    context: '천연 규사·석영사와 기타 천연 모래를 구분합니다. 가공된 인조 골재와 별도 광물은 실제 조성에 따라 다시 분류하세요.',
    items: [
      { ...sandReview, name: '천연 규사·석영사', code: '2505 10 00' },
      { ...sandReview, name: '기타 천연 모래', code: '2505 90 00' },
    ],
  },
  shipping: {
    context: '일반적인 상업 화물선의 2026년 항해를 검토합니다. 특수 항로 예외와 노르웨이·아이슬란드 기항은 규제별 원문을 확인하세요.',
    items: [
      { ...shippingReview, name: '건화물 벌크선 운항', code: '벌크선' },
      { ...shippingReview, name: '일반화물선 운항', code: '일반화물선', generalCargo: true },
    ],
  },
  steel: {
    context: '2026년 CBAM 부속서 I의 철강 대표 품목입니다. 철강 전 품목에 일괄 적용되는 규정은 아니므로 수입신고에 쓰는 전체 CN 코드로 대조하세요.',
    items: [
      { ...steelReview, name: '열연 평판제품 · 철·비합금강', code: '7208' },
      { ...steelReview, name: '냉연 평판제품 · 철·비합금강', code: '7209' },
      { ...steelReview, name: '클래드·도금·도포 평판제품 · 철·비합금강', code: '7210' },
      { ...steelReview, name: '기타 철강제 관·중공 프로파일', code: '7306' },
      { ...steelReview, name: '철강제 나사·볼트·너트 등', code: '7318' },
      {
        ...metalReview, name: '철강 스크랩·재용해용 스크랩 잉곳', code: '7204', codeType: 'CN 호',
        cbam: 'CN 7204는 CBAM 부속서 I의 철강 범위에서 제외됩니다. 이 코드로 신고하는 물품에는 CBAM 인증서 부담이 없습니다.',
        reach: '물품의 수입 상태와 폐기물 분류를 먼저 확인합니다. 폐기물에서 회수해 판매하는 물질은 REACH 의무와 면제 요건을 별도로 확인하세요.',
        clpNote: '폐기물인지, 회수된 물질 또는 혼합물인지에 따라 CLP 적용 여부를 확인합니다.',
        checklist: ['CN 7204 분류 근거와 물품 상태, 원산지·수입신고 자료', '폐기물로 분류되면 별도 반입·운송 요건 확인'],
      },
    ],
  },
  metals: {
    context: '비철금속은 가공 형태에 따라 품목코드가 달라집니다. 합금·순도와 원산지를 확인하세요.',
    items: [
      { ...aluminiumReview, name: '괴·잉곳 등 미가공 알루미늄', code: '7601', codeType: 'CN 호' },
      { ...aluminiumReview, name: '알루미늄 봉·프로파일', code: '7604', codeType: 'CN 호' },
      { ...metalReview, name: '정제 구리 음극과 그 절단품', code: '7403 11 00', cbam: '이 코드의 정제 구리 음극은 부속서 I 대상에 포함되지 않습니다. 이 조항에 따른 CBAM 인증서 부담은 없습니다.' },
      { ...metalReview, name: '미가공 아연', code: '7901', codeType: 'CN 호', cbam: '이 코드의 미가공 아연은 부속서 I 대상에 포함되지 않습니다. 이 조항에 따른 CBAM 인증서 부담은 없습니다.' },
    ],
  },
};
