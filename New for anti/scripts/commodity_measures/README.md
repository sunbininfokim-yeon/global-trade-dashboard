# Commodity measures — 생산 조절 조치 엔진

정부가 안전·환경 등을 명분으로 생산을 조절하는 조치를 품목·국가·부처별로 보여 준다.
카드: `New for anti/commodity-measures.js` (무역 지도 품목 화면과 국가 화면). 데이터: `public/data/commodity_measures_v1.json`.

```bash
cd "New for anti/scripts/commodity_measures"
python3 -m unittest discover -s tests
python3 measures.py validate
python3 measures.py build
```

## 층

| 층 | 만드는 방법 | 화면 |
|---|---|---|
| `measures` | `catalogue/<ISO3>.json`을 사람이 관리 | 부처, 명분, 수단, 공급 방향, 발동 기록 |
| `signals` | `commodity_reports_v1.json`의 제목을 규칙으로 분류 | 「자동 탐지 기사 · 보조」 |

`build`는 `commodity_reports.yml`에서 4시간마다 돈다. 신호는 180일 보관하고, 돌 때마다 현재 규칙으로 다시 판정한다.

기업 간 협약은 `agreements.json`에 따로 둔다. 탈퇴(`exit`), 광산 단위 심사 철회(`site_exit`), 합의와 다른 행보(`deviation`), 가입(`join`)을 구분하고
기업마다 출처를 단다. 날짜를 모르면 `null`이다. 협약 이름과 탈퇴 표현이 함께 나온 기사는 `agreement_news`로 붙는다.

## 원칙

- **명분(`grounds`)은 당국이 밝힌 이유다.** 숨은 의도를 추정해 적지 않는다. 제목에 이유가 없으면 「명분 미확인」이다.
- **보도는 보조, 읽은 원문만 공식이다.** `basis`는 `official`(원문을 읽음), `official_unread`(정부 문서를 찾았으나 원문은 못 읽음), `reported`(보도).
  `official`이 없으면 `status`를 확정할 수 없고 화면에 「보조 · 원문 확인 전」으로 나온다.
  원문을 읽었어도 현재 효력을 확인하지 못하면 `needs_review`이고 화면에 「공식 문서 확인 · 현재 효력 미확인」으로 나온다. 이때 `last_verified`는 원문을 읽은 날이다.
- 요약에서 원문이 뒷받침하지 않는 문장은 「보도에 따르면」으로 구분한다.
- 공급 방향이 우리 해석이면 `effect_basis: editorial`이고 화면에 「해석」으로 나온다.
- 시행이 미뤄진 조치는 `supply_effect: deferred`로 두고 앞으로의 날짜를 `schedule`에 적는다. 철회와 구분한다.
- 항만 취급 제한은 수출 규제가 아니라 시설 규제라 여기 둔다.
- 수출 금지·쿼터·관세는 넣지 않는다. 수출통제 모니터에만 둔다.
- 기업이 스스로 줄인 생산, 시황 기사, RKAB를 언급만 한 논평은 신호로 잡지 않는다.

## 한계

- 신호는 제목만 본다. 놓치거나 잘못 분류할 수 있다.
- 원문을 읽은 조치는 일부다(2026-12-24 1차 대조). 나머지는 보도 기준이다. 전 세계 전수 조사가 아니다. 담긴 나라는 `catalogue/` 파일로 확인한다.
- 국제 합의인 OPEC+ 생산 쿼터는 한 나라 부처의 조치가 아니라서 넣지 않았다.
- 찾아봤지만 근거 있는 정부 조치를 확인하지 못해 비워 둔 것(2026-12-23): 필리핀 니켈, 브라질 철광석, 중국 흑연·코크스, 태국 고무 재배면적 감축(2018년 이후 새 계획 없음), 코트디부아르 코코아 생산 상한.
- 수요 쪽 조치라 뺀 것: 한국 NCC 감축(나프타 소비), 중국 사료 대두박 비중 축소, 한국 목재펠릿 REC 축소.
- 정부 조치가 아니거나 생산 조절이 아니어서 뺀 것: EU 산림전용방지법(수입 규제), 이집트 면화 품종 고시, 임팔라 루스텐버그 자체 중단.
