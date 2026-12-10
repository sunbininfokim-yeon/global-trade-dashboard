# 2026-12-05 · Claude · 기업집단 출자 관계도 + 교보생명 K-ICS 경과조치 열

브랜치 `claude/kfa-governance-map` (origin/main 6b1749c6b 이후).
`scripts/dart/` 는 Codex 소유 — 아래 변경은 Codex 가 확인해 주길 바람.

## 새로 만든 것

- `dart_kfa/group_structure.py` — `structure(group, snaps)`:
  - groups.json 의 계열사 명단과 각 계열사 스냅샷을 읽는다.
  - 출자 간선의 출처: 최대주주 현황(보통주), 5% 대량보유 보고, 종속·관계기업 지분율.
  - Tarjan SCC 로 상호출자(2개사)와 순환출자(3개사 이상)를 찾는다.
  - 고리를 한 점으로 접은 그래프에서 도달 범위가 가장 넓은 회사를 정점으로 잡는다.
  - 판정: KSIC 64992 = 지주회사, 고리가 있으면 순환출자.
  - 공정위 명단 밖의 해외 자회사(영풍 → Sun Metals Holdings)도 계열사 지분을 갖고 있으면 노드가 된다.
  - 특별계정(보험사 변액계정)과 사우회(대한항공 사우회 ≠ 대한항공)는 자기 지분으로 보지 않는다.
  - 관계가 '비영리법인 임원'인 개인은 재단이 아니라 개인으로 분류한다.
- `tools/ops/build_kfa_pecr_snapshots.py::write_structure` → `kfa_pecr/structure_v1.json`
  (`kfa_structure/1`, `by_corp`, `groups`). 일일 빌드가 groups 다음에 함께 쓴다.
- UI: `calculator-gov.js` 지분·이사 탭 맨 위에 "지배구조 — 기업집단 출자 관계" 섹션.
  - 정점과 정점의 최대주주, 고리 경로.
  - "위로": 이 회사를 소유한 곳을 4단계까지.
  - "아래로": 이 회사가 소유한 계열사, 손자회사 포함.

현재 판정: 교차출자 113 · 판정 불가 86 · 지주회사 17 · 순환출자 1 (영풍).

## 고친 것

- `regulatory_capital.py`: 교보생명 공시는 기간마다 "경과조치 전 | 경과조치 후" 두 칸을 둔다.
  - 전에는 열이 밀려 K-ICS 가 틀리게 잡혔다. `_sub_columns` 를 추가했다.
  - 본 값은 경과조치 후로 잡고, 경과조치 전 값은 `pre_transitional` 에 따로 둔다.
  - 2026-09 기준 후 199.03% / 전 151.76%.
- `ownership.py` `bulk_report`: 라틴 문자 보유자 이름이 빠지던 문제를 고쳤다 ('Sun Metals Holdings Limited' 영풍 10.72%).
  - `PARSER_VERSION = 2` 를 추가했다. 빌드는 parser 가 다르면 governance 재사용을 끊고 새로 읽는다.
- `_latest_periodic_list`: '-'·'계'만 있는 최대주주 표는 건너뛴다.
  - 교보증권 3분기 표가 이 경우였다. 이제 교보생명보험 84.74% 가 잡힌다.

## 확인한 것 (구현 안 함)

- 저축은행 검색이 안 되는 이유:
  - DART 에 사업보고서·XBRL 이 없는 곳이 대부분이다 (OK·페퍼·웰컴·SBI 등은 2025 이후 사업보고서 0건, fnltt 013).
  - `dart_unlisted_filers_v1.json` 은 XBRL 이 있는 비상장사만 넣는다.
  - 상장사인 푸른저축은행만 나온다.
  - 대안: FISIS 상호저축은행 통계(재무·BIS 비율)를 쓴다. 아직 만들지 않았다.

## 남은 TODO

- 공시 회사가 적은 집단은 판정 불가(86)로 남는다. 매일 공시가 들어오며 채워진다.
- 요청 큐 cron 이 30분이 아니라 하루 2번쯤 돈다. 워커가 즉시 dispatch 하는 안을 아직 결정하지 않았다.
- 회사 뉴스 중복 제거는 아직 못 했다.

## 추가 (같은 날 오후) — 사업지주형 판정

- `group_structure.py` 에 kind `operating_holding` 을 추가했다. 조건을 모두 만족해야 한다.
  - 고리가 없다.
  - 정점이 도달하는 계열사의 2/3 이상을 직접 보유한다.
  - 정점의 최대주주 표가 있고, 그 최대주주가 개인이나 재단이다.
  - 현재 교보생명 1곳.
- 지주회사 인식에 이름 규칙(`홀딩스|지주|holdings`)을 더했다.
  - 포스코홀딩스·동국홀딩스는 업종코드가 옛 사업 업종으로 남아 있어 놓치고 있었다.
  - 지주회사 17 → 26.
  - 공정위 지주회사 명단과는 아직 대조하지 않았다.
- `apex.direct` 를 추가했다 (정점이 직접 보유한 계열사 수).

## 2026-12-09 추가 — 출자 관계도 · 공급망 · 외감 비상장사 (claude/kfa-governance-diagram)

- **출자 관계도** (`calculator-gov.js` `govDiagram*`): 층 = 역방향 간선 뺀 최장 경로, 층 안 순서는
  barycenter, 선은 둥근 직각. 기본 화면은 자산 상위 24곳 + 정점 + 순환출자 고리 + 내 위쪽 사슬
  (`group_structure.structure(..., assets_by_name)` 의 `show`), 1% 미만 계열사 지분선과 0.5% 미만 개인
  지분선은 숨김 ('계열사 전체 보기'에서 모두). 주주 상자 셋: 지배지분 / 우호지분 / 그 밖의 대주주.
- **우호 vs 기타** (`group_structure.py` holders): 우호 = 지배 측이 낸 대량보유 보고의 공동보유자
  + `ALLY_CONTRACT` 계약 상대. 지배 측 보고자가 아닌 펀드(Silchester), '특수관계인 12인' 같은
  묶음 이름, 친족·임원 관계자는 제외.
- **5% 이상 주주** (`ownership.five_pct_table`): 사업보고서 `SH5_PRE_STT` 표. 교보처럼 비상장 회사도
  위쪽 주주가 보인다. 스냅샷 `five_pct`, 같은 접수번호면 재사용.
- **블록 클릭 → 회사 열기**: `window.finOpenCompany({stock_code, corp_code, name})` (calculator.js).
  출자 관계도·산업 연관도(`industry-relations/view.mjs` `.ir-link`)·공급망 블록이 부른다.
- **공급망** (`dart_kfa/supply_chain.py`, `tools/ops/build_kfa_supply.py`, `supply-chain.js`):
  사업보고서 'II. 사업의 내용' 표·문장의 매출처/매입처를 corpCode 이름과 맞춤 (라틴 약어는 5자 이상
  정확 일치만). 화면: 고객사 → 선택 기업 → 1차 공급사 → 2차 공급사. 한 쪽만 밝혀도 양방향으로 잇는다.
  OpenDART 규정: 문서 사이 최소 0.6초 + 하루 상한. 첫 백필은 2026-12-09 로컬에서 9초 간격으로 돌림.
  주간 워크플로 `kfa_supply_weekly.yml` (토 03:00 UTC, 2초 간격, 600건).
- **외감 비상장사 (하이호금속)**: 검색은 `public/data/dart_names/<받침 뺀 첫 음절>.json`
  (`build_dart_name_shards.py`, 217조각). 고르면 스냅샷이 없을 때 `/api/kfa-request` 로 큐에 넣고,
  `build_kfa_pecr_snapshots` 가 사업보고서가 없으면 `build_audit_only` (최신 감사보고서 본문 재무제표,
  결산월은 보고서명 우선)로 `audit_only: true` 스냅샷을 쓴다. 화면 `auditOnlyHtml` (calculator-pecr.js).
- **워크트리 메모**: sparse checkout 이라 새 경로는 `git sparse-checkout add` 필요. pytest 는
  `/opt/miniconda3/bin/python3`.
- **남은 것**: 교보 금융지주 전환 시뮬레이터(제안만), 저축은행 FISIS 엔진(보류), 공급망 문장 파서는
  '주요 고객: A사' 같은 익명 표기를 못 살린다 (공시에 이름이 없으면 관계도 없음).

## 2026-12-09 밤 — 원그래프·공시 목록·외감사 지분·카드 추이 (branch claude/kfa-filings-pie)

- 지분 탭 원그래프(`govPieHtml`): 5% 이상 주주 / 기관(`GOV_INST_RE` — 연기금·국책은행·운용사, 계열회사는 제외) / 소액 / 자사주.
  관계도의 '그 밖의 대주주' 상자는 '5% 이상 주주'와 '기관'으로 나눴다. 시뮬레이터의 '그 밖의 주주' 줄은 '소액주주 (개미)'.
- 국민연금 등은 사업보고서 '5% 이상 주주' 표(governance.five_pct)에만 있는 경우가 많은데, 1,039곳 중 1곳만 채워져 있었다.
  `tools/ops/backfill_kfa_five_pct.py` 가 FY 사업보고서 한 건씩(3초 간격) 그 표만 채운다. 정기 빌드도 같은 표를 읽으므로 이후엔 저절로 유지된다.
- 공시 목록(`filings.js`): 워커 `/api/dart-filings`(OpenDART list.json, 회사당 하루 1회 KV)와 `/api/sec-filings`(submissions JSON, 기존 SEC_HEADERS, 하루 1회 KV).
  로컬 정적 서버에서는 스냅샷 접수번호로 대체한다.
- 외감 비상장사(`audit_fs.audit_shareholders`, `audit_related`, Codex 소유 디렉터리 — 테스트 `tests/test_audit_owners.py`):
  감사보고서 '주요 주주현황' 표와 특수관계자 주석의 종속·관계회사 → 스냅샷 `owners` → `auditOwnersHtml` 블록.
- 카드 추이: `investor_metrics.card_history` 가 같은 계산을 연도만 바꿔 다시 돌린다(최대 5년). 화면은 `kfaFillSeries`·`kfaDecorateHistory`.
  이자보상배율·CCC 는 연도 시계열에 이자비용·매출채권이 없어 아직 비어 있고, Altman Z(시가총액)·FCCR·배당수익률·주주환원 수익률·자기주식·주식보상비용도 이력 없음.
- 남은 것: 미국 지배구조(DEF 14A 지분표·차등의결권), 미국 카드 이력, Cargill·Trafigura(EDGAR 등록 없음 — 회사 연차보고서 링크만 가능).

## 2026-12-10 (Claude) — Codex 참고: scripts/dart 수정
- `dart_kfa/investor_metrics.py` EXTRA 에 `interest`·`finance_costs`·`payables`·`rd_expense` 추가 (pe_cr_inputs.json 과 같은 id + 한글 이름).
  card_history 의 이자보상배율·CCC 가 이 키를 기다렸는데 series 에 없었다. 추가 호출 없음. 테스트 1개 추가 (363 passed).
- `dart_kfa/supply_chain.py` PARSER 3: 해외·비상장 거래처 `external`, 나라, 화주·수입처 낱말.
- `BUILDER_VERSION = '2026-12-10.1'` → 일일 스냅샷이 전 종목을 다시 만든다 (일일 예산 안에서 며칠).
- 한일인터내셔널(01413432, 비상장·감사보고서): 유연탄·무연탄 판매업이지만 감사보고서·한일시멘트 사업보고서 모두
  수입처 회사·나라를 적지 않음("유연탄은 전량 수입"까지만). → 공시 없음.

## 2026-12-10 (Claude) — 산업 핵심 지표 엔진 (Codex 참고: scripts/dart 새 모듈)
- `dart_kfa/industry_kpi.py`: 사업보고서 정해진 표에서 수주잔고(II-4)·가동률(II-3)·재고자산 현황(III-8)·연구개발비(II-6).
  목차는 `<TITLE>` 로 자르고, 연도는 `AUNIT="PERIODTO"` 값으로 읽는다 (`supply_chain.fiscal_year_of` 도 수정).
- 핵심 지표 순서: KSIC 앞자리 → PROFILES. 지주회사(64992)·기타는 공시 표로 판단 (수주잔고 ≥ 매출 1년치 → 수주산업).
- 06:03 공급망 수집(`build_kfa_supply.py`)이 같은 문서에서 `kfa_pecr/industry/<corp>_v1.json` 을 쓴다. `kpi` 버전이 바뀌면 다시 읽음.
  rd_v1.json 은 없앴다 (연구개발비 추이는 industry 파일의 rd).
- 한계: 종속회사별 수주표는 합산(회사 간 거래 미제거, 현대건설 95.70조 vs 주석 95.04조). 방산 비공개 계약은 빠짐(현대로템 → 안내 문구).
  한화오션은 가동률 표를 생략함.

## 2026-12-10 (Claude) — 산업 핵심 v2: 가격 추이·신규수주·미청구공사
- `industry_kpi.price_trends`: II-2 제품 / II-3 원재료 '가격변동추이' 표. '가격' 소제목 바로 뒤 표만 읽고(매출·생산능력 표 제외),
  값은 줄의 오른쪽 n 칸(규격 칸 "320,000 DWT" 은 이름으로). 단위가 품목마다 달라 가격을 빼지 않고 전년 대비 변화율 중앙값 비교.
- 수주상황 표의 '신규계약액' → 신규수주 ÷ 매출. 미청구공사는 엔진 스냅샷 contract_assets_to_sales 를 화면이 쓴다.
- 정유(KSIC 192) 프로필 추가. VERSION 2 → 06:03 수집이 전 종목 다시 읽음.

## 2026-12-10 (Claude) — 산업 핵심 v3: 주석 (대장주 5곳으로 검증)
- `industry_kpi`: contract_estimates(총계약수익·총계약원가 추정치 변경), loss_provision(공사손실·손실부담계약충당부채 기초→기말),
  inventory_allowance(재고 평가충당금 ÷ 평가 전 금액). 주석 표는 행/열 방향이 회사마다 달라 '행 이름 × 열 이름'으로 칸을 찾고
  값은 오른쪽 끝 기준으로 맞춘다(_header/_right/_row). 머리줄은 숫자 없는 줄만.
- XBRL note_items.provisions 는 한화오션 비어 있고 삼성중공업 공사손실 없음 → 문서 표로 보완.
- 검증: HD 당기 +7,927억/미래 −7,782억, 공사손실 983→763억 · 한화오션 413억(추정표 41,268백만과 일치) · 삼성중공업 888→33억(천원 단위)
  · 삼성전자 평가충당 10.0% · SK하이닉스 3.4%. VERSION 3 → 06:03 수집이 전 종목 다시 읽음.

## 2026-12-10 — industry_kpi v4 (전력·화장품·자동차·방산·항공·해운)

- 새 리더: `volume` (판매량 줄 → 없으면 생산실적 표 수량 칸), `export_share` (매출실적 수출/내수 줄)
- 프로필: 281 전력기기(수주형), 282 배터리, 35 전력, 2042 화장품, 252·313x 방산, 21 바이오, 511 항공, 501/502 해운
- 화면 `overseas` 카드는 스냅샷 segments geography 를 쓴다 ('외국' 소계 줄 자동 제거)
- 가격 '마진 유리/불리' 판정은 원재료 비중 큰 업종만 (화장품은 숨김)
- 사업보고서 원문 없음(014) 50곳 → 최신 정기보고서로 KPI (`report` 필드, 화면 머리말에 표시)
- 남은 것: 한전 가격은 판매단가·연료비가 섞여 중앙값이 0 근처 — 판매단가 전용 줄 분리 여지. 셀트리온 업종 카드 빈약.

## 2026-12-10 — industry_kpi v5 (v4 한계 해소)

- 가격 대표값: 표에 사업부문이 여럿이면 첫 부문 (`products_basis`, `by_group`). 한전 판매단가 +0.4% vs 전력구입 −2.2%
- `sales_mix`: 매출실적 품목별 (수출/내수 줄 재결합, 비중% 칸 제거, 합계 뒤 줄 무시, 분기 누적은 증가율 생략).
  표에 품목이 없으면 화면이 스냅샷 segments(kind=segment) 의 매출 비중·이익률로 대체 (현대모비스)
- 가로형 생산표(생산능력/생산실적/가동률 줄) → volume·utilization (삼성바이오로직스), 생산능력 대용 (셀트리온)
- 남은 것: 자동차 '평균 판매가격'은 비중 없는 중앙값. 한화에어로 매출실적은 연결 한화오션 포함 (정상).
