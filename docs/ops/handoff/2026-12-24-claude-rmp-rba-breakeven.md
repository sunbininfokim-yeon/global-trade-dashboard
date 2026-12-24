# 2026-12-24 claude — RMP·준비금, RBA, 사우디 균형유가

- 미국 `bank_reserves`: RMP / 은행자산 대비 / 수요곡선 / 탄력성 / 은행 설문 탭 (`wire_fed_reserves.py`). `fed_ust_ops` 의 미래 날짜 수정.
- 핵심 문서(`card_news.KEY_DOCS`): 일정이 정해져 있고 금리·대차대조표·국채 발행을 결정하거나 그 공식 자문인 문서. 종류별 최신 1건을 100일까지 맨 위에 고정. TBAC 보고서·의사록은 재무부 분기 리펀딩 페이지에서 자동 수집.
- 호주: `cb_policy_v1.json` 의 AUS, `wire_rba.py`, 카드 `rba_es_balances`·`rba_total_assets`·`m3_yoy`(IMF, 자동).
- 사우디: 새 국가 SAU (`wire_oil_breakeven.py`).

## 사람이 갱신해야 하는 파일
- `config/rba_mpb_v1.json` — RBA 사이트가 스크립트에 403. 다음 회의 2027-02-09. 지나면 화면에 "결과는 아직 반영 전"으로 표시된다. 회의마다 meetings 한 줄, reasons_ko, latest_minutes, balance_sheet.
- `config/oil_breakeven_v1.json` — IMF 2025년 5월 표. 더 최신 표를 찾으면 통째로 교체. 2027년 1월 자료가 들어오면 표에 2027년이 없어 스크립트가 멈추고 이전 카드가 남는다.
- `config/sfos_v1.json` — 연 2회(5월·11월).

`tests/test_macro_monitor.py` 3건 실패는 main 에서도 같다.

## ATI 탭 (국채 평균만기 카드)
- `ust_maturity.add_ati_panel`: 기준(15~20%) 초과 잔액, 최근 1년 순차입 중 단기채 몫, 늘어난 단기채 중 연준 몫(NY Fed SOMA summary). 자동 갱신.
- 상수 `ATI_NORM`(18%)과 `ATI_BP_PER_TN`(30bp)은 Miran·Roubini 논문 10쪽, 3·21쪽 값. 추정치라 화면에 범위(14~40bp)와 반론을 같이 적는다.
