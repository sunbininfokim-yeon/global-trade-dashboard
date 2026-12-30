# 2026-12-30 CCUS·석유가스 탐사 지도 검토 (#1627 이어받음)

브랜치 `claude/ccus-ep-review`. Codex의 `codex/ccus-ep-review` 커밋 2개에 main을 합치고 고쳤다.

## 고친 것

- main과의 `resource-monitor.css` 충돌은 양쪽을 모두 살렸다.
- 탐사 지도를 연 채 나라·시설·메뉴를 열거나 다른 화면에 갔다 오면 탐사 화면에 갇혔다. `resource-monitor.js`의 `leaveStudy()`가 다른 것을 열 때와 화면을 떠날 때 탐사 지도를 닫는다.
- 배출권 가격(EUA 214건, KAU26 5건)을 자료, 화면, 생성 코드에서 뺐다. 원문 링크만 남겼다. 허가를 확인하기 전에는 다시 넣지 않는다. `test_areas.py`가 막는다.
- 지도 안내문에 Global Energy Monitor와 노르웨이 해양청 자료의 이용 조건 표기를 넣었다.

## 확인하지 못한 것

출처 원문은 이 환경의 네트워크에서 열리지 않아 내용과 날짜를 원문과 대조하지 못했다. 확인하려면 아래 호스트가 필요하다.

| 호스트 | 이유 |
|---|---|
| factpages.sodir.no, www.sodir.no | 노르웨이 시추공 좌표·상태·발표 |
| www.data.bsee.gov | 멕시코만 탐사공 |
| www.epa.gov | 시설별 저장 보고량 |
| www.saskpower.com | Boundary Dam 3호기 포집량 |
| norlights.com | 순감축 전망 |
| www.energy.gov, hgeo.energy.gov | Parish와 West Ranch의 사업 연결 |

나머지 기업·정부 발표 링크도 각 사이트가 막혀 확인하지 못했다. IEA와 EIA는 사이트가 자동 요청을 거절했다.

## 남은 것

- 공용 상단 메뉴에는 새 페이지 두 개를 넣지 않았다. 자원 모니터 안의 링크로 들어간다.
- 병합할 때는 squash를 쓴다. 일반 병합은 가격 자료가 든 옛 커밋까지 main 기록에 남긴다.
- `codex/ccus-ep-review` 브랜치에는 가격 자료가 그대로 있다. 지울지는 사용자가 정한다.

## 노르웨이 전통 유·가스전 화면 (같은 날 추가)

- 방향: 전통 유·가스전 E&P와 CCU 두 축. CCU에는 EOR까지 넣는다(사용자 결정).
- 자원 모니터 › 노르웨이 전통 유·가스전. 기존 `countries/NOR.json`의 전통형 139곳을 단계별로 보여 준다. 새 자료 파일은 없다. 코드는 `resource-monitor-fields.js`, 검사는 `tests/resource-monitor/norway-fields.test.cjs`.
- 해양청 원본은 받지 못했다. `factpages.sodir.no`는 `global-trade-dashboard` 환경에 허용돼 있지만, 다른 세션이 만든 이 세션은 환경을 옮길 수 없다. 그 환경에서 새 세션을 열어 유·가스전별 월별 생산량, 매장량, 개발 승인일을 받고 지금 값과 대조하면 된다.
- 그다음은 CCU 축이다. 제품 전환과 EOR을 나눠 표시한다.

## CCU 화면 (같은 날 추가)

- 자원 모니터 › CCU · CO₂ 활용. CCUS 기록 42건을 사용처로 나눴다: EOR 14, EGR 1, 공정 재투입 1, 저장 전용 20, 용도 미확인 6. 제품 전환은 아직 수록한 사례가 없다. 근거 주소는 `ccus_ep/co2_use.json`.
- 사용처 근거는 검색 결과에 나온 EPA·주정부 문서 내용으로 확인했다. 원문 대조가 필요하다(`www.epa.gov`, `www.saskatchewan.ca`).
- 노르웨이 해양청 대조는 `claude/norway-fields-sodir` 세션이 맡는다. 그 세션은 `resource-monitor-ccus.js`, `resource-monitor-study.js`를 고치지 않는다.

## CCU 제품 전환 대표 사례 (같은 날 추가)

- `ccus_ep/ccu.json`에 제품 전환 9건, 온실 직접 공급 2건을 넣었다. 대표 사례이며 전체 목록이 아니다.
- 시설 좌표를 찾지 못해 도시 대표점(GeoNames)을 속 빈 점으로 그린다. O.C.O는 공장이 3곳이라 지도에 찍지 않았다.
- 값은 대부분 설비 용량이다. 검색 결과 내용으로 확인했고 원문 대조와 시설 좌표가 남아 있다.
- 다음 후보는 한국과 일본이다. 미국 Searles Valley는 공식 수치를 확인하지 못해 뺐다.
