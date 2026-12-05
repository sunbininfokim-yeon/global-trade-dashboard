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
