# 중남미·카리브해 위치 보강 · Claude 인계

로컬 `codex/resource-latam-locations`는 [러시아 지도 보강](2026-12-21-codex-resource-russia-locations.md) 커밋 `b95801546`에서 시작했다. 이번 변경은 기존 중남미 시설 위에 별도로 조회하는 자료다. UI·송유관·워크플로·배포는 변경하지 않았다. 모든 파일은 `New for anti/public/data/` 기준이다.

## 시추 지점

`wells/latin_america/index.json`의 shards에서 선택한 국가 경로만 읽는다. 신규 원본으로 확인한 지점은 37,785곳이다. 시추 상태와 생산량은 독립적인 자료다.

| 국가 | 경로 | 화면 검증 |
|---|---|---|
| 아르헨티나 | ARG/active-*.json | 2025-02-04 당시 원유 18,854곳, 가스 3,002곳이 ACTIVE와 PRODUCING으로 기록됐다. 현시점 가동으로 표시하지 않는다. |
| 아르헨티나 | ARG/other-*.json | 폐공, 관측, 일시 중단 등 15,812곳이다. status_raw와 status_ogim을 구분한다. 두 그룹의 전체 원유정 32,760곳과 가스정 4,908곳 중 37곳은 해상이다. |
| 멕시코 | MEX/ihfc.json | 과거 탐사 100곳 중 해상 15곳이다. |
| 볼리비아·페루·칠레 | BOL·PER·CHL 각각의 ihfc.json | 과거 탐사 지점이 각각 8곳, 8곳, 1곳이다. 현재 상태와 운영사는 미확인이다. |

아르헨티나 검증 예시는 ARG/active-9.json의 ogim:2949353이다. 원본 FAC_ID 212, 명칭 CH.CH.EALE.X-1, 원유, 운영사 COLHUE HUAPI S.A.다. 이름만으로 유전을 매칭하지 않는다. 기존 브라질은 wells/BRA, 콜롬비아·베네수엘라는 wells/SGC에서 읽는다. 신규 파일에는 세 국가의 자료를 중복 수록하지 않았다. 가장 큰 신규 시추 파일은 480,063바이트다.

## 기존 시설과 함께 표시할 자료

`resource_monitor/manifest.json`에서 latin_america_supply가 가리키는 파일을 연다. countries[ISO3]에 47개 국가·지역 항목이 있다.

- rig_key로 `rig_count_v1.json`의 by_country 및 by_country_drill_for를 읽는다. 12개국 중 페루는 2026-04의 실제 값 0까지 제공한다. 최신 월을 글로벌 자료로 고정하지 않는다. 나머지 11개국은 2026-10까지 있다. 키가 null인 국가에는 0을 표시하지 않는다.
- coal_locations는 기존 GEM 시설 ID와 연결한다. 콜롬비아 30, 브라질 9, 멕시코 6, 베네수엘라 4, 아르헨티나·칠레·페루 각 1곳에서 주·도 표기와 좌표가 일치했다. 정확도는 기존 26곳 exact, 26곳 approximate를 유지한다.
- rare_earth_geology.points는 기존 광산과 구분하는 지질 정보다. 브라질 115, 아르헨티나 13, 페루 9, 멕시코 8, 베네수엘라·우루과이 각 6, 자메이카 4, 볼리비아 3, 파라과이 2, 칠레·수리남 각 1곳이다. category_raw가 Deposit인 37건만 확정 분류 광상으로 표시한다. 나머지 131건은 산출지·광화 징후 및 불확실 분류다. production_raw로 현재 가동을 확정하지 않는다.

## 운영

[원본과 제외 기준](../../../New%20for%20anti/scripts/resource_monitor/SOURCES.md) 및 [재생성 절차](../../../New%20for%20anti/scripts/resource_monitor/README.md)를 참조한다. OGIM 전체를 복제하지 않고 아르헨티나 조회에 필요한 24개 구간을 따로 재다운로드해 해시와 산출물을 대조했다. 중남미 시추는 refresh_latin.py, 광상과 지역 검사는 refresh.py가 생성한다. 기존 월간 GitHub 점검은 main 반영 후 새 OGIM 배포판과 해역 경계 변경, 공개 JSON 및 리그 시계열 정렬을 확인한다. 자동 배포는 없다.

데이터 테스트 96개, 점검 테스트 4개 및 오프라인 점검을 통과했다. 중남미·아프리카·러시아 시추 및 전체 시설 재빌드 차이는 0건이다. 화면 연결과 브라우저 검증은 별도 작업이다.
