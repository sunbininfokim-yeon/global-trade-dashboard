# 자원 모니터: 상품별 시장 기사 (2026-12-25)

- 자료 `public/data/resource_news_v1.json`: 23개 품목을 모두 덮는 기사 40건. 가격 조사기관(Argus, Platts, Fastmarkets, SMM, Mysteel, Benchmark, Kallanish, TradeTech 등)이 냈거나 인용한 것. 사람이 웹 검색에서 골랐고 자동 수집은 없다.
- 모듈 `resource-monitor-news.js`: 세계 화면(시설·항만·수급 위험)과 국가 화면에 "○○ 시장 기사"를 붙인다. 국가 화면은 그 나라가 적힌 기사만, 수급 위험은 품목 구분(LNG, LPG 등)이 맞는 기사만 보인다.
- 항목 형식은 러시아 철도 기사(`resource_rail/news_v1.json`)와 같고 `rowHtml(x)`를 함께 쓴다. `segments`는 수급 위험 구분, `title_from`은 원제를 검색 결과(page)와 주소(url) 가운데 어디서 읽었는지다.

## 규칙
- 원문을 열지 못하면 `verified:false`, `figures:[]`. 화면에 "원문 미확인"으로 나오고 수치를 싣지 않는다. 지금 40건 모두 여기에 해당한다. 원제에 든 숫자는 링크에 마우스를 올렸을 때만 보인다.
- `date`는 확인된 만큼만 적는다(연-월만 있거나 null = 날짜 미확인).
- 수출 금지·통제·제재가 주제인 기사는 넣지 않는다(수출통제 모니터 전용). 콩고 코발트 수출 중단, 짐바브웨 리튬 정광 수출 금지, 중국 희토류 수출 관련 기사를 이 때문에 뺐다. 테스트가 막는다.

## 원문 확인에 필요한 호스트
| 호스트 | 이유 |
|---|---|
| www.spglobal.com, www.argusmedia.com, www.fastmarkets.com, news.metal.com, www.mysteel.net, source.benchmarkminerals.com | 조사기관 공개 기사(자동 수집은 하지 않고 한 건씩 확인) |
| gmk.center, www.timeslive.co.za, wisevoter.com, sprott.com, www.bigmint.co, www.moneymetals.com | 조사기관을 인용한 공개 기사 |

## 남은 일
- 갱신 방법은 정해지지 않았다. 지금은 2026-12-25에 고른 목록이다.
- 시설·회사별 기사 연결은 별도 계획.
