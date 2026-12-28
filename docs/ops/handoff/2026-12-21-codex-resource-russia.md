# 러시아 자원 모니터 · Claude 인계

로컬 `codex/resource-russia`는 [아프리카 보강](2026-12-21-codex-resource-africa-minerals.md) 커밋 b64e11770에서 분기했다. 해당 선행 변경에 의존한다. 화면·배포·워크플로·Supabase·송유관 자료에는 변경이 없다. 원격 반영과 배포는 사용자 승인 대기다.

## 러시아 화면 확인

모든 경로는 `New for anti/public/data/` 기준이다. `resource_monitor/manifest.json`의 regional_detail.russia는 RUS 한 국가다.

| 조회 대상 | 파일과 확인 사항 |
|---|---|
| 시설 | `resource_monitor/countries/RUS.json`에 743개가 있다. 유전·가스전 332, 석탄광 223, 비철 광산 73, 철광석 광산 32, 제철소 31, 정유소 38, 비철 제련소 13, 가공공장 1이다. 737개가 위치 검사를 통과했다. |
| 원유·가스 | 332개 중 158개는 두 품목에 해당한다. 운영사 299곳, 소유주 원문 332곳, 상위 프로젝트가 연결된 곳은 52곳이다. index.RUS.oil.count에는 정유소도 포함된다. capacity는 생산 실적과 구분한다. |
| 석탄·철강 | 연간 보고량 692건과 주표의 연산율을 구별한다. 제철소 하위 설비 119개는 기존 점에 속한다. |
| 광산 | `resource_monitor/country_summary.json`의 RUS는 19개 품목, 국가 생산량 152건, 매장량 13건, 출처 표시 추정치 65건을 포함한다. 시설 참조 172행 중 47행에 지분이 있다. 우라늄은 U 함유량 기준이고 시설 좌표는 없다. 리튬은 시설표 참조만 있다. |
| 기업 | `resource_monitor/russia_supply.json`에서 facility_links[시설 ID] 322건과 yearbook_links[원본 행 ID] 43건을 조회한다. companies[LEI] 11곳 중 등록 만료가 5곳이다. Gazprom Neft는 연결 공시도 만료돼 최상위 연결 주체가 null이다. GEM 모회사·직접 소유주·회계상 모회사를 구분한다. |
| 시추공 | `wells/IHFC/index.json`의 스키마는 ihfc-regional-v1이다. `wells/IHFC/RUS.json`에는 육상 탄화수소 탐사 지점 145곳이 있다. 198개 관측의 ID_parent별 지점으로 별도 레이어에서 표시한다. 현재 가동 유정 수·시추 리그 수로 사용하지 않는다. |
| 생산량 | `energy_production/national_v1.json`의 원유·건성 천연가스·석탄은 2000~2025년이다. `monthly_v1.json`의 리스 콘덴세이트 포함 원유와 `russia_monthly_v1.json`의 ngpl.countries.RUS는 각각 2008-01~2026-08의 224개월이다. 단위는 천 배럴/일이다. NGPL은 천연가스에서 분리한 액체다. |

## 검토 대기

- 기존 좌표 691건은 변경하지 않았다. 아래 5건은 위치 충돌이다. Konyukhtinskaya-South 석탄광 M5660은 좌표가 없다. 러시아·카자흐스탄 공동 필드의 shared_with를 유지하고 별도 국가 점을 만들지 않는다.

| GEM ID | 이름 | 판정 | 지도 국가 |
|---|---|---|---|
| L100000312326 | Korchagin | offshore_other | KAZ |
| L100000313933 | Tsentralnoye | offshore_other | KAZ |
| L100000313934 | Imashevskoye | inside_other | KAZ |
| L100000318575 | Khvalynskoye | offshore_other | KAZ |
| L100000318923 | Kruzenshternskoye onshore | outside_tolerance | RUS |

- 우도칸 icmm:ICMM14127의 2024년 실적은 동 정광 160,000 t이다. 소유관계는 USGS 원본끼리 달라 equity_review에 보류했다. 솔리캄스크 희토류 추출 근거는 processing_references에만 있다. 공장 좌표와 희토류 생산량은 확인하지 못했다.
- 월별 건성 천연가스·석탄, 개별 유정별 생산 이력, 러시아 리그 수는 미확보다. STEO.COPR_RS.M은 국가 이름과 geography 값이 달라 제외했다.

## 검증·갱신

[원본 목록](../../../New%20for%20anti/scripts/resource_monitor/SOURCES.md)과 [재생성 절차](../../../New%20for%20anti/scripts/resource_monitor/README.md)를 참조한다. 정유소·법인 응답 58개를 새로 수집했다. 기존 GEM·ICMM·USGS·Jasansky·EIA·IHFC 원본은 고정판에서 재생성했다. 공개 원본 65개 재대조, 데이터 테스트 81개, 월간 점검 테스트 4개와 오프라인 점검을 통과했다. 기준 파일 대비 다른 국가의 인덱스·국가 생산량과 기존 시추 지점에는 변경이 없다.

전체 검토본은 19,700개 시설이다. 위치 판정은 ok 16,899, near_border 113, offshore_ok 1,974, mismatch 95, 좌표 없음 619건이다. 국가 대응표 누락과 출처 없는 시설 수치는 0건이다. 월간 GitHub 점검은 main 반영 후 매월 2일 원본 변경을 보고한다. 자료를 자동 게시하지 않는다.

| 산출물 | 바이트 |
|---|---:|
| index.json | 221,075 |
| USA.json | 3,053,707 |
| CHN.json | 2,522,257 |
| CAN.json | 1,084,286 |
| RUS.json | 899,544 |
| IDN.json | 830,492 |
