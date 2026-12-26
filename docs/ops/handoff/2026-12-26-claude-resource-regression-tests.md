# 자원 모니터 회귀 테스트와 Shapely 최소 버전

브랜치 `claude/resource-regression-tests`. Codex 검증(2026-12-26)에서 남은 두 가지를 처리했다.

- `requirements.txt`: Shapely 최소 버전을 2.0.7에서 2.1로 올렸다. 새로 만든 Python 3.12 환경에서 2.0.7은 `coverage_simplify`가 없어 1건 실패하고, 2.1.0과 2.2.0은 364건 모두 통과한다. 월간 점검 테스트 4건도 통과한다.
- `tests/resource-monitor/thai-production.test.cjs`: 태국 7곳 607행, 파일린 232행 중 75행, 월이 겹친 10행 제외(597건), 이름으로 연결한 4곳 유지.
- `tests/resource-monitor/mobile-switch.test.cjs`: 390x844에서 원자재 → 자원 모니터 전환. 누른 직후, 작황 자료를 받는 도중, 6.5초 뒤 세 경우에 작황 패널과 지도 레이어가 남지 않고 사우디 Abqaiq 상세가 열리는지 본다.
- 두 테스트 모두 예전 버그를 되살리면 실패하는 것을 확인했다.
- `resource_monitor_checks.yml`: 자원 모니터 관련 PR마다 위 테스트와 데이터 테스트를 돌린다. 전에는 데이터 테스트가 매달 한 번만 돌았다.

좌표 검토 대기 710건은 Codex가 원출처와 대조한다. 검토 상태는 바꾸지 않았다.
