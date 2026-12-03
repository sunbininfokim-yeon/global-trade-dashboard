# 미국 → 대만 다음 거래일 방향 (v1)

미국 장 마감(06:00 KST 전후) 뒤, 대만 개장(09:00 TST = 10:00 KST) 전에
가권지수(^TWII)와 TSMC(2330.TW)의 **다음 거래일 시가·종가가 전 거래일 종가보다 오를 확률**을 낸다.
연구용이며 매매 신호가 아니다. 한국판(`run_us_kr_preopen.py`, `us_kr_direction_v1.json`)과는
엔진·모델·파일이 모두 따로다.

| 파일 | 역할 |
|---|---|
| `us_to_tw_preopen.py` | 엔진: 자료 수집, 패널, 순차 검증, `train` |
| `publish_tw_preopen.py` | 매일 실행: 실시간 예측 · 재생 · 채점, 공개 JSON 두 개 작성 |
| `models/shadow/us_tw_preopen_20260930_v1.json` | 동결 모델 (2026-09-30까지 학습, `model_id` = 내용 SHA-256) |
| `config/twse_holidays.json` | TWSE 공식 휴장표 스냅샷 2025-2027 (매 실행 공식 API로 재확인) |
| `tests/test_tw_preopen.py` | 시점·누출·휴장·첫 기록 보존 계약 테스트 |
| `.github/workflows/tw_direction_preopen.yml` | 실행 워크플로 (예약 작업이 07:05 KST에 dispatch) |
| `New for anti/public/data/tw_direction_v1.json` | 화면 카드 (금융 › 매크로 모니터 › 대만 패널 맨 위; 그리는 코드는 `market-microstructure.js`의 `window.TwDirection`, `macro.js`가 TWN일 때만 지연 로드) |
| `New for anti/public/data/tw_direction_history_v1.json` | 예측 vs 실제 누적 |
| `data/forecasts/tw_direction/<T>/<model16>/first.json` | 대상일별 첫 실시간 기록 (한 번만 쓰고 덮어쓰지 않음) |

## 자료 (무료·키 없음)

Yahoo 일봉 차트(`query1.finance.yahoo.com/v8/finance/chart`): ^TWII, 2330.TW, 2454.TW, 2317.TW,
^SOX, ^GSPC, NVDA, TSM, TWD=X. TWSE 휴장표: `www.twse.com.tw/rwd/en/holidaySchedule/holidaySchedule`.
Investing.com 등 스크래핑 없음.

## 시점 (누출 방지)

- T: 대상 대만 거래일, S: 직전 대만 거래일(기준 종가)
- U: T보다 앞선 날짜의 마지막 NYSE 거래일 — 대만 시각 T 05:00/06:00에 마감
- U0: S보다 앞선 날짜의 마지막 NYSE 거래일 — S 종가 때 이미 알려진 미국 장
- 미국 특성 = U0 → U 로그수익률. 대만 연휴 중 미국 장이 여러 번 열리면 모두 합산하고,
  미국 휴장으로 새 미국 장이 없으면 0.
- 대만 휴장: 과거는 TAIEX 실제 체결일, 미래는 평일 − TWSE 공식 휴장표.
  2025-2026 기준 두 출처는 2026-07-10(태풍 임시 휴장) 하나만 다르다. 예정일인데 체결이 없으면
  다음 날 `actual: {"status": "no_session"}`으로 표시하고 채점에서 뺀다.
  (`exchange_calendars` 4.5.6의 XTAI는 2026-02-12·02-20·09-28·10-26·12-25 등을 빠뜨려 쓰지 않는다.)

## 특성 (검증 전에 고정, 탐색하지 않음)

`sox, spx, nvda, tsm` (미국 U0→U), `adr_premium_dev` (TSM ADR ÷ (5 × 2330.TW ÷ USD/TWD)의 로그 프리미엄에서
직전 20거래일 평균을 뺀 값), `own_prev` (대상 종목의 S-1 → S 수익률). 로지스틱 회귀(C=1, 표준화).
목표: `opening` = 시가 > 전일 종가, `closing` = 종가 > 전일 종가 (배당락 보정, 보합 제외).

## 검증 (정직하게)

2016-01 ~ 2026-09 분기별 순차 검증: 매 분기를 그 이전 자료로만 학습한 모델로 채점.
Brier는 모델 / TSM ADR 하나만 쓴 모델 / 학습기간 상승 비율(기준).

| 대상 | 목표 | 일수 | 적중 | 늘 상승 | Brier 모델 / TSM만 / 기준 | 기준 대비 개선 | 상승 / 하락 포착 |
|---|---|---|---|---|---|---|---|
| 가권 | 시가 | 2,580 | 76.9% | 58.9% | 0.154 / 0.183 / 0.245 | 37.1% | 91% / 57% |
| 가권 | 종가 | 2,586 | 67.4% | 55.5% | 0.208 / 0.222 / 0.247 | 15.7% | 80% / 52% |
| TSMC | 시가 | 2,547 | 77.3% | 54.9% | 0.154 / 0.177 / 0.248 | 37.9% | 82% / 72% |
| TSMC | 종가 | 2,396 | 70.7% | 53.5% | 0.192 / 0.204 / 0.249 | 22.7% | 76% / 64% |
| 미디어텍 | 시가 | 2,565 | 70.9% | 60.9% | 0.193 / 0.208 / 0.239 | 19.3% | 92% / 38% |
| 미디어텍 | 종가 | 2,456 | 62.3% | 50.7% | 0.232 / 0.240 / 0.250 | 7.2% | 67% / 57% |
| 훙하이 | 시가 | 2,497 | 73.3% | 61.2% | 0.181 / 0.200 / 0.238 | 23.7% | 90% / 47% |
| 훙하이 | 종가 | 2,332 | 61.6% | 51.5% | 0.232 / 0.238 / 0.250 | 7.1% | 69% / 54% |

- 연도별 적중은 2016~2026 모두 비슷하다(가권 시가 70~82%). 한 해에 몰린 결과가 아니다.
- 보정: 가권 시가는 30~70% 구간에서 실제 상승 비율이 평균 예측보다 6~7%p 낮다(과신).
  70% 이상 구간(1,283일)은 87% 예측 → 84% 실제. TSMC 종가는 거의 일치.
- 동결 뒤 재생(2026-10-01 ~ 12-02, 사전 예측 아님): 가권 시가 33/42, 종가 27/42,
  TSMC 시가 31/39, 종가 26/38. 표본이 작아 순차 검증 수준과 구별할 힘은 없다.
- 해석: 시가는 미국 장을 거의 기계적으로 반영하므로 적중이 높은 게 당연하다. 실질적인 정보는
  "종가도 같은 방향으로 끝나는가"이고, 이쪽은 기준 대비 16~23% 개선에 그친다.
  `nvda` 계수는 거의 0(다른 미국 변수와 겹침). 상승 편향이 있어 하락 포착(가권 시가 57%)이 약하다.

## 종목 추가 제안

미디어텍(2454.TW, 대만 반도체 시총 2위)과 훙하이(2317.TW, AI 서버)는 같은 엔진으로 함께 계산해
화면의 접힌 "참고" 표에만 보인다. 시가는 기준 대비 19~24% 개선되지만 종가 개선은 7% 수준이고,
하락 포착이 38~47%로 약하다. 주 카드로 올릴 근거는 아직 부족하다. 하나를 올린다면 반도체 비중을
위해 미디어텍이지만, 실시간 기록이 한두 달 쌓인 뒤 다시 판단하자.

## 공개 JSON 스키마

`tw_direction_v1.json` (`schema_version: tw-direction-display-v1`)

```
model_id, trained_through, engine, research_only: true,
probability_basis, holiday_source, names_ko, tickers, main: ["twii","tsmc"],
latest: { status: research_preopen_forecast | retrospective_replay,
          target_date, tw_source_date, us_source_date, as_of,
          inputs: {<key>: {sox, spx, nvda, tsm, adr_premium_dev, own_prev}} | null (replay),
          adr_premium | null,
          cards: [{key, ticker, name_ko, main, opening_up, closing_up,
                   actual_open_return | null, actual_close_return | null,
                   oos_hit: {opening, closing}, oos_skill_vs_base: {opening, closing}}] },
next?: { target_date, status: pending | unavailable, us_source_date, note_ko, reason? }
```

`tw_direction_history_v1.json` (`schema_version: tw-direction-history-v1`)

```
model_id, trained_through, names_ko, tickers, main, notes_ko,
rows: [{date, kind: live | replay, as_of, tw_source_date, us_source_date,
        p: {<key>: {opening, closing}},           # P(up vs previous TW close)
        actual?: {<key>: {open, close}} | {status: "no_session"}}],
forward_score: {live|replay: {<key>: {opening|closing: {n, hit, brier}}}},
oos: {<key>: {opening|closing: <frozen model's walk-forward summary>}}
```

확률은 모두 전 거래일 종가 대비 상승. 두 확률을 곱해 경로로 읽지 않는다. 보합은 학습·채점 모두 제외.

## 운영

- 07:05 KST 평일: 예약 작업 `tw-preopen-daily-0705`가 워크플로를 dispatch. 실패하면 로컬에서
  `publish_tw_preopen.py`를 돌려 결과를 PR로 올린다(병합하지 않음).
- 16:00 KST: GitHub 예약이 그날 실제값을 채점.
- 모델 교체: 새 경로로 `python us_to_tw_preopen.py train --through YYYY-MM-DD --model models/shadow/<new>.json`
  후 리뷰된 PR에서 `MODEL` 경로를 바꾼다. 기존 아티팩트는 덮어쓸 수 없다(`os.link`).
