# 2026-12-18 자원 모니터 다음 작업 — Codex 인계 (claude)

세 작업: ㄱ 파이프라인 · ㄴ 정유소 · ㄷ 국가 생산량 추이.
(리그 수 원유·가스·기타 분리는 완료·운영 반영 — PR #1421)

## 공통 규칙 (세 작업 모두)
- 레포 CLAUDE.md·AGENTS.md 우선. 작업마다 별도 워크트리·브랜치·초안 PR. 병합·배포는 사용자 확정 후.
- **출력 위치:** `public/data/resource_monitor/` 아래에 새 파일을 두지 않는다(그 폴더의 `refresh.py`가 자기 빌드가 만들지 않은 JSON을 보면 멈춤). 단, ㄴ 정유소를 자원 모니터 빌드에 **모듈로 통합**하는 경우는 예외(빌드가 생성).
- `scripts/resource_monitor/`의 `build.py`·`validate.py`·`manifest.json`은 ㄴ 통합 외에는 수정하지 않는다.
- 국가 매칭은 ISO3, `country_crosswalk.json`은 읽기만.
- 값·좌표·노선은 추정·보간·합산하지 않는다. 출처 없는 값은 비움. 정의·단위·연도·출처 필수.
- 유료 DB(S&P/Platts, Enerdata, Wood Mackenzie, Rystad, BNEF), OSM(ODbL), GEM Wiki 본문(CC BY-NC-SA) 금지.
- 원본 파일(GEM 등 신청서 배포분)은 공개 저장소에 넣지 않는다. URL·바이트·SHA256·수집일만 기록.
- UI 파일(`New for anti/{app.js,index.html,style.css,data.js,trade.js}`, `resource-monitor.*`)과 `.github/workflows/**`는 Claude 소유 — 수정하지 않는다. 스키마가 정해지면 Claude에 공유.
- 인수인계는 `docs/ops/handoff/<날짜>-codex-<주제>.md` 자기 파일에만.

## ㄱ. 파이프라인 (Codex **새 세션** 권장)
- 상세 인계: `claude/pipelines-probe` 브랜치(PR #1419)의 `docs/ops/handoff/2026-12-17-claude-pipelines-to-codex.md` 와 조사 `docs/ops/research/2026-12-17-pipelines-feasibility.md`.
- 출력: `public/data/pipelines/`, 스크립트 `scripts/pipelines/` (위 공통 규칙).
- 원본: GEM GGIT(가스)·GOIT(석유) — **사용자가 신청서로 받아 전달**. 받기 전엔 라이선스 문구·형상 필드·커버리지 확인(P0)만.
- 흐름: ENTSOG(유럽 일별), CER(캐나다), EIA(미국 국경 지점), 그 외 Comtrade 271121 연간(단위 오류·$/t 검사). 값마다 `basis: measured_daily|measured_monthly|annual_trade|rule_estimate`.
- 노선 형상 없는 구간은 직선으로 만들지 않는다 → 목록 전용 + 검토 대기열.
- Claude: 지도 레이어(PathLayer), GGIT·GOIT 릴리스 확인을 `resource_monitor_watch.yml`에 추가.

## ㄴ. 정유소 (기존 자원 모니터 세션)
- **P0 먼저(빌드 전 보고):** Climate TRACE 정유소(oil refining) 자산 데이터
  - 원문 라이선스(제3자 설명으로는 CC BY 4.0, 미확인), 다운로드 경로·버전, 필드(좌표·용량·운영사·상태), 국가 수·정유소 수
  - **사우디 자잔(Jazan) 정유단지 포함 여부**, 사우디 전체 건수
  - 좌표 정확도(시설 점인지 행정구역 대표점인지)
- 보조 후보(지역 한정, CC BY): Geoscience Australia 정유소, HELCOM 발트해. 미국 HIFLD(정부 자료).
- 통과하면: 시설 유형 `oil_refinery`로 자원 모니터 빌드에 모듈 추가(commodity `oil`), 용량은 단위·기준연도와 함께 `metrics(kind=capacity)`. 기존 희토류 `refinery`와 유형 이름이 겹치지 않게.
- 전 세계 공개 자료가 없으면 국가별 상태를 `no_public_data`로 두고 보고.

## ㄷ. 국가 생산량 추이 (기존 자원 모니터 세션)
화면은 이미 준비됨(PR #1422): `public/data/energy_production/national_v1.json`이 생기면 원유·가스·석탄 막대가 자동 표시. 금속은 `country_summary.json`.

1. **에너지(원유·가스·석탄) — 전 세계, 연간**
   - 스크립트 있음: `New for anti/scripts/energy_production/build_national.py` (EIA API v2, `EIA_API_KEY` 필요, 제품·활동·단위 코드는 이름으로 조회). **아직 한 번도 실제 EIA에 실행되지 않았다** — 첫 실행에서 제품명·단위 선택 로그를 확인하고 필요하면 고칠 것.
   - 키 없는 대안: EIA 국제 통계 CSV(`https://www.eia.gov/international/data/csv/…`, `scripts/energy_demand/balance_sources.py`가 이미 석탄·가스에 사용). 원유 파일명은 확인 필요.
   - 출력 구조 유지: `countries[ISO3][oil|gas|coal].production[] = {value, unit, year, basis, source:"eia_intl", estimated}`.
   - 원유는 "리스 콘덴세이트 포함 원유"(NGL 제외)로 정의 명시.
2. **원유·가스 월간 (선택)** — JODI 생산(INDPROD). 재배포 조건 원문 확인 후, 불명확하면 제외. TOTCRUDE는 NGL 포함 → basis 명시. EIA 연간과 합치지 않고 별도 계열.
3. **철광석·철강** — 이미 받은 USGS MCS/MYB 파일에서 `country_summary.json`에 `iron_ore`, `steel` 추가(Codex 빌드 안에서).
4. **금속 범위 확장** — `country_summary.json`을 MENA·동남아 → 전 세계 국가로.
- 검증: 국가·품목·출처별 시계열이 원본과 일치, 단위 혼합 없음, 추정 표기 분리.

## 순서 (권장)
1. 기존 세션: 앞선 인계의 A·B(정밀 국경 재판정, 검토 결정 파일) → **ㄷ-1 에너지(사우디부터)** → ㄷ-3·4 → ㄴ P0 → 지역 확장(중남미 …)
2. 새 세션: ㄱ 파이프라인 P0 → (사용자가 GGIT·GOIT 전달 후) 빌드
3. Claude: 각 PR 미리보기·검증, 파이프라인 레이어, 정유소 유형 화면 반영, 월간 점검 항목 추가

## 참고 문서
- `docs/ops/handoff/2026-12-16-codex-resource-monitor-data.md` (데이터 구조)
- `docs/ops/handoff/2026-12-17-claude-resource-monitor-review-rules.md` (검토 규칙 A~E, 월간 점검)
