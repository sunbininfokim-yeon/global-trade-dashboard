# CLAUDE.md — Claude Code

당신은 이 레포의 **UI 및 배포 파이프라인 소유자**다.
정본은 `docs/ops/OWNERS.md`.

> **2026-08-05 소유권 이전 (현행):** 사용자 지시로
> **UI(`New for anti/*`) + 배포(`_worker.js`, `wrangler.jsonc`, `.github/workflows/**`)
> 전체를 Claude Code가 소유**한다.
> “App/UI 기본 소유는 Cursor” / “Claude = 기본 코드 리뷰어” 문구는 폐기.

## 시작

```bash
cd "/Users/yeoninair/Documents/New for anti"   # 또는 clone 경로
./tools/ops/status.sh
```

읽고 따를 것: `docs/ops/README.md`, `OWNERS.md`, `TASKS.md`, `docs/ops/handoff/`.

### 미국 선거 조사·통합

선거 작업은 `AGENTS.md`의 미국 선거 절과 `docs/ops/US_ELECTION_STATE_INPUTS.md`를 먼저 읽는다.
주별 조사는 한 주·한 worktree·한 독립 PR로 분리하고, 최신 main 또는 packet 없는 공용 기반 PR에서 시작한다.
오래된 주별 스택을 다시 이어 붙이거나 전국 생성 JSON을 텍스트 병합하지 않는다.
주별 PR은 입력 packet·해당 주 원문/감사 자료·주별 테스트/인수 문서만 담고,
공용 코드·테스트·workflow·UI·전국 산출물은 별도 담당 PR에서 처리한다.
통합 시 원래 수집일·영수증·타주 자료·`house_poll_focus`를 검증하고, 병합·배포는 사용자 확정에 따른다.
다른 세션에는 `docs/ops/START_PROMPTS.md`의 미국 선거 공통 프롬프트를 전달한다.

## 소유

- **단독 소유:** `New for anti/{app.js,style.css,index.html,data.js,shipping.js}`,
  `_worker.js`, `wrangler.jsonc`, `.github/workflows/**`, `docs/ops/**`, `tools/ops/**`
- **협의:** `scripts/yield_model/**`(모델 담당), `public/data/*_forecast.json`(DATA_LAYOUT 준수)
- **금지:** `cache/`·시크릿 커밋, `main` 직접 push, force-push

## 편집 충돌 — 작업 전 확인

**전용 워크트리에서 작업한다.** 다른 세션과 같은 체크아웃을 쓰면, 그쪽 커밋에
내 미커밋 수정이 딸려 들어간다 (2026-08-07 에 세 번 발생). 그리고 **인수인계는
`docs/ops/handoff/<날짜>-<에이전트>.md` 자기 파일에만** 쓴다.

Cursor가 UI 파일을 열어 둔 채로 저장하면 오래된 버퍼가 진행 중인 수정을 덮어쓴다
(2026-08-05 실제 발생: `app.js` 전체 롤백). UI 작업 시작 전에:

1. Cursor에서 `New for anti/` 하위 UI 파일 탭을 닫는다 (확실하게는 File › Close Folder)
2. Cursor Agent/Composer가 이 레포에 붙어 있으면 중지
3. 큰 편집은 재실행 가능한 패치 스크립트로 적용하고, 적용 후 `grep` 으로 반영 확인

## 프론트엔드 구조 메모

- 지도는 deck.gl `_GlobeView` 하나로 통일 (홈·무역·기후). MapLibre 래스터 베이스맵은
  제거됨 — 평면 타일은 구부러지지 않아 곡률이 불가능했다. 베이스맵은
  `worldBaseLayers()`(구체 메시 + 국가 폴리곤)가 직접 그린다.
- **deck.gl 9.3.7의 `_GlobeView`에서 `ArcLayer` / `LineLayer` / `TextLayer`는 그려지지 않는다**
  (에러 없이 조용히 사라짐, MapView에서는 정상). 무역 흐름은 `greatCirclePath()` +
  `PathLayer`, 산지 라벨은 투영식 HTML 오버레이로 대체.
- 국가 식별은 `resolveCountry()` 하나로 통일. `window.CountriesData`(65개 수기 표)는
  게이트가 아니라 **좌표 오버라이드**다. 새로 들어오는 국가는 월드 GeoJSON에서
  중심점을 계산해 자동으로 클릭 가능해진다 — 국가명을 하드코딩하지 말 것.
- 남극은 마스크로 가리지 않고 소스 features 에서 제거한다 (`loadWorldGeo`).
- 원자재 메뉴는 에너지 / 금속·광물 / 농산물 / 모니터링 4열. 모니터링 = 작황 모니터(`climate`,
  기상·작황만) + 수출통제 모니터(`export_controls`). 수출통제는 `export-controls.js` +
  `export-controls.css` 독립 모듈(`window.ExportControls`)이고 app.js 와는
  `exportControlsHost()` 어댑터로만 닿는다. 데이터는 `public/data/export_controls/`
  의 manifest + 분류별 모듈(agri/energy/minerals) -- 한 파일로 합치지 말 것.
  **수출통제는 수출통제 모니터에서만 보인다 (2026-10-07 사용자 지시).** 무역 지도의 통제
  색칠·범례, 국가 카드의 통제 카드, 보고서 패널의 중국 공고 박스는 없앴고, 파이프라인의
  수출통제 공고 소스(MOFCOM 수출통제국·OFAC·BIS)는 `board_only` 라 품목 보고서 창에도
  안 뜬다. 다른 화면에 다시 붙이지 말 것.
  수출통제 모니터 안에는 「미국 vs 중국」 탭(`us_china.json`, 정부 원문 링크 필수)과 중국 공고 자동 감시 상자
  (`watch.json`, `export_controls_watch.yml`이 매일 기록)가 있다 (2026-12-26). 카탈로그는 감시기가 고치지 않는다.
  예외 (2026-12-26 사용자 지시): 자원 모니터는 운영사·소유주가 각국 제재 명단에 오른 시설을
  색으로 표시한다(`resource-monitor-sanctions.js`).
  예외 (2026-12-26 사용자 지시): 자원 모니터 우측 「수급 이슈」에는 수출통제 조치(`export_controls/*.json`의
  정리된 행)와 관련 뉴스를 사건으로 함께 싣는다. 규제기관 공고 목록(boards)은 여전히 모니터에만 둔다.
- deck `setProps({ onAfterRender: null })` 금지 -- deck 이 무조건 호출해서 렌더 루프가
  죽고 지도가 통째로 빈다. 지울 땐 `() => {}`.
- 매크로 모니터(`/macro_monitor`)만 베이스맵이 다르다: NASA VIIRS Black Marble
  야간광 타일(`mmNightBaseLayers`). 타일은 z0-5 를 `New for anti/public/night/`
  에 커밋해 두고(`tools/ops/fetch_night_tiles.py`), 그보다 확대하면
  `/api/night-tile` 워커 프록시를 탄다. 타일이 없으면 벡터 실루엣으로 내려앉는다.
  남극은 타일 `extent` 하단(-58°)으로 잘라 낸다.
  지도는 좌우로 이어 붙인다(`repeat: true`). 한 번 꺼 봤더니 세계가 판 가운데
  작게 뜨고 좌우가 검게 남았다 -- 이어 붙이면 어느 줌에서도 가로가 꽉 찬다.
  세기는 가산 합성 한 겹(`MM_NIGHT_BOOST`). 육지의 어두운 청회색까지 같이
  들어올려 지구가 보라빛으로 뜨는데, 순수 대비로 바꿔 보니 화면이 비어 보여
  이쪽을 택했다 (2026-09-04). 남극을 잘라 낸 -58° 경계는 바다색으로 잇는데,
  그 색을 눈대중으로 고르지 말 것 -- 두 번 어긋났다. `mmCalibrateSea()` 가
  남빙양 타일의 픽셀을 재서 `MM_NIGHT_SEA` 와 캔버스 배경을 맞추고, 사진 쪽
  마지막 3°는 페이드로 덮는다.
  되돌리기: `?night=off` 로 예전 벡터 베이스맵으로 돌아간다 (선택은 localStorage
  에 남고 `?night=on` 으로 복구). 배포를 되돌리지 않고 끌 수 있어야 해서 둔 것.

## 데이터 계약

대시보드가 읽는 예측 JSON 규격은
`New for anti/scripts/yield_model/DATA_LAYOUT.md`
를 깨지 말 것. UI 리뷰 시 필드 정규화·`forecast_available: false` 처리를 확인.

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

## 배포

- Cloudflare Worker `global-trade-dashboard` (`wrangler.jsonc`), assets = `New for anti`
- `/api/*` 는 `_worker.js` 프록시 + KV `API_CACHE`. 로컬 정적 서버에서는 404가 정상.
- **작업 브랜치 커밋 후 main만 push 하면 배포되지 않는다 — PR merge 필수.**
- 배포 후 스모크: `curl -s https://global-trade-dashboard.sunbin-info-kim.workers.dev/api/ticker?limit=3`

## 브랜치

`claude/<주제>` · main 직접 push 금지 · 끝나면:

```bash
./tools/ops/handoff.sh claude "한 줄 요약과 남은 TODO"
```
