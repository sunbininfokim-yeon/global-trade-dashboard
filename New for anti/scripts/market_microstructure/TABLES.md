# Market microstructure tables — 2026-12-10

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
| Conc_top2 (005930+000660) % | 45.3046 | KRX OpenAPI sto/stk_bydd_trd basDd=20261210 | observed |
| Conc_top5 % | 52.2532 | KRX OpenAPI sto/stk_bydd_trd basDd=20261210 | observed |
| Conc_top10 % | 59.3312 | KRX OpenAPI sto/stk_bydd_trd basDd=20261210 | observed |
| Top5 tickers | 005930, 000660, 005935, 402340, 373220 | | |
| Top10 tickers | 005930, 000660, 005935, 402340, 373220, 009150, 207940, 005380, 032830, 105560 | | |

Conc_topN = Σ(시총 TopN) / KOSPI 전체시총 ×100. constituent 표는 Top30 보관이어도 분모는 전종목 합; Top10은 시총 정렬로 확정.

## 2. Foreign vs retail (paper: foreign vs retail)

| actor | net_krw | scope | quality |
|-------|--------:|-------|---------|
| foreign | -1965871759900 | covered_underlyings_spot | estimated |
| retail | 1540035952700 | covered_underlyings_spot | estimated |
| institution | -469282041600 | covered_underlyings_spot | estimated |

## 3. Leveraged ETF AUM (paper: leverage reset)

| metric | KRW | USD | source | quality |
|--------|----:|----:|--------|---------|
| total levered ETF AUM | 17,677,442,840,059 | 12,626,744,885.76 | KRX OpenAPI etp/etf_bydd_trd names 레버리지|인버스 basDd=20261210 | observed |
| KR single-stock LETF AUM (listed) | 3,018,392,460,519 | 2,155,994,614.66 | sum products | observed |

## 4. Stock LETF turnover & leverage exposure

| ticker | LETF AUM | ADV spot | LETF turnover / ADV | lev_exposure % free float | short_ratio % |
|--------|---------:|---------:|--------------------:|--------------------------:|--------------:|
| 000660 | 1,878,974,246,444 | 4,220,885,867,500 | 0.0839 | 0.5824 | None |
| 005930 | 1,139,418,214,075 | 4,713,305,237,000 | 0.0136 | 0.2979 | None |

## 4b. Flow tangle (수급이 어떻게 꼬였는지)

| ticker | day_R | wag_the_dog | long_aum% | inv_aum% | inv_tv% | retail_net | foreign_net | realized IR% |
|--------|------:|:-----------:|----------:|---------:|--------:|-----------:|------------:|-------------:|
| 000660 | 0.0317 | mid | 93.9 | 6.1 | 35.1 | 419719412000 | -1018877308000 | 3.1662 |
| 005930 | 0.024700000000000003 | low | 98.7 | 1.3 | 5.1 | 1120316540700 | -946994451900 | 1.2262 |

해석 힌트: `wag_the_dog=high`면 LETF 거래가 현물을 잠식. 인버스 거래비중(`inv_tv%`)이 AUM 비중보다 크면 하락일에 리밸런싱 압력이 비대칭.

## 4c. Product-level LETF (국내, 합산 금지: 홍콩 별도)

| underlying | product | L | AUM | trading_value | structure |
|------------|---------|--:|----:|--------------:|-----------|
| 000660 | 0193T0 KODEX SK하이닉스단일종목레버리지 | 2.0 | 1,050,004,454,438 | 156,369,597,060 | cash |
| 000660 | 0195S0 TIGER SK하이닉스단일종목레버리지 | 2.0 | 638,473,483,740 | 72,009,431,899 | cash |
| 000660 | 0194T0 ACE SK하이닉스단일종목레버리지 | 2.0 | 23,118,685,127 | 121,119,840 | cash |
| 000660 | 0192L0 RISE SK하이닉스단일종목레버리지 | 2.0 | 17,417,003,228 | 191,721,185 | cash |
| 000660 | 0197W0 SOL SK하이닉스단일종목레버리지 | 2.0 | 21,111,129,334 | 671,373,005 | cash |
| 000660 | 0194R0 KIWOOM SK하이닉스선물단일종목레버리지 | 2.0 | 4,389,935,627 | 179,736,105 | futures |
| 000660 | 0198D0 1Q SK하이닉스선물단일종목레버리지 | 2.0 | 9,978,961,827 | 180,194,260 | futures |
| 000660 | 0197X0 SOL SK하이닉스선물단일종목인버스2X | -2.0 | 114,480,593,123 | 124,478,298,726 | futures |
| 005930 | 0193W0 KODEX 삼성전자단일종목레버리지 | 2.0 | 636,004,602,479 | 39,564,399,705 | cash |
| 005930 | 0195R0 TIGER 삼성전자단일종목레버리지 | 2.0 | 440,740,907,427 | 21,173,622,729 | cash |
| 005930 | 0194M0 ACE 삼성전자단일종목레버리지 | 2.0 | 18,929,287,321 | 54,201,870 | cash |
| 005930 | 0192M0 RISE 삼성전자단일종목레버리지 | 2.0 | 12,370,808,849 | 17,073,275 | cash |
| 005930 | 0193K0 PLUS 삼성전자단일종목레버리지 | 2.0 | 6,319,695,526 | 4,757,840 | cash |
| 005930 | 0194N0 KIWOOM 삼성전자선물단일종목레버리지 | 2.0 | 3,427,957,305 | 28,969,210 | futures |
| 005930 | 0198B0 1Q 삼성전자선물단일종목레버리지 | 2.0 | 6,386,632,567 | 108,231,895 | futures |
| 005930 | 0193L0 PLUS 삼성전자선물단일종목인버스2X | -2.0 | 15,238,322,601 | 3,286,263,717 | futures |

## 4d. Global leverage stack (HK + crypto, venue-separated)

venue 분리: KR cash 회전율 식에 HK/US/crypto 합산 금지. 다만 Distortion·Spillover에서는 해외 롱/인버스 노셔널을 1급으로 표시 (스왑 상대 헷지 → 국내 압력).

| venue | metric | USD |
|-------|--------|----:|
| KR single-stock LETF | notional AUM×\|L\| | 4311989229.31 |
| HK CSOP swap LETF | notional AUM×\|L\| | None |
| Crypto Binance perps | OI notional | None |
| Crypto Binance perps | 24h quote volume | 0.0 |
| Stack (KR+HK+crypto OI) | sum (reference only) | 166679861925.31 |

| underlying | HK notional USD | Crypto OI USD | HK/spot ADV | Crypto OI/spot ADV |
|------------|----------------:|--------------:|------------:|-------------------:|
| 000660 | None | 0.0 | None | 0.0 |
| 005930 | None | 0.0 | None | 0.0 |

| HK product | underlying | L | AUM USD | TV USD | impact |
|------------|------------|--:|--------:|-------:|--------|
| 7709.HK CSOP SK Hynix Daily Max (2x) | 000660 | None | None | 238089755.06256524 | indirect_swap |
| 7747.HK CSOP Samsung Electronics Daily Max (2x) | 005930 | None | None | 42615748.52526008 | indirect_swap |
| 7347.HK CSOP Samsung Electronics Daily Max (-2x) | 005930 | None | None | 5251736.711149722 | indirect_swap |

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
| 000660 | -0.05 | 210,793,543,269 | 4.9941 | watch |
| 000660 | -0.1 | 421,587,086,538 | 9.9881 | watch |
| 000660 | 0.05 | 210,793,543,269 | 4.9941 | watch |
| 000660 | 0.0317 | 133,643,106,433 | 3.1662 | watch |
| 005930 | -0.05 | 116,989,485,928 | 2.4821 | low |
| 005930 | -0.1 | 233,978,971,855 | 4.9642 | watch |
| 005930 | 0.05 | 116,989,485,928 | 2.4821 | low |
| 005930 | 0.024700000000000003 | 57,792,806,048 | 1.2262 | low |

## 6. Paper calibration

| field | paper_anchor | model_value | delta_pct | quality |
|-------|-------------:|------------:|----------:|---------|
| levered_etf_aum_usd | 26000000000.0 | 12626744885.76 | -51.44 | observed |
| leverage_exposure_pct_aum_over_ff | 2.1 | 0.5369 | -74.43 | estimated |
| leverage_exposure_pct_notional | None | 0.4281 |  | estimated |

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
| foreign | -2664700000000.0 | 26.12.11 | observed |
| retail | 2309300000000.0 | 26.12.11 | observed |
| institution | -520300000000.0 | 26.12.11 | observed |

## 9. Levered ETF TV by category

이름에 레버리지·인버스·곱버스가 든 상장 ETF의 당일 거래대금이다. 방향은 상품명 분류이며 투자자의 실제 순포지션이 아니다.

| category | n | TV 조 | % of lev TV | % of KOSPI TV |
|----------|--:|------:|------------:|--------------:|
| index | 53 | 3.316 | 80.16 | 21.767 |
| overseas | 25 | 0.013 | 0.32 | 0.086 |
| sector | 8 | 0.456 | 11.02 | 2.994 |
| single_stock | 16 | 0.352 | 8.51 | 2.31 |

## 10. Short interest

| quality | missing |
| source | None |
| note | 공매도 잔고는 이 일일 공개 수집기에서 확인하지 못했다. 값을 추정하지 않는다. |
