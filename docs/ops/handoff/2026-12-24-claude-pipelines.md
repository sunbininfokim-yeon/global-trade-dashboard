# 2026-12-24 자원 모니터 파이프라인 레이어 — claude

브랜치 `claude/pipelines-resource-monitor`. 사용자가 전달한 GEM GGIT(2026-10)·GOIT(2026-06) 엑셀로 만들었다. 원본은 커밋하지 않았다. 병합·배포는 사용자 확인 대기.

## 만든 것
- `scripts/pipelines/` 빌드·테스트·README, `public/data/pipelines/` (개략 노선 64개, 140개국 목록, 6,053행, 2.2MB).
- `resource-monitor-pipelines.{js,css}` = `window.ResourceMonitorPipes`. `resource-monitor.js` 연결은 `tools/ops/patches/resource_monitor_pipes_wire.py`(재실행 가능).
- 세계·국가 화면에 노선(색 = 가스/원유, 굵기 = 설비 용량, 점선 = 비가동, 밝은 테두리 = 해저), 국가 화면 '파이프라인' 탭, 노선 상세. 수출 탭에서는 항로와 겹쳐 숨긴다.

## 알아 둘 것
- **엑셀에 노선 좌표와 해저 구분이 없다.** 선은 직접 그린 개략 경로다. 앞선 Codex 규칙(형상 없으면 목록만)과 다른데, 사용자가 개략 경로 표기를 승인했다(대상은 64개뿐, 화면마다 표기). GEM GIS를 받으면 `ProjectID`로 교체한다.
- Codex #1425·#1423의 파이프라인 데이터 작업과 겹친다. 데이터 빌드는 이 브랜치가 맡았으니 Codex는 시작하지 말 것.
- 실제 수송량(ENTSOG·CER·EIA)은 아직 연결하지 않았다. 화면의 값은 모두 설비 용량이다.
- 그린스트림 용량은 원본 값이 의심돼 '확인 필요'로 표시한다.
- 2026년 사건 4건(드루즈바 남부, CPC, 키르쿠크–제이한, 사우디 동서)은 이 세션에서 원문을 열지 못해 `risks_src.py` 주석에만 뒀다. 실은 사건 4건도 검색 결과 발췌로만 확인했다.

## 검증
- 파이프라인 테스트 10, resource_monitor 176, tools/ops 44 통과.
- 로컬 Chromium 1440×900·390×844: 노선 클릭·툴팁·국가 탭·수출 탭 숨김·석탄에서 탭 숨김 확인, 가로 스크롤 없음. 바탕 지도는 외부 주소가 막혀 대체 지도로 확인했다. 실제 사이트는 미확인.

## 남은 것
- GEM GIS로 노선 교체, 실측 흐름 연결, 사건 원문 확인, `resource_monitor_watch.yml`에 GGIT·GOIT 판 확인 추가.
