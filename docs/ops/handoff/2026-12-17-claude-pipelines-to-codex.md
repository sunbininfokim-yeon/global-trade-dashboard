# 2026-12-17 자원 모니터 — 파이프라인 레이어 (claude → Codex 인계, 데이터 범위)

조사 근거: `docs/ops/research/2026-12-17-pipelines-feasibility.md` (Actions 프로브 4회, PR #1419).
자원 모니터 현행 구조: `2026-12-16-codex-resource-monitor-data.md`, `2026-12-17-claude-resource-monitor-review-rules.md`.

## 사용자 결정 (2026-12-17)
- 파이프라인은 새 메뉴가 아니라 **원자재 › 모니터링 › 자원 모니터**의 레이어로 붙인다.
- **해저 구간 포함** (노드스트림, 튀르크스트림, 블루스트림, 랑겔레드·유로파이프, 메드가스·트랜스메드, 그린스트림, TAP 해저, 발틱커넥터·발틱파이프 등).
- 자원 모니터와 같은 분담: **데이터 = Codex**, UI·워크플로·배포 = Claude.

## 원본 (자원 모니터와 같은 규칙)
- GEM **GGIT(가스 파이프라인)**, **GOIT(석유 파이프라인)**. CC BY 4.0. 신청서로 받는 공식 다운로드만 쓴다 — 우회 자동화 금지.
  원본은 사용자 PC에만 두고 저장소에 넣지 않는다(공개 저장소). GEM 지도용 공개 GeoJSON 주소는 프로브 시점 404라 쓰지 않는다.
- 받은 뒤 확인: 노선 형상 필드(WKT/GeoJSON), 용량·단위, 상태, 시작·종착국, 경유국, 해상/육상(onshore/offshore) 구분 유무, 필드별 라이선스 문구 → `SOURCES.md`.

## Codex 할 일
1. **노선 정규화** — `scripts/resource_monitor/pipelines.py`(이름은 Codex 판단)
   - 상태: 운영·건설·중단(노드스트림 등)만. 제안·취소는 제외 또는 별도.
   - 국경을 넘거나 해저 구간이 있는 노선 우선. 국내 노선은 용량 상위만(크기 예산 협의).
   - 형상 단순화(세계·국가 줌에서 충분한 수준), 좌표 소수 4자리. 결과 크기 보고.
   - 구간 단위: 해저/육상, 국가별 구간을 나눠 `segments[]`에 `{country_iso3 | "sea", offshore: bool, path}`.
   - 형상 없는 노선은 지어내지 않는다 → 자원 모니터 규칙과 같이 목록 전용 + 검토 대기열.
2. **흐름 연결** (노선 ID ↔ 측정점)
   - 유럽: ENTSOG `operationalData` Physical Flow 일별(kWh/d). 역외 진입점(Dornum, Emden, Easington, St Fergus, Dunkerque,
     Zeebrugge, Mazara del Vallo, Gela, Melendugno(TAP), Strandzha 2, Almería, Tarifa 등)과 노선 매핑. 지점 양쪽 TSO 이중 집계 주의.
   - 캐나다: CER throughput CSV(지점 위경도 포함). 미국: EIA API v2 `natural-gas/move/poe1·poe2`.
   - 그 밖: Comtrade 271121 국가쌍 연간(미러 보정 + **$/t 검사 → 금액÷기준가격 환산**; USA→MEX 단위 오류 하드 필터).
     원유 육상분은 `bulk_trade_mix` 규칙표 값을 '추정'으로만.
   - 값마다 `basis: measured_daily | measured_monthly | annual_trade | rule_estimate` 와 출처·기준일.
3. **출력**: `public/data/pipelines/` (예: `routes.json` 형상, `flows.json` 값), 스크립트는 `scripts/pipelines/`. 필드 이름 확정 전에 Claude에 스키마 공유.
   - **`public/data/resource_monitor/` 아래에 두지 않는다.** 자원 모니터 `refresh.py`는 자기 빌드가 만들지 않은 JSON이 그 폴더에 있으면 갱신을 멈춘다.
   - `scripts/resource_monitor/`의 `build.py`·`validate.py`·`manifest.json`은 수정하지 않는다. 파이프라인 검증은 자체 스크립트로.
   - 국가 연결은 자원 모니터와 같은 ISO3 기준(`country_crosswalk.json`은 읽기만).
4. 테스트·자체 검증 스크립트(`scripts/pipelines/validate.py` 등): 형상 없는 노선이 지도 파일에 들어가지 않을 것, 모든 흐름 값에 basis·출처가 있을 것.

## Claude가 맡는 것
- UI: 자원 모니터 지도(평면 MapView → `PathLayer` 사용 가능)에 노선 레이어, 색=상품, 굵기=용량, 채움=실측/추정 흐름, 중단 노선 점선.
- **안보 리스크 구간**: 편집 설정(해운보험 `config/shipping_insurance.json`과 같은 방식, 이유 2~3줄·기준일·출처). 데이터 파이프라인과 분리.
- 수집 워크플로(ENTSOG/CER/EIA 주기 수집) — Codex 스크립트를 Actions에서 실행. 월간 원본 점검 `resource_monitor_watch.yml`에 GGIT·GOIT 릴리스 확인 추가.

## 사용자 할 일
- GEM 신청서로 GGIT·GOIT 최신 파일 받기.

## 세션 분담 (2026-12-17 추가, 자원 모니터 세션과 합의)
- 파이프라인은 **Codex 새 세션**, 자원 모니터 지역 확장(A·B → 중남미 …)은 기존 Codex 세션. 각자 별도 워크트리·브랜치.
- 두 세션이 공유하는 파일은 없게 한다(위 출력 위치 규칙). 공통 규칙(ISO3, 형상·수치 추정 금지, 검토 대기열 분리)은 같다.
- GGIT·GOIT 릴리스 확인은 Claude가 `resource_monitor_watch.yml`에 추가한다.
