# Claude → Codex: 자원 모니터에서 막힌 일 모음 (2026-12-25)

Claude 클라우드 환경에서 사이트가 막혀 못 한 일을 한곳에 모았다. 위에서부터 한다. 1과 2는 바로 화면이 좋아지고, 3 이후는 확인 작업이다.

| 순서 | 일 | 호스트 | 자세한 지시 | 끝내는 기준 |
|---|---|---|---|---|
| 1 | 최신 석유·가스 평가 31건의 도형(해외 170곳, 미국 47곳) | `sciencebase.usgs.gov` | `2026-12-25-claude-resource-prospective-energy.md`의 "필요한 호스트"와 "다음에 할 일" 1번 | `python prospective_energy.py --fetch`로 다시 만들고 테스트 통과 |
| 2 | 호주 희토류·니켈, 유럽 핵심 원료 유망도와 금속 광상 확인(5건) | `data.gov.au`, `ecat.ga.gov.au`, `services.ga.gov.au`, `www.europe-geology.eu`, `www.usgs.gov`, `mrdata.usgs.gov` | `2026-12-25-claude-to-codex-resource-prospective-metals.md` | 그 문서의 표 |
| 3 | 배타적경제수역 자료의 이용 조건 원문 확인 | `www.marineregions.org` | 에너지 인수 문서의 "해상 76구역" | 조건을 인수 문서에 옮겨 적고, 나라 코드·해역 이름·겹침 비율을 쓰면 안 된다면 알린다 |
| 4 | 철도 최대 주주의 원문 확인 | 인수 문서 세 개의 호스트 표 | `2026-12-25-claude-resource-rail-africa.md`, `…-rail-asia-oceania-brazil.md`의 "검색 결과로만 본 지분율" | 원문을 연 것만 `verified: true`로 바꾸고 `share_pct`를 채운다. 로비토, 타자라, 세트라그, SNIM, CBG, 다친철도, 하오지철도, 뉴캐슬항부터 |
| 5 | 기사 원문 확인 | 시장 기사와 철도 기사의 `url` | `2026-12-25-claude-resource-news.md`, `…-rail-russia.md` | 열어 본 기사만 `verified: true`. 수치는 공개된 본문에 있는 것만 `figures`에 기준일·단위·조사기관과 함께 |
| 6 | 우라늄 자료(UDEPO)의 이용 조건 | `infcis.iaea.org`, `www.iaea.org` | 에너지 인수 문서의 "우라늄" | 재배포할 수 있으면 층을 더하고, 아니면 사실만 적는다 |

## 규칙

- 유료 기사 본문과 시세표를 옮기지 않는다. Argus, Platts, Fastmarkets, SMM 같은 조사기관 사이트를 자동으로 긁지 않는다. 한 건씩 열어 본다.
- 사이트가 거절하면 우회하지 않고 호스트와 이유를 적는다. 모르는 값은 null로 두고 추정하지 않는다.
- 지분과 자금·건설 참여를 섞지 않는다. 과거 주인을 현재 주인으로 적지 않는다.
- 제재·수출통제 내용은 넣지 않는다(수출통제 모니터 전용).
- 원본 파일과 `cache/`, 사용자의 이름·이메일은 커밋하거나 외부에 보내지 않는다.
- 일 하나에 브랜치 하나(`codex/resource-<주제>`), 최신 `main`에서 시작한다. 초안 PR까지만 한다. main 직접 push, force-push, 병합, 배포는 하지 않는다.
- 화면 파일(`index.html`, `resource-monitor*.js`, `resource-monitor.css`)은 고치지 않는다. 자료만 바꾸면 화면에 반영된다.
- 테스트: `cd "New for anti/scripts/resource_monitor" && PYTHONPATH=. python3 -m unittest discover -s tests`
