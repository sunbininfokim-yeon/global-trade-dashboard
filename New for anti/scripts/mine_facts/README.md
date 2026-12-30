# 광산별 소유주·생산량·매장량 채우기

`.github/workflows/mine_facts.yml`이 매일 18:41 UTC에 돌린다. 결과는 `public/data/mine_facts/<ISO>.json`이고 화면은 `resource-monitor-updates.js`가 읽는다.

1. `msha.py` (월요일): 미국 광산안전보건청 공개 자료. 이름이 같고 15km 안에 하나뿐일 때만 맞춘다.
   `canada.py` (월요일): 캐나다 유전별 유정 면허 보유 회사. 아래 "캐나다" 참고.
2. `seeds.py`: 사람이나 세션이 `seeds.json`에 적은 값과 주소. 원문을 열어 광산 이름·숫자·기준일이 있을 때만 싣는다. AI를 쓰지 않는다.
3. `search.py`: 빈 광산을 큰 곳부터 하루 20곳. 이미 확인된 같은 회사 문서 → Gemini 검색 → 그래도 없으면 Grok 검색(하루 최대 12번).

AI는 주소만 알려 준다. 스크립트가 그 원문을 직접 열고, 쪽 글자만 다시 읽혀 나온 값이 원문의 숫자와 맞아야 싣는다. 한 회사 몫, 여러 광산 합계, 전망·설비용량, 기준일이나 산정 기준이 없는 매장량은 싣지 않는다.

못 찾으면 `checked`에 `not_found`(공개된 값 없음)나 `unverified`(원문에서 확인 안 됨)와 날짜를 남기고, 화면에 그대로 적는다. 120일·60일 뒤 다시 찾는다.

필요한 GitHub 시크릿: `AI_STUDIO_API_KEY`(Gemini), `XAI_API_KEY`(Grok), `SEC_USER_AGENT`(있음). 둘 다 못 쓰면 3번만 쉬고 1·2번은 계속된다.

## 캐나다 유전의 운영사

| 주 | 자료 | 이용 조건 |
|---|---|---|
| 서스캐처원 | Petroleum 지도 서비스의 유정 두 층(`COMPLETIONPOOL`, `WELLLICENCEBUSINESSASSOCIATE`) | Standard Unrestricted Use Data Licence v2.0 |
| 브리티시컬럼비아 | 에너지규제청 `WELL_BOTTOM_HOLE_STATE_PT`(`WELL_AREA_NAME`, `OPERATOR_ABBREVIATION`) | BCER Open Data Licence |
| 앨버타 | 에너지규제기관(AER) ST37 엑셀 묶음(`Field_Code`, `Licensee`, `Licence_Status`)과 유전 코드표. `alberta.py` | 비상업적 이용은 무료·무허가, 출처 표시([조건](https://www.aer.ca/copyright-disclaimer)) |

이용 조건을 실행할 때마다 읽고, 위와 다르면 그 주를 건너뛴다. 유전 이름이 같을 때만 맞춘다. 폐정과 계획 유정을 빼고 유정이 많은 순으로 5개 회사까지 싣는다. 유정 면허 보유 회사이지 유전의 소유주가 아니다.

앨버타 자료는 사용자가 이 사이트를 상업적으로 쓰지 않는다고 확인해(2026-12-30) 받는다. **상업적으로 바꾸면 이 주를 빼거나 AER(media@aer.ca)에 먼저 문의한다.**

쓰지 않은 것: 브리티시컬럼비아 정부 자료 목록의 `5355cb39…`는 "Access Only"다.

## AER(앨버타) 이용 조건 점검 (2026-12-30)

- 비상업적 이용은 무료·무허가. 조건은 정확성 확인, AER 출처 표시, 공식판이나 AER 보증처럼 보이지 않게 하기. 화면 문구로 지킨다.
- 상업적 재배포는 AER의 서면 허락이 있어야 한다. 사이트가 상업적으로 바뀌면 앨버타를 빼거나 허락을 받는다.
- ST37 페이지에는 별도 이용약관(Terms of Use)이 있다. 세션에서 aer.ca가 막혀 전문은 읽지 못했고, 검색 결과로 면책 조항만 확인했다.
