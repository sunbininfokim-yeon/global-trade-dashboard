# USTR 통상조사 목록·상세 인계

- 작업: 사용자 요청의 조사 박스 → 상세 현황 화면
- checkout: `/Users/yeoninair/Documents/ustr-investigations-20261202`
- branch: `codex/ustr-investigations-20261202`
- base: `841eeba1`; 제출 전 확인한 main `5c7d9e5e`와 이 PR 경로 변경 겹침 없음
- 한일 품목 PR #1176과 독립. 병합·운영 배포는 수행하지 않음.

## 진입·구성

정책 → 미국 → 행정부 → **USTR 통상조사 현황**

- 목록: `/policy/us/executive/investigations`
- 상세: `/policy/us/executive/investigations/<case-id>`
- `New for anti/policy-investigations/catalog.mjs`: 공식 원문 검토 자료
- `New for anti/policy-investigations/view.mjs`, `style.css`: 독립 모듈·스타일
- `New for anti/policy.js`: 진입 카드·하위 경로·모듈 로딩·정리 연결

박스에는 쟁점·대상·상태·산업·다음 일정·최근 수록 근거일을 표시한다. 클릭하면 조사 절차와 조치 절차를 나눈 단계, 국가별 현황(과잉생산 사건), 확인 이력, 원문·도켓, 해석 범위를 보여준다. 검색·필터·6개 단위 페이지와 상세에서 목록 복귀 시 조건 유지 지원. 새로고침은 기본 목록 조건으로 시작한다.

## 수록 범위·증거 경계

자료 확인일은 **2026-12-02**다. 코드·화면 검사일 12월 3일로 자료 기준일을 올리지 않았다.

USTR [공식 목록](https://ustr.gov/issue-areas/enforcement/section-301-investigations)의 2024~2026년 개시가 확인된 최근 **9개 사건군**을 수록한다. USTR 모든 사건·청원 전수 서비스가 아니다.

| 구분 | 사건군 |
|---|---|
| 조사·의견수렴·후속확인 5 | 제조업 구조적 과잉생산, 브라질 디지털·통상 관행, 독일 의약품, 베트남 지식재산권, 중국 1단계 합의 이행 |
| 조치·유예 4 | 강제노동 수입금지 제도, 중국 반도체, 니카라과 노동·인권·법치, 중국 해운·물류·조선 |

- `tracking`은 모두 조사가 계속 진행 중이라는 확정 판정이 아니다. 최근 결과를 확인하지 못한 사례를 별도 문구로 노출한다. 중국 1단계 합의의 오래된 공청회 기록으로 현재 상태를 단정하지 않는다.
- 과잉생산의 16개 경제체 개시와 14개 경제체 판정·조치안 발표를 구분한다. 멕시코·노르웨이는 같은 발표에서 판정하지 않은 것으로 구분한다. 한국 조치안은 확정 관세로 계산하지 않는다.
- 조사 판정, 조치안, 최종 조치, 발효, 유예를 분리한다. 원문에 있는 발행일과 발효일이 다르면 각각 표시한다.
- 예정일 경과로 공청회 완료·관세 발효·유예 종료 후 재개를 자동 확정하지 않는다. 미래 일정은 자료 기준일 기준이며 최신 변경은 원문 확인 대상이다.
- USTR·GovInfo 공식 페이지/공고만 연결했다. 대표 상세 근거: 한국 조치안 PDF, 브라질 변경안 PDF, FR 2026-15181·2025-23912·2025-23892, 해운 추가 유예 공고. 개별 URL은 catalog에 보존한다.
- **수동 검증 스냅샷. 자동 수집·변경 감지·알림은 미연결**이며 화면에도 표시한다. 기존 관세표나 시뮬레이터 계산 입력을 복제·변경하지 않는다.

## 검증

Node 25개 통과:

```sh
node --test scripts/lib/ustr-investigations.test.mjs scripts/lib/ustr-investigations-navigation.test.cjs scripts/lib/country-tariff-navigation.test.cjs scripts/lib/policy-favorites-ui.test.js scripts/lib/policy-search-ui.test.js
```

신규 9개 검증은 공식 출처·상태 근거, 판정/조치 분리, 날짜 경과에 따른 허위 상태 승격 방지, 검색/페이지/이스케이프, 이벤트 정리, 필터 유지, URL 복원, API 실패 시 독립 진입을 포함한다. 나머지 16개는 기존 정책 검색·즐겨찾기·시뮬레이터 탐색 회귀검사다.

소유권 규칙 단위검사 16개, 변경 JS 3개 구문 검사, `git diff --check` 통과. 공유 style.css/index.html/app.js/Worker/워크플로 변경 없음.

실제 앱 내 브라우저에서 loopback preview로 확인:

- 행정부의 새 진입 카드 → 목록 → 상세 이동
- 상세 직접 URL·새로고침·브라우저 뒤로가기
- 상태 필터, `반도체` 검색 2건, 전체 9건의 2페이지
- 전체/검색 조건을 유지한 상세 → 목록 복귀
- 데스크톱 1440×960 및 좁은 화면의 목록/상세; 좁은 화면은 브라우저 배율 때문에 실제 CSS 너비 약 257px에서 측정했으며 가로 넘침 없음. 임시 viewport override는 해제함.
- 콘솔 error 없음

preview는 `scripts/trade_policy/preview_ustr_investigations.py --port 8790`으로 실행한다. 정책 모듈 실제 파일을 사용하되 기관·법안 overview만 빈 fixture다. Supabase나 운영 데이터 검증, 전체 앱 배포 스모크를 대신하지 않는다.

## 후속

공식 자료 자동 갱신, 청원/과거 사건 범위 확대, 검토 후 상태 반영 절차는 별도 작업이다. 현재 PR은 검토 가능한 목록·상세 구현이며 자동 감시 서비스 완료로 소개하지 않는다. 운영 병합 후 실제 사이트에서 자산 로딩·진입 경로를 확인해야 한다.
