# Market microstructure tables — 2026-12-30

공개 상품 AUM·거래대금 기반 추정. 증권사 고객 레버리지 공시가 아님. 투자 권유 아님.

## 0. 증권사 레버리지 공시?

| 항목 | 값 |
|------|-----|
| available | False |
| note | 증권사는 종목별 고객 레버리지 비율을 공시하지 않음. 대체: LETF AUM, FreeSIS 신용·미수 집계, KRX 투자자별 매매. |
| public_proxies | krx_letf_aum, krx_letf_turnover, kofia_freesis_margin, krx_investor_flows, krx_short_interest, yahoo_hk_letf, yahoo_us_levered_inverse, binance_stock_perps, us_options_regime |

## 1. Concentration (paper: concentration matters)

| metric | value | source | quality |
|--------|------:|--------|---------|
| Conc_top2 (005930+000660) % | 43.0375 | KRX OpenAPI sto/stk_bydd_trd basDd=20261230 | observed |
| Conc_top5 % | 49.9609 | KRX OpenAPI sto/stk_bydd_trd basDd=20261230 | observed |
| Conc_top10 % | 57.379 | KRX OpenAPI sto/stk_bydd_trd basDd=20261230 | observed |
| Top5 tickers | 005930, 000660, 005935, 402340, 373220 | | |
| Top10 tickers | 005930, 000660, 005935, 402340, 373220, 207940, 005380, 009150, 032830, 068270 | | |

Conc_topN = Σ(시총 TopN) / KOSPI 전체시총 ×100. constituent 표는 Top30 보관이어도 분모는 전종목 합; Top10은 시총 정렬로 확정.

## 2. Foreign vs retail (paper: foreign vs retail)

| actor | net_krw | scope | quality |
|-------|--------:|-------|---------|
| foreign | -273833949600 | covered_underlyings_spot | estimated |
| retail | 1118005400300 | covered_underlyings_spot | estimated |
| institution | -870229013200 | covered_underlyings_spot | estimated |

## 3. Leveraged ETF AUM (paper: leverage reset)

| metric | KRW | USD | source | quality |
|--------|----:|----:|--------|---------|
| total levered ETF AUM | 0 | 0.00 | KRX OpenAPI etp/etf_bydd_trd names 레버리지|인버스 basDd=20261230 | partial |
| KR single-stock LETF AUM (listed) | 0 | 0.00 | sum products | partial |

## 4. Stock LETF turnover & leverage exposure

| ticker | LETF AUM | ADV spot | LETF turnover / ADV | lev_exposure % free float | short_ratio % |
|--------|---------:|---------:|--------------------:|--------------------------:|--------------:|
| 000660 | — | 1,733,023,851,000 | 0.0814 | None | None |
| 005930 | — | 1,945,185,208,350 | 0.0219 | None | None |

## 4b. Flow tangle (수급이 어떻게 꼬였는지)

| ticker | day_R | wag_the_dog | long_aum% | inv_aum% | inv_tv% | retail_net | foreign_net | realized IR% |
|--------|------:|:-----------:|----------:|---------:|--------:|-----------:|------------:|-------------:|
| 000660 | -0.0285 | mid | None | None | 42.6 | 427516772000 | 5364852000 | None |
| 005930 | -0.0276 | low | None | None | 9.9 | 690488628300 | -279198801600 | None |

해석 힌트: `wag_the_dog=high`면 LETF 거래가 현물을 잠식. 인버스 거래비중(`inv_tv%`)이 AUM 비중보다 크면 하락일에 리밸런싱 압력이 비대칭.

## 4c. Product-level LETF (국내, 합산 금지: 홍콩 별도)

| underlying | product | L | AUM | trading_value | structure |
|------------|---------|--:|----:|--------------:|-----------|
| 000660 | 0193T0 KODEX SK하이닉스단일종목레버리지 | 2.0 | — | 58,389,998,583 | cash |
| 000660 | 0195S0 TIGER SK하이닉스단일종목레버리지 | 2.0 | — | 21,454,308,079 | cash |
| 000660 | 0194T0 ACE SK하이닉스단일종목레버리지 | 2.0 | — | 116,195,305 | cash |
| 000660 | 0192L0 RISE SK하이닉스단일종목레버리지 | 2.0 | — | 372,577,885 | cash |
| 000660 | 0197W0 SOL SK하이닉스단일종목레버리지 | 2.0 | — | 513,981,455 | cash |
| 000660 | 0194R0 KIWOOM SK하이닉스선물단일종목레버리지 | 2.0 | — | 77,950,205 | futures |
| 000660 | 0198D0 1Q SK하이닉스선물단일종목레버리지 | 2.0 | — | 65,385,800 | futures |
| 000660 | 0197X0 SOL SK하이닉스선물단일종목인버스2X | -2.0 | — | 60,034,607,078 | futures |
| 005930 | 0193W0 KODEX 삼성전자단일종목레버리지 | 2.0 | — | 26,369,830,112 | cash |
| 005930 | 0195R0 TIGER 삼성전자단일종목레버리지 | 2.0 | — | 11,673,154,647 | cash |
| 005930 | 0194M0 ACE 삼성전자단일종목레버리지 | 2.0 | — | 88,397,195 | cash |
| 005930 | 0192M0 RISE 삼성전자단일종목레버리지 | 2.0 | — | 165,534,945 | cash |
| 005930 | 0193K0 PLUS 삼성전자단일종목레버리지 | 2.0 | — | 25,089,925 | cash |
| 005930 | 0194N0 KIWOOM 삼성전자선물단일종목레버리지 | 2.0 | — | 70,924,730 | futures |
| 005930 | 0198B0 1Q 삼성전자선물단일종목레버리지 | 2.0 | — | 21,838,835 | futures |
| 005930 | 0193L0 PLUS 삼성전자선물단일종목인버스2X | -2.0 | — | 4,199,942,000 | futures |

## 4d. Global leverage stack (HK + crypto, venue-separated)

venue 분리: KR cash 회전율 식에 HK/US/crypto 합산 금지. 다만 Distortion·Spillover에서는 해외 롱/인버스 노셔널을 1급으로 표시 (스왑 상대 헷지 → 국내 압력).

| venue | metric | USD |
|-------|--------|----:|
| KR single-stock LETF | notional AUM×\|L\| | 0 |
| HK CSOP swap LETF | notional AUM×\|L\| | None |
| Crypto Binance perps | OI notional | 445654720.95 |
| Crypto Binance perps | 24h quote volume | 2424542804.88 |
| Stack (KR+HK+crypto OI) | sum (reference only) | 162813527416.95 |

| underlying | HK notional USD | Crypto OI USD | HK/spot ADV | Crypto OI/spot ADV |
|------------|----------------:|--------------:|------------:|-------------------:|
| 000660 | None | 144656253.79 | None | 0.1169 |
| 005930 | None | 31382890.5 | None | 0.0226 |

| HK product | underlying | L | AUM USD | TV USD | impact |
|------------|------------|--:|--------:|-------:|--------|
| 7709.HK CSOP SK Hynix Daily Max (2x) | 000660 | None | None | 127572708.73577315 | indirect_swap |
| 7747.HK CSOP Samsung Electronics Daily Max (2x) | 005930 | None | None | 13415129.1662512 | indirect_swap |
| 7347.HK CSOP Samsung Electronics Daily Max (-2x) | 005930 | None | None | 3122632.717531766 | indirect_swap |

| Crypto product | underlying | OI USD | 24h vol USD | funding | impact |
|---------------|------------|-------:|------------:|--------:|--------|
| SKHYNIXUSDT | 000660 | 144656253.78950003 | 228774558.883 | 0.0 | indirect_synthetic |
| SAMSUNGUSDT | 005930 | 31382890.5008 | 51888504.7881 | 0.0 | indirect_synthetic |
| KORUUSDT | KORU | 35416186.519949995 | 213805502.94593 | 0.0 | indirect_synthetic |
| SOXLUSDT | SOXL | 181249381.242 | 1566599664.6401 | 7.113e-05 | indirect_synthetic |
| SOXSUSDT | SOXS | 52950008.89919999 | 363474573.6276 | -0.00014654 | indirect_synthetic |

## 5. Rebalancing short-gamma scenarios (TR / IR)

| ticker | R | TR_abs | IR % | band |
|--------|--:|-------:|-----:|------|

## 6. Paper calibration

| field | paper_anchor | model_value | delta_pct | quality |
|-------|-------------:|------------:|----------:|---------|
| levered_etf_aum_usd | 26000000000.0 | 0.0 | -100.00 | partial |
| leverage_exposure_pct_aum_over_ff | 2.1 | 0.0 | -100.00 | estimated |
| leverage_exposure_pct_notional | None | None |  | estimated |

## 7. Deposit & credit (Naver / FreeSIS-style)

금투협 FreeSIS 공개 집계. 종목·증권사·계좌별 아님. UI 기본은 예탁금·신용거래융자·미수·반대매매만 표시. 예탁증권담보융자·대주·광의신용공여(융자+담보)는 원본 필드만 유지·기본 표 제외 (코스피 가격대 수급 설명력 낮음). 반대매매는 시장 전체 미수 대비 금액·비중만 공개.

| metric | 억원 | as_of | quality |
|--------|-----:|-------|---------|
| 고객예탁금 | 893266.4 | 2026-12-29 | carried_forward |
| 신용잔고 | 262895.59 | 2026-12-29 | carried_forward |
| 신용/예탁금 % | 29.431 |  |  |

## 8. KOSPI market investor flows

| actor | net_krw | date | quality |
|-------|--------:|------|---------|
| foreign | -240800000000.0 | 26.12.30 | observed |
| retail | 1149000000000.0 | 26.12.30 | observed |
| institution | -930700000000.0 | 26.12.30 | observed |

## 9. Levered ETF TV by category

이름에 레버리지·인버스·곱버스가 든 상장 ETF의 당일 거래대금이다. 방향은 상품명 분류이며 투자자의 실제 순포지션이 아니다.

| category | n | TV 조 | % of lev TV | % of KOSPI TV |
|----------|--:|------:|------------:|--------------:|
| index | 53 | 2.35 | 82.08 | 21.451 |
| overseas | 25 | 0.017 | 0.58 | 0.151 |
| sector | 8 | 0.313 | 10.93 | 2.858 |
| single_stock | 16 | 0.184 | 6.41 | 1.676 |

## 10. Short interest

| quality | missing |
| source | None |
| note | 공매도 잔고는 이 일일 공개 수집기에서 확인하지 못했다. 값을 추정하지 않는다. |
