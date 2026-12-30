# 광산별 소유주·생산량·매장량 채우기

`.github/workflows/mine_facts.yml`이 매일 18:41 UTC에 돌린다. 결과는 `public/data/mine_facts/<ISO>.json`이고 화면은 `resource-monitor-updates.js`가 읽는다.

1. `msha.py` (월요일): 미국 광산안전보건청 공개 자료. 이름이 같고 15km 안에 하나뿐일 때만 맞춘다.
2. `seeds.py`: 사람이나 세션이 `seeds.json`에 적은 값과 주소. 원문을 열어 광산 이름·숫자·기준일이 있을 때만 싣는다. AI를 쓰지 않는다.
3. `search.py`: 빈 광산을 큰 곳부터 하루 20곳. 이미 확인된 같은 회사 문서 → Gemini 검색 → 그래도 없으면 Grok 검색(하루 최대 12번).

AI는 주소만 알려 준다. 스크립트가 그 원문을 직접 열고, 쪽 글자만 다시 읽혀 나온 값이 원문의 숫자와 맞아야 싣는다. 한 회사 몫, 여러 광산 합계, 전망·설비용량, 기준일이나 산정 기준이 없는 매장량은 싣지 않는다.

못 찾으면 `checked`에 `not_found`(공개된 값 없음)나 `unverified`(원문에서 확인 안 됨)와 날짜를 남기고, 화면에 그대로 적는다. 120일·60일 뒤 다시 찾는다.

필요한 GitHub 시크릿: `AI_STUDIO_API_KEY`(Gemini), `XAI_API_KEY`(Grok), `SEC_USER_AGENT`(있음). 둘 다 못 쓰면 3번만 쉬고 1·2번은 계속된다.
