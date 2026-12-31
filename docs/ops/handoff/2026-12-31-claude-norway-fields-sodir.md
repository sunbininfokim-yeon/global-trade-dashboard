# 2026-12-31 노르웨이 유·가스전: 월간 갱신과 위치 수정

브랜치 `claude/norway-fields-sodir`(#1633 다음 작업).

- 월간 갱신: `.github/workflows/norway_fields_refresh.yml`이 매달 25일 해양청 자료를 받는다. 바뀐 것이 있을 때만 PR을 연다. 멈추면 `norway-fields-refresh` 이슈를 연다.
- 자동 PR에는 다른 검사가 돌지 않는다. 노르웨이 검사는 PR을 열기 전에 이 workflow 안에서 돌린다.
- 위치: Carmen(539 km)과 Othello(84 km)를 `site_fixes.py`로 바로잡았다. `build.py`에도 넣어 전체를 다시 만들어도 유지된다. Global Energy Monitor가 좌표를 고치면 생성이 멈춘다.
- 전체 빌드(`build.py --cache`)는 원본 통합문서가 이 환경에 없어 돌리지 않았다. 두 줄의 결과는 단위 검사로 확인했다.
- #1639 병합 뒤 갱신을 직접 한 번 실행했다. 성공했고 바뀐 것이 없어 PR은 열리지 않았다.

## 이어서: 해양청에만 있는 36곳 추가

- `norway_fields_sodir.json`의 `extra`. 생산 중 9, 개발 중 4, 종료 23곳이다. 노르웨이 화면에만 나오고 `countries/NOR.json`에는 넣지 않았다.
- 위치는 해양청 등록 경계(`fldArea.zip`, ED50) 안의 한 점이다. Sindre는 경계가 비어 있고 Hugin Satellitter는 Frøy와 겹쳐 발견 시추공을 쓴다.
- Enoch, Islay, Flyndre는 영국 자료에도 있다. 더하면 안 된다.
- 발견부터 첫 생산까지 중앙값이 12년에서 10년으로 바뀌었다. 끝난 곳이 빠져 있던 영향이다.
- 남은 것: 유·가스전 비교 화면, 투자비.
