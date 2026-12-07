# 국내 상장사 산업별 공급망

포트폴리오 랩에서 보유 종목과 연결된 기업을 보여 주기 위한 연구 스냅샷이다. 가격 기준일은 2026-12-04이다. 화살표는 수요·구매 쪽에서 기자재·부품·소재 공급 쪽으로 향한다. 실제 거래관계는 공시와 공개 IR을 근거로 표시하며, 동종 비교와 지분 관계는 별도 항목으로 제공한다.

| 산업 | 카탈로그 | 카드 | 추가 자료 |
|---|---|---:|---|
| 반도체 | [테마 카드](semiconductor_chain_v1.json) | 6 | [전공정·패키징 시차 분석](delayed_paths.json) |
| 조선 | [대형 3사와 기자재](shipbuilding_chain_enriched_v1.json) | 22 | [조선 분석](shipbuilding_watchlist.md) · [수주 반응](shipbuilding_order_reactions_v1.json) |
| 자동차 | [완성차에서 부품과 소재까지](automotive_chain_enriched_v1.json) | 15 | [미국 판매 발표와 주가](automotive_us_sales_reaction.json) |
| 전력기기 | [변압기·전선·권선](power_equipment_chain_enriched_v1.json) | 11 | [수주 반응](power_equipment_orders_v1.json) |
| 방산·우주 | [육상·해상·공중·유도무기·위성](defense_chain_v1.json) | 23 | [계약 반응](defense_contract_reactions_v1.json) |
| 2차전지·ESS | [배터리 3사에서 소재·부품·장비까지](battery_ess_chain_v1.json) | 22 | [계약 반응](battery_ess_events_v1.json) |

전력기기는 효성중공업·LS ELECTRIC·대한전선을 공급사로 다룬다. 지주사 LS와 비상장 LS전선·호반산업은 지분 관계에 담았다. [LS 사업보고서](https://kind.krx.co.kr/external/2026/03/12/002206/20260312005023/00591.htm) · [대한전선 분기보고서](https://www.taihan.com/resources/files/%5B%EB%8C%80%ED%95%9C%EC%A0%84%EC%84%A0%5D%EB%B6%84%EA%B8%B0%EB%B3%B4%EA%B3%A0%EC%84%9C%282026.11.13%29.pdf)

배터리의 상장 출발점은 LG에너지솔루션, 삼성SDI, SK이노베이션이고 SK온은 실제 거래 당사자인 비상장 법인으로 기록한다. 상장된 공급사 중 코스닥도 포함했다. 반도체 바스켓을 기준으로 만든 카드에는 측정에 사용한 종목 묶음의 이름을 남겼다.

## 읽는 방법

- [매칭 모듈](select_portfolio_theme_candidates.mjs)의 `selectPortfolioThemeCandidates`는 한 산업의 카탈로그와 확인된 KRX 종목 코드 문자열 목록을 받는다. 코드에는 선행 0이나 영문자가 들어갈 수 있다.
- 공급 단계가 확인된 카탈로그에서 `selectPortfolioThemePaths`로 최대 두 개의 공급 연결을 이어 볼 수 있다. 두 단계는 같은 산업과 프로그램 안에서 연결한다. 각 연결의 출처와 측정 기준은 `paths[].edges`에 유지된다. 두 단계의 통계를 합산하지 않는다.
- `selectBatteryEssLeader`는 배터리 출발점별로 전기차, ESS, 최종 용도 미확인 경로를 조회한다. 비상장 거래 당사자가 있으면 경로에 포함한다.
- `price_history`는 지정된 후속 구간, `cumulative_price_history`는 관찰 시점 직후부터의 누적 구간이다. 기간별 상승·하락 비율은 과거 관측 빈도다. 121~180거래일처럼 긴 구간은 관측이 중첩되므로 `bands_per_sample_approx`를 함께 본다. 공시와 주가의 동행으로 원인을 확인할 수는 없다.
- 일별 종가는 Yahoo Finance, 관계 증거는 각 카드의 KRX·DART·기업 발표를 이용했다. 저장소에는 요약 통계와 출처만 포함했다. 원시 일봉과 연구 재계산 환경은 로컬에 있다.

검증 명령은 이 디렉터리에서 `node --test select_portfolio_theme_candidates.test.mjs`다. 제품 화면과 연결하기 전 Claude가 확인할 수 있도록 파일 경로와 조회 계약을 문서화했다.
