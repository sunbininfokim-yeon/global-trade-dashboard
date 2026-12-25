# 2026-12-25 자원 모니터: 러시아 석탄 철도 노선 (Claude)

노선 9개와 기사 12건, 이를 그리는 모듈을 만들었다. 화면 연결은 총괄 세션 몫이라 아직 화면에는 나오지 않는다.

- 모듈: `New for anti/resource-monitor-rail.js` (`window.ResourceMonitorRail`)
- 자료: `public/data/resource_rail/russia_coal_v1.json`, `news_v1.json`
- 스크립트·테스트: `scripts/resource_monitor/rail_russia.py`, `scripts/resource_monitor/tests/test_rail_russia.py`(매월 도는 자원 모니터 테스트에 함께 잡힌다)

## 화면 연결

- `index.html`에서 `resource-monitor.js`보다 먼저 불러온다.
- `layers(h, { route, onReady })`의 `route`는 노선 `key`다. 자료가 없으면 스스로 불러온 뒤 `onReady`를 부른다. `routeOf(info)`는 노선 객체를 준다.
- 목록 단추는 `data-rm-rail="<key>"`이다. 클릭 처리는 연결할 때 붙인다.
- 여러 노선이 본선을 함께 쓴다. 겹친 곳을 누르면 맨 위 노선이 잡히므로 `listHtml()` 목록도 함께 보여 주는 편이 좋다.
- 새 CSS 이름은 없다. 좁은 폭에서 "원문 미확인" 배지가 두 줄로 갈라지니 `.rm-badge { white-space: nowrap; }`를 더하면 좋다.

## 노선

- 쿠즈바스 출발점은 켐로보 지역 안에서 가동 중이고 위치가 정확한 탄광 가운데 최근 생산량이 가장 큰 바차츠키(GEM M0772)다. 지역 안 석탄 시설은 120곳이다.
- 경유 도시는 직접 골랐다(`ROUTES`). 실제 석탄 열차가 이 길로 다니는지는 확인하지 않았다.
- **타만은 끊겨 있다.** 원본에 타만항으로 들어가는 철로가 없어 항만에서 약 27 km 앞에서 선을 끝냈다. 거기서 이어지는 선은 카프카스항 지선이라 쓰지 않았다.
- 원본 철로의 최신성은 확인하지 못했다. 최근 놓인 우회선이 빠졌을 수 있다.

## 기사

- 12건 모두 검색 결과로만 봤다. 전부 `verified: false`이고 `figures`는 비어 있다.
- `date`는 주소나 제목에 날짜가 있거나 검색 결과에 나온 것만 적었다. 5건은 `null`이고 화면에 "날짜 미확인"으로 나온다. `agency`도 검색 결과 기준이다.
- `title_from`은 원제를 어디서 읽었는지다. `page`는 검색 결과에 나온 페이지 제목, `url`은 주소이며 상품별 기사 자료와 뜻이 같다. 12건 모두 `page`이고, 페이지를 직접 연 것은 아니다.
- 원문 미확인 기사의 한국어 제목과 요약에는 수치를 쓰지 않는다. 원제에만 남아 있다.
- 넷백 주제는 비어 있다. 검색 요약에 넷백 수치가 나왔지만 어느 기사에 실린 것인지 확인하지 못했다.
- 원문을 확인하면 `verified`를 `true`로 바꾸고 `figures`를 채운다.

## 접속이 필요한 호스트

접속을 시도해 막힌 곳은 앞의 여섯 곳이다. `trans.ru`는 시도하지 않았다.

| 호스트 | 이유 |
|---|---|
| neftegaz.ru | 보스토치니 가격, 동부 구간 수송 능력 기사 |
| www.tks.ru | 발트해 가격, 발트해·남부 하역비, 쿠즈바스 동쪽 수송 기사 |
| www.korabel.ru | 우스트루가 하역비, 튀르키예행 수출 기사 |
| www.rzd-partner.ru | 화차 회차 기사 |
| vgudok.com | 운임·화차 운영사 기사 |
| www.eastrussia.ru | 주간 석탄 동향 |
| trans.ru | 10월 운임 인상 기사 |
