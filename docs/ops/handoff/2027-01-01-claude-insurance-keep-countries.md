# 인수인계 2027-01-01 — claude-insurance-keep-countries

- `shipping_insurance.py`: 회람 국가 목록을 못 읽은 회차는 같은 회람 번호일 때만 이전 목록을 유지하고 `errors` 와 `listed_countries_fetched_at` 에 남긴다. 회람이 바뀌면 유지하지 않는다.
- 2026-12-26 에 비었던 `jwc.listed_countries` 24곳은 같은 회람(JWLA-035)의 12-19 수집분으로 되살렸다.
