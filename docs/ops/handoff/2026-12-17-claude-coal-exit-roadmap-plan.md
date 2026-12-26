# 2026-12-17 · claude · 석탄 국가 카드 — 종료 로드맵·국가 전략·제재·정부 조치 기획 (v4)

> 상태: **기획만 함. 코드·데이터 변경 없음.** 사용자 승인 전 구현 금지.
> 브랜치: `claude/coal-exit-roadmap-plan` (이 문서 1개만)
>
> **v4 사용자 결정:** 국가 카드에 **정부 조치(행정명령·단속·쿼터)** 를 원자재 상품별로 붙인다.
> **석탄 3개국(중국·인도네시아·호주)으로 시범**하고, 결과를 본 뒤 다른 나라·품목으로 넓힌다 (§2-5).
>
> **v3 (2026-12-23) 사용자 결정:**
> - 석탄 국가 카드는 **종료 로드맵 + 국가 전략 + 제재**를 다룬다. 종료 로드맵은 "국가 전략"의 한 항목으로 흡수한다 (§2-3).
> - **제재는 수출통제 모니터에 둔다.** 데이터와 상세는 모니터에만 두고, 연료탄 국가 카드에는
>   "이 나라 석탄 제재 N건 → 수출통제 모니터에서 보기" **링크 한 줄만** 둔다 (§2-4).
>   2026-10-07 규칙("수출통제는 수출통제 모니터에서만")을 유지하는 방식이다. 숫자와 내용은 카드에 쓰지 않는다.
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
[정책 층]  국가 석탄 정책 (신규, 얇게 — v3에서 이름 변경, §2-3)
  New for anti/public/data/coal_policy/
    manifest.json          schema_version coal_policy_v1, 국가 목록
    countries/<ISO3>.json  exit_roadmap + 전략 블록, 정부 문서 기반 수기 큐레이션

[제재]  수출통제 모니터 데이터 (기존, §2-4)
  New for anti/public/data/export_controls/energy.json  석탄 행 확장 → 카드에는 링크 한 줄만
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
// coal_policy/countries/KOR.json 의 exit_roadmap 블록 (v2 시안 — 필드는 그대로 옮김)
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

### 2-3. 국가 전략 층 (v3 추가 — 로드맵 파일을 확장)

종료 로드맵만 따로 두지 않고, 한 나라의 **석탄 정책 전체**를 담는 파일로 넓힌다.
파일 이름은 `coal_exit/` 대신 **`coal_policy/countries/<ISO3>.json`**, 스키마 `coal_policy_v1`.
위 §2-2의 로드맵 필드는 이 파일의 `exit_roadmap` 블록으로 들어간다.

| 블록 | 무엇 | 예 (**조사 대상 — 아래 항목은 모두 원문 확인 전, 사실로 기입 금지**) |
|---|---|---|
| `exit_roadmap` | 석탄발전 종료 계획 (§2-2 그대로) | 한국 2026-12-16 로드맵 |
| `supply_policy` | 증산·감산 목표, 국가 생산 계획 | 중국 석탄 생산·비축 정책, 인도 석탄 생산 목표 |
| `domestic_obligation` | 국내 우선공급 의무, 국내 가격 상한 | 인도네시아 DMO, 인도네시아 HBA 기준가 (가격 자체는 기존 `CoalPrices`가 보여 줌 — 중복 금지) |
| `export_policy` | 수출세·수출 쿼터·수출 통관 제도 (**제재가 아닌 자국 정책**) | 인도네시아 수출 통관 일원화 — 단, 이미 수출통제 데이터에 있으면 §2-4 링크로만 |
| `import_policy` | 수입 쿼터·관세·수입 대체 정책 | 중국 석탄 수입관세, 인도 수입 대체 |
| `transition` | 정의로운 전환·지역 지원·JETP 같은 재원 | 인도네시아·베트남 JETP, 한국 정의로운 전환 특구 |

- 블록마다 `status`(`legislated`/`adopted_plan`/`announced`/`pledge`/`none_found`/`not_researched`),
  `as_of`, `sources[]`, 원문 인용 필수. 수치는 원문에 있는 것만.
- **제재·수출통제와 겹치는 것은 이 파일에 쓰지 않는다.** 수출통제 데이터에 있는 조치는 §2-4 링크로만 보이게 하고,
  여기에는 그 조치의 존재도 복사하지 않는다 (데이터 한 곳).
- 어떤 블록이 없는 나라는 그 블록 줄을 숨기지 않고 "미조사" 또는 "없음(확인일)"으로 둔다.

### 2-4. 제재 → 수출통제 모니터 (v3 추가)

**확인한 현재 상태 (main):**
- `public/data/export_controls/energy.json`(스키마 `export-controls-v2`)에 석탄 행은 **1개**:
  `idn-coal-single-gate` (인도네시아 수출 통관 일원화, `measure_type: state_trading`, 2026-06-01~, `needs_reconfirm: true`).
- `trade_policy/us_sanctions_v1.json`에 석탄 언급 **0건**.
- 기존 `measure_type`은 `ban` / `state_trading` / `quota` / `licensing` — 전부 **조치국이 자기 수출을 막는** 구조.
  `country` 필드 하나가 조치국이다.
- `export-controls.js`에 다른 화면에서 특정 품목·국가로 바로 여는 **딥링크가 없다** (URL 파라미터 처리 없음).

**석탄 제재는 구조가 다르다.** 대부분 "A가 B산 석탄 **수입**을 막는다"이다. 그래서 행 형식을 넓혀야 한다.

| 추가 필드 | 뜻 |
|---|---|
| `direction` | `export_restriction`(기존 행 기본값) / `import_ban` / `sanction` |
| `target_iso` | 대상국 ISO3 (예: 러시아산 금지면 `RUS`). 자국 수출 통제면 `null` |
| `measure_type` 값 추가 | `sanction` (기존 값 의미는 유지) |
| `legal_basis` | 법령·결정 번호 원문 표기 |

- 기존 행은 `direction` 없으면 `export_restriction`으로 읽어 하위 호환. 기존 화면 회귀 테스트 필수.
- 카드 링크 집계: 연료탄 국가 카드에서 그 나라가 **조치국이거나 대상국인** 석탄 행 수(`thermal_coal`/`coal`)를 센다.
  0건이면 링크 줄을 그리지 않는다. 링크 문구: "석탄 관련 통제·제재 N건 · 수출통제 모니터에서 보기 →".
- 딥링크: 수출통제 모니터에 `?view=export_controls&ec_commodity=thermal_coal&ec_country=<ISO3>` 같은 진입 파라미터를
  추가해야 한다 (Claude, `export-controls.js` + `app.js` 메뉴 분기). 형식은 구현 때 기존 라우팅을 보고 확정.
- 조사 대상 (**모두 원문 확인 전 — 사실로 기입 금지**): EU 대러 석탄 수입 금지, 영국·일본·미국 등의 대러 석탄·에너지 조치,
  중국의 호주산 석탄 수입 제한과 해제, 그 밖에 석탄을 명시한 제재. 해제된 조치도 `level: lifted`로 남길지는
  기존 수출통제 운영 규칙(만료 12개월 뒤 삭제 — manifest note의 인도 쌀 선례)을 따른다.
- 수출통제 데이터의 주간 점검 절차(`scripts/export_controls/README.md`)에 석탄 제재 행도 포함한다.

### 2-5. 정부 조치 층 — 석탄 3개국 시범 (v4 추가)

**두 층으로 나눈다.**

| 층 | 내용 | 만드는 방법 |
|---|---|---|
| 조치 사전 | 제도가 무엇이고 공급에 어느 방향으로 작용하나 | 원문 기반 수기 정리 |
| 최근 발동 | 실제 공고: 날짜·기관·제목·원문 링크 | 기존 `commodity_reports` 수집분에서 후보 추출 → **사람 검토 후** 조치에 연결 |

이미 있는 것 (main 확인): `scripts/commodity_reports/`가 공고·뉴스를 상품×국가로 태깅해 4시간마다 갱신하고
`trade.js`의 `renderCommodityReports()`가 국가 창에 붙인다. 지금은 제목 목록이라 조치 종류와 방향이 없다.
인도네시아 ESDM(`id_esdm`)·무역부(`id_kemendag`)는 최근 수집 성공. **중국 국가에너지국·국가광산안전감찰국은 소스에 없고,
자동 수집 가능 여부는 미확인.** 호주 연방·주정부의 석탄 규제 공고 소스 유무와 수집 가능 여부도 P7에서 확인한다.

**파일** — 품목으로 넓힐 수 있게 석탄 전용 이름을 쓰지 않는다. 품목마다 파일 하나, 합치지 않는다.

```
New for anti/public/data/commodity_measures/
  manifest.json        # commodity_measures_v1, 품목 목록
  thermal_coal.json    # 시범: CHN, IDN, AUS
```

```jsonc
{ "id": "chn-coal-overproduction-check", "iso3": "CHN", "commodities": ["thermal_coal"],
  "kind": "government_measure",        // 또는 supply_factor (파업 등, 정부 조치 아님)
  "name_ko": "초과생산 단속", "name_local": "查超产",
  "issuer": null, "legal_basis": null, "summary_ko": null,   // 원문 확인 후 기입
  "supply_effect": "decrease",         // increase | decrease | mixed | unclear
  "effect_basis": "document",          // document(원문에 명시) | editorial(우리 해석, 화면에 표시)
  "status": "needs_review",            // in_force | suspended | ended | needs_review
  "last_verified": null,
  "events": [ { "date": null, "issuer": null, "title_original": null, "title_ko": null,
                "action": null,         // issued | amended | suspended | ended
                "url": null, "basis": null } ],   // official | reported
  "sources": [] }
```

**시범 항목 — 사용자 제공 목록에서 시작. 전부 원문 확인 전이며 사실로 기입 금지.**

| 국가 | 정부 조치 | 공급 변수 (정부 조치 아님) | 확인할 점 |
|---|---|---|---|
| 중국 | 안전생산 감찰(安全督察), 초과생산 단속(查超产), 반내권(反内卷), 보공온가(保供稳价) | — | 보도로는 2025-07-10 국가에너지국 查超产 통지, 2026-09 3개 부처 보공 통지. **방향이 바뀌었으므로** 원문 날짜·현재 효력 확인. 반내권은 개별 명령이 아닌 정책 기조일 수 있음 |
| 인도네시아 | RKAB, DMO, HBA | — | HBA는 매월이 아니라 **월 2회** (레포 `coal-prices.js` 기준). DMO 25%의 2026년 유효 여부 **미확인**. 2026 RKAB 약 5.8억 톤 승인은 보도 기준 |
| 호주 | Safeguard Mechanism, 환경영향평가(EIS), 퀸즐랜드 석탄 로열티 | 노조 파업 | 연방/주 관할 구분(`issuer`에 주 정부 명시), 로열티 최고 구간 40%와 현재 요율표 |

**겹침 규칙 — 한 조치는 한 곳:**
- 수출금지·수출쿼터·수출세·수출 통관은 수출통제 모니터에만 두고 카드에는 §2-4 링크만 둔다.
  `board_only` 공고도 카드 "최근 발동"에 올리지 않는다.
- 생산·안전·국내 의무·로열티 등 국내 규제는 이 층에 둔다. DMO는 제도 설명을 여기 두되,
  위반에 따른 **수출 정지 조치**가 나오면 그 건은 모니터로 보낸다.
- §2-3의 `supply_policy`·`domestic_obligation`은 장기 목표만 담고, 이 층의 조치는 복사하지 않고 `id`로 참조한다.
- HBA 가격은 기존 `CoalPrices` 카드가 보여 주므로 여기에는 제도 설명만 둔다.

**표시 규칙:**
- 순서는 최근 발동일. 발동 기록이 없으면 "발동 기록 미조사". 상충하는 조치(查超产 ↔ 保供)는 둘 다 날짜와 함께 보여 주고
  "현재 증산/감산 국면"이라고 자동 판정하지 않는다.
- 방향이 우리 해석이면 "해석" 표시. 보도만 있으면 "보도" 표시. `needs_review`는 화면에 올리지 않는다.
- 자동 수집 제목이 키워드에 걸려도 바로 발동으로 올리지 않는다. 기존 "기관 보고서" 목록에는 지금처럼 나온다.
- 공급 변수는 제목을 나눠 따로 묶는다. 시범 3개국 밖에서는 이 섹션을 그리지 않는다.

```
중국 · 연료탄 — 정부 조치                       (예시 배치, 값은 검증 후)
 [공급 ↓] 초과생산 단속 查超产   최근 발동 <날짜> · <기관> · 원문 →
 [공급 ↑] 보공온가 保供稳价      최근 발동 <날짜> · <기관> · 원문 →
호주 · 연료탄 — 공급 변수 (정부 조치 아님)
 노조 파업                      최근 <날짜> · 보도 →
```

**시범 뒤 확대 판단:** 3개국 모두 조치별 원문이 있는지, 후보 추출 오탐이 감당할 만한지, 검토 부담이 얼마인지 보고
사용자가 정한다. 후보 순서는 석탄 나머지 국가(몽골·남아공·러시아 등) → 니켈·팜유 → 철광석·구리.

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
│ (d) 국가 석탄 전략 (v3)                                  │
│   수급 정책     미조사                                   │
│   수입 정책     미조사                                   │
│   전환 지원     정의로운 전환 특구 지정 계획 (로드맵, 출처)│
│ (e) 석탄 관련 통제·제재 N건 · 수출통제 모니터에서 보기 → │
│     ↑ 0건이면 이 줄 없음. 내용·숫자는 모니터에만          │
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
| **P3** | Claude | `coal_policy_v1` 스키마·테스트, P0 대조표로 `coal_policy/countries/KOR.json`의 `exit_roadmap` 작성, `coal-policy.js` 카드 모듈 + 두 화면 연결 | 출처 없는 숫자 0, 비동기 가드, 스크린샷 |
| **P4** | Codex 조사 → Claude 검증 | 국가별 석탄 정책 조사 packet (국가당 1 PR: §2-3 블록별 정부 원문 URL·인용문·status 후보·기준일) | packet마다 Claude 검증 후 `coal_policy/countries/<ISO3>.json` |
| **P5** | Codex 조사 → Claude 검증 | 석탄 제재·통제 조사 packet (조치 1건 = 1행: 조치국·대상국·방향·법적 근거·시행/해제일·원문 인용) | 수출통제 데이터 운영 규칙대로 검증 |
| **P6** | Claude | 수출통제 스키마 확장(§2-4, 하위 호환·회귀 테스트), 모니터 딥링크, 연료탄 카드 링크 한 줄 | 기존 수출통제 화면 회귀 없음, 링크 0건이면 안 그림 |
| **P7** | Codex 조사 → Claude 검증 | 정부 조치 packet: 중국·인도네시아·호주 석탄 (§2-5), 정부 공고 소스별 자동 수집 가능 여부 | 조치마다 원문 인용·발동일·현재 효력, 못 찾은 것은 "미확인" |
| **P8** | Claude | `commodity_measures_v1` 스키마·테스트, `thermal_coal.json`, 국가 카드 섹션, 발동 후보 추출 | 출처 없는 발동 0, 수출통제 항목 중복 0, 3개국 스크린샷 |
| **P9** | 사용자 결정 | 시범 결과를 보고 국가·품목 확대 여부 결정 | — |

P7·P8은 P0~P6과 독립이라 먼저 시작할 수 있다.

P4·P5 우선 국가 (석탄 생산·수출입 규모로 고르되 **규모 숫자는 조사 때 출처와 함께 확인**):
한국, 중국, 인도, 인도네시아, 호주, 러시아, 미국, 남아공, 콜롬비아, 몽골, 베트남, 일본, EU(회원국 대신 EU 단위 조치).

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
| 제재를 카드에 넣고 싶어지는 압력 (10/07 규칙) | 카드에는 건수와 링크만. 내용 표시는 모니터. 바꾸려면 사용자 지시 + CLAUDE.md 개정 |
| 수출통제 스키마 확장으로 기존 모니터 회귀 | `direction` 없으면 기존 의미, 기존 행·화면 회귀 테스트 |
| 전략과 제재의 경계 모호 (예: 인니 수출 통관) | 수출통제 데이터에 이미 있으면 전략 파일에 복사 안 함 — 한 조치는 한 곳 |
| 해제된 제재의 표시 기간 | 수출통제 기존 규칙(해제 후 12개월) 따름 |
| 오래된 조치를 현재 명령처럼 보임 (정책 방향 전환) | 발동일·`status`·`last_verified` 표시, 국면 자동 판정 안 함 |
| 공급 ↑/↓ 표시가 우리 해석일 수 있음 | `effect_basis: editorial`이면 "해석" 표시 |
| 키워드 자동 매칭 오탐 | 후보만 추출, 사람 검토 후 연결 |
| 중국 정부 사이트 자동 수집 불가 가능성 | P7에서 확인, 안 되면 수기 갱신 + 확인일 표시 |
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

### 8-2. Codex 지시 — 석탄 국가 전략·제재 조사 (P4·P5, 복사용)

```
레포 CLAUDE.md·AGENTS.md를 먼저 읽고 따르세요. 국가마다 브랜치 하나: codex/coal-policy-<iso3>.
제재 조사는 별도 브랜치: codex/coal-sanctions-survey. main 직접 push 금지.
설계: docs/ops/handoff/2026-12-17-claude-coal-exit-roadmap-plan.md (§2-3 국가 전략, §2-4 제재, §6 P4·P5).

산출물은 조사 packet(문서)만입니다. UI 파일과 export-controls.js, 그리고
public/data/export_controls/*.json, public/data/coal_policy/** 같은 화면용 JSON은 만들지도 고치지도 마세요.
JSON 반영은 Claude가 검증한 뒤에 합니다. Supabase는 쓰지 않습니다.

국가 전략 packet (docs/research/coal_policy/<ISO3>.md):
- §2-3의 블록(exit_roadmap, supply_policy, domestic_obligation, export_policy, import_policy, transition)마다
  정부 원문 URL, 원문 인용(원어 + 한국어 요지), 문서 날짜, 성격(법률/확정 계획/발표/공약), 확인일.
- 원문이 없으면 "없음(확인일, 찾아본 곳)", 조사 못 했으면 "미조사". 보도만 있으면 reported로 표시하고 정본으로 쓰지 않음.
- 제재·수출통제에 해당하는 조치는 이 packet에 쓰지 말고 제재 packet으로 보낼 것.

제재 packet (docs/research/coal_sanctions/survey-<날짜>.md):
- 석탄(HS 2701 등)을 명시한 제재·수입금지·수출통제를 조치 1건 = 1행으로:
  조치국, 대상국, 방향(import_ban/export_restriction/sanction), 법적 근거 번호, 시행일, 해제일, 원문 URL·인용, 확인일.
- 조사 대상 예: EU 대러 석탄 수입 금지, 영국·일본·미국의 대러 석탄·에너지 조치, 중국의 호주산 석탄 수입 제한과 해제.
  이 목록은 출발점일 뿐이며 사실로 가정하지 말고 원문으로 확인할 것.
- 기존 export_controls/energy.json의 idn-coal-single-gate는 needs_reconfirm=true라서 재확인 결과도 적을 것.

PR은 초안으로, 병합은 사용자 확정 후.
```

### 8-3. Codex 지시 — 정부 조치 시범 조사 (P7, 복사용)

```
레포 CLAUDE.md·AGENTS.md를 먼저 읽고 따르세요. 브랜치 codex/coal-measures-pilot, main 직접 push 금지.
설계: docs/ops/handoff/2026-12-17-claude-coal-exit-roadmap-plan.md (§2-5, §6 P7).

산출물은 docs/research/commodity_measures/thermal_coal/{CHN,IDN,AUS}.md 와 SOURCES.md 뿐입니다.
UI 파일, 화면용 JSON, commodity_reports 설정은 고치지 마세요. Supabase는 쓰지 않습니다.

1. §2-5 시범 항목마다: 현지어 정식 명칭, 발표 기관(호주는 연방/주 구분), 법적 근거 번호, 제도 요지,
   원문 URL과 원문 인용(원어 + 한국어 요지), 현재 효력(시행/유예/종료)과 확인일.
2. 최근 24개월 발동·개정·유예·종료 기록을 한 건씩: 날짜, 기관, 원문 제목, URL, official/reported 구분.
3. 공급 방향(증가/감소/혼합/불명)과 근거: 원문에 명시됐는지, 해석인지 구분.
4. 꼭 확인할 것: 查超产 통지 원문과 월간 한도, 2026-09 보공 통지와의 관계, 2026년 DMO 비율과 상한가,
   HBA 고시 주기, 2026·2027 RKAB, 퀸즐랜드 로열티 현행 요율표, Safeguard Mechanism의 석탄광 적용.
5. 수출금지·쿼터·수출세·수출 통관은 여기 쓰지 말고 §8-2 제재·통제 packet으로 보낼 것.
6. SOURCES.md: 기관별 공고 목록 URL, RSS 유무, 자동 요청 응답(상태 코드·확인일), 이용 조건. 접근 제한은 우회하지 말 것.

항목 목록은 출발점이며 사실로 가정하지 마세요. 원문을 못 찾으면 "미확인"과 찾아본 곳을 적습니다.
PR은 초안으로, 병합은 사용자 확정 후.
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
- §2-5 보도 (원문 미열람): RKAB <https://www.thejakartapost.com/business/2026/03/30/indonesia-approves-580-million-tonne-coal-production-plan-signals-output-boost> · DMO <https://www.thejakartapost.com/opinion/2026/02/27/analysis-stabilizing-coal-prices-through-production-cuts-dmo-expansion> · 查超产 <https://pdf.dfcfw.com/pdf/H3_AP202602071819822844_1.pdf> · 2026-09 보공 통지 <https://m.gmw.cn/2026-09/18/content_1304565137.htm>
