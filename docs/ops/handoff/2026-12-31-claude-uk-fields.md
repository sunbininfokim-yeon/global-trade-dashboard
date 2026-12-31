# 영국 유·가스전 화면 (2026-12-31)

브랜치 `claude/uk-fields`, PR #1645. #1643 위에 쌓았으므로 #1643을 먼저 병합한다.

- `resource-monitor-fields.js`가 나라별 자료를 따로 들고 있다. 노르웨이는 예전 그대로이고, 나머지 나라는 `COUNTRIES`에 설정을 넣으면 `off…` 함수들이 같은 틀로 그린다. 자료 형식은 `uk_nsta.py`가 쓰는 version 2다.
- 영국 558곳: Global Energy Monitor 317곳과 NSTA에만 있는 241곳. 육상·해상과 생산 유형을 고르면 개수, 목록, 지도가 함께 바뀐다.
- 단계, 연도, 생산량은 NSTA가 먼저다. 다른 값은 함께 적는다. 원유와 가스는 단위가 달라 따로 그린다.
- NSTA에만 있는 곳은 전통형인지 적혀 있지 않아 "유형 미기재"다.
- 노르웨이 자료에도 있는 9곳(Blane, Enoch, Flyndre, Frigg, Islay, Murchison, Statfjord, Tommeliten A, Utgard)은 더하면 안 된다고 표시한다. Fram과 Maria는 이름만 같은 다른 유전이다.
- 검사: `tests/resource-monitor/uk-fields.test.cjs`. 노르웨이 검사는 고치지 않았다.
