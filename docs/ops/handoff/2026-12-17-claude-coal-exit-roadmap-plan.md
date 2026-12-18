# 2026-12-17 · claude · 석탄발전 종료 로드맵 국가 카드 — 조사·기획 (v2)

> 상태: **기획만 함. 코드·데이터 변경 없음.** 사용자 승인 전 구현 금지.
> 브랜치: `claude/coal-exit-roadmap-plan` (이 문서 1개만)
>
> **v2 (2026-12-18) 변경:** 자원 모니터(#1406 설계 → #1408 Codex 데이터 → #1415 UI, 둘 다 main 병합)가
> 같은 출처(GEM)와 같은 국가 매칭 구조를 이미 갖췄다. 그래서 방향을 바꾼다.
> - 석탄**발전소** 데이터는 별도 파이프라인을 만들지 않고 **자원 모니터 파이프라인의 5번째 GEM 소스**로 넣는다 (Codex).
> - 종료 **로드맵**은 정부 문서 수기 큐레이션이라 성격이 달라서 얇은 별도 파일로 두고, ISO3 키만 공유한다.
> - "전 세계 자동 집계"(v1의 3단계)는 발전소 소스 추가로 바로 해결되므로 앞당긴다.

## 0. 먼저 알릴 것

1. **발표일은 12/17이 아니라 2026-12-16.** 기후에너지환경부 「석탄발전 폐지 및 지원 로드맵」
   ('석탄발전 폐지 지원 임시위원회', 중부발전 서울발전본부). 12/17자 별도 발표는 못 찾았다.
   - 보도자료(사용자 제공): <https://www.korea.kr/briefing/pressReleaseView.do?newsId=156794044>
   - 정책브리핑 정책뉴스: <https://www.korea.kr/news/policyNewsView.do?newsId=148978145>
2. **이 세션은 원문을 열지 못했다** (korea.kr 등은 세션 네트워크 정책에서 거부). 한국 수치는 같은 날
   여러 매체 보도의 일치값이다. 원문 대조는 §8 P0에서 Codex가 한다.
3. **GEM 라이선스는 해결 경로가 확인됐다.** Codex가 #1408에서 GEM 공식 다운로드 양식으로 받은 4개 트래커
   (유전·가스전, **석탄광**, 철광석, 제철소) 파일 각각에서 "Distributed under a Creative Commons Attribution 4.0
   International License" 문구를 원문으로 확인했다 (`New for anti/scripts/resource_monitor/SOURCES.md`).
   **석탄발전소 트래커(GCPT)는 아직 그 4개에 없다.** 태양광 트래커가 CC BY-NC였던 예외가 있으므로
   GCPT 파일의 문구는 따로 확인해야 한다 (§8 P0).
4. **기수 기준: 정부 60기.** 61기는 2025-11 COP30 당시 수치(차이는 태안 1호기 폐지로 추정, 미확인).
   GEM 발전소 수와 정부 기수는 집계 단위·기준일이 달라 **맞추지 않고 각각 출처와 함께 나란히** 보여 준다.

## 1. 한국 — 확인된 사실 (확정/제안 구분)

| 시점 | 문서/행사 | 내용 | 성격 |
|---|---|---|---|
| 2025-11-17 | COP30, 탈석탄동맹(PPCA) 가입 | 61기 중 40기 2040년까지 폐지, 신규 감축장치 없는 석탄 불허 | 국제 공약 |
| 2026-09-18 | 12차 전기본 7차 공개토론회 「2040년 석탄발전 폐지 정책 방안」 | 27기(13.6GW) LNG, 12기(6.8GW) 양수, 잔여 21기(19.1GW) 2037~39 조기폐지, 최대 10기 안보전원 | 제안 — 12/16 로드맵으로 대체 |
| **2026-12-16** | 기후에너지환경부 「석탄발전 폐지 및 지원 로드맵」 | 아래 표 | **정부 발표 로드맵 (미확정)** |

| 단계 | 기간 | 기수 | 용량 | 조건/비고 |
|---|---|---|---|---|
| 1 | 2027~2032 | 23기 | 11GW | 기존 폐지 예정분, 대체전원 상업운전 시점에 맞춰 |
| 2 | 2033~2037 | 16기 | 9.4GW | 전력수급 여건에 따라 조정. 4~6기 LNG, 10~12기 BESS·양수. 보령 3·4호기 2038→2035 |
| 3 | 2038~2040 | 21기 | **미확인** | 상업운전 30년 미만. 9월 안의 19.1GW를 여기 쓰지 말 것 |
| 합계 | ~2040 | 60기 | **미확인** | 11차 전기본 39기 + 30년 미만 21기 |

- 안보전원: 최대 9기·약 9GW, "2035년까지 지정"(보도 표현). 가동시간·최종 종료 시점 **미정**.
- 미확정: 호기별 폐지일·대체전원(→ 12차 전기본, 2027년 하반기 예정 보도), 2040 목표 법적 구속력(→ 입법), 재원.
- 비판: 노동계 "당사자 배제", 환경단체 "LNG·SMR 의존, NDC 하한 기준"(경향 2026-12-16).

→ 로드맵 상태 `announced_roadmap`. 화면에 "확정"이라고 쓰지 않는다.

## 2. 구조 — 두 층, 한 키

```
[시설 층]  자원 모니터 파이프라인 (Codex, 기존)
  New for anti/public/data/resource_monitor/
    index.json            [ISO3].coal.types.coal_plant 추가 (count, status)
    countries/<ISO3>.json facility_type: "coal_plant" 시설 추가 (호기는 detail.units)
    manifest.json         sources.gcpt (citation, release, license, changes)
                    │
                    │  ISO3 (country_crosswalk.json 공유)
                    ▼
[정책 층]  석탄발전 종료 로드맵 (신규, 얇게)
  New for anti/public/data/coal_exit/
    manifest.json         schema_version coal_exit_v1, 국가 목록
    roadmaps/<ISO3>.json  정부 문서 기반 수기 큐레이션
```

- 시설 층은 **전 세계 자동** — GCPT가 들어가면 석탄발전소가 있는 모든 국가가 같은 틀로 잡힌다.
- 정책 층은 **공식 문서가 있는 국가만** — 국가 하나 = JSON 하나 = PR 하나.
- 두 층의 숫자를 섞지 않는다 (GEM 호기 수 ↔ 정부 기수, GEM 계획 폐지연도 ↔ 정부 일정).

### 2-1. 시설 층: GCPT를 자원 모니터에 넣는 규칙 (Codex용)

기존 README 규칙을 그대로 따른다. 추가로 정할 것만 적는다.

| 항목 | 제안 |
|---|---|
| `facility_type` | `coal_plant` (석탄광 `coal_mine`과 구분) |
| `commodities` | `["coal"]` — 기존 키 재사용, 새 원자재 키 만들지 않음 |
| index | 금속처럼 `coal.types = {coal_mine: n, coal_plant: m}`. 석탄광만 보던 기존 화면이 깨지지 않게 기존 `coal.count` 의미를 바꾸지 말 것 (바꿔야 하면 Claude와 합의) |
| 시설 단위 | 발전소(plant) 1개 = 시설 1개, 호기는 `detail.units[]` (GIST 제철소 설비와 같은 방식) |
| 호기 필드 | 상태, 용량(MW), 가동 연도, 계획 폐지 연도 — **원본에 있는 것만.** GCPT 필드 목록은 파일로 확인 전 **미확인** |
| 상태 | 원값 `status_raw` 보존, 변환표는 `build.py STATUS`에 추가 |
| 국가 요약 | 국가별 운영 중 호기 수·MW 합계는 **같은 릴리스·같은 상태 정의로 시설 층에서만** 계산. 계산식 문서화. 정부 수치와 보정하지 않음 |
| 갱신 | 기존 월 1회 `refresh.py` 점검에 GCPT 릴리스 확인을 추가. 양식 재신청은 사람이 |

### 2-2. 정책 층: 로드맵 파일 (Claude 스키마, 내용은 조사 packet 기반)

```jsonc
// coal_exit/roadmaps/KOR.json
{ "iso3": "KOR", "roadmap_status": "announced_roadmap", "target_year": 2040,
  "target_scope": "all_operating_units", "binding": "pending_legislation",
  "as_of": "2026-12-16", "last_reviewed": "<검증일>",
  "official_fleet": { "units": 60, "capacity_gw": null, "source": "kr_moe_20261216" },
  "phases": [
    { "from": 2027, "to": 2032, "units": 23, "capacity_gw": 11,  "source": "kr_moe_20261216" },
    { "from": 2033, "to": 2037, "units": 16, "capacity_gw": 9.4, "source": "kr_moe_20261216" },
    { "from": 2038, "to": 2040, "units": 21, "capacity_gw": null, "source": "kr_moe_20261216" } ],
  "reserve": { "max_units": 9, "capacity_gw_approx": 9, "end": null, "source": "kr_moe_20261216" },
  "history": [ { "date": "2025-11-17", "kind": "pledge", "summary": "...", "source": "..." },
               { "date": "2026-09-18", "kind": "proposal", "summary": "...", "source": "..." } ],
  "sources": { "kr_moe_20261216": { "title": "...", "publisher": "기후에너지환경부", "date": "2026-12-16",
               "url": "https://www.korea.kr/briefing/pressReleaseView.do?newsId=156794044" } } }
```

- 모든 숫자에 `source` 필수, 없으면 `null` → 화면 "미확인". 테스트로 강제.
- 값은 위 §1처럼 **보도 교차값으로 넣지 않는다.** P0 원문 확인 후 확정.

## 3. 상태값 — 두 축을 분리

자원 모니터 상태와 로드맵 상태는 **다른 질문**이라 섞지 않는다.

**시설 축 (자원 모니터 기존 값 그대로):** `ok` · `none_in_source` · `not_covered` · `no_public_data` · `license_pending`

**정책 축 (`roadmap_status`, 신규):**

| 값 | 화면 문구 |
|---|---|
| `legislated` | 법정 종료 (연도) |
| `adopted_plan` | 정부 확정 계획 |
| `announced_roadmap` | 정부 발표 로드맵 (미확정) — **한국** |
| `pledge` | 국제 공약만 |
| `exited` | 석탄발전 종료 완료 (연도) |
| `none_found` | 공식 종료 계획 없음 (확인일) |
| `not_researched` | 종료 계획: 미조사 (기본값) |

조합별 화면:

| 시설 축 | 정책 축 | 화면 |
|---|---|---|
| `ok` (발전소 있음) | 어느 값이든 | 현황 + 로드맵 줄. `not_researched`도 숨기지 않고 표시 |
| `none_in_source` / `not_covered` | `exited` | 한 줄 "석탄발전 종료 · 연도 (출처)" |
| `none_in_source` / `not_covered` | 그 외 | 카드 없음 (기존 `CoalPrices.render`가 행이 없으면 그리지 않는 것과 같은 규칙) |
| `license_pending` | — | "자료 확인 중" 한 줄, 숫자 없음 |

카드 제목은 "석탄**발전** 종료"로 고정 (채굴·수출 종료와 혼동 방지).

## 4. 한국 카드 시안

어디에 보이나 — 데이터는 한 곳, 화면은 둘:
1. **연료탄 무역 화면 → 국가 클릭** (`trade.js`에서 `window.CoalPrices?.render(countryName)` 옆 한 줄)
2. **자원 모니터 → 석탄 선택 → 국가 클릭** (`resource-monitor.js` 국가 패널, 시설 목록 위)

```
┌ 석탄발전 종료 로드맵 · 대한민국 ───────────────────────┐
│ [정부 발표 로드맵 · 미확정]  목표 2040                  │
│ (a) 현황                                                │
│   정부 기준  운영 중 60기 · —GW (기후부, 2026-12-16)     │
│   GEM 기준   발전소 N곳 · 호기 N · N MW (GCPT <릴리스>)  │
│              ↑ 집계 기준이 달라 두 수가 다를 수 있음     │
│ (b) 단계별 일정                                         │
│   2027–2032  23기 · 11GW   대체전원 상업운전 시점에 폐지 │
│   2033–2037  16기 · 9.4GW  전력수급 여건에 따라 조정     │
│   2038–2040  21기 · —GW    순차 폐지                     │
│   안보전원   최대 9기 · 약 9GW · 종료 시점 미정 ⚠        │
│   호기별 일정 → 12차 전기본 확정 예정 · 2040 → 입법 예정 │
│ (c) 구간별 폐지 기수 (연도별 아님)                        │
│   2027–32 ███████████████████████ 23                    │
│   2033–37 ████████████████ 16                           │
│   2038–40 █████████████████████ 21                      │
│ 이력  2025-11 PPCA 가입 → 2026-09 토론회 안 → 12-16 로드맵│
│ 출처 · 기후에너지환경부(2026-12-16) · GEM GCPT (CC BY 4.0)│
└─────────────────────────────────────────────────────────┘
```

- (c)는 구간 막대. 정부 문서에 연도별 기수가 없으므로 쪼개지 않는다. 12차 전기본이 호기별 일정을 내면 연도별로 바꾼다.
- GEM의 호기별 계획 폐지 연도는 자원 모니터 시설 상세에만 보이고, 이 차트와 합치지 않는다.
- 자원 모니터에서는 GCPT가 들어가는 순간 한국 발전소가 지도 점으로 자동 표시된다 (기존 마커 규칙).
- 무역 지도(GlobeView)에는 레이어를 추가하지 않는다.

## 5. "모든 국가에 붙이나?" — 결론

- **발전소 현황: 예, 전 세계 자동.** GCPT를 자원 모니터에 넣으면 끝난다.
- **로드맵: 화면은 전 세계, 내용은 조사된 나라만.** 나머지는 `not_researched`를 숨기지 않고 표시.
- 조사 우선순위: 한국 → PPCA 회원 중 석탄 사용국(31개, GEM wiki 2026-07 기준) → OECD 석탄 보유국 →
  주요 비회원(중·인·인니·베트남 등, 대부분 `none_found` 또는 `pledge` 예상 — 예상만, 조사 전 기입 금지).

## 6. 단계와 담당

| 단계 | 담당 | 내용 | 완료 기준 |
|---|---|---|---|
| **P0** | Codex | ① GCPT 공식 파일 받아 라이선스 문구 원문·권장 표기·필드 목록·행 수·KOR 행 수를 `SOURCES.md`에 추가 ② 한국 보도자료 newsId=156794044 원문(첨부 PDF 포함)에서 §1 표 수치 대조, 3단계·전체 GW와 안보전원 "2035년까지"의 뜻 확인, 공공누리 유형 기록 | SOURCES.md 갱신, 한국 대조표(원문 인용 + 쪽수) |
| **P1** | Codex | GCPT를 `resource_monitor` 빌드에 추가 (§2-1), validate·테스트, refresh.py 릴리스 확인 추가 | 기존 테스트 + 신규 테스트 통과, crosswalk 누락 0, mismatch 목록 PR 표 |
| **P2** | Claude | 자원 모니터 UI에 `coal_plant` 유형 표시 (필터·범례·상세의 호기 목록) | 로컬 렌더 스크린샷 |
| **P3** | Claude | `coal_exit_v1` 스키마·테스트, P0 대조표로 `roadmaps/KOR.json` 작성, `coal-exit.js` 카드 모듈 + 두 화면 연결 | 출처 없는 숫자 0, 비동기 가드, 스크린샷 |
| **P4** | Codex 조사 → Claude 검증 | 국가별 로드맵 조사 packet (국가당 1 PR: 정부 원문 URL·인용문·`roadmap_status` 후보·기준일) | packet마다 Claude 검증 후 JSON |

갱신: 시설 층은 기존 월 1회 점검(GEM 릴리스 주기에 맞춤), 정책 층은 이벤트 기반 + `last_reviewed` 180일 초과 시 카드에 "재검토 필요". 일일 수집 없음.

## 7. 위험

| 위험 | 대응 |
|---|---|
| GCPT 라이선스가 CC BY가 아닐 수 있음 | P0 확인 전 P1 착수 금지. BY-NC면 공개 재배포 가부를 사용자 판단 |
| GEM 호기 수 ≠ 정부 기수 | 두 줄로 따로, 출처·기준일 표기, 보정 안 함 |
| 보도마다 기수 상이 (60/61, 39/40, 9/10기) | 정부 원문만 정본, 문서 간 수치 혼합 금지 |
| 확정 vs 제안 혼동 | `roadmap_status` 배지, "확정"은 `legislated`/`adopted_plan`에서만 |
| 로드맵 변경 (12차 전기본, 입법) | `history`에 누적, 덮어쓰지 않음 |
| 안보전원으로 2040 이후 석탄 가동 가능 | ⚠ + "종료 시점 미정" 그대로 |
| 자원 모니터 `coal` index 의미 변경 시 기존 화면 회귀 | `types` 추가로만 확장, 기존 필드 의미 유지 |
| UI 동시 편집 | `resource-monitor.js`·`trade.js`는 Claude 전용 워크트리, ui-safe-edit 체크리스트 |

## 8. Codex에게 넘길 지시 (복사용)

```
레포 CLAUDE.md·AGENTS.md를 먼저 읽고 따르세요. 작업 브랜치 codex/coal-plant-tracker, main 직접 push 금지.
설계: docs/ops/handoff/2026-12-17-claude-coal-exit-roadmap-plan.md (§2-1, §6 P0·P1).
기존 파이프라인: New for anti/scripts/resource_monitor/ (README·SOURCES.md 규칙 그대로).

UI 파일(New for anti/{app.js,index.html,style.css,data.js,trade.js,resource-monitor.js})은 건드리지 마세요.
Supabase는 쓰지 않습니다.

P0
1. GEM Global Coal Plant Tracker 최신 공식 파일을 양식으로 받아 SOURCES.md에 다른 4종과 같은 형식으로 기록:
   라이선스 문구 원문, 권장 표기, 릴리스, 원본 URL·바이트·SHA256, 시트별 행 수·전체 헤더, 국가 수, KOR 행 수.
   CC BY 4.0이 아니면 거기서 멈추고 보고.
2. 기후에너지환경부 보도자료 https://www.korea.kr/briefing/pressReleaseView.do?newsId=156794044 원문과 첨부를 읽고
   기획 문서 §1 표의 각 수치(60기, 23/16/21기, 11/9.4GW, 3단계 GW, 전체 GW, 안보전원 9기·9GW·"2035년까지")를
   원문 인용·쪽수와 대조한 표를 handoff 문서에 남기기. 원문에 없는 값은 "원문에 없음". 공공누리 유형 기록.

P1 (P0에서 CC BY 4.0 확인 시에만)
3. GCPT를 resource_monitor 빌드에 추가: facility_type "coal_plant", commodities ["coal"], 발전소=시설·호기=detail.units,
   index는 coal.types로 확장(기존 coal.count 의미 유지), 상태 변환표·crosswalk·좌표 검증 기존 규칙.
   원본에 없는 필드는 null, 추정·보간·합산 금지. 국가 합계를 낸다면 계산식을 README에 기록.
4. refresh.py에 GCPT 릴리스 확인 추가. 테스트 추가. 파일 크기 표.
5. 인수인계 docs/ops/handoff/<날짜>-codex-coal-plant-tracker.md, PR은 초안, 병합은 사용자 확정 후.
```

## 참고 출처 (검색으로 확인, 원문 미열람 — GEM은 #1408 SOURCES.md에 원문 기록)

- 경향신문 2026-12-16 <https://www.khan.co.kr/article/202612161654011/>
- 이투데이 <https://www.etoday.co.kr/news/view/2661667> · 전기신문 <https://www.electimes.com/news/articleView.html?idxno=376132>
- 투데이에너지 <https://www.todayenergy.kr/news/articleView.html?idxno=307055> · 서플 <https://supple.kr/news/cmxpsjbof4b7cd36inc9u658z>
- 전자신문 2026-09-18 <https://www.etnews.com/20260918000144> · 파이낸셜뉴스 <https://www.fnnews.com/news/202609190704205143>
- Korea Times 2025-11-18 <https://www.koreatimes.co.kr/southkorea/20251118/s-korea-pledges-to-phase-out-coal-plants>
- GEM 태양광 다운로드(CC BY-NC 예외) <https://globalenergymonitor.org/projects/global-solar-power-tracker/download-data/>
- PPCA <https://poweringpastcoal.org/who-we-are/> · GEM wiki 목표 정리 <https://www.gem.wiki/Planning_the_end_of_coal-fired_power:_Phaseout_targets_and_NDCs> (본문 CC BY-NC-SA — 긁어 오기 금지, 조사 출발점으로만)
- OWID 종료 연도 <https://ourworldindata.org/grapher/coal-phase-out-timeline> (연도 없으면 2049식 채움 → 교차검증만)
- Ember <https://ember-energy.org/data-catalogue/yearly-electricity-data/> (CC BY 4.0, 국가 GW 교차검증 후보)
