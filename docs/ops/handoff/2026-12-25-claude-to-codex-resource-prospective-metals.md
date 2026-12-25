# Claude → Codex: 자원 모니터 금속 유망 구역, 막힌 자료 (2026-12-25)

Claude 클라우드 세션에서 호스트가 막혀 못 한 일만 모았다. 끝난 자료와 읽는 법은 [인수 문서](2026-12-25-claude-resource-prospective-metals.md), PR은 #1538이다.

## 할 일 (이 순서로, 하나 끝날 때마다 push)

| # | 일 | 호스트 | 시작점 | 결과 파일 |
|---|---|---|---|---|
| 1 | 호주 희토류(카보나타이트) 유망도 | `data.gov.au`, `ecat.ga.gov.au`, `services.ga.gov.au` | [목록](https://data.gov.au/data/dataset/33ec6d16-43cd-45a2-aa78-eec5220b3e74) | `australia_rare_earths.json` |
| 2 | 호주 니켈(관입암 Ni-Cu-PGE) 유망도 | 위와 같음 | [목록](https://data.gov.au/data/dataset/potential-for-intrusion-hosted-ni-cu-pge-sulfide-deposits-in-australia-a-continental-scale-anal) | `australia_nickel.json` |
| 3 | 유럽 핵심 원료 유망도(EGDI): 리튬, 흑연, 희토류 등 | `www.europe-geology.eu`. 실제 내려받기 주소는 확인하지 못했다 | [설명 자료](https://repositorio.lneg.pt/bitstreams/9b6366da-cb9f-4438-9008-5c71452bf712/download) | 품목별 `europe_*.json` |
| 4 | 화산성 황화물 납·아연·금 광상(1,090곳)의 이용 조건 확인. 확인되면 광상 점에 더한다 | `www.usgs.gov`(저작권 정책) | [OFR 2009-1034](https://pubs.usgs.gov/of/2009/1034/) | `deposits_metals.json` 갱신 |
| 5 | OFR 2005-1294의 PDF 해석을 USGS가 합친 공간 파일과 대조. 좌표 오류로 뺀 13곳도 확인 | `mrdata.usgs.gov` | [major-deposits](https://mrdata.usgs.gov/major-deposits/) | 차이를 인수 문서에 적고 필요하면 갱신 |

1~3은 이용 조건을 원문에서 먼저 확인한다. 조건이 없거나 재배포를 막으면 받지 말고 그 사실만 적는다. 1~3의 자료 형식과 이용 조건은 아직 아무도 확인하지 않았다.

## 형식과 규칙

- `scripts/resource_monitor/prospective_metals.py`에 층을 더한다(`FILES`, `LAYERS`). 격자는 `build_canada`와 `build_lead_zinc`를 본보기로 쓴다. 목록은 `index.metals.json`이며 `index.json`과 화면 파일은 고치지 않는다.
- 격자 유망도는 확률이나 순위다. 원문 정의를 `rating`에 그대로 적고 매장량처럼 쓰지 않는다. 확인 자원과 미발견 추정량을 합치지 않는다.
- 없는 값은 null이나 빈 배열이다. 추정하지 않는다. 파일 하나는 3MB 이하, 원본은 커밋하지 않는다.
- 광상 점은 광산 목록과 겹치면 `facility`에 표시한다(`build_deposits`가 한다).
- 4번: 황화물 자료를 읽는 코드는 커밋하지 않았다. 원본 zip의 `VMS.tab`은 머리글이 없는 탭 구분 latin-1 파일이다. 0부터 세어 이름 0, 나라 4, 위도 9, 경도 13, 유형 14, 규모(Mt) 17, 아연 19, 납 20, 금 21열이다. 구리만 있는 광상은 뺀다. 시험 때 685곳이 남았고 Chance(CAN)와 Copper King(USA)은 원문 경도의 부호가 틀려 빠졌다.
- 원문에 접근이 막히면 우회하지 말고 호스트와 이유를 적는다. 사용자의 이름이나 이메일을 외부에 보내지 않는다.
- 테스트: `cd "New for anti/scripts/resource_monitor" && PYTHONPATH=. python3 -m unittest tests.test_prospective_metals`

## 브랜치와 끝내기

- #1538이 병합됐으면 최신 `main`에서, 아니면 `claude/resource-prospective-metals`에서 `codex/resource-prospective-metals`를 만든다.
- `SOURCES.md`에 자료와 이용 조건을 더하고, 인수 문서는 `docs/ops/handoff/<날짜>-codex-resource-prospective-metals.md`에 쓴다.
- 초안 PR까지만 한다. main 직접 push, force-push, 병합, 배포는 하지 않는다.
