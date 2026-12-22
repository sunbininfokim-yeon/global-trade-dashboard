# Market microstructure tables — 2026-12-21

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
| Conc_top2 (005930+000660) % | 45.2899 | KRX OpenAPI sto/stk_bydd_trd basDd=20261221 | observed |
| Conc_top5 % | 52.3997 | KRX OpenAPI sto/stk_bydd_trd basDd=20261221 | observed |
| Conc_top10 % | 59.6065 | KRX OpenAPI sto/stk_bydd_trd basDd=20261221 | observed |
| Top5 tickers | 005930, 000660, 005935, 402340, 373220 | | |
| Top10 tickers | 005930, 000660, 005935, 402340, 373220, 009150, 207940, 005380, 032830, 028260 | | |

Conc_topN = Σ(시총 TopN) / KOSPI 전체시총 ×100. constituent 표는 Top30 보관이어도 분모는 전종목 합; Top10은 시총 정렬로 확정.

## 2. Foreign vs retail (paper: foreign vs retail)

| actor | net_krw | scope | quality |
|-------|--------:|-------|---------|
| foreign | -423503854800 | covered_underlyings_spot | estimated |
| retail | -431901164400 | covered_underlyings_spot | estimated |
| institution | 895696314200 | covered_underlyings_spot | estimated |

## 3. Leveraged ETF AUM (paper: leverage reset)

| metric | KRW | USD | source | quality |
|--------|----:|----:|--------|---------|
| total levered ETF AUM | 17,831,925,910,841 | 12,737,089,936.32 | KRX OpenAPI etp/etf_bydd_trd names 레버리지|인버스 basDd=20261221 | observed |
| KR single-stock LETF AUM (listed) | 2,913,576,444,796 | 2,081,126,032.00 | sum products | observed |

## 4. Stock LETF turnover & leverage exposure

| ticker | LETF AUM | ADV spot | LETF turnover / ADV | lev_exposure % free float | short_ratio % |
|--------|---------:|---------:|--------------------:|--------------------------:|--------------:|
| 000660 | 1,835,298,013,966 | 3,288,690,047,000 | 0.0832 | 0.5784 | None |
| 005930 | 1,078,278,430,830 | 3,630,932,130,730 | 0.024 | 0.2839 | None |

## 4b. Flow tangle (수급이 어떻게 꼬였는지)

| ticker | day_R | wag_the_dog | long_aum% | inv_aum% | inv_tv% | retail_net | foreign_net | realized IR% |
|--------|------:|:-----------:|----------:|---------:|--------:|-----------:|------------:|-------------:|
| 000660 | 0.018000000000000002 | mid | 95.0 | 5.0 | 38.4 | -225450118000 | -88145442000 | 2.2081 |
| 005930 | 0.0421 | low | 98.7 | 1.3 | 6.7 | -206451046400 | -335358412800 | 2.5675 |

해석 힌트: `wag_the_dog=high`면 LETF 거래가 현물을 잠식. 인버스 거래비중(`inv_tv%`)이 AUM 비중보다 크면 하락일에 리밸런싱 압력이 비대칭.

## 4c. Product-level LETF (국내, 합산 금지: 홍콩 별도)

| underlying | product | L | AUM | trading_value | structure |
|------------|---------|--:|----:|--------------:|-----------|
| 000660 | 0193T0 KODEX SK하이닉스단일종목레버리지 | 2.0 | 1,030,420,442,555 | 132,075,341,541 | cash |
| 000660 | 0195S0 TIGER SK하이닉스단일종목레버리지 | 2.0 | 640,500,298,874 | 34,796,221,369 | cash |
| 000660 | 0194T0 ACE SK하이닉스단일종목레버리지 | 2.0 | 22,376,508,598 | 160,995,600 | cash |
| 000660 | 0192L0 RISE SK하이닉스단일종목레버리지 | 2.0 | 16,798,382,914 | 39,632,490 | cash |
| 000660 | 0197W0 SOL SK하이닉스단일종목레버리지 | 2.0 | 20,241,946,959 | 901,783,295 | cash |
| 000660 | 0194R0 KIWOOM SK하이닉스선물단일종목레버리지 | 2.0 | 4,257,714,951 | 358,091,990 | futures |
| 000660 | 0198D0 1Q SK하이닉스선물단일종목레버리지 | 2.0 | 9,779,948,831 | 74,380,077 | futures |
| 000660 | 0197X0 SOL SK하이닉스선물단일종목인버스2X | -2.0 | 90,922,770,284 | 105,092,757,805 | futures |
| 005930 | 0193W0 KODEX 삼성전자단일종목레버리지 | 2.0 | 630,047,443,432 | 57,422,753,440 | cash |
| 005930 | 0195R0 TIGER 삼성전자단일종목레버리지 | 2.0 | 387,356,307,046 | 22,648,233,389 | cash |
| 005930 | 0194M0 ACE 삼성전자단일종목레버리지 | 2.0 | 18,621,326,589 | 687,776,155 | cash |
| 005930 | 0192M0 RISE 삼성전자단일종목레버리지 | 2.0 | 12,070,512,567 | 457,637,595 | cash |
| 005930 | 0193K0 PLUS 삼성전자단일종목레버리지 | 2.0 | 6,165,314,614 | 32,418,675 | cash |
| 005930 | 0194N0 KIWOOM 삼성전자선물단일종목레버리지 | 2.0 | 3,345,324,776 | 81,886,265 | futures |
| 005930 | 0198B0 1Q 삼성전자선물단일종목레버리지 | 2.0 | 6,230,988,925 | 40,272,165 | futures |
| 005930 | 0193L0 PLUS 삼성전자선물단일종목인버스2X | -2.0 | 14,441,212,881 | 5,808,763,799 | futures |

## 4d. Global leverage stack (HK + crypto, venue-separated)

venue 분리: KR cash 회전율 식에 HK/US/crypto 합산 금지. 다만 Distortion·Spillover에서는 해외 롱/인버스 노셔널을 1급으로 표시 (스왑 상대 헷지 → 국내 압력).

| venue | metric | USD |
|-------|--------|----:|
| KR single-stock LETF | notional AUM×\|L\| | 4162252063.99 |
| HK CSOP swap LETF | notional AUM×\|L\| | None |
| Crypto Binance perps | OI notional | None |
| Crypto Binance perps | 24h quote volume | 0.0 |
| Stack (KR+HK+crypto OI) | sum (reference only) | 166530124759.99 |

| underlying | HK notional USD | Crypto OI USD | HK/spot ADV | Crypto OI/spot ADV |
|------------|----------------:|--------------:|------------:|-------------------:|
| 000660 | None | 0.0 | None | 0.0 |
| 005930 | None | 0.0 | None | 0.0 |

| HK product | underlying | L | AUM USD | TV USD | impact |
|------------|------------|--:|--------:|-------:|--------|
| 7709.HK CSOP SK Hynix Daily Max (2x) | 000660 | None | None | 244329073.85158345 | indirect_swap |
| 7747.HK CSOP Samsung Electronics Daily Max (2x) | 005930 | None | None | 17050237.279514577 | indirect_swap |
| 7347.HK CSOP Samsung Electronics Daily Max (-2x) | 005930 | None | None | 4406243.169541632 | indirect_swap |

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
| 000660 | -0.05 | 201,714,355,453 | 6.1336 | watch |
| 000660 | -0.1 | 403,428,710,907 | 12.2672 | high |
| 000660 | 0.05 | 201,714,355,453 | 6.1336 | watch |
| 000660 | 0.018000000000000002 | 72,617,167,963 | 2.2081 | low |
| 005930 | -0.05 | 110,716,085,659 | 3.0492 | watch |
| 005930 | -0.1 | 221,432,171,318 | 6.0985 | watch |
| 005930 | 0.05 | 110,716,085,659 | 3.0492 | watch |
| 005930 | 0.0421 | 93,222,944,125 | 2.5675 | low |

## 6. Paper calibration

| field | paper_anchor | model_value | delta_pct | quality |
|-------|-------------:|------------:|----------:|---------|
| levered_etf_aum_usd | 26000000000.0 | 12737089936.32 | -51.01 | observed |
| leverage_exposure_pct_aum_over_ff | 2.1 | 0.5476 | -73.92 | estimated |
| leverage_exposure_pct_notional | None | 0.418 |  | estimated |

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
| foreign | -475700000000.0 | 26.12.21 | observed |
| retail | -868900000000.0 | 26.12.21 | observed |
| institution | 1301500000000.0 | 26.12.21 | observed |

## 9. Levered ETF TV by category

이름에 레버리지·인버스·곱버스가 든 상장 ETF의 당일 거래대금이다. 방향은 상품명 분류이며 투자자의 실제 순포지션이 아니다.

| category | n | TV 조 | % of lev TV | % of KOSPI TV |
|----------|--:|------:|------------:|--------------:|
| index | 53 | 3.727 | 79.29 | 21.47 |
| overseas | 25 | 0.012 | 0.25 | 0.068 |
| sector | 8 | 0.538 | 11.46 | 3.102 |
| single_stock | 16 | 0.423 | 9.0 | 2.437 |

## 10. Short interest

| quality | missing |
| source | None |
| note | 공매도 잔고는 이 일일 공개 수집기에서 확인하지 못했다. 값을 추정하지 않는다. |
