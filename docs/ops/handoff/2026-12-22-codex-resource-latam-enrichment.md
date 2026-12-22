# 중남미·카리브해 자원 모니터 보강 · Claude 인계

로컬 브랜치 `codex/resource-latam-locations`의 이전 커밋 `b9680fcc9` 위에서 작업했다. [이전 인계](2026-12-21-codex-resource-latam-locations.md)의 지도 자료를 유지하고 12월 21일 원본 대조 결과를 추가했다. 아래 파일은 `New for anti/public/data/` 기준이다. UI·워크플로·송유관과 배포는 변경하지 않았다.

## 화면 연결 순서

1. 정유소는 `resource_monitor/countries/<ISO3>.json`의 기존 ct ID로 읽는다. 61곳에 Climate TRACE 소유주 관계 85건을 연결했다. 운영사·지분율·소유 기준일은 미확인이다. 정제 능력을 생산량으로 표시하지 않는다.
2. 유전·가스전 1,224곳 중 소유주가 있는 시설은 576곳이다. 나머지 648곳은 `resource_monitor/latin_america_supply.json`의 countries[ISO3].owner_review에서 확인한다. 정부 ID가 들어온 482곳 중 225곳은 소유주 대조가 필요하다. 유전의 detail.government_unit_id_raw에는 원문이 들어 있다. 운영사와 광구 참여사를 소유주로 표시하지 않는다.
3. `wells/latin_america/index.json`에서 국가별 inventory-*.json을 불러온다. 아래 세 국가의 신규 47,169개 지점에는 해상 3,033개가 포함된다. status_raw와 status_ogim을 구분한다. 원본 기준일은 index.sources[row.source_key].source_date다. type_raw에는 시추 목적이 올 수 있다. 이름으로 유전·운영사를 매칭하지 않는다.
4. `energy_production/monthly_v1.json`의 원유·리스 콘덴세이트와 `energy_production/latin_monthly_v1.json`의 NGPL을 별도 계열로 표시한다. EIA 기준 양쪽 모두 42개 국가·지역, 2026년 8월까지다. 신규 계열은 천연가스액이며 단위는 천 배럴/일이다. 값·원문·CSV 행 번호 순서다. 국가 통계에서 유정별 생산량을 만들지 않는다.
5. 브라질 countries.BRA.rare_earth_sites의 BRA0246은 비가동으로 보고된 Buena Sul 광산이고 BRA0288은 Serra Verde의 혼합 희토류 정광 공장이다. 후자는 USGS 2024 원문 상태가 Assumed active다. 둘 다 용량은 출처 추정치이며 위치 설명만 있다. 국가 요약의 같은 USGS ID와 중복 집계하지 않는다. 제련·분리 시설로 분류하거나 지질도 좌표를 대입하지 않는다.

| 국가 | 기준일 | 신규 지점 | 해상 | 운영사 확인 | 예시 ID |
|---|---|---:|---:|---:|---|
| 멕시코 | 2025-02-02 | 32,740 | 2,414 | 미기재 | ogim:4923328 |
| 페루 | 2022-01-01 | 12,972 | 619 | 11,492 | ogim:6084736 |
| 볼리비아 | 2024-07-11 | 1,457 | 0 | 1,457 | ogim:3096240 |

멕시코 6,680곳은 자료 기준일의 OGIM 상태가 PRODUCING이다. 페루와 볼리비아는 상태가 없다. 기존 MEX·PER·BOL의 ihfc.json은 과거 탐사 레이어로만 제공한다. 84,954행이라는 전체 파일 합계에는 과거 탐사 117건과 아르헨티나 37,668건이 들어 있어 현역 유정 수로 쓰면 안 된다.

## 검토 대기와 자료 한계

- countries[ISO3].location_review에 기존 73건의 대조 근거를 추가했다. 좌표가 없는 60건 중 5건은 원본에 경계 도형이 있다. 도형에서 임의로 점을 만들지 않았다.
- 해상 충돌 6건 중 가이아나 1건·멕시코 2건·트리니다드토바고 1건은 VLIZ 단일 EEZ와 일치했다. 베네수엘라 Loran과 Cocuina는 트리니다드토바고 수역으로 판정됐다. 육상 7건 중 프랑스령 기아나 4건은 Natural Earth 행정구역 FR-GF에 있다. 원본 좌표, 귀속 및 검토 결정 파일은 유지했다.
- 아르헨티나 정부의 2026년 Capítulo IV CSV 연결은 시간 초과였다. 브라질 ANP 해상 파일은 고정본과 동일했고 육상은 3분기까지 확인했다. 이 작업으로 새 유정별 월별 실적은 추가하지 않았다. 베네수엘라의 기존 SGC 외 확장과 에콰도르 개별 유정은 미해결이다.
- 기존 리그 데이터는 12개국 연결을 유지한다. 전 세계 시계열 마지막 월은 2026년 10월이며 페루는 4월까지다. 미보고 월은 공란으로 유지한다.

## 갱신과 검증

[README](../../../New%20for%20anti/scripts/resource_monitor/README.md)의 latin_draft.py 명령으로 저장소 밖의 신규 폴더에 정유소·원유·NGPL 검토 후보를 만든다. 두 번의 오프라인 실행에서 세 파일이 바이트 단위로 같았다. 유정은 refresh_latin.py, 시설은 refresh.py가 담당한다. [출처와 제외 기준](../../../New%20for%20anti/scripts/resource_monitor/SOURCES.md)에 원본별 세부 사항을 기록했다.

기존 매월 2일 GitHub 점검은 main 반영 후 새 정유소 핀과 공유 EIA 원본, OGIM 판본과 경계 변경을 점검한다. 로컬 예약은 추가하지 않았다. 자동 초안 생성까지 필요하면 Claude가 별도 워크플로에서 latin_draft.py를 호출하고 검토 결과만 아티팩트로 보관한다. 변경 원본 및 핀을 자동 반영하거나 공개하지 않는다.

데이터 테스트 102개와 점검 테스트 4개, 오프라인 원본 점검, 고정 원본 전체 시설 재빌드 대조를 통과했다. 전국가 crosswalk 누락과 출처 없는 metric은 각각 0건이다. OGIM 필요 구간 34개의 재다운로드 해시가 모두 일치했다. 화면 연결과 브라우저 검증, 배포는 별도 작업이다.
