# 시추·포집 자료 주간 갱신 (2026-12-31)

브랜치 `claude/ccus-ep-refresh`. 다른 PR과 순서가 없다.

- `.github/workflows/ccus_ep_refresh.yml`이 매주 화요일 `ccus_ep/refresh.py`를 돌린다. 내용이 바뀌었을 때만 PR을 연다.
- 노르웨이 시추 결과·허가와 Boundary Dam 분기 포집량이 같은 빌드에서 나오므로 일정은 하나다. 다음 분기 글이 올라오면 그 주에 들어간다.
- `areas.py`가 PROJ 새 판에서 좌표 변환을 찾지 못하던 문제를 고쳤다.
- 새 발표는 제목이 영어로 들어온다. PR 본문에 적힌 건수만큼 `reviewed_titles.json`에 한국어 제목을 넣는다.
