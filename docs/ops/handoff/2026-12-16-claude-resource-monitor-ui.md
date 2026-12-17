# 2026-12-16 자원 모니터 UI · 미리보기 — claude

브랜치 `claude/resource-monitor-ui` = Codex 데이터 `codex/resource-monitor-data`(#1408) + 최신 main 병합 + UI.
설계 #1406, 데이터 인수인계 `2026-12-16-codex-resource-monitor-data.md`.
**main 병합·운영 배포 안 함 — 사용자 확인 대기.**

## 미리보기
- URL: https://resource-monitor-global-trade-dashboard.sunbin-info-kim.workers.dev/resource_monitor
- 방식: `preview/resource-monitor` 브랜치 푸시 → `.github/workflows/preview.yml` → `wrangler versions upload --preview-alias`.
  Worker **버전만 올리고 배포하지 않는다** — 운영은 그대로. 바인딩(KV `API_CACHE`, 시크릿)은 운영과 공유.
- 갱신: `git push origin claude/resource-monitor-ui:refs/heads/preview/resource-monitor`
- CI 확인(실행 49935072672): `/` · `index.json` · `countries/SAU.json` · `/api/ticker` 모두 200, 메뉴 링크 있음. 스크린샷은 실행 아티팩트.

## 만든 것
- `New for anti/resource-monitor.js` · `.css` (`window.ResourceMonitor`), app.js는 `resourceMonitorHost()` 어댑터 + 메뉴 분기 + 클릭 폴백 집합만.
  적용 스크립트 `tools/ops/patches/resource_monitor_wire.py`(재실행 가능).
- 메뉴: 원자재 › 모니터링 › 자원 모니터 (`/resource_monitor`). 평면 MapView.
- 세계: 품목별 국가 시설 수 색칠·순위. 상태 구분: 출처상 0곳(회색) / 출처 범위 밖(무색).
- 국가: ISO3 → `countries/<ISO3>.json`(ok 품목이 하나라도 있을 때만), 국가 경계로 줌, 시설 점(근사 위치는 속 빈 점), 유형 필터, 전체 품목 토글.
- 지도 규칙: `geo_check ∈ {ok, near_border, offshore_ok}` + 좌표 있음만 점. (2026-12-17 변경 — 아래 추가 절 참조)
- 숫자 구분: "국가 합계"(USGS country_summary, 연도 막대, 출처 추정치는 빗금 + 추정 태그) vs "개별 시설"(시설 metrics 표, 정의 원문·단위·연도·보고서 링크). 합산 없음.
  원유·가스는 국가 생산량 대신 Baker Hughes 리그 수(기존 `rig_count_v1.json`, 사우디 집계 단절 주석).
- 품목: 에너지(원유·가스/원유/가스/석탄), 광석(철광석·보크사이트·망간·크롬), 금속(구리·니켈·코발트·리튬·희토류·알루미늄·아연·납·주석·흑연·금·은·백금), 철강.
- 모바일 ≤720px: 지도 위·패널 아래(`body.rm-mode`).

## 검증
- 로컬 Playwright(데스크톱 1440×900, iPhone 13): 렌더, 실제 캔버스 클릭/탭으로 국가 선택, 시설 상세, 가로 스크롤 없음.
- MENA 18 + 동남아 11 = 29개국 × 16품목 = 464조합: 그린 점 수 = 데이터의 지도 가능 수, 비-ok 상태 문장 표시, 시설 수 표시 일치. 문제 0, 콘솔 오류 0.
- Codex 데이터 테스트 34 통과, `tools/ops/tests` 46 통과, 정적 파일 7,999/20,000.
- 이 세션 망에서 workers.dev·아티팩트 저장소가 막혀 **미리보기 화면을 직접 보지는 못함**(CI의 HTTP·내용 확인과 로컬 동일 커밋 렌더로 대신).

## 2026-12-17 추가
- 좌표 충돌도 주황 테두리로 표시, 관련 두 나라 어디서든 보임, 좌표 없음은 수도 임시 표시 + 패널 목록, 세계 화면 검토 대기 상자.
- 상세와 Codex 인계: `2026-12-17-claude-resource-monitor-review-rules.md`.

## 남은 것
- 좌표 불일치 245건 사람 검토(Codex 감사 파일) — 병합 전 조건.
- 원유·가스·석탄·철광석·철강의 국가 생산량 시계열 미연결(문구로 표시 중).
- 국가 생산량은 MENA·동남아 금속만(Codex 범위). 다른 지역은 "현재 연결 범위 밖" 문구.
- 병합 시 #1408(데이터)과 함께 들어감 — 이 PR이 데이터 커밋을 포함한다.
