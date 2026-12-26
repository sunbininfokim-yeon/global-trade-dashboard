# 2026-12-25 Claude — 미국 10-K 원본 엔진 + 배당 계산기

- `dart_kfa/sec_segments.py`: 10-K 원본 XBRL에서 사업부문·제품·지역·주요 고객. 합계가 맞지 않는 표는 화면에 표시한다.
- `dart_kfa/sec_operating.py`: 10-K 본문 표의 판매량·단가·단위원가. 광업·항공만. 석유·소매는 시험에서 엉뚱한 표가 걸려 뺐다.
- `sec_rows.py`: 주당 배당금(`us_dividends`), 주주 몫 순이익(`_parent_income`: 순이익 태그가 없으면 전체 − 비지배 몫).
- `build_kfa_sec_snapshots.py`: `--detail T1,T2` 로 고른 회사만 10-K 원본을 읽는다. 한 번 붙은 회사는 매일 작업이 새 공시 때 갱신한다.
- `calculator-dividend.js`: 배당 계산기 탭 (한국·미국 상장사). 포트폴리오 계산기의 세 번째 토글(`renderDividendPortfolio`)도 이 파일에 있다: 여러 종목, 한국·해외 소계, 원화 합산.
- 40개사 선정: 시가총액 순위를 업종별로 번갈아 뽑고 FCX·NEM·SCCO·BTU 를 더함.

남은 것: 전체(약 240개사)로 넓힐지 결정. NEM 의 AISC·판매단가는 연도가 반복되는 표라 읽지 않는다. Ahafo 이익은 매출과 다른 이름으로 태그돼 비워 둔다.
