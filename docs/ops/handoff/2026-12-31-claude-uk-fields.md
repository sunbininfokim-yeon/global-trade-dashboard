# 영국 전통 유·가스전 화면 (2026-12-31)

브랜치 `claude/uk-fields`. PR #1643 위에 쌓았으므로 #1643을 먼저 병합한다.

- `resource-monitor-fields.js`가 나라별 자료를 따로 들고 있다. 메뉴와 화면 안의 버튼(`data-field-open="NOR|GBR"`)으로 바꾼다.
- 영국 312곳(해상 284, 육상 28). 전체, 해상, 육상을 고르면 개수, 목록, 지도가 함께 바뀐다.
- 영국의 단계, 생산량, 매장량은 Global Energy Monitor 값이고 승인일과 첫 생산일은 NSTA 값이다. 서로 다르면 둘 다 적고 판정하지 않는다.
- 검사: `tests/resource-monitor/uk-fields.test.cjs`. 노르웨이 검사는 고치지 않았고 그대로 통과한다.

## 남은 것

- NSTA 월별 생산량과 공식 유전 경계. `open-data-ukcs-transition.hub.arcgis.com`이 허용돼야 한다. 받으면 노르웨이처럼 생산량 그래프를 넣을 수 있다.
- Kirklington은 육지에 있지만 자료에 해상으로 적혀 있어 해상 목록에 나온다.
- 다음 나라는 브라질이다. 브라질 석유청(ANP) 자료(`www.gov.br/anp`)는 유전 경계, 상태, 월별 생산량이 모두 열린다. 미국 멕시코만은 생산 유형이 적혀 있지 않아 전통형이라고 쓰면 안 된다.
- 노르웨이 시추 주간 갱신과 Boundary Dam 분기 갱신 workflow.
