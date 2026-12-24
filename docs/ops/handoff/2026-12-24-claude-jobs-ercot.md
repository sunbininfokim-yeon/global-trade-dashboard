# 2026-12-24 · Claude · 고용 탭, ERCOT 전력 심사 카드, CPI 발표일 확인

## 한 일
- 매크로 모니터에 **고용** 탭 신설. 성장 등 다른 탭의 고용 카드를 옮기고(`employment.move_cards`), 산업별 고용 화면(`type: "jobs"`)을 추가.
  패널은 **수준(천 명)** 만 담고 전월·전년 증감은 `macro.js` 의 `mmJobsView` 가 계산한다. 산업 합계가 전체와 어긋나면 수집이 실패하고 이전 값을 둔다.
- 출처: 미국 BLS·ADP(FRED), 한국 ECOS 901Y027, 유로존 등 Eurostat, 영국 ONS, 캐나다 StatCan, 일본·이스라엘·호주 OECD.
- `ercot_large_load` 카드: `config/ercot_batch_zero_v1.json` 을 손으로 고친다(ERCOT·PUCT 가 자동 접속을 막음).
- US CPI 사전 관찰: bls.gov 403 일 때 쓰던 저장 일정표가 21일이면 만료돼 12-24 부터 실패. 뉴욕 연은·FRED 달력과 대조하도록 바꿈.
  같은 날이면 기한 없이 사용, 다른 날이면 실패, 아직 안 실렸으면 확인일부터 45일까지 사용.

## 남은 것
- `cpi_release_fallback_reviewed.json` 은 2027-04-13 발표분까지만 있음.
- ERCOT 연구 일정(2027-04~10)은 한 매체에서만 확인. 다음 결정이 나오면 config 갱신.
- 산업별 자료가 없는 곳: 중국·대만·홍콩·인도·베트남 등. 호주는 ABS API 503 때문에 OECD 대분류(2026-Q1)로 대신함.
