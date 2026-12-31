# 2026-12-31 노르웨이 유·가스전: 월간 갱신과 위치 수정

브랜치 `claude/norway-fields-sodir`(#1633 다음 작업).

- 월간 갱신: `.github/workflows/norway_fields_refresh.yml`이 매달 25일 해양청 자료를 받는다. 바뀐 것이 있을 때만 PR을 연다. 멈추면 `norway-fields-refresh` 이슈를 연다.
- 자동 PR에는 다른 검사가 돌지 않는다. 노르웨이 검사는 PR을 열기 전에 이 workflow 안에서 돌린다.
- 위치: Carmen(539 km)과 Othello(84 km)를 `site_fixes.py`로 바로잡았다. `build.py`에도 넣어 전체를 다시 만들어도 유지된다. Global Energy Monitor가 좌표를 고치면 생성이 멈춘다.
- 전체 빌드(`build.py --cache`)는 원본 통합문서가 이 환경에 없어 돌리지 않았다. 두 줄의 결과는 단위 검사로 확인했다.
- 남은 것: 해양청에만 있는 36곳 추가, 유·가스전 비교.
