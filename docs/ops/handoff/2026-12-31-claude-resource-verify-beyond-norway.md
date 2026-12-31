# 노르웨이 밖 자원 자료 원본 대조 (2026-12-31)

브랜치 `claude/resource-verify-beyond-norway`, PR #1643. 노르웨이 유·가스전은 다시 하지 않았다.

## 결과

- CCUS 기록 92건: 원문 확인 62, 일부 확인 8, 원문 미확인 22. 기록별 표와 막힌 호스트는 `scripts/resource_monitor/review/ccus_ep_check.md`.
- 고친 것: 미국 3곳의 CO₂ 용도(미확인 → 처분), 헹엘로 용도, 카쇠 가동 설명, 아루 오니의 CO₂ 출처와 링크, 세일보트 날짜, 레녹스 링크, 하동 설비 용량.
- 영국 유·가스전 320곳: 해상 261곳을 NSTA 목록과 이름으로 연결했다. 생산 시작 연도 218곳 중 205곳이 같다. 표는 `review/uk_nsta_diff.md`.
- 영국 위치 8곳이 틀려 NSTA 시추공 등록부 좌표로 옮겼다: Cavendish, Hunter, Ketch, Malton, Isabella, Murlach, Leverett, Cheviot.
- 영국 9곳은 육상과 해상이 바뀌어 있었다. Dalton, Guinevere, Kittiwake, Markham은 이 때문에 지도에서 빠져 있었다.
- 같은 좌표 7쌍 가운데 Clair, Harding/Tullich 재개발, Penguins, Leman은 한 유전의 단계나 지분이다. Columba B/D와 Ninian, Franklin과 West Franklin은 확인하지 못했다.

## 확인하지 못한 것

- 영국 생산량과 공식 유전 좌표. NSTA 공개 자료가 `open-data-ukcs-transition.hub.arcgis.com`으로 옮겨졌고 이 환경에서 막혀 있다. 받을 때 다른 호스트로 넘어갈 수 있다.
- NSTA 생산 목록에 있는데 Global Energy Monitor는 중단으로 적은 28곳. 어느 쪽이 맞는지 생산량이 있어야 안다.
- 영국 육상 유전의 상태와 연도. NSTA 목록은 해상만 다룬다.
- Kirklington은 육상으로 보이지만 같은 이름의 시추공을 찾지 못해 고치지 않았다.

## 남은 것

- 영국 화면은 `claude/uk-fields`.
- 미국 Bone Spring, West(Jonah Energy)는 뉴멕시코인데 경도가 -10.733으로 모로코 앞바다다. 공식 좌표로 고쳐야 한다.
- 인도네시아 Anoa는 해상인데 육상으로 적혀 있는 것으로 보인다.
