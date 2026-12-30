# 2026-12-24 자원 모니터 파이프라인 레이어 — claude

브랜치 `claude/pipelines-gem-routes`. 개략 경로 버전(#1462)이 먼저 병합·배포됐고, 이 PR이 GEM 실제 노선으로 바꾼다. 사용자가 전달한 GEM GGIT·GOIT 엑셀과 GeoPackage로 만들었다. 원본은 커밋하지 않았다. 병합·배포는 사용자 확인 대기.

## 만든 것
- `scripts/pipelines/` 빌드·테스트·README, `public/data/pipelines/` (140개국 6,053행, 그중 4,950행에 선, 5.4MB). 상세 규칙은 그 README.
- `resource-monitor-pipelines.{js,css}` = `window.ResourceMonitorPipes`. `resource-monitor.js` 연결은 `tools/ops/patches/resource_monitor_pipes_wire.py`(재실행 가능).
- 세계 화면: 이름 붙인 64개 + 국경을 넘거나 큰 노선 648개. 국가 화면: 그 나라 전체 노선, '파이프라인' 탭, 노선 상세. 수출 탭에서는 항로와 겹쳐 숨긴다.

## 알아 둘 것
- 해저 구간은 출처 값이 아니라 해안선으로 계산한 것이다. 화면에도 적었다.
- 정확도 낮음·직선 등급은 흐리게 그린다. 길이가 출처와 3배 넘게 다른 노선은 상세에 경고한다(`shape_review`).
- 용량만 있고 실제 수송량(ENTSOG·CER·EIA)은 아직 연결하지 않았다.
- Codex #1425·#1423의 파이프라인 데이터 작업과 겹친다. Codex는 시작하지 말 것.
- 2026년 사건 4건(드루즈바 남부, CPC, 키르쿠크–제이한, 사우디 동서)은 원문을 열지 못해 `risks_src.py` 주석에만 뒀다. 실은 사건 4건도 검색 결과 발췌로만 확인했다.

## 검증
- 파이프라인 테스트 11, resource_monitor 196, tools/ops 44 통과. 8개 해저 노선 길이가 알려진 값과 10% 안에서 일치.
- 로컬 Chromium 1440×900·390×844: 노선 클릭, 국가 탭, 목록에서 선택, 가로 스크롤 없음. 바탕 지도는 대체본으로 확인했다. 실제 사이트는 미확인.

## 남은 것
- 실측 흐름 연결, 사건 원문 확인, `resource_monitor_watch.yml`에 GGIT·GOIT 판 확인 추가.
