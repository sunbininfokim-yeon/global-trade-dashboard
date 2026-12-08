# Market microstructure tables — 2026-12-07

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
| Conc_top2 (005930+000660) % | 45.6616 | KRX OpenAPI sto/stk_bydd_trd basDd=20261207 | observed |
| Conc_top5 % | 52.5781 | KRX OpenAPI sto/stk_bydd_trd basDd=20261207 | observed |
| Conc_top10 % | 59.5142 | KRX OpenAPI sto/stk_bydd_trd basDd=20261207 | observed |
| Top5 tickers | 005930, 000660, 005935, 402340, 009150 | | |
| Top10 tickers | 005930, 000660, 005935, 402340, 009150, 373220, 207940, 005380, 032830, 105560 | | |

Conc_topN = Σ(시총 TopN) / KOSPI 전체시총 ×100. constituent 표는 Top30 보관이어도 분모는 전종목 합; Top10은 시총 정렬로 확정.

## 2. Foreign vs retail (paper: foreign vs retail)

| actor | net_krw | scope | quality |
|-------|--------:|-------|---------|
| foreign | -477280651500 | covered_underlyings_spot | estimated |
| retail | 128817962000 | covered_underlyings_spot | estimated |
| institution | -509022235500 | covered_underlyings_spot | estimated |

## 3. Leveraged ETF AUM (paper: leverage reset)

| metric | KRW | USD | source | quality |
|--------|----:|----:|--------|---------|
| total levered ETF AUM | 17,148,579,606,119 | 12,248,985,432.94 | KRX OpenAPI etp/etf_bydd_trd names 레버리지|인버스 basDd=20261207 | observed |
| KR single-stock LETF AUM (listed) | 2,959,739,753,757 | 2,114,099,824.11 | sum products | observed |

## 4. Stock LETF turnover & leverage exposure

| ticker | LETF AUM | ADV spot | LETF turnover / ADV | lev_exposure % free float | short_ratio % |
|--------|---------:|---------:|--------------------:|--------------------------:|--------------:|
| 000660 | 1,880,971,754,364 | 3,811,782,700,500 | 0.0873 | 0.5991 | None |
| 005930 | 1,078,767,999,393 | 2,981,480,904,394 | 0.0285 | 0.2842 | None |

## 4b. Flow tangle (수급이 어떻게 꼬였는지)

| ticker | day_R | wag_the_dog | long_aum% | inv_aum% | inv_tv% | retail_net | foreign_net | realized IR% |
|--------|------:|:-----------:|----------:|---------:|--------:|-----------:|------------:|-------------:|
| 000660 | -0.0152 | mid | 91.3 | 8.6 | 42.4 | -23158478000 | -345605146000 | 1.7596 |
| 005930 | -0.0175 | low | 98.4 | 1.6 | 7.5 | 151976440000 | -131675505500 | 1.3072 |

해석 힌트: `wag_the_dog=high`면 LETF 거래가 현물을 잠식. 인버스 거래비중(`inv_tv%`)이 AUM 비중보다 크면 하락일에 리밸런싱 압력이 비대칭.

## 4c. Product-level LETF (국내, 합산 금지: 홍콩 별도)

| underlying | product | L | AUM | trading_value | structure |
|------------|---------|--:|----:|--------------:|-----------|
| 000660 | 0193T0 KODEX SK하이닉스단일종목레버리지 | 2.0 | 1,030,532,630,795 | 124,329,143,021 | cash |
| 000660 | 0195S0 TIGER SK하이닉스단일종목레버리지 | 2.0 | 614,969,796,360 | 66,318,298,806 | cash |
| 000660 | 0194T0 ACE SK하이닉스단일종목레버리지 | 2.0 | 21,829,093,853 | 140,428,575 | cash |
| 000660 | 0192L0 RISE SK하이닉스단일종목레버리지 | 2.0 | 16,806,701,146 | 163,035,760 | cash |
| 000660 | 0197W0 SOL SK하이닉스단일종목레버리지 | 2.0 | 20,302,864,443 | 466,246,110 | cash |
| 000660 | 0194R0 KIWOOM SK하이닉스선물단일종목레버리지 | 2.0 | 4,377,816,440 | 92,373,630 | futures |
| 000660 | 0198D0 1Q SK하이닉스선물단일종목레버리지 | 2.0 | 9,464,791,913 | 120,687,240 | futures |
| 000660 | 0197X0 SOL SK하이닉스선물단일종목인버스2X | -2.0 | 162,688,059,414 | 141,132,241,874 | futures |
| 005930 | 0193W0 KODEX 삼성전자단일종목레버리지 | 2.0 | 640,643,636,532 | 42,229,310,938 | cash |
| 005930 | 0195R0 TIGER 삼성전자단일종목레버리지 | 2.0 | 373,931,282,028 | 35,575,291,086 | cash |
| 005930 | 0194M0 ACE 삼성전자단일종목레버리지 | 2.0 | 18,624,628,614 | 719,258,490 | cash |
| 005930 | 0192M0 RISE 삼성전자단일종목레버리지 | 2.0 | 12,173,180,680 | 23,176,505 | cash |
| 005930 | 0193K0 PLUS 삼성전자단일종목레버리지 | 2.0 | 6,220,564,319 | 50,528,430 | cash |
| 005930 | 0194N0 KIWOOM 삼성전자선물단일종목레버리지 | 2.0 | 3,503,520,754 | 49,059,490 | futures |
| 005930 | 0198B0 1Q 삼성전자선물단일종목레버리지 | 2.0 | 6,292,314,209 | 10,048,190 | futures |
| 005930 | 0193L0 PLUS 삼성전자선물단일종목인버스2X | -2.0 | 17,378,872,257 | 6,361,300,789 | futures |

## 4d. Global leverage stack (HK + crypto, venue-separated)

venue 분리: KR cash 회전율 식에 HK/US/crypto 합산 금지. 다만 Distortion·Spillover에서는 해외 롱/인버스 노셔널을 1급으로 표시 (스왑 상대 헷지 → 국내 압력).

| venue | metric | USD |
|-------|--------|----:|
| KR single-stock LETF | notional AUM×\|L\| | 4228199648.22 |
| HK CSOP swap LETF | notional AUM×\|L\| | None |
| Crypto Binance perps | OI notional | None |
| Crypto Binance perps | 24h quote volume | 0.0 |
| Stack (KR+HK+crypto OI) | sum (reference only) | 166596072344.22 |

| underlying | HK notional USD | Crypto OI USD | HK/spot ADV | Crypto OI/spot ADV |
|------------|----------------:|--------------:|------------:|-------------------:|
| 000660 | None | 0.0 | None | 0.0 |
| 005930 | None | 0.0 | None | 0.0 |

| HK product | underlying | L | AUM USD | TV USD | impact |
|------------|------------|--:|--------:|-------:|--------|
| 7709.HK CSOP SK Hynix Daily Max (2x) | 000660 | None | None | 404391514.4075768 | indirect_swap |
| 7747.HK CSOP Samsung Electronics Daily Max (2x) | 005930 | None | None | 32707758.812945656 | indirect_swap |
| 7347.HK CSOP Samsung Electronics Daily Max (-2x) | 005930 | None | None | 7922575.173781704 | indirect_swap |

| Crypto product | underlying | OI USD | 24h vol USD | funding | impact |
|---------------|------------|-------:|------------:|--------:|--------|
| SKHYNIXUSDT | 000660 |  |  |  | ERROR |
| SAMSUNGUSDT | 005930 |  |  |  | ERROR |
| KORUUSDT | KORU |  |  |  | ERROR |
| SOXLUSDT | SOXL |  |  |  | ERROR |
| SOXSUSDT | SOXS |  |  |  | ERROR |

## 5. Rebalancing short-gamma scenarios (TR / IR)

| ticker | R | TR_abs | IR % | band |
|--------|--:|-------:|-----:|------|
| 000660 | -0.05 | 220,634,787,319 | 5.7882 | watch |
| 000660 | -0.1 | 441,269,574,638 | 11.5765 | high |
| 000660 | 0.05 | 220,634,787,319 | 5.7882 | watch |
| 000660 | -0.0152 | 67,072,975,345 | 1.7596 | low |
| 005930 | -0.05 | 111,352,574,391 | 3.7348 | watch |
| 005930 | -0.1 | 222,705,148,781 | 7.4696 | watch |
| 005930 | 0.05 | 111,352,574,391 | 3.7348 | watch |
| 005930 | -0.0175 | 38,973,401,037 | 1.3072 | low |

## 6. Paper calibration

| field | paper_anchor | model_value | delta_pct | quality |
|-------|-------------:|------------:|----------:|---------|
| levered_etf_aum_usd | 26000000000.0 | 12248985432.94 | -52.89 | observed |
| leverage_exposure_pct_aum_over_ff | 2.1 | 0.5336 | -74.59 | estimated |
| leverage_exposure_pct_notional | None | 0.4267 |  | estimated |

## 7. Deposit & credit (Naver / FreeSIS-style)

금투협 FreeSIS 공개 집계. 종목·증권사·계좌별 아님. UI 기본은 예탁금·신용거래융자·미수·반대매매만 표시. 예탁증권담보융자·대주·광의신용공여(융자+담보)는 원본 필드만 유지·기본 표 제외 (코스피 가격대 수급 설명력 낮음). 반대매매는 시장 전체 미수 대비 금액·비중만 공개.

| metric | 억원 | as_of | quality |
|--------|-----:|-------|---------|
| 고객예탁금 | 820497.0 | 2026-11-24 | carried_forward |
| 신용잔고 | 258777.46 | 2026-11-24 | carried_forward |
| 신용/예탁금 % | 31.539 |  |  |

## 8. KOSPI market investor flows

| actor | net_krw | date | quality |
|-------|--------:|------|---------|
| foreign | -1003200000000.0 | 26.12.08 | observed |
| retail | -219600000000.0 | 26.12.08 | observed |
| institution | 308400000000.0 | 26.12.08 | observed |

## 9. Levered ETF TV by category

이름에 레버리지·인버스·곱버스가 든 상장 ETF의 당일 거래대금이다. 방향은 상품명 분류이며 투자자의 실제 순포지션이 아니다.

| category | n | TV 조 | % of lev TV | % of KOSPI TV |
|----------|--:|------:|------------:|--------------:|
| index | 53 | 4.387 | 79.7 | 47.296 |
| overseas | 25 | 0.009 | 0.16 | 0.095 |
| sector | 8 | 0.659 | 11.97 | 7.104 |
| single_stock | 16 | 0.449 | 8.16 | 4.845 |

## 10. Short interest

| quality | missing |
| source | None |
| note | 공매도 잔고는 이 일일 공개 수집기에서 확인하지 못했다. 값을 추정하지 않는다. |
