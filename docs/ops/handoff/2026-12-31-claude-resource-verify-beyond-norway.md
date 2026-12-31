# 노르웨이 밖 자원 자료 원본 대조 (2026-12-31)

브랜치 `claude/resource-verify-beyond-norway`, PR #1643. 노르웨이 유·가스전은 다시 하지 않았다.

## 결과

- CCUS 기록 92건: 원문 확인 62, 일부 확인 8, 원문 미확인 22. 표와 막힌 호스트는 `scripts/resource_monitor/review/ccus_ep_check.md`.
- 영국 320곳 중 291곳을 NSTA 원본과 이름으로 연결했다. 표는 `review/uk_nsta_diff.md`.
  - 위치 278곳 중 272곳, 발견 연도 232곳 중 229곳, 생산 개시 연도 232곳 중 227곳, 연간 생산량 984개 중 975개가 같다.
  - 단계는 288곳 중 45곳이 다르다. Global Energy Monitor가 생산 중으로 적었지만 이미 끝난 곳이 대부분이다.
  - 위치 8곳과 육상·해상 10곳을 고쳤다. Dalton, Guinevere, Kittiwake, Markham은 이 때문에 지도에서 빠져 있었다.
- NSTA에만 있는 241곳은 `uk_fields_nsta.json`의 `extra`에 넣었다. 화면은 `claude/uk-fields`.

## 확인하지 못한 것

- 연결하지 못한 29곳은 대부분 개발되지 않은 발견지로 NSTA 등록부에 없다.
- 영국의 유전별 매장량은 공개되지 않는다.
- Rosebank의 점은 등록 경계에서 5.4 km, Marnock은 2.1 km 떨어져 있다. 다른 유전에 찍힌 것은 아니어서 그대로 두었다.

## 남은 것

- 미국 Bone Spring, West(Jonah Energy)는 뉴멕시코인데 경도가 -10.733이다. 인도네시아 Anoa는 해상인데 육상으로 적혀 있는 것으로 보인다.
