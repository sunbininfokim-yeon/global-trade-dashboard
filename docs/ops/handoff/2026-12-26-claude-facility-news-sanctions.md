# 시설별 뉴스와 제재 명단 표시

브랜치 `claude/facility-news` (제재 작업 `claude/resource-sanctions` 포함).

## 시설별 뉴스

- 수집기 `scripts/facility_news/`, 매일 21:23 UTC(`Facility news daily`), 결과 `public/data/facility_news_v1.json`.
- 이름과 함께 나라·회사·시설 종류가 맞아야 후보가 되고, Gemini가 "정말 이 시설 이야기인가"를 확인한 것만 싣는다. Gemini가 없으면 나라·회사가 맞은 것만 남긴다.
- 제목·언론사·날짜·링크만 싣는다. 수출통제·제재 기사는 뺀다.
- 규칙을 고치면 이미 실린 기사도 다음 실행 때 새 규칙으로 다시 거른다.
- 검색어·언론사·한글 이름은 `config.json`에 있다.
- 화면 `resource-monitor-facility-news.js`. 나라 정책은 `commodity_measures_v1.json`을 읽고 "나라 단위"라고 적는다.

## 제재 명단

- 대조기 `scripts/resource_sanctions/`, 매일 20:47 UTC(`Resource sanctions daily`), 결과 `public/data/resource_sanctions_v1.json`.
- 정부 원문 8개: 미국 SDN과 비SDN 통합 명단, EU, 영국, 캐나다, 호주, 스위스, 유엔. 하나라도 못 읽으면 어제 파일을 그대로 둔다.
- 회사 이름(법인 형태 제외)이 같고 나라가 맞아야 인정한다. 흔한 단어 이름은 `GENERIC`에서 뺀다. 안 받아들인 것은 실행 기록에 남는다.
- "회사가 명단에 있다"는 뜻이다. 시설 제재나 50% 규칙 판단이 아니다.

## 한계

- 나라 전체 금수, EU의 부문별 거래 금지(예: Rosneft)는 명단에 이름이 없어 빠진다.
- 소유주 자료가 없는 시설(특히 USGS·ICMM 금속 광산)은 제재 표시가 안 된다.
- 발전소 자료에 원전이 없어 원전 뉴스는 붙지 않는다.
