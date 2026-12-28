# Claude 인계 · 아프리카 광산·제련소·기업 조회

로컬 `codex/resource-africa`의 47c3ae561 이후 검토본이다. [아프리카 기본 자료](2026-12-21-codex-resource-africa-p0-p6.md)를 유지하고 아래 내용을 추가했다. 원격 반영·배포와 UI 연동은 진행하지 않았다.

## 먼저 확인할 내용

아프리카 52개 국가·지역 중 38곳에 시설 1,231개가 있다. 위치 검사 통과 1,098개, 불일치 9개, 좌표 없음 124개다. 새 위치 9곳 모두 ok다. 2024년 지분 이력을 연결한 시설은 115개다. 국가별 생산량은 기존 country_summary, 상세 자료는 manifest.africa_supply가 가리키는 africa_supply.json을 사용한다.

| 순서 | 대상 | 화면에서 확인할 항목 |
|---|---|---|
| P0 | 콩고민주공화국 COD | usgs:COD0031의 437,061 t은 2024년 카모아–카쿨라 단지의 정광 내 구리량이다. 위치는 근사다. icmm:ICMM13575 제련소에 이 수치를 표시하지 않는다. 지분은 2024년 연감에 기재된 Ivanhoe 39.6%, Zijin 39.6%, 정부 20%, Crystal River 0.8%다. COD의 코발트 국가 추정치는 source_estimates에 있다. |
| P1 | 잠비아 ZMB | 참비시 동 제련소 usgs:ZMB0050은 공단 공통 좌표다. 은창가 제련소는 ICMM18212에 연결했다. 칸산시 광산의 2024년 동 정광 136,007 t은 reported_output, 전기동 34,922 t은 기존 시설 실적에 있다. |
| P2 | 기니 GIN | 디안디안과 프리기아를 연감과 연결했다. 철광석 시만두 1·2광구는 gem-giomt:P100000128453, 3·4광구는 gem-giomt:P100000128452다. 지분이 없는 모회사에는 비율을 붙이지 않는다. |
| P3 | 짐바브웨 ZWE | 산다와나 리튬 광산 usgs:ZWE0110의 좌표는 근사다. events에서 아카디아·사비스타·비키타 사업에 참여한 중국 기업을 구분한다. 회사 소재국으로 지배 국가를 추론하지 않는다. |
| P4 | 나미비아 NAM·니제르 NER | uranium_ore는 두 나라에만 추가했다. 2024년 광산 생산량은 우라늄 함유량 기준 각각 7,333 t과 962 t이다. 각 3개 광산에 비가동 시설이 포함돼 있다. 나미비아 개발·시추 사업 4건은 events에서 확인한다. 니제르 신규 개발사업은 미확인이다. |
| P5 | 모잠비크 MOZ·탄자니아 TZA | projects의 모마·응구알라 등은 2024년 10월 USGS 발표 당시의 사업이다. events의 안쿠아베 가동 중단, 발라마 생산 차질, 린디점보 생산 개시를 별도 표시한다. 가스전의 모회사 정보는 gem_reported_parents에서 찾는다. 희토류 사업을 제련소로 표시하지 않는다. |
| P6 | 나이지리아 NGA | nga_fields_without_coordinates 118개는 GEM의 위경도와 경계가 모두 공란이다. 91개에 모회사 표기가 있고 33개는 최소 한 곳의 LEI까지 연결했다. 상위 프로젝트 위치, 시추공, 유역 중심을 대신 찍지 않는다. |

## 상세 조회

- USGS의 facility_refs에서 row를 읽고 yearbook_links[row]를 조회한다. 원본 237행에 법인 연결이 있고 지도 시설 46곳과 연결된다. operator_lei와 owner_leis는 각각 운영사와 지분 보유자다. 다른 품목에서 같은 시설을 중복 집계하지 않는다.
- GEM의 gem_reported_parents는 시설 ID로 조회한다. companies[lei]의 legal_address_country와 headquarters_country는 ISO2다. 등록 상태와 기준일을 같이 표기한다. ultimate_accounting_parent는 가나 법인 두 곳에서만 확인됐다. 보고 예외는 미확인으로 표시한다.
- projects의 흑연 17건·희토류 8건과 events의 사업 이력 11건은 점 개수에서 제외한다. reported_output은 원문에 실린 9개 관측이다. 텡케풍구루메·키산푸의 합산 공시와 카모토 운영사 실적은 개별 광산 추이에 넣지 않는다.

## 점검

신규 원본 71개를 다시 대조했다. 고정 원본 재빌드 결과 일치, 국가 매칭 누락 및 출처 누락 0건, 데이터 테스트 75개·월간 점검 테스트 4개 통과. 전체 검토 대기 714건은 그대로다. 기존 매월 2일 GitHub 점검은 main 반영 뒤 공개 원본 변경을 감지한다. 자동 발행은 하지 않는다. [재생성 절차](../../../New%20for%20anti/scripts/resource_monitor/README.md)와 [출처](../../../New%20for%20anti/scripts/resource_monitor/SOURCES.md)를 참고한다.
