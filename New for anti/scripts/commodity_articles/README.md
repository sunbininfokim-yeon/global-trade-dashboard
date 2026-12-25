# Commodity articles — 공용 기사 묶음

무역 화면과 자원 모니터가 같은 기사를 쓰게 하는 합치기 단계다. **여기서는 수집하지 않는다.**

- 새 뉴스 소스는 `scripts/commodity_reports`에만 추가한다. 자원 모니터 전용 수집기를 따로 만들지 않는다.
- 입력: `commodity_reports_v1.json`, `commodity_measures_v1.json`, `resource_monitor/countries/*.json`
- 출력: `public/data/commodity_articles_v1.json` (주소나 제목이 같으면 한 건)
- 화면: `commodity-articles.js` → 자원 모니터의 「기사」 탭과 시설 상세
- 수출통제 공고(`boards`)는 넣지 않는다. 수출통제 모니터에서만 보인다.

시설 연결은 제목의 이름, 국가, 품목이 모두 맞을 때만 한다. 국가 태그가 없는 기사는 이름이 전 세계에서 한 나라에만 있어야 한다.
흔한 단어와 지명은 이름으로 치지 않는다. 틀린 연결보다 빠진 연결이 낫다는 기준이라 놓치는 기사가 있다. 회사 이름으로는 아직 연결하지 않는다.

```bash
python3 -m unittest discover -s tests
python3 build.py
```

`commodity_reports.yml`이 4시간마다 보고서·조치 다음에 돌린다.
