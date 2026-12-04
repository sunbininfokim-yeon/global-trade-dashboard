# Market microstructure tables — 2026-12-03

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
| Conc_top2 (005930+000660) % | 46.8223 | KRX OpenAPI sto/stk_bydd_trd basDd=20261203 | observed |
| Conc_top5 % | 53.9724 | KRX OpenAPI sto/stk_bydd_trd basDd=20261203 | observed |
| Conc_top10 % | 60.7364 | KRX OpenAPI sto/stk_bydd_trd basDd=20261203 | observed |
| Top5 tickers | 005930, 000660, 005935, 402340, 009150 | | |
| Top10 tickers | 005930, 000660, 005935, 402340, 009150, 373220, 207940, 005380, 032830, 105560 | | |

Conc_topN = Σ(시총 TopN) / KOSPI 전체시총 ×100. constituent 표는 Top30 보관이어도 분모는 전종목 합; Top10은 시총 정렬로 확정.

## 2. Foreign vs retail (paper: foreign vs retail)

| actor | net_krw | scope | quality |
|-------|--------:|-------|---------|
| foreign | 217983447000 | covered_underlyings_spot | estimated |
| retail | -1310319679000 | covered_underlyings_spot | estimated |
| institution | 210120711000 | covered_underlyings_spot | estimated |

## 3. Leveraged ETF AUM (paper: leverage reset)

| metric | KRW | USD | source | quality |
|--------|----:|----:|--------|---------|
| total levered ETF AUM | 19,004,935,241,500 | 13,574,953,743.93 | KRX OpenAPI etp/etf_bydd_trd names 레버리지|인버스 basDd=20261203 | observed |
| KR single-stock LETF AUM (listed) | 3,451,575,840,600 | 2,465,411,314.71 | sum products | observed |

## 4. Stock LETF turnover & leverage exposure

| ticker | LETF AUM | ADV spot | LETF turnover / ADV | lev_exposure % free float | short_ratio % |
|--------|---------:|---------:|--------------------:|--------------------------:|--------------:|
| 000660 | 2,182,699,977,272 | 4,720,084,333,500 | 0.0861 | 0.6416 | None |
| 005930 | 1,268,875,863,328 | 2,802,673,768,900 | 0.048 | 0.3085 | None |

## 4b. Flow tangle (수급이 어떻게 꼬였는지)

| ticker | day_R | wag_the_dog | long_aum% | inv_aum% | inv_tv% | retail_net | foreign_net | realized IR% |
|--------|------:|:-----------:|----------:|---------:|--------:|-----------:|------------:|-------------:|
| 000660 | 0.0356 | mid | 95.3 | 4.7 | 42.3 | -766881808000 | -77195706000 | 3.6005 |
| 005930 | 0.0281 | low | 98.9 | 1.1 | 3.6 | -543437871000 | 295179153000 | 2.6008 |

해석 힌트: `wag_the_dog=high`면 LETF 거래가 현물을 잠식. 인버스 거래비중(`inv_tv%`)이 AUM 비중보다 크면 하락일에 리밸런싱 압력이 비대칭.

## 4c. Product-level LETF (국내, 합산 금지: 홍콩 별도)

| underlying | product | L | AUM | trading_value | structure |
|------------|---------|--:|----:|--------------:|-----------|
| 000660 | 0193T0 KODEX SK하이닉스단일종목레버리지 | 2.0 | 1,249,512,923,598 | 156,332,733,306 | cash |
| 000660 | 0195S0 TIGER SK하이닉스단일종목레버리지 | 2.0 | 743,333,781,646 | 75,522,889,200 | cash |
| 000660 | 0194T0 ACE SK하이닉스단일종목레버리지 | 2.0 | 25,976,536,923 | 440,186,440 | cash |
| 000660 | 0192L0 RISE SK하이닉스단일종목레버리지 | 2.0 | 20,003,153,282 | 307,623,830 | cash |
| 000660 | 0197W0 SOL SK하이닉스단일종목레버리지 | 2.0 | 24,949,039,382 | 1,012,621,325 | cash |
| 000660 | 0194R0 KIWOOM SK하이닉스선물단일종목레버리지 | 2.0 | 5,477,697,095 | 290,873,880 | futures |
| 000660 | 0198D0 1Q SK하이닉스선물단일종목레버리지 | 2.0 | 11,347,873,956 | 416,431,510 | futures |
| 000660 | 0197X0 SOL SK하이닉스선물단일종목인버스2X | -2.0 | 102,098,971,390 | 171,894,878,123 | futures |
| 005930 | 0193W0 KODEX 삼성전자단일종목레버리지 | 2.0 | 763,130,492,615 | 69,328,400,336 | cash |
| 005930 | 0195R0 TIGER 삼성전자단일종목레버리지 | 2.0 | 436,017,471,321 | 60,083,832,854 | cash |
| 005930 | 0194M0 ACE 삼성전자단일종목레버리지 | 2.0 | 22,435,196,761 | 112,912,805 | cash |
| 005930 | 0192M0 RISE 삼성전자단일종목레버리지 | 2.0 | 14,318,140,794 | 6,319,610 | cash |
| 005930 | 0193K0 PLUS 삼성전자단일종목레버리지 | 2.0 | 7,331,530,734 | 11,733,340 | cash |
| 005930 | 0194N0 KIWOOM 삼성전자선물단일종목레버리지 | 2.0 | 4,131,481,635 | 85,040,110 | futures |
| 005930 | 0198B0 1Q 삼성전자선물단일종목레버리지 | 2.0 | 7,434,161,185 | 100,902,145 | futures |
| 005930 | 0193L0 PLUS 삼성전자선물단일종목인버스2X | -2.0 | 14,077,388,283 | 4,863,555,510 | futures |

## 4d. Global leverage stack (HK + crypto, venue-separated)

venue 분리: KR cash 회전율 식에 HK/US/crypto 합산 금지. 다만 Distortion·Spillover에서는 해외 롱/인버스 노셔널을 1급으로 표시 (스왑 상대 헷지 → 국내 압력).

| venue | metric | USD |
|-------|--------|----:|
| KR single-stock LETF | notional AUM×\|L\| | 4930822629.43 |
| HK CSOP swap LETF | notional AUM×\|L\| | None |
| Crypto Binance perps | OI notional | None |
| Crypto Binance perps | 24h quote volume | 0.0 |
| Stack (KR+HK+crypto OI) | sum (reference only) | 167298695325.43 |

| underlying | HK notional USD | Crypto OI USD | HK/spot ADV | Crypto OI/spot ADV |
|------------|----------------:|--------------:|------------:|-------------------:|
| 000660 | None | 0.0 | None | 0.0 |
| 005930 | None | 0.0 | None | 0.0 |

| HK product | underlying | L | AUM USD | TV USD | impact |
|------------|------------|--:|--------:|-------:|--------|
| 7709.HK CSOP SK Hynix Daily Max (2x) | 000660 | None | None | 401893619.3683251 | indirect_swap |
| 7747.HK CSOP Samsung Electronics Daily Max (2x) | 005930 | None | None | 24856658.706775866 | indirect_swap |
| 7347.HK CSOP Samsung Electronics Daily Max (-2x) | 005930 | None | None | 6694742.435278965 | indirect_swap |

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
| 000660 | -0.05 | 238,689,792,005 | 5.0569 | watch |
| 000660 | -0.1 | 477,379,584,010 | 10.1138 | high |
| 000660 | 0.05 | 238,689,792,005 | 5.0569 | watch |
| 000660 | 0.0356 | 169,947,131,908 | 3.6005 | watch |
| 005930 | -0.05 | 129,703,063,989 | 4.6278 | watch |
| 005930 | -0.1 | 259,406,127,979 | 9.2557 | watch |
| 005930 | 0.05 | 129,703,063,989 | 4.6278 | watch |
| 005930 | 0.0281 | 72,893,121,962 | 2.6008 | low |

## 6. Paper calibration

| field | paper_anchor | model_value | delta_pct | quality |
|-------|-------------:|------------:|----------:|---------|
| levered_etf_aum_usd | 26000000000.0 | 13574953743.93 | -47.79 | observed |
| leverage_exposure_pct_aum_over_ff | 2.1 | 0.5596 | -73.35 | estimated |
| leverage_exposure_pct_notional | None | 0.4593 |  | estimated |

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
| foreign | 657200000000.0 | 26.12.03 | observed |
| retail | -2275100000000.0 | 26.12.03 | observed |
| institution | 681400000000.0 | 26.12.03 | observed |

## 9. Levered ETF TV by category

이름에 레버리지·인버스·곱버스가 든 상장 ETF의 당일 거래대금이다. 방향은 상품명 분류이며 투자자의 실제 순포지션이 아니다.

| category | n | TV 조 | % of lev TV | % of KOSPI TV |
|----------|--:|------:|------------:|--------------:|
| index | 53 | 4.23 | 81.79 | 54.679 |
| overseas | 25 | 0.014 | 0.26 | 0.175 |
| sector | 8 | 0.543 | 10.49 | 7.012 |
| single_stock | 16 | 0.386 | 7.46 | 4.986 |

## 10. Short interest

| quality | missing |
| source | None |
| note | 공매도 잔고는 이 일일 공개 수집기에서 확인하지 못했다. 값을 추정하지 않는다. |
