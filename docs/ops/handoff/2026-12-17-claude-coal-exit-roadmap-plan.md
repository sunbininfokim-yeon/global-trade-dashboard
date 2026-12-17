# 2026-12-17 · claude · 석탄발전 종료 로드맵 국가 카드 — 조사·기획

> 상태: **기획만 함. 코드·데이터 변경 없음.** 사용자 승인 전 구현 금지.
> 브랜치: `claude/coal-exit-roadmap-plan` (이 문서 1개만 추가)

## 0. 먼저 알릴 것 (사실 확인 결과)

1. **"오늘(12/17) 발표"는 날짜가 하루 다르다.** 기후에너지환경부는 **2026-12-16**에
   「석탄발전 폐지 및 지원 로드맵」을 발표했다 (서울 마포 중부발전 서울발전본부,
   '석탄발전 폐지 지원 임시위원회'). 12/17자 별도 발표는 찾지 못했다. 한 매체(한국사회복지저널)는
   12일로 적었으나 다수 매체·정책브리핑은 16일이다.
   - 사용자가 준 보도자료: <https://www.korea.kr/briefing/pressReleaseView.do?newsId=156794044>
   - 정책브리핑 정책뉴스: <https://www.korea.kr/news/policyNewsView.do?newsId=148978145>
2. **이 세션은 원문을 열지 못했다.** korea.kr, globalenergymonitor.org, ember-energy.org,
   poweringpastcoal.org, climateactiontracker.org, e3g.org, iea.org, data.go.kr, epsis.kpx.or.kr
   모두 세션 네트워크 정책에서 거부됐다 (프록시 403 / DNS 실패). 아래 수치·라이선스 문구는
   **웹 검색 결과에 나온 기사·페이지 인용을 교차 확인한 것**이고 원문 PDF 대조는 하지 않았다.
   원문 대조는 §7의 검증 TODO에 둔다. GitHub(WRI GPPD README)만 직접 읽었다.
3. **기수 기준: 60기 (2026-12 로드맵의 "현재 운영 중" 기준).** 61기는 2025-11 COP30 공약 당시
   보도 수치다. 차이 원인은 그 사이 태안 1호기 폐지로 보이지만(뉴시스 2026-02-13 "문 닫는 태안석탄발전
   1호기") **확인하지 않은 추정**이다. UI에는 기수마다 "기준 문서·기준일"을 함께 표시한다.

## 1. 한국 — 확인된 사실 (출처별, 확정/제안 구분)

| 시점 | 문서/행사 | 내용 | 성격 |
|---|---|---|---|
| 2025-11-17 | COP30, 탈석탄동맹(PPCA) 가입 선언 | 61기 중 40기 2040년까지 폐지, 신규 감축장치 없는(unabated) 석탄 불허 | 국제 공약 |
| 2026-09-18 | 12차 전기본 7차 공개토론회 「2040년 석탄발전 폐지 정책 방안」 | 2036년까지 27기(13.6GW) LNG, 2037~38년 12기(6.8GW) 양수, 잔여 21기(19.1GW) 2037~39 분할 조기폐지, 최대 10기 안보전원 | **제안(토론회 안)** — 12/16 로드맵으로 대체됨 |
| **2026-12-16** | 기후에너지환경부 「석탄발전 폐지 및 지원 로드맵」 | 아래 표 | **정부 발표 로드맵** — 호기별 일정은 12차 전기본에서 확정, 2040 목표는 입법 예정 |

### 2026-12-16 로드맵 (보도 교차 확인)

| 단계 | 기간 | 기수 | 용량 | 조건/비고 |
|---|---|---|---|---|
| 1 | 2027~2032 | 23기 | 11GW | 기존 폐지 예정분, 대체전원 상업운전 시점에 맞춰 폐지 |
| 2 | 2033~2037 | 16기 | 9.4GW | 전력수급 여건에 따라 조정. 4~6기 LNG(수도권·호남), 10~12기 BESS·양수 대체. 보령 3·4호기 2038→2035 |
| 3 | 2038~2040 | 21기 | **미확인** (12월 보도에서 못 찾음) | 상업운전 30년 미만 설비. 9월 안의 19.1GW를 여기 쓰지 말 것 — 다른 문서 |
| 합계 | ~2040 | 60기 | **미확인** | 11차 전기본 폐지 대상 39기 + 30년 미만 21기 |

- 안보전원: **최대 9기, 약 9GW**. 보도 표현은 "2035년까지 지정". 가동시간과 최종 운영 종료 시점은
  **미정**. 그래서 2040년 이후에도 일부 석탄 발전이 가능하다는 지적이 있다 (서플).
- 확정되지 않은 것: 호기별 폐지일·대체전원(→ 12차 전기본, 2027년 하반기 예정 보도), 2040 목표의
  법적 구속력(→ 국회 입법), 재원.
- 비판: 노동계 "당사자 배제", 환경단체 "LNG·SMR 의존, NDC 하한 기준"(경향 2026-12-16).

**→ 카드 상태값: `announced_roadmap` (정부 발표, 법정 계획 아님, 입법 전).** "확정"이라고 쓰지 않는다.

## 2. 데이터 소스 평가

라이선스 문구는 검색 결과에 인용된 문장이고 원문 열람은 못 했다(§0-2). "미확인"은 못 본 것이지 없다는 뜻이 아니다.

### 2-1. 발전소 (기수·용량·연도·상태·소유사·위치)

| 소스 | 단위 | 라이선스 (인용) | 갱신 | 커버리지 | 신뢰도/비고 | 판정 |
|---|---|---|---|---|---|---|
| **GEM Global Coal Plant Tracker** | 호기(unit): 상태, MW, 가동연도, 계획 폐지연도, 소유사, 위경도 (필드 목록 원문 **미확인**) | GEM 일반 고지: "All Global Energy Monitor data are freely available under a Creative Commons Attribution 4.0 International Public License unless otherwise noted." **단 태양광 트래커는 CC BY-NC 4.0** → 석탄 트래커 다운로드 파일의 고지를 반드시 확인. 출처 표기 형식은 "<트래커명>, Global Energy Monitor, <월 연도> release." 패턴 (다른 트래커 예시) | **미확인** (반기 릴리스로 알려짐, 원문 확인 필요) | 108~111개국, 약 1.4만 호기 (GEM 페이지 vs 2차 사이트 수치 상이) | 사실상 업계 표준. 호기 단위 다운로드는 **양식 제출 필요** (2차 출처) → 자동 수집 불가 가능성 | **3단계 1순위** (라이선스 확인 후) |
| **Ember Yearly Electricity Data** | 국가×연료별 설비용량(GW)·발전량 | "Ember content is released under a Creative Commons Attribution Licence (CC-BY-4.0)" / 데이터는 "fully open ... under a CC BY 4.0 license" | 연중 수시 갱신(월 2회 언급) | 200+ 지역 | 국가 합계만, 호기 없음. "as is" | **3단계 GW 합계용** (기수는 못 줌) |
| WRI Global Power Plant Database | 발전소 단위, 용량·연료·소유·위경도 | README 직접 확인: "Creative Commons-Attribution 4.0 (CC BY 4.0) license" | **중단** — v1.3.0(2021-06)이 마지막, "not currently maintained" | 전 세계 | 5년 묵음. 가동연도 필드 README에 없음 | **사용 안 함** |
| IEA | 국가 통계 | **미확인** (약관 못 열람). 상당수 데이터 유료 | — | — | — | 사용 안 함 |
| 한국전력거래소 / 공공데이터포털 | 연료원별 일별 설비용량, 발전원별 발전량 | 일부 데이터셋 "이용허락범위 제한 없음". 단 '연료원별 일별 설비용량'은 **데이터안심구역 전용** 표기 | 일·월 | 한국 | 호기별 석탄 목록 데이터셋은 **미확인** | 한국 합계 교차검증용 후보 |
| EPSIS (전력통계정보시스템) | 발전설비 현황 | **미확인** | — | 한국 | — | 미확인 |
| 각국 정부 문서 (한국 보도자료 등) | 로드맵 집계(단계별 기수·GW) | 한국 정책브리핑 공공누리 유형 **미확인** | 이벤트 단위 | 국가별 | 1차 출처 | **1단계 정본** |

### 2-2. 종료 계획 (목표 연도·법적 구속력)

| 소스 | 내용 | 라이선스 | 갱신 | 커버리지 | 판정 |
|---|---|---|---|---|---|
| **PPCA 회원 목록** | 회원 여부 (연도는 없음 — 회원 ≠ 종료 연도) | **미확인** | 가입 시 | 국가 회원 약 65 (PPCA "who we are", 날짜 미확인). 이 중 석탄 쓰는 나라 31개 (GEM wiki, 2026-07) | 2단계 대상 목록 뼈대 |
| Our World in Data `coal-phase-out-timeline` | 국가별 종료 연도 | OWID 자체는 CC BY, **3자 데이터는 원 저작자 조건 유지**. 원천: PPCA, Ember, Beyond Coal EU, Bloomberg Coal Countdown(2021) | 비정기 | 수십 개국 | **연도가 없으면 "그 10년의 마지막 해"로 채움(2040s→2049)** — 우리 원칙(보간 금지)과 충돌. 교차검증 참고만 |
| Beyond Fossil Fuels (Europe coal exit tracker) | 유럽 국가 종료 연도·변경 이력 | **미확인** | 비정기 (확인된 스냅샷 2024-10) | 유럽 | 유럽 교차검증용 |
| E3G OECD·EU Coal Transition Progress Tracker | OECD·EU 진척 평가 | **미확인** | 비정기 | OECD·EU | 2단계 교차검증용 |
| Climate Action Tracker | 국가 정책 평가 | **미확인** (법률 페이지는 개인정보 내용만 색인됨) | — | — | 사용 보류 |
| GEM wiki "Planning the end of coal-fired power: Phaseout targets and NDCs" | 국가별 목표 정리 | **미확인** | 2026-07 | 전 세계 | 조사 출발점 |
| **각국 정부 원문** | 법률·계획·발표 | 국가별 | 이벤트 | 국가별 | **정본.** 카드의 모든 연도는 여기서만 |

**원칙:** 2차 트래커는 "어느 나라를 조사할지"와 교차검증에만 쓰고, 카드에 찍히는 연도·기수는 정부 원문 링크가 있는 값만 쓴다.

## 3. "모든 국가에 붙여야 하나?" — 의견

**발전소 현황은 전 국가, 로드맵은 출처가 있는 나라만.** 두 층을 분리한다.

| 층 | 범위 | 방식 |
|---|---|---|
| 발전소 현황 (기수·GW) | 데이터가 있는 모든 국가 | 자동 집계 (GEM 호기 → 국가 합계, Ember GW로 교차검증) |
| 종료 로드맵 | 공식 문서가 있는 국가 | 수기 큐레이션, 국가 JSON 1개 = 1 PR |

로드맵 상태는 아래 enum 하나로 표시한다. **"조사 안 함"과 "조사했는데 없음"을 구분**하는 것이 핵심이다.

| status | 화면 문구 | 예 |
|---|---|---|
| `legislated` | 법정 종료 (연도) | 법률로 정한 나라 |
| `adopted_plan` | 정부 확정 계획 | 법정 전력계획에 반영 |
| `announced_roadmap` | 정부 발표 로드맵 (미확정) | **한국 2026-12** |
| `pledge` | 국제 공약 | PPCA 가입 선언만 |
| `exited` | 석탄발전 종료 (연도) | 이미 0기 |
| `none_found` | 공식 종료 계획 없음 (확인일) | 조사했고 없음 |
| `not_researched` | 종료 계획: 미조사 | 기본값 |

빈 카드 처리:
- **석탄발전 0기 + `exited`**: 한 줄 "석탄발전 없음 · 20XX 종료 (출처)". 차트 숨김.
- **석탄발전 0기 + 원래 없음**: 한 줄 "운영 중 석탄발전 없음 (GEM <릴리스>)". 로드맵 줄 생략.
- **발전소 있음 + 로드맵 `not_researched`**: 현황은 보여 주고 "종료 계획: 미조사"를 숨기지 않고 표시.
- **어느 데이터셋에도 없는 국가**: 카드 자체를 안 붙인다 (기존 `CoalPrices.render`가 행이 없으면 `return` 하는 것과 같은 규칙).
- 석탄 **수출국**(인니·호주 등)은 발전 종료 ≠ 채굴·수출 종료. 카드 제목을 "석탄**발전** 종료"로 못박아 오해를 막는다.

## 4. 한국 카드 시안 (연료탄 화면 → 대한민국 클릭 → 우측 `#news-content`)

```
┌ 석탄발전 종료 로드맵 · 대한민국 ───────────────────────┐
│ [정부 발표 로드맵 · 미확정]  목표 2040                  │
│                                                         │
│ (a) 현황                                                │
│   운영 중 석탄발전  60기   (기후부 로드맵 기준, 2026-12-16)│
│   설비용량          —  GW  미확인 · 출처 확보 후 표시    │
│                                                         │
│ (b) 단계별 일정                                         │
│   2027–2032  23기 · 11GW   대체전원 상업운전 시점에 폐지 │
│   2033–2037  16기 · 9.4GW  전력수급 여건에 따라 조정     │
│   2038–2040  21기 · —GW    순차 폐지                     │
│   안보전원   최대 9기 · 약 9GW · 종료 시점 미정 ⚠        │
│   호기별 일정 → 제12차 전력수급기본계획에서 확정 예정     │
│   2040 목표 법제화 → 국회 입법 예정                      │
│                                                         │
│ (c) 구간별 폐지 기수  (연도별 아님)                       │
│   2027–32 ███████████████████████ 23                    │
│   2033–37 ████████████████ 16                           │
│   2038–40 █████████████████████ 21                      │
│                                                         │
│ 이력  2025-11 PPCA 가입(40기 공약) → 2026-09 토론회 안    │
│       → 2026-12-16 로드맵                               │
│ 출처 · 기후에너지환경부 보도자료(2026-12-16) · 기준일 …  │
└─────────────────────────────────────────────────────────┘
```

- (c)는 **구간 막대**다. 정부 문서에 연도별 기수가 없으므로 연도로 쪼개지 않는다(보간 금지).
  12차 전기본이 호기별 일정을 내면 그때 연도별 막대로 바꾼다.
- GW 합계 칸은 출처 없으면 "—"와 "미확인". 단계 GW를 더해 합계를 만들지 않는다(3단계 GW가 없음).
- 9월 토론회 안의 수치(27/12/21, 10기)는 카드 본문에 넣지 않고 "이력" 한 줄로만 남긴다.
- 색칠·지도 레이어 추가 없음. 패널 카드만. (GlobeView에서 TextLayer 등 안 그려짐 — 지도 손대지 않음)

### 데이터 파일 시안 (구현 시)

`New for anti/public/data/coal_exit/` — 수출통제처럼 manifest + 분리 파일:

```jsonc
// manifest.json
{ "schema_version": "coal_exit_v1", "countries": { "KOR": "roadmaps/KOR.json" },
  "plants_summary": "plants_by_country.json" }

// roadmaps/KOR.json
{ "iso3": "KOR", "status": "announced_roadmap", "target_year": 2040,
  "target_scope": "all_operating_units", "binding": "pending_legislation",
  "as_of": "2026-12-16", "last_reviewed": "2026-12-17",
  "fleet": { "units": 60, "units_source": "kr_moe_20261216", "capacity_gw": null },
  "phases": [
    { "from": 2027, "to": 2032, "units": 23, "capacity_gw": 11,  "source": "kr_moe_20261216" },
    { "from": 2033, "to": 2037, "units": 16, "capacity_gw": 9.4, "source": "kr_moe_20261216" },
    { "from": 2038, "to": 2040, "units": 21, "capacity_gw": null, "source": "kr_moe_20261216" } ],
  "reserve": { "max_units": 9, "capacity_gw_approx": 9, "end": null, "source": "kr_moe_20261216" },
  "history": [ ... ],
  "sources": { "kr_moe_20261216": { "title": "...", "url": "https://www.korea.kr/briefing/pressReleaseView.do?newsId=156794044", "publisher": "기후에너지환경부", "date": "2026-12-16" } } }
```

- 국가 키는 ISO3. UI는 `resolveCountry()` 결과에서 ISO3를 얻는다 (지금 `resolveCountry`가 ISO3를
  주는지 구현 전에 확인할 것 — 안 주면 라벨→ISO3 매핑은 월드 GeoJSON 속성에서). 국가명 하드코딩 금지.
- 모든 숫자에 `source` 키 필수. 없으면 `null` → 화면 "미확인". 테스트로 강제.
- UI는 `coal-exit.js` 독립 모듈 + `window.CoalExit.render(countryName)`, `trade.js`의
  `window.CoalPrices?.render(countryName)` 옆에 한 줄 추가. `currentCommodity === 'thermal_coal'`일 때만.

## 5. 단계별 계획

| 단계 | 범위 | 데이터 | 갱신 | 산출 |
|---|---|---|---|---|
| **1. 한국** | KOR 1개국 | 정부 보도자료 수기 JSON | 이벤트 기반 (12차 전기본 확정, 입법 시) + 분기 1회 재검토 | `coal-exit.js`, `KOR.json`, 스키마 테스트 |
| **2. PPCA·OECD** | 석탄 쓰는 PPCA 회원(~31) + OECD 중 석탄 보유국 + 주요 비회원(중·인·인니·베트남 등은 `none_found`/공약만) | 국가별 정부 원문, 2차 트래커는 교차검증 | 이벤트 + 반기 일괄 재검토. `last_reviewed` 180일 초과 시 카드에 "재검토 필요" | 국가 JSON 1개 = 1 PR |
| **3. 전 세계 현황** | 석탄발전 보유 전 국가 | GEM 호기 데이터 → `plants_by_country.json`, Ember로 GW 교차검증 | GEM 릴리스 주기(반기로 알려짐, 확인 필요). 양식 다운로드면 **수동 다운로드 + 변환 스크립트**, 일일 Actions 아님. Ember는 월 1회 | 국가 합계 + (선택) 호기 목록 |

일일 수집은 하지 않는다. 로드맵은 매일 바뀌지 않고, 바꿔 봐야 사람 검토가 필요하다.

## 6. 위험

| 위험 | 대응 |
|---|---|
| GEM 석탄 트래커 라이선스가 CC BY가 아닐 수 있음 (태양광은 BY-NC) | 다운로드 파일 고지 원문 확인 전 3단계 착수 금지. BY-NC면 공개 대시보드 재배포 가부를 사용자 판단으로 |
| 보도마다 기수 상이 (60/61, 39/40, 9/10기) | 숫자마다 `source`+기준일. 정부 원문만 정본. 서로 다른 문서 수치 섞지 않기 (9월 19.1GW ↛ 12월 3단계) |
| 확정 vs 제안 혼동 | `status` enum과 배지. "확정" 단어는 `legislated`/`adopted_plan`에서만 |
| 로드맵 변경 (12차 전기본, 입법, 정권 교체) | `history` 배열에 누적, 덮어쓰지 않음. `last_reviewed` 만료 표시 |
| GEM 계획 폐지연도 ≠ 정부 일정 | 두 값을 한 차트에 합치지 않음. 정부 일정이 있으면 정부만 |
| 안보전원으로 "2040 완전 종료"가 사실상 아닐 수 있음 | 경고 아이콘 + "종료 시점 미정" 그대로 표기 |
| 원문 미열람 (이 세션) | §7 TODO 완료 전 한국 JSON 커밋 금지 |

## 7. 검증 TODO (구현 전 필수)

- [ ] 보도자료 newsId=156794044 원문(첨부 PDF 포함)에서: 60기 기준일, 총 GW, 3단계 GW, 안보전원 "2035년까지"의 정확한 의미, 공공누리 유형
- [ ] GEM 석탄 트래커 다운로드 페이지의 라이선스·인용 문구 원문, 양식 필요 여부, 릴리스 주기, 필드 목록
- [ ] Ember 데이터 페이지 출처 표기 요구 문구
- [ ] PPCA 회원 목록 원문 (회원 수, 날짜)
- [ ] `resolveCountry()`가 ISO3를 반환하는지

이 세션은 위 호스트에 접근 불가. 레포 전용 환경 `global-trade-dashboard`의 허용 도메인에
`www.korea.kr`, `globalenergymonitor.org`, `ember-energy.org`, `poweringpastcoal.org`를 추가하고
그 환경에서 새 세션을 열면 확인 가능하다.

## 8. 역할 분담 제안

**Codex — 기획·데이터 조사**
- §7 원문 확인 (한국 보도자료 PDF 수치 추출, 라이선스 문구 원문 캡처)
- 2단계 국가별 조사 packet: 국가당 1파일, 정부 원문 URL·인용문·상태 enum 후보·기준일 (미국 선거 주별 packet과 같은 방식, 한 나라 한 PR)
- GEM 데이터 수동 다운로드 + 라이선스 고지 보관

**Claude — 검증·구현**
- packet 검증: 인용문과 숫자 일치, 문서 간 수치 혼합 없음, status 판정
- `coal_exit_v1` 스키마·테스트 (출처 없는 숫자 거부)
- `coal-exit.js` 모듈과 `trade.js` 한 줄 연결 (ui-safe-edit 체크리스트, 전용 워크트리)
- 3단계 GEM→국가 합계 변환 스크립트와 갱신 workflow

## 참고 출처 (검색으로 확인, 원문 미열람)

- 경향신문 2026-12-16 <https://www.khan.co.kr/article/202612161654011/>
- 이투데이 <https://www.etoday.co.kr/news/view/2661667>
- 전기신문 <https://www.electimes.com/news/articleView.html?idxno=376132>
- 투데이에너지 <https://www.todayenergy.kr/news/articleView.html?idxno=307055>
- 아시아경제 <https://view.asiae.co.kr/article/2026121612230056851>
- 서플 <https://supple.kr/news/cmxpsjbof4b7cd36inc9u658z>
- 전자신문 2026-09-18 <https://www.etnews.com/20260918000144>, 파이낸셜뉴스 <https://www.fnnews.com/news/202609190704205143>
- Korea Times 2025-11-18 <https://www.koreatimes.co.kr/southkorea/20251118/s-korea-pledges-to-phase-out-coal-plants>, S&P Global <https://www.spglobal.com/energy/en/news-research/latest-news/energy-transition/111825-cop30-south-korea-commits-to-phase-out-majority-of-coal-plants-by-2040>
- GEM Creative Commons <https://globalenergymonitor.org/creative-commons-public-license/>, GEM 태양광 다운로드(BY-NC) <https://globalenergymonitor.org/projects/global-solar-power-tracker/download-data/>
- Ember <https://ember-energy.org/data-catalogue/yearly-electricity-data/>, <https://ember-climate.org/creative-commons>
- WRI GPPD (직접 읽음) <https://github.com/wri/global-power-plant-database>
- OWID <https://ourworldindata.org/grapher/coal-phase-out-timeline>
- PPCA <https://poweringpastcoal.org/who-we-are/>, GEM wiki <https://www.gem.wiki/Planning_the_end_of_coal-fired_power:_Phaseout_targets_and_NDCs>
- Beyond Fossil Fuels <https://beyondfossilfuels.org/coal-exit-tracker>, E3G <https://www.e3g.org/news/e3g-coal-transition-progress-tracker-oecd-eu-countries/>
