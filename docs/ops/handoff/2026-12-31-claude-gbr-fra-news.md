# 2026-12-31 Claude — 영국·프랑스 정치 기사 검색을 GDELT로

- 미국(#1603)과 같은 방식이다. `gdelt_headlines.search_reader()`를 세 나라가 함께 쓴다. 첫 실행은 7일치, 그 뒤에는 `search_through`부터 읽는다.
- 이미 모은 Google 경유 기사는 30일이 지나면 빠진다. 같은 제목이 매체 주소로 들어오면 그쪽으로 바뀐다.
- GDELT 6시간분(12월 31일)에서 잡히지 않은 매체: FT, 텔레그래프, 데일리메일, 로이터, AP, 스카이뉴스, ITV / 레제코, 리베라시옹, 프랑스24. 영국은 성향 근거가 등록된 보수 매체가 모두 빠진다.
- 남은 Google 사용처: 일본·중국·러시아 정치 뉴스, `us_executive/voices.py`, `facility_news.py`, `macro_monitor/card_news.py`, `ust_auctions.py`, `commodity_reports/newsfilter.py`.
