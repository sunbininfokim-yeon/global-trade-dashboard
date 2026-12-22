# 러시아 지도 보강 · Claude 인계

[앞선 검토](2026-12-21-codex-resource-russia-review.md)의 로컬 커밋 `996e3d685`에 이어진다. 기존 시설 743곳의 좌표와 국가 판정은 그대로다. 화면·워크플로·배포와 검토 결정은 변경하지 않았다. 아래 경로는 `New for anti/public/data/` 기준이다.

## 지도에 연결할 자료

| 대상 | 읽을 경로 | 표시할 내용 |
|---|---|---|
| 과거 탐사 시추 | `wells/IHFC/RUS.json` | 관측 246건을 시추 지점 155곳으로 구분했다. 기존 육상 145곳에 북극해 10곳이 추가됐다. 개별 생산 유정 여부는 미확인이다. |
| 희토류 지질 자료 | `resource_monitor/russia_supply.json`의 `rare_earth_geology.points` | USGS ID_No별 111곳이다. Deposit 23곳과 나머지 산출지·광화 징후 88곳을 구분한다. 광산 수나 현재 가동 여부에 포함하지 않는다. |
| 석탄광 지역 확인 | 같은 파일의 `coal_locations[시설 ID]` | 좌표는 `resource_monitor/countries/RUS.json`의 시설 ID에서 읽는다. 위치가 있는 222곳 중 출처 지역과 일치 214곳, 지도에만 지역이 있는 곳 4곳, 충돌 4곳이다. |
| 리그 수 | 같은 파일의 `rig_count` | Baker Hughes가 러시아를 제외한다. `status=not_covered`, `value=null`이며 글로벌 수치로 채우지 않는다. |

시추 레이어에서 `label_scope=single_number`를 선택하면 원문에 번호가 하나만 적힌 126곳이 보인다. 여러 번호·범위 28곳과 미분류 1곳을 개별 유정으로 분할하지 않는다. `publication_years`는 참고 문헌의 발간 연도다. 측정 깊이는 Dolinovskaya-2와 Nizhnekvakchinskaya-3에서만 제공한다. 육상은 `map_region`, 해상은 `country_basis=VLIZ:5690`을 표시한다. 유전별 연결, 월별 생산량, 현 가동 상태와 공인 유정 번호는 미확인이다.

희토류 예시는 9058 Karnasurt, 9098 Lovozero, 9162 Tomtor다. 같은 복합체와 하위 광상이 공존한다. 36건은 원본 위치 주석 때문에 보류했고 9005는 경계 검사를 통과하지 못했다. 솔리캄스크는 계속 `processing_references`에서만 읽는다. USGS 2007년 시설표의 마그네슘 공장 운영사가 최신 연감과 달라 과거 좌표를 희토류 처리 시설에 연결하지 않았다.

## 검토할 석탄광

| GEM ID | 이름 | 원본 지역 | 좌표 기준 |
|---|---|---|---|
| M0783 | Tugnuisky | 부랴티야 | 자바이칼 |
| M5659 | Konstantinovsky | 연해주 | 사할린 |
| M5664 | Nikolsky (Sakhalin) | 연해주 | 사할린 |
| M5668 | Udarnovskaya | 연해주 | 사할린 |
| M5660 | Konyukhtinskaya-South | 케메로보 | 좌표 없음 |

지역명 충돌과 국가 경계 충돌은 서로 구분한다. M0784·M1275·M4251·M4275는 원문 지역이 비어 있다. 지도에서 케메로보로 조회되며 원본은 그대로 보존했다.

## 재현·점검

[출처](../../../New%20for%20anti/scripts/resource_monitor/SOURCES.md)와 [재생성 절차](../../../New%20for%20anti/scripts/resource_monitor/README.md)를 참조한다. USGS 희토류·Natural Earth Admin 1·VLIZ 북극해·IHFC 원본 재다운로드 검증, 데이터 테스트 91개, 점검 테스트 4개와 오프라인 점검을 통과했다. 두 빌드 모두 재생성 차이 0건이다. 기존 아프리카 시추 지점은 변경하지 않았다.

main 반영 후 기존 매월 2일 GitHub 점검으로 공개 원본 변경을 확인한다. 리그 수는 기존 `rig_count_v1.json`에서 러시아 계열이 새로 생기는지 확인한다. Baker Hughes에서 러시아 수치를 직접 수집하는 기능은 없다. 자동 게시와 로컬 예약은 없다.
