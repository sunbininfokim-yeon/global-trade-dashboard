# AGENTS.md — 모든 코딩 에이전트용

이 저장소는 여러 CLI 에이전트가 협업한다.

**운영 규칙 정본:** [`docs/ops/README.md`](docs/ops/README.md)  
**소유권 정본:** [`docs/ops/OWNERS.md`](docs/ops/OWNERS.md)

필수 읽기:

1. `docs/ops/GOAL.md`
2. `docs/ops/OWNERS.md`
3. `docs/ops/TASKS.md`
4. `docs/ops/PIPELINE.md`
5. 모델/데이터: `New for anti/scripts/yield_model/DATA_LAYOUT.md`

시작:

```bash
./tools/ops/status.sh
```

역할 요약 (2026-08-04 이후):

- **Cursor** = ops · 제품 통합 · ML · (기본) 프론트/워커 소유  
- **Claude** = 코드 리뷰 · `TASKS` claim 시 대형 UI/아키텍처  
- **Codex** = 좁은 모델/데이터 작업  
- **Antigravity** = 문헌만  

---

## 국가를 대시보드에 올리는 법 (2026-08-07)

**`New for anti/app.js` 는 수정하지 않는다.** 국가 추가에 UI 코드 변경은 필요 없다.

예전에는 `app.js` 의 `CLIMATE_COUNTRIES` 객체를 고쳐야 했고, 두 터미널이 각각
국가를 추가하면 같은 줄에서 충돌했다. 지금은 매니페스트 한 장이 그 자리를 대신한다.

```bash
cd "New for anti/scripts/yield_model"
python3 scaffold_manifest.py <country>     # model.yaml 초안
# TODO 채운 뒤
python3 build_registry.py --check          # 검증
```

스캐폴드가 자동으로 채우는 것: 산지 키·라벨·단위(forecast JSON), 좌표(regions.py
관측점 평균), `model_status`(실측 skill).
사람이 채울 것: `iso`, `label_ko`, `label_en`(월드 GeoJSON 이름과 일치), `view`,
`sources.labels`(기관·URL·데이터 최신 시점), `trade_policy.note_ko`.

**추측으로 채우지 말 것.** 틀린 좌표는 빈칸보다 나쁘다.

### 수정 금지

`New for anti/app.js` · `public/data/climate_registry_v1.json`(CI 생성물) ·
`public/data/admin1/*.json`(생성물) · `.gitignore`

### 자유

`New for anti/scripts/yield_model/{country}/**` ·
`New for anti/public/data/{country}_yield_forecast.json`
국가마다 경로가 달라 동시 작업해도 충돌하지 않는다.

### 학습이 덜 끝났으면

`model_status: training` + `status_note_ko` 로 밝히면 된다. 완성할 필요 없다.
`validated` 는 실측 skill 이 뒷받침해야 CI 를 통과한다.

전체 규격: `New for anti/scripts/yield_model/MODEL_MANIFEST.md`

## 외부 데이터 요청 속도 (2026-12-31 사용자 지시)

모든 세션·에이전트·수집기에 적용한다. 세션끼리는 서로의 요청량을 모른다. 2026-12-30 에 원자재 수집이 1시간 반
동안 10번(7번이 작업 브랜치) 돌아 Google 이 검색을 모두 거절했다.

- 같은 사이트에는 한 번에 하나씩, 4초 이상 간격으로 요청한다. 공식 한도가 더 엄격하면 그쪽을 따른다.
- 429·503 을 받으면 60초 쉬고 한 번만 다시 시도한다. 또 막히면 그 회차는 멈추고 이전 자료를 유지한다.
- 작업 브랜치에서는 실제 수집을 돌리지 않는다. 저장된 자료나 시험용 응답으로 확인하고, 꼭 필요하면 사용자에게 먼저 묻는다.
- 수집을 수동 실행하기 전에 최근 실행 기록을 본다. 3시간 안에 돌았거나 실행 중이면 돌리지 않는다.
- 새 수집기를 만들거나 주기를 늘릴 때는 사이트별 하루 총요청 수를 계산해 PR 에 적는다.
- 차단을 피하려고 주소, 계정, User-Agent 를 바꾸지 않는다.
- `commodity_reports` 의 Google 검색은 main 실행에서만 나간다. 다른 곳에서 꼭 필요하면 `ASK_GOOGLE_NEWS=1`.

## 자원 모니터에 국가·품목을 추가할 때 (2026-12-23)

시설 좌표만 넣고 끝내지 않는다. **그 나라의 수출 항만 위치와 취급 품목까지 같은 작업 범위다.**
계약·출처 후보·금지 사항: [`docs/ops/handoff/2026-12-23-claude-to-codex-resource-ports.md`](docs/ops/handoff/2026-12-23-claude-to-codex-resource-ports.md)

## 미국 선거 주별 데이터 작업 (2026-10-10)

주별 PR을 시작하기 전에 `docs/ops/US_ELECTION_STATE_INPUTS.md`를 읽는다.
주별 검토 입력은 `scripts/election_watch/config/state_evidence/2026/<STATE>.json`에 둔다.
전국 생성 JSON·공용 검토 목록·공용 수집기·`TASKS.md`를 주별 PR에 함께 넣지 않는다.
공용 코드 보강은 별도 기반 PR로 먼저 처리하고, 주별 진행 기록은 주별 인수 문서에 남긴다.
생성 파일 충돌은 Git 텍스트 병합으로 해결하지 않는다. 최신 main과 원래 수집 입력으로 재생성한다.
입력의 다른 주 혼입·기준 자료 충돌은 보류하고, 종전 기준일·영수증과 `house_poll_focus`를 유지한다.
병합·배포는 사용자가 확정한다.

### 모든 세션의 선거 조사 시작 규칙 (2026-10-11)

대화 기록의 오래된 브랜치·PR·순서를 그대로 실행하지 않는다. 현재 checkout과 최신 main의
`docs/ops/US_ELECTION_STATE_INPUTS.md`를 확인하고, 열린 PR·다른 세션·PID/잠금에서 같은 주의 담당을 확인한다.
한 세션은 한 주·한 전용 worktree·한 PR만 맡는다. 다른 세션의 checkout을 전환하거나 수정하지 않는다.
자료만 추가하는 조사에도 이 규칙을 적용한다. 브랜치 이름을 바꾸어 검사를 우회하지 않는다.

미병합 주별 PR 위에 다음 주 PR을 쌓지 않는다. 공용 기능이 필요하면 입력 packet을 포함하지 않는
별도 기반 PR을 만들고, 주별 PR은 그 공통 기반에서 각각 분기하며 의존성을 명시한다.
주별 PR에서는 공용 진행표·에이전트 규칙·수집 코드·전국 산출물을 수정하지 않는다.
공용 JS 테스트의 날짜/fixture 보강도 기반 PR에서 처리한다. 주별 테스트는 해당 주 파일에 둔다.

PR 제출 전 `check_state_packet_changes.py --base-ref <PR-base-SHA> --head-ref HEAD --branch <branch>`를 실행한다.
인수 문서에는 담당 주, checkout/브랜치, base SHA·의존 PR, 실제 신규 수집과 기존 입력 재생성의 구분,
원래 수집일·검사 결과·미완료 항목·다음 주를 남긴다. 다음 주는 최신 사용자 지시와 현행 순서로 결정한다.
다른 세션에 전달할 공통 시작 프롬프트는 `docs/ops/START_PROMPTS.md`의 미국 선거 절을 사용한다.
