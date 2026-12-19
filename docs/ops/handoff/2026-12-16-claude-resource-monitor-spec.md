# 자원 모니터(Resource Monitor) 구조 설계 — Codex 인계용 · 2026-12-16 claude

> 상태: **구조 설계만. UI·데이터 변경 없음.** 이 문서를 Codex가 받아 데이터 파이프라인을 만들고,
> Claude가 UI를 붙인 뒤 검증·배포한다. 병합·배포는 사용자 확정 후.
> 이전 기획(국가 카드 안 "자원" 섹션안)은 `2026-12-16-claude-resource-map-plan.md`. 이 문서가 그것을 대체한다:
> 사용자 지시로 **원자재 › 모니터링 열에 별도 화면**으로 간다.
> 숫자는 지어내지 않는다. 확인 못 한 것은 "미확인"이다.

## 1. 무엇을 만드나

- 메뉴: 원자재 › **모니터링** 열에 `자원 모니터` 추가 (`data-target="resource_monitor"`).
  현재 열: 수출통제 모니터(`export_controls`), 작황 모니터(`climate`) → 그 아래에 셋째 항목.
- 범위(사용자 지정): **에너지 · 광석 · 금속 · 철강**.

| 분류 | 시설 유형(`facility_type`) | 1차 원자재 키 |
|---|---|---|
| 에너지 | `oil_gas_field`(유전·가스전), `coal_mine` | `oil`, `gas`, `coal` |
| 광석 | `ore_mine` | `iron_ore` (후속: `manganese`, `chromium`, `bauxite`) |
| 금속 | `metal_mine` (후속: `smelter`/`refinery`) | `copper`, `nickel`, `lithium`, `cobalt` … (2차) |
| 철강 | `steel_plant` (고로·전기로·DRI) | `steel` |

원자재 키는 `data.js`에 있는 키를 그대로 쓴다(`iron_ore`, `copper`, `nickel`, `steel` 등). 새 키를 만들지 않는다.

## 2. 화면 동작

### 2.1 세계 화면 (진입 시)
- 지도: 국가 폴리곤을 **해당 필터의 시설 수**로 단계 색칠(0이면 무색, 자료 상태가 `no_public_data`면 빗금/회색 + 범례에 표기).
- 상단 필터 칩: 분류(에너지/광석/금속/철강) → 원자재(원유·가스, 석탄, 철광석, 철강 …). 복수 선택 가능.
- 좌측 패널: 선택 필터의 국가 순위(시설 수, 자료 있으면 생산량), 출처·기준일.
- 세계 화면에서는 점을 찍지 않는다(수만 개). 국가 단위 집계만.

### 2.2 국가 클릭 → 국가 화면
1. 지도가 해당 국가 bbox로 줌. 국가 폴리곤 강조.
2. 그 국가 시설 샤드(`countries/<ISO3>.json`)를 받아 **점 마커**로 표시. 색 = 시설 유형, 크기 = 규모 값이 출처에 있을 때만(없으면 고정 크기 — 크기를 추정하지 않음).
   위치 정확도가 `approximate`이면 속 빈 원.
3. 우측 패널 카드 순서:
   1. 국가 요약: 원자재별 국가 생산량·매장량(출처 있는 것만, 출처·기준연도·정의 병기). 리그수는 기존 `rig_count_v1.json` 재사용(원유·가스일 때만).
   2. 시설 목록: 유형별 그룹, 정렬 = 출처에 있는 생산/용량 값 내림차순, 없으면 이름순. 행 = 이름 · 운영사 · 상태 · 원자재.
   3. 자료 상태 줄: "GEM 유전·가스전 추적기 2026-xx 릴리스 기준 N곳 / 이 국가는 출처에 없음(공개 자료 없음)" 등.
4. 마커 또는 목록 행 클릭 → 시설 상세: 이름, 유형, 원자재, 운영사·소유 지분(출처가 준 그대로), 상태, 용량/생산/매장(있을 때만, 단위·연도), 좌표 정확도, 출처 링크, 데이터 기준일.
5. 뒤로가기(세계) 버튼. 다른 국가 클릭 시 바로 전환.

### 2.3 "없음"을 숨기지 않는다
국가×분류마다 상태를 하나 가진다:
- `ok` — 시설 있음
- `none_in_source` — 출처가 이 나라를 다루지만 시설 0 (= "이 출처 기준 0곳", 실제 0이라는 뜻 아님)
- `not_covered` — 출처 커버리지 밖
- `no_public_data` — 찾아봤지만 재배포 가능한 공개 자료 없음
- `license_pending` — 자료는 있으나 라이선스 확인 전이라 비공개
화면 문구는 상태별로 고정 문장을 쓰고, 상태를 숨기거나 0으로 바꾸지 않는다.

## 3. 프론트엔드 구조 (Claude 담당)

수출통제 모니터와 같은 방식이다.

- 새 파일: `New for anti/resource-monitor.js` + `resource-monitor.css`, 전역 `window.ResourceMonitor = { mount(host), unmount() }`.
- `app.js`는 **어댑터 하나만**: `resourceMonitorHost()` (= `exportControlsHost()` 복제: `GeoJsonLayer`, `ScatterplotLayer`, `worldBaseLayers`, `loadWorldGeo`, `resolveIso3`, `setMap`, `updateLayers`, `setPanels`, `setHeader`, `showTooltip`), 메뉴 분기 1곳, `MAP_PICK_FALLBACK_VIEWS`에 `'resource_monitor'` 추가, 화면 전환 시 `unmount()`.
- `index.html`: 메뉴 링크 1줄, 패널 컨테이너 1개, 범례 1개, css/js 태그.
- **지도 뷰**: 수출통제 모니터처럼 `MapView({ repeat: true })` 평면 지도. 국가 줌이 핵심이라 평면이 맞다.
  (CLAUDE.md의 "Arc/Line/TextLayer 안 그려짐"은 `_GlobeView` 한정. MapView에서는 정상이지만, 라벨은 우선 HTML 오버레이로 하고 TextLayer는 스파이크 후 결정.)
- 마커: `ScatterplotLayer`(레포에서 이미 사용). `IconLayer`는 레포 사용 이력이 없어 쓰지 않는다.
- 클릭: 수출통제와 같은 포인터 폴백 경로. 국가 클릭은 `feature.id`(ISO3) → `host.resolveIso3()`. **국가명 문자열로 매칭하지 않는다.**
- 비동기 가드: 샤드 로드 후 `isActive()`와 현재 선택 ISO3를 다시 확인하고, 바뀌었으면 버린다.
- 규칙 유지: `setProps({ onAfterRender: null })` 금지(`() => {}`), 수출통제 표시를 이 화면에 붙이지 않는다.

## 4. 데이터 구조 (Codex 담당)

```
New for anti/public/data/resource_monitor/
  manifest.json                 # 버전, 모듈 목록, 출처·라이선스·릴리스일, 분류/원자재 정의
  index.json                    # 세계 화면용: 국가(ISO3)×원자재별 시설 수 + 상태
  country_summary.json          # 국가×원자재 생산량·매장량 (출처별 병렬, 합산 금지)
  country_crosswalk.json        # 출처의 국가 표기 → ISO3 (명시적 표, 실행 중 퍼지 매칭 금지)
  countries/<ISO3>.json         # 국가 화면용 시설 샤드 (클릭 시 로드)
  audit/geo_check_report.json   # 좌표 검증 결과 (커밋, UI는 안 읽음)
New for anti/scripts/resource_monitor/
  README.md  fetch_*.py  build.py  validate.py  tests/
```

샤드로 나누는 이유: 전 세계 시설을 한 파일로 주면 크다(GEM 추적기 합계 수만 행 예상 — 정확한 수는 미확인). 세계 화면은 `index.json`만, 국가 화면은 그 나라 샤드만 받는다. 파일 하나는 수 MB 이하로 유지.
"분류별 모듈을 한 파일로 합치지 말 것" 규칙(수출통제)과 같은 취지.

### 4.1 시설 레코드

```jsonc
{
  "id": "gem-goget:<원본 unit id>",          // 출처 접두사 + 원본 ID. 안정적이어야 함
  "name": "…",                                // 출처 표기 그대로 (영문). 한글명은 확인된 것만 name_ko
  "facility_type": "oil_gas_field",
  "commodities": ["oil", "gas"],              // data.js 키
  "country_iso3": "SAU",
  "shared_with": [],                          // 공동개발구역 등 (예: 사우디–쿠웨이트 분할지대)
  "location": { "lon": 0.0, "lat": 0.0, "accuracy": "exact|approximate|unknown", "setting": "onshore|offshore|unknown" },
  "status": "operating|development|discovered|shut_in|closed|unknown",   // 출처 값 → 정규화 표, 원값도 status_raw로 보존
  "operator": "…", "owners": [{ "name": "…", "share_pct": null }],      // 출처에 없으면 null. 추정 금지
  "metrics": [                                // 있을 때만. 단위·연도·정의 필수, 소스 원값 보존
    { "kind": "production|capacity|reserves", "value": 0, "unit": "…", "year": 2025, "basis": "출처 정의 문구" }
  ],
  "geo_check": "ok|offshore_ok|near_border|mismatch",
  "source": { "dataset": "GEM GOGET", "release": "YYYY-MM", "url": "…", "license": "CC BY 4.0" }
}
```

### 4.2 국가 요약 (`country_summary.json`)
`[ISO3][commodity] = { production: [{value, unit, year, source}], reserves: [...], status }`.
출처가 둘이면 배열에 둘 다 넣는다(예: EIA와 EI). 평균·합산·보정 금지.

## 5. 지도–시설 매칭 규칙 (핵심)

지도 폴리곤 = johan `countries.geo.json`(app.js `COUNTRIES_GEOJSON`), feature `id` = ISO3. 이 파일이 기준이다.

1. **매칭 키는 ISO3.** 출처의 국가 필드 → `country_crosswalk.json` → ISO3. 표에 없는 국가 표기는 빌드 실패(조용히 버리지 않음). 지도 feature가 없는 ISO3도 목록으로 보고.
2. **좌표 검증(빌드 시)**: 같은 geojson으로 point-in-polygon.
   - 육상 점이 자기 나라 폴리곤 안 → `ok`
   - 밖이지만 경계에서 가까움(johan 폴리곤이 저해상도라 해안·국경 점이 밖으로 떨어짐) → `near_border` (허용 거리 값은 Codex가 실측 분포 보고 제안, 문서화)
   - 해상(`setting: offshore`) → 가장 가까운 국가가 자기 ISO3이면 `offshore_ok`
   - **다른 나라 폴리곤 안**에 떨어짐 → `mismatch`, 빌드 실패 목록에 올려 사람이 판정
   - 좌표를 옮기거나 보정하지 않는다. 판정만 한다.
3. **특수 지역**: 공동개발구역(사우디–쿠웨이트 분할지대 등)은 `country_iso3` 하나 + `shared_with`. 분쟁·미승인 지역(johan에서 id가 `-99`이거나 없는 곳: 서사하라·소말릴란드·코소보 등)은 출처의 국가 표기를 따르되 `audit`에 별도 목록. 이 규칙은 매번 표로 남긴다.
4. **프론트**: 국가 클릭 → ISO3 → `countries/<ISO3>.json`. 샤드 안 시설만 그린다. 다른 나라 시설을 bbox로 끌어오지 않는다.
5. **좌표계**: [경도, 위도] 순서, WGS84. 소수 5자리 이하로 반올림(정확도 이상으로 정밀해 보이지 않게).

## 6. 데이터 소스 후보

라이선스는 이 세션의 웹 검색 결과 기준이며 **원문 다운로드 파일의 라이선스 표기를 Codex가 직접 확인**해야 한다.

| 용도 | 소스 | 라이선스(검색 기준) | 비고 |
|---|---|---|---|
| 유전·가스전 | GEM Global Oil and Gas Extraction Tracker (GOGET) | CC BY 4.0 | 운영사·지분·상태·생산·매장·위치. 매장량 정의는 원출처별로 상이. 사우디 커버리지 미확인 |
| 석탄광 | GEM Global Coal Mine Tracker | GEM 트래커 데이터 일반 CC BY 4.0("달리 명시 없으면") | 파일별 확인 필요 |
| 철광석 광산 | GEM Global Iron Ore Mines Tracker | 미확인(다운로드 제공은 확인) | |
| 제철소 | GEM Global Iron and Steel Tracker(구 Steel Plant Tracker) | GEM 일반 CC BY 4.0 | |
| 주의 | GEM Wiki(gem.wiki) 본문 | **CC BY-NC-SA** — 상업 이용 제한 | **위키 본문 긁어 오기 금지.** 다운로드 데이터만 사용 |
| 금속 광산(구리·니켈 등) | USGS MRDS | 퍼블릭 도메인(USGS 페이지 표기) | 오래된 레거시, 미국 외 커버리지 불완전 → 보조용 |
| 금속 광산 | 광산 폴리곤 데이터(Tang & Werner 2023 Zenodo, Maus 2025 원자재 연결판) | **미확인** | 확인 전 사용 금지 |
| 국가 생산·매장(금속) | USGS Mineral Commodity Summaries (CSV 데이터 릴리스) | 미국 정부 자료, 명시 확인 필요 | 연 1회, 비연료 광물 |
| 국가 생산·매장(에너지) | EIA International (API) / JODI / Energy Institute | EIA 퍼블릭 도메인 기록, JODI·EI 미확인 | 이전 기획 문서 표 참조 |
| 리그수 | Baker Hughes (레포에 이미 있음) | 출처 표기 조건 사용 허용(FAQ) | `rig_count_v1.json` 재사용 |
| 쓰지 않음 | S&P/SNL, Rystad, Wood Mackenzie, Enverus, OSM 파생(ODbL) | 유료 또는 share-alike | |

결론: **에너지·광석·철강은 GEM 트래커 4종으로 한 번에 뼈대가 선다.** 금속은 같은 품질의 공개 전 세계 시설 DB를 아직 확인 못 했다 → 2차.

## 7. 단계

| 단계 | 담당 | 내용 | 완료 기준 |
|---|---|---|---|
| P0 | Codex | 4개 GEM 다운로드 파일의 라이선스 문구 원문 확인·기록, 각 파일 행 수·필드 목록·국가 수 보고, 사우디 포함 여부 | `scripts/resource_monitor/SOURCES.md`에 원문 인용과 확인일 |
| P1 | Codex | 수집·정규화·crosswalk·샤드·index 빌드, 좌표 검증, 감사 보고, 테스트 | `validate.py` 통과: 스키마, crosswalk 누락 0, `mismatch` 목록 사람 검토 완료, 출처 없는 metric 0 |
| P2 | Claude | 자원 모니터 화면(세계 집계 → 국가 줌 → 마커·목록·상세) | 로컬 렌더 확인(스크린샷), 비동기 가드, 상태 문구 |
| P3 | Codex+Claude | 국가 요약(생산·매장, 리그수 연결) | 출처 병렬 표시 |
| P4 | Codex | 금속(구리·니켈·리튬·코발트) 소스 확정 후 추가, 제련소 | 라이선스 확인 후에만 |

## 8. Codex에게 넘길 작업 지시 (복사용)

```
레포 CLAUDE.md·AGENTS.md를 먼저 읽고 따르세요. 작업 브랜치 codex/resource-monitor-data, main 직접 push 금지.
설계 문서: docs/ops/handoff/2026-12-16-claude-resource-monitor-spec.md (4~7절).

할 일 (데이터만, UI 파일 New for anti/{app.js,index.html,style.css,data.js}와 resource-monitor.js는 건드리지 말 것):
1. P0: GEM 추적기 4종(유전·가스전, 석탄광, 철광석 광산, 제철소)의 최신 다운로드 파일을 받아
   라이선스 문구를 원문 그대로 SOURCES.md에 기록. 행 수·필드·국가 수·사우디 포함 여부 보고.
   원본 파일은 커밋하지 말고 cache/ 또는 외부 경로에 두고 URL·바이트 수·SHA256만 기록.
2. P1: New for anti/scripts/resource_monitor/ 에 fetch/build/validate 작성.
   출력은 New for anti/public/data/resource_monitor/ (manifest, index, country_crosswalk, countries/<ISO3>.json, audit/).
   스키마는 문서 4.1, 매칭 규칙은 5절. 국가 매칭은 ISO3, 지도 기준은 johan countries.geo.json.
3. 규칙: 값을 추정·보간·합산하지 않는다. 출처에 없는 필드는 null. 상태(ok/none_in_source/not_covered/
   no_public_data/license_pending)를 국가×원자재마다 기록. GEM Wiki 본문은 쓰지 않는다(CC BY-NC-SA).
   Supabase는 이 작업에서 쓰지 않는다(정적 JSON).
4. 테스트: 스키마 검증, crosswalk 누락 0, 좌표 검증 결과(mismatch 목록은 PR 본문에 표로), 파일 크기.
5. 인수인계: docs/ops/handoff/<날짜>-codex-resource-monitor-data.md. PR은 초안으로, 병합은 사용자 확정 후.
```

## 9. 남은 결정 (사용자)
1. 1차 원자재: 원유·가스 / 석탄 / 철광석 / 철강 4개로 시작해도 되는지.
2. 금속(구리 등)은 소스 확정 전까지 메뉴에 "준비 중"으로 둘지, 숨길지.
3. 세계 화면 색칠 기준: 시설 수(제안) vs 국가 생산량.
