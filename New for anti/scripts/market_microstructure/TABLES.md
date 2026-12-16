# Market microstructure tables — 2026-12-15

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
| Conc_top2 (005930+000660) % | 44.3077 | KRX OpenAPI sto/stk_bydd_trd basDd=20261215 | observed |
| Conc_top5 % | 51.3159 | KRX OpenAPI sto/stk_bydd_trd basDd=20261215 | observed |
| Conc_top10 % | 58.3884 | KRX OpenAPI sto/stk_bydd_trd basDd=20261215 | observed |
| Top5 tickers | 005930, 000660, 005935, 402340, 373220 | | |
| Top10 tickers | 005930, 000660, 005935, 402340, 373220, 207940, 009150, 005380, 068270, 032830 | | |

Conc_topN = Σ(시총 TopN) / KOSPI 전체시총 ×100. constituent 표는 Top30 보관이어도 분모는 전종목 합; Top10은 시총 정렬로 확정.

## 2. Foreign vs retail (paper: foreign vs retail)

| actor | net_krw | scope | quality |
|-------|--------:|-------|---------|
| foreign | -1626465880600 | covered_underlyings_spot | estimated |
| retail | 907386913000 | covered_underlyings_spot | estimated |
| institution | -58893519000 | covered_underlyings_spot | estimated |

## 3. Leveraged ETF AUM (paper: leverage reset)

| metric | KRW | USD | source | quality |
|--------|----:|----:|--------|---------|
| total levered ETF AUM | 16,496,635,010,781 | 11,783,310,721.99 | KRX OpenAPI etp/etf_bydd_trd names 레버리지|인버스 basDd=20261215 | observed |
| KR single-stock LETF AUM (listed) | 2,556,349,325,638 | 1,825,963,804.03 | sum products | observed |

## 4. Stock LETF turnover & leverage exposure

| ticker | LETF AUM | ADV spot | LETF turnover / ADV | lev_exposure % free float | short_ratio % |
|--------|---------:|---------:|--------------------:|--------------------------:|--------------:|
| 000660 | 1,608,337,224,404 | 3,821,531,699,000 | 0.0867 | 0.5473 | None |
| 005930 | 948,012,101,234 | 3,601,019,465,627 | 0.0191 | 0.2698 | None |

## 4b. Flow tangle (수급이 어떻게 꼬였는지)

| ticker | day_R | wag_the_dog | long_aum% | inv_aum% | inv_tv% | retail_net | foreign_net | realized IR% |
|--------|------:|:-----------:|----------:|---------:|--------:|-----------:|------------:|-------------:|
| 000660 | -0.0302 | mid | 93.4 | 6.6 | 45.2 | 253512105000 | -853538070000 | 2.8783 |
| 005930 | -0.0217 | low | 98.3 | 1.7 | 6.6 | 653874808000 | -772927810600 | 1.1819 |

해석 힌트: `wag_the_dog=high`면 LETF 거래가 현물을 잠식. 인버스 거래비중(`inv_tv%`)이 AUM 비중보다 크면 하락일에 리밸런싱 압력이 비대칭.

## 4c. Product-level LETF (국내, 합산 금지: 홍콩 별도)

| underlying | product | L | AUM | trading_value | structure |
|------------|---------|--:|----:|--------------:|-----------|
| 000660 | 0193T0 KODEX SK하이닉스단일종목레버리지 | 2.0 | 887,480,375,263 | 109,487,598,718 | cash |
| 000660 | 0195S0 TIGER SK하이닉스단일종목레버리지 | 2.0 | 551,373,887,077 | 69,582,343,809 | cash |
| 000660 | 0194T0 ACE SK하이닉스단일종목레버리지 | 2.0 | 19,142,417,961 | 315,248,020 | cash |
| 000660 | 0192L0 RISE SK하이닉스단일종목레버리지 | 2.0 | 14,444,722,866 | 315,272,237 | cash |
| 000660 | 0197W0 SOL SK하이닉스단일종목레버리지 | 2.0 | 17,474,303,657 | 1,398,418,810 | cash |
| 000660 | 0194R0 KIWOOM SK하이닉스선물단일종목레버리지 | 2.0 | 3,653,389,594 | 71,508,580 | futures |
| 000660 | 0198D0 1Q SK하이닉스선물단일종목레버리지 | 2.0 | 8,389,607,219 | 308,945,565 | futures |
| 000660 | 0197X0 SOL SK하이닉스선물단일종목인버스2X | -2.0 | 106,378,520,767 | 149,942,139,264 | futures |
| 005930 | 0193W0 KODEX 삼성전자단일종목레버리지 | 2.0 | 535,560,967,847 | 36,647,448,982 | cash |
| 005930 | 0195R0 TIGER 삼성전자단일종목레버리지 | 2.0 | 356,162,951,540 | 27,006,735,720 | cash |
| 005930 | 0194M0 ACE 삼성전자단일종목레버리지 | 2.0 | 16,009,704,552 | 267,424,635 | cash |
| 005930 | 0192M0 RISE 삼성전자단일종목레버리지 | 2.0 | 10,395,156,839 | 111,586,365 | cash |
| 005930 | 0193K0 PLUS 삼성전자단일종목레버리지 | 2.0 | 5,312,236,574 | 61,448,135 | cash |
| 005930 | 0194N0 KIWOOM 삼성전자선물단일종목레버리지 | 2.0 | 2,882,461,666 | 8,544,885 | futures |
| 005930 | 0198B0 1Q 삼성전자선물단일종목레버리지 | 2.0 | 5,366,937,001 | 36,883,460 | futures |
| 005930 | 0193L0 PLUS 삼성전자선물단일종목인버스2X | -2.0 | 16,321,685,215 | 4,557,807,276 | futures |

## 4d. Global leverage stack (HK + crypto, venue-separated)

venue 분리: KR cash 회전율 식에 HK/US/crypto 합산 금지. 다만 Distortion·Spillover에서는 해외 롱/인버스 노셔널을 1급으로 표시 (스왑 상대 헷지 → 국내 압력).

| venue | metric | USD |
|-------|--------|----:|
| KR single-stock LETF | notional AUM×\|L\| | 3651927608.05 |
| HK CSOP swap LETF | notional AUM×\|L\| | None |
| Crypto Binance perps | OI notional | None |
| Crypto Binance perps | 24h quote volume | 0.0 |
| Stack (KR+HK+crypto OI) | sum (reference only) | 166019800304.05 |

| underlying | HK notional USD | Crypto OI USD | HK/spot ADV | Crypto OI/spot ADV |
|------------|----------------:|--------------:|------------:|-------------------:|
| 000660 | None | 0.0 | None | 0.0 |
| 005930 | None | 0.0 | None | 0.0 |

| HK product | underlying | L | AUM USD | TV USD | impact |
|------------|------------|--:|--------:|-------:|--------|
| 7709.HK CSOP SK Hynix Daily Max (2x) | 000660 | None | None | 206244689.6564839 | indirect_swap |
| 7747.HK CSOP Samsung Electronics Daily Max (2x) | 005930 | None | None | 13781797.961644007 | indirect_swap |
| 7347.HK CSOP Samsung Electronics Daily Max (-2x) | 005930 | None | None | 1986842.1226958458 | indirect_swap |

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
| 000660 | -0.05 | 182,109,426,594 | 4.7654 | watch |
| 000660 | -0.1 | 364,218,853,188 | 9.5307 | watch |
| 000660 | 0.05 | 182,109,426,594 | 4.7654 | watch |
| 000660 | -0.0302 | 109,994,093,663 | 2.8783 | low |
| 005930 | -0.05 | 98,065,547,166 | 2.7233 | low |
| 005930 | -0.1 | 196,131,094,333 | 5.4465 | watch |
| 005930 | 0.05 | 98,065,547,166 | 2.7233 | low |
| 005930 | -0.0217 | 42,560,447,470 | 1.1819 | low |

## 6. Paper calibration

| field | paper_anchor | model_value | delta_pct | quality |
|-------|-------------:|------------:|----------:|---------|
| levered_etf_aum_usd | 26000000000.0 | 11783310721.99 | -54.68 | observed |
| leverage_exposure_pct_aum_over_ff | 2.1 | 0.5354 | -74.50 | estimated |
| leverage_exposure_pct_notional | None | 0.3962 |  | estimated |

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
| foreign | -933900000000.0 | 26.12.16 | observed |
| retail | -204700000000.0 | 26.12.16 | observed |
| institution | 215400000000.0 | 26.12.16 | observed |

## 9. Levered ETF TV by category

이름에 레버리지·인버스·곱버스가 든 상장 ETF의 당일 거래대금이다. 방향은 상품명 분류이며 투자자의 실제 순포지션이 아니다.

| category | n | TV 조 | % of lev TV | % of KOSPI TV |
|----------|--:|------:|------------:|--------------:|
| index | 53 | 4.715 | 80.91 | 32.104 |
| overseas | 25 | 0.027 | 0.47 | 0.187 |
| sector | 8 | 0.626 | 10.75 | 4.265 |
| single_stock | 16 | 0.458 | 7.87 | 3.121 |

## 10. Short interest

| quality | missing |
| source | None |
| note | 공매도 잔고는 이 일일 공개 수집기에서 확인하지 못했다. 값을 추정하지 않는다. |
