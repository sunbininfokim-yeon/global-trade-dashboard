# 2026-12-17 자원 모니터 — 검토 규칙·양국 표시·좌표 없음 (claude → Codex 인계)

대상 브랜치 `claude/resource-monitor-ui` (PR #1415, 데이터 #1408 포함). **로컬 커밋만, 원격 푸시는 사용자 지시 후.**

## 사용자 결정 (2026-12-17)
1. 사람 검토가 필요한 항목은 지역이 늘어나도 **항상 별도 목록으로 남긴다.**
2. 해상·공동소유·국경 걸친 시설은 **관련된 두 나라 어디를 눌러도 보이게** 한다.
3. 좌표 없는 시설은 **수도에 임시 표시 하나 + 좌측 패널에 "좌표 없음" 목록**으로 보여 준다. 시설별 위치 추정은 하지 않는다.
4. GitHub 반영은 마지막에 한 번에.

## Claude가 UI에 반영한 것 (이번 커밋)
- 좌표 충돌(`geo_check = mismatch`) 245건도 출처 좌표 그대로 **주황 테두리 점**으로 그린다. 상세에 사유·관련국 표시.
- **양국 표시:** `audit/geo_check_report.json`의 `mismatches[].country/map_id`와 `shared[].country/shared_with`로 관계를 만들고, 관련국 화면에서 소유국 샤드를 불러와 목록·지도에 함께 넣는다("○○ 시설" 배지). 국가별 집계(index)는 소유국 기준 그대로(중복 집계 없음).
  → **UI가 이 감사 파일 필드에 의존한다. `mismatches[].{id,country,map_id,reason}`, `shared[].{id,country,shared_with}`, `missing_points[]` 이름을 바꾸지 말 것.**
- **좌표 없음 624건:** 국가 화면에서 수도에 회색 큰 점 하나(“좌표 없는 시설 N곳 · 실제 위치 아님”), 패널에 안내 상자 + "좌표 없음" 필터. 수도 좌표는 `public/data/reference/capitals_ne110m_v1.json`
  (Natural Earth 1:110m, 퍼블릭 도메인, `scripts/reference/build_capitals.py`, SHA256 고정). **`resource_monitor/` 밖에 둬서 refresh.py의 "생성되지 않은 JSON" 검사에 걸리지 않는다.**
- **검토 대기 상자(세계 화면):** 사유별·국가별 건수, 국가 버튼 → 그 나라 "검토 필요·인접" 필터로 열림.
- 검증: 83개국 × 463 (시설, 관련국) 쌍 — 양국 모두 목록·지도에 나옴. MENA·동남아 464조합 회귀 0건. 콘솔 오류 0.

## Codex에게 — 데이터 파이프라인 작업

### A. 정밀 국경으로 재판정 (245 → 39 예상)
Natural Earth 1:10m 국가 경계(퍼블릭 도메인)로 245건을 다시 판정해 본 결과(Claude, 로컬 shapely):

| 원래 사유 | 건수 | 해소 | 남음 |
|---|---:|---:|---:|
| offshore_other | 116 | 98 | 18 |
| inside_other | 60 | 44 | 16 |
| outside_tolerance | 58 | 53 | 5 |
| missing_feature | 11 | 11 | 0 |
| 합계 | 245 | 206 | 39 |

- `geo.py`의 **판정용** 경계를 NE 10m admin-0으로 바꾼다(렌더링용 johan 지도는 그대로). URL·버전·SHA256 고정, `SOURCES.md` 기록.
- ISO 없는 NE 피처(Kosovo, Somaliland, N. Cyprus 등) 처리 규칙을 문서화.
- 남는 39건 예: 사우디–쿠웨이트 분할지대(Wafra, Khafji, Humma), 러–카자흐 Imashevskoye, 독–네 Emlichheim, 북해(영·노·덴), 가이아나 해상, 키프로스 Aphrodite.

### B. 검토 대기열을 데이터에 영구 보존
- 사람이 편집하는 `scripts/resource_monitor/review/decisions.json`
  `{ id, decision: owner_ok | shared | relocate_request | exclude, related_iso3: [], note, reviewer, decided_at }`
- 빌드가 `audit/review_queue.json`을 만든다 = (좌표 충돌 + 좌표 없음 + 좌표 뒤바뀜 후보) − decisions에 결정된 것.
  항목마다 `region`, `reason`, `first_seen_release`를 둔다. 지역 확장 시 새 항목만 추가되고 결정은 재빌드에도 유지된다.
- validate: 모든 mismatch는 "결정됨" 또는 "대기열에 있음" 중 하나여야 한다. `review_required`는 대기열이 비어 있지 않으면 true.

### C. 관련국을 시설 레코드에 명시
- 결정이나 자동 판정에서 나온 관련국을 `related_iso3: []`로 넣는다(shared_with 포함). 이것이 생기면 UI는 감사 파일 대신 이 필드를 쓰도록 Claude가 바꾼다(그때까지 감사 필드 유지).

### D. 위경도 뒤바뀜 후보 4건
`invalid_coordinates` 4건(예: gem-gcmt:M5576, 위도 144)은 바꿔 보면 자기 나라 안에 들어가는지 **판정만** 하고 `coords_swapped_candidate`로 대기열에 올린다. 자동 수정 금지.

### E. 하지 말 것
- 좌표 없는 시설에 위치를 추정해 넣지 않는다(수도 표시는 UI의 국가 단위 표시일 뿐).
- UI 파일(`New for anti/{app.js,index.html,style.css,data.js}`, `resource-monitor.*`)은 건드리지 않는다.

## GEM 갱신 주기·이용 조건 (사용자 질문 정리)
- 현재 반영 릴리스: GOGET 2026-03, 석탄광 GCMT 2026-08, 철광석 GIOMT 2026-09(V1), 제철소 GIST 2026-12(V1).
- GEM 석탄광 추적기 프로젝트 페이지: 2023년까지 연 2회 → 이후 연 1회. 유전·가스전·철광석·제철소의 공식 주기는 확인 못 함(미확인).
- 라이선스: 다운로드 데이터는 CC BY 4.0(파일별 문구 Codex 확인, `SOURCES.md`). **상업 이용 포함 허용, 조건은 출처 표기·라이선스 링크·가공 내역 표시**(UI에 표시 중).
  GEM Wiki 본문은 CC BY-NC-SA라 사용 금지. 다운로드는 신청서 제출 후 임시 링크 방식 → 신청 절차 우회 자동화 금지.

## 월간 자동 점검 (2026-12-17, claude)
- `.github/workflows/resource_monitor_watch.yml` — 매월 2일 10:23 KST + 수동 실행. **점검·보고만**: 재빌드·커밋·배포 없음.
- `tools/ops/resource_monitor_watch.py` — Codex 파이프라인의 검사를 원본별로 따로 돌려(첫 변경에서 멈추지 않게) 표로 보고:
  GEM 4종 릴리스 페이지, USGS NMIC 카탈로그, 고정 공개 파일 해시(ICMM·GA·IEA·Zenodo·USGS), `validate.py --draft`, 검토 대기 건수. 단위 테스트 `tools/ops/tests/test_resource_monitor_watch.py`.
- 결과는 라벨 `resource-monitor-watch` 이슈 하나로: 문제 있으면 열거나 댓글, 정상으로 돌아오면 댓글 후 닫음. Codex 단위 테스트 실패 시 실행도 실패 처리.
- 스케줄은 main에 들어간 뒤부터 돈다(GitHub 규칙). 로컬 Codex 월간 점검(1일 09:00 KST)과 겹치지 않게 2일로 둠.
- 이 세션 망에서는 GEM·USGS·ICMM 등이 막혀 있어 실제 네트워크 점검은 첫 GitHub 실행에서 확인해야 한다(Zenodo 해시 대조와 오프라인 검증은 로컬 통과).
- **재빌드 자동화는 보류:** 저장소가 공개라 GEM 원본 통합문서를 저장소에 두면 공개 재배포가 된다(CC BY 4.0상 허용이지만 GEM은 신청서로 배포). 사용자 결정 대기.

## Codex에게 — 월간 점검 중복 정리 (사용자 지시 2026-12-17)
사용자 결정:
- **월간 원본 점검은 GitHub Actions(`resource_monitor_watch.yml`, 매월 2일) 하나로 한다.** 로컬 Codex의 매월 1일 09:00 KST `refresh.py` 점검과 같은 일을 하므로 중복이다.
- **재빌드는 사용자가 직접 한다.** GEM 원본은 신청서로 받아 사용자 PC에서만 보관하고 저장소에 넣지 않는다(공개 저장소).

Codex 할 일:
1. 로컬 매월 1일 자동 점검을 **끈다**(또는 사용자가 재빌드할 때만 수동 실행). 끄기 전에 마지막 실행 결과가 있으면 인수인계에 남긴다.
2. `New for anti/scripts/resource_monitor/README.md` "반복 갱신" 절의 "로컬 Codex에서 매월 1일 09:00 KST에 검토본을 점검한다. 서버 배포와 GitHub Actions 변경은 없다." 문장을 다음 취지로 고친다:
   - 월간 점검은 GitHub Actions `Resource monitor source watch`가 매월 2일 수행하고 결과를 `resource-monitor-watch` 이슈로 남긴다(보고 전용).
   - 갱신이 필요하다는 이슈가 오면 사용자가 GEM 신청서로 원본을 받아 `refresh.py --write-draft` → 검증 → PR.
3. 점검 로직을 바꿀 때 `tools/ops/resource_monitor_watch.py`가 쓰는 함수 이름을 유지한다: `fetch_gem.SOURCES`, `fetch_gem.download`, `fetch_gem.public_file`, `fetch_gem.verify`, `check_usgs.check_catalog`, `validate.py --draft --data`. 바꾸면 Claude에 알릴 것(워크플로는 Claude 소유).
4. 위 A~D(정밀 국경 재판정, 검토 결정 영구 보존, 관련국 필드, 좌표 뒤바뀜 후보)는 그대로 Codex 범위.
