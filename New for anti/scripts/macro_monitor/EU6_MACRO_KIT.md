# 유럽 6개국 Macro Kit (`de|fr|it|es|se|pl_macro_v1`)

독일·프랑스·이탈리아·스페인(유로존)과 스웨덴·폴란드(자국 통화). 카드 정의는 `macro_monitor/eu6_public_series.py`
한 곳, 갱신은 `wire_world_public_series.py`(매일 refresh 워크플로). 모두 키 없는 공개 출처.

## 구조 (6탭)
| 탭 | 유로존 4개국 | 스웨덴·폴란드 |
|----|-------------|---------------|
| 유동성 | TARGET2 잔액(ECB TGB) · 가계대출 증가율(ECB BSI) | 민간신용/GDP · 가계신용/GDP (BIS WS_TC, 분기) |
| 금리 | ECB 수신금리 · 국채 10년(ECB IRS) · 독일 대비 스프레드 · 정부부채/GDP · 신용등급 | 릭스방크 / NBP 정책금리(BIS WS_CBPOL) · 이하 동일 |
| 환율 | EUR/USD · 경상수지(Eurostat) | USD/SEK·PLN(Yahoo) · EUR/SEK·PLN(ECB EXR) · 경상수지 |
| 주식 | DAX · CAC 40 · FTSE MIB · IBEX 35 | OMXS30 · MSCI 폴란드 ETF(EPOL, 달러) |
| 성장 | GDP QoQ/YoY · 실업률 · 산업생산 · ESI · 주택가격(BIS) | 동일 |
| 물가 | HICP · 근원 HICP (Eurostat, 6개국 같은 정의) | 동일 |

## 헤드라인
GDP YoY · HICP · 정책금리 · 대표 환율 · 대표지수 · 신용등급 (`rebuild_headlines_canonical.py`).

## 한계
- 국가별 M3는 공개 API가 없어(ECB는 각국 '기여분'만, NCB 사이트) 유동성은 TARGET2·가계대출·BIS 신용으로 대신한다.
- 폴란드 WIG20: Yahoo에 월간 이력이 없고 stooq는 봇 확인을 요구해 쓰지 않는다. 달러 표시 ETF라 환율 효과가 섞인다.
- 국가 PMI(S&P Global)·CDS는 유료라 없음. 경기는 EU 집행위 ESI로 본다.
- 정책금리(BIS)는 월말 값이라 회의 당일 변경이 다음 달 초에 반영될 수 있다.
