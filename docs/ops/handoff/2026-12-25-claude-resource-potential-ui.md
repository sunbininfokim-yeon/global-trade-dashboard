# 2026-12-25 자원 모니터: 유망 지역 화면과 제련 메뉴 (Claude)

- 유망 지역(구리, 석유, 가스) 화면을 만들었다. 모듈은 `resource-monitor-potential.js`, 자료는 #1526의 `resource_prospective/`다.
- 확인된 자원과 미발견 추정량은 제목과 색을 나눴고 어디에서도 더하지 않는다. 가스는 가스전 값으로 칠하고 유전의 가스는 상세에 따로 적는다.
- 메뉴 "정유·제련·제철"에 금속 제련·가공시설을 모았다. 메뉴 값 `metal_plant`는 smelter, refinery, processing_plant를 함께 고른다.
- 남은 일: 금속과 에너지 세션이 만드는 새 층(`index.metals.json`, `index.energy.json`)을 `index.json`과 메뉴에 합치기.
