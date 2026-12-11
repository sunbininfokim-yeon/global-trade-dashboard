# 철강 데스크 (원자재 › 철강) — 2026-12-10 · Claude

- 브랜치: `claude/steel-products` (origin/main `dffdcdfa` 기준)
- 사용자 요청: 철강 전문 상사용. 열연~스테인리스 제품, 거래 방향 셋 다(수입·수출·삼국간),
  가격·조달 검색·통상규제·지도 전부, 원자재 메뉴에 「철강」 묶음, 철강 수요 RSS 보고서.

## 품목 계약

| 화면 키 | HS | 비고 |
|---|---|---|
| `steel` (철강 종합) | 72 (장 전체) | 선철·합금철·고철 포함. 아래 제품 합계가 아님. 단가 카드 없음 |
| `steel_hrc` 열연(코일) | 720810, 720825~720839 | 코일만. 절단 후판은 `steel_plate`, 얇은 절단 시트(720840/53/54/90)는 제외 |
| `steel_crc` 냉연 | 7209 | |
| `steel_coated` 도금·컬러 | 7210 | |
| `steel_plate` 후판 | 720851, 720852 | 비코일 4.75mm 이상 |
| `steel_long` 철근·선재 | 7213, 7214 | 철근 = 721420 |
| `steel_pipe` 강관 | 7304, 7305, 7306 | |
| `steel_stainless` 스테인리스 판재 | 7219, 7220 | 반제품·봉형강 제외 |
| `steel_semi` 슬래브·빌릿 | 7207 | |
| `steel_scrap` 철스크랩 | 7204 | 고철. 사용자가 "고철 해야 해?"라고 물어서 넣음 (전기로 원료, 한국 수입 품목) |

철광석·망간·크롬은 금속·광물 열에서 철강 열로 **메뉴 위치만** 옮겼다 (화면은 그대로).

## 바뀐 것

- `New for anti/data.js` — 분류(exact alias), Comtrade 바구니, 화면 항목(`hsNote`, `totalVolume: "—"`, 허구 수치 없음). `?v=31`.
- `New for anti/index.html` — 철강 열 메뉴, `steel.js?v=1`, trade.js/style.css 캐시 버전.
- `New for anti/steel.js` (신규) — 세계 화면: 통관 단가(USD/t, 시세 카드 바로 아래) → 순위 → 조달·판로 빠른 검색 → 통상규제(미국 반덤핑 카탈로그 + 규제 소식) → 철강 수요·시황 보고서. 국가 화면: 그 나라 수출·수입 상대국별 통관 단가.
  - 단가 = 신고 금액 ÷ 순중량, 한 제품의 HS 줄끼리만 톤을 더함. FOB/CIF 혼재·강종 미구분이라고 카드에 명시.
  - 반덤핑: `policy-simulator/antidumping-catalog.mjs`를 동적 import. 현재 예치 = 최신 final(발효일 있음), 그 뒤 예비결과는 "예치 미적용". 열연·후판 → A-580-883, 강관 → A-580-897.
- `New for anti/trade.js` — `window.SteelDesk?.render()` 두 줄 (세계 패널·국가 포커스).
- `New for anti/style.css` — 철강 화면 모바일(≤720px) 레이아웃 (광석 화면과 같은 규칙).
- `_worker.js` — `FUTURES.steel_hrc`/`steel` = HRC=F (미국 중서부 내수, 숏톤 — 아시아·수출가 아님 표시). 나머지 제품은 `FUTURES_UNPRICED` 사유.
- `New for anti/sitemap.xml` — 철강 10개 주소.
- 보고서 파이프라인 (`scripts/commodity_reports/config`):
  - `commodities.json` 끝에 철강 10키 (기존 창 우선순위 유지 — 기사당 3창 상한). 'HRC'/'CRC'/bare 'steel'은 context_aliases (UN HRC 등 오탐 방지). 'semis'·'scrap metal' 제외.
  - `series_catalog.json` — WORLDSTEEL_CRUDE_STEEL에 `steel` 추가, WORLDSTEEL_SRO(단기 수요 전망) 신설.
  - `sources.json` — Google News 경유 4개 (`gn_steel_market`, `gn_steel_products`, `gn_steel_remedy`, `gn_steel_korea`(한국어)). 기존 아프리카 광물 gn_* 와 같은 형식.

## 검증

- Python `scripts/commodity_reports`: 136 OK (철강 태깅 5개 신규).
- Node `tests/comtrade/*.test.mjs`: 77 pass (신규 `steel.test.mjs` 7개).
- Chromium(로컬, **가상 Comtrade·보고서·선물 응답**, 빈 GeoJSON): 1440 / 390 폭, 세계·국가 포커스, pageerror 0(외부 Supabase 미로드 오류 제외), 가로 스크롤 없음. 반덤핑 카드는 실제 카탈로그 값.
- **확인 못 함**: 이 세션 네트워크가 Comtrade·Yahoo·Google News·worldsteel을 막아 실데이터 미확인. `_worker.js`는 세션 보안 훅 때문에 `node --check`를 못 돌렸다(객체 항목 추가뿐, 수정은 Edit 2건).

## 남은 TODO / 배포 후 확인

1. 병합·배포 후 `/steel_hrc` 등에서 Comtrade 첫 로딩(콜드 캐시) 시간과 노선 수 확인. HS6 8줄 바구니(열연)가 Comtrade 행 수 한도에 걸리는지.
2. 다음 보고서 빌드(4시간 주기)에서 gn_steel_* 4개 피드 상태(`feed_status`)와 철강 창 건수 확인.
3. 공식 협회 피드(EUROFER·AISI·한국철강협회·SEAISI·JISF)는 Actions `tools/ops/feed_probe.py`로 확인 후 추가.
4. 월별 국가 카드: `scripts/commodity_trade` 월별 파이프라인(`priority_universe.py`, `hs_match.py`, `trade-monthly.js MONTHLY_ID`)에 철강 품목 미등록 — 호출 상한 협의 후 별도 PR.
5. 워커 연간 선행 캐시 목록(HS 캐시 TTL 표)에 철강 HS 미등록 (망간 선례와 같이 요청 시 캐시). 기간 승격 조건에 영향 주지 않으려고 일부러 뺐다.
6. 무료 가격 보강 후보: FRED 생산자물가(WPU1017 철강 제품, WPU1012 고철) 월간 — 수집 스크립트 + 정적 JSON 필요.

---

# 2차 (같은 날, 브랜치 `claude/steel-desk-2`) — 세계 통상규제 표·도착가 계산기·협회 보고서·국가별 조강 생산

사용자 요청: "5번 세계통상표, 도착가 계산기, 공식협회보고서 추가" + "수출국 통관 단가뿐 아니라 조강생산량 국가별로" + 슬래브·빌릿 명칭 질문(→ 메뉴 「반제품 (슬래브·빌릿)」).

## 검증 수단 — feed probe (Actions)

이 세션은 외부 호스트가 막혀 있어 `tools/ops/feed_probe_targets.json`을 철강 대상으로 바꿔 `claude/**` 푸시로 Actions에서 돌렸다 (로그는 `gh api .../actions/jobs/<id>/logs`로 읽힌다). 결과:
- 운영 스모크(1차 배포): steel.js 서빙, `/api/futures?commodity=steel_hrc` = HRC=F $1,468/숏톤, 냉연 사유 문구, Comtrade 냉연 1,476행·열연 5,123행(2025) 정상.
- 피드 확인: AISI `steel.org/feed/`(RSS), worldstainless `worldstainless.org/feed/`(RSS), 영국 TRA `.atom`. EUROFER·JISF·SEAISI·인도 철강부는 목록 페이지만(추후 html_list), KOSA·CISA는 JS 렌더라 불가, OECD Cloudflare 차단.
- 통상규제 조회처 200: EU 무역방어·세이프가드·CBAM, 한국 무역위, 캐나다 CBSA, 영국 TRA, 호주 ATRC, 베트남 TRAV, WTO. 실패(링크 제외): trade.gov ITA(captcha), CBP 232(404), USITC(403), 인도 DGTR, 멕시코, 브라질, 튀르키예.

## 새 수집기 + 워크플로 `Steel desk data` (`.github/workflows/steel_data.yml`)
- 매주 화 06:17 UTC + 수동 + `claude/steel-*` 푸시(스크립트 변경 시, 그 브랜치에 데이터 커밋). `deploy.yml` workflow_run 목록에 추가.
- `scripts/steel_remedies/build.mjs` → `public/data/steel_trade_measures_v1.json`: Federal Register ITA 공고(steel·stainless·tubular, 2024-01-01~) 제목에서 품목·원산지·AD/CVD·단계 파싱 → 품목×국가×관세 사건별 최신 공고. **세율은 싣지 않음**. 첫 실행 1,463건 → 372건. `portals.json` = probe 통과 조회처 + 제도 3개(232조·EU 세이프가드·CBAM, 수치 없이 설명+원문).
- `scripts/steel_output/build.py` → `public/data/steel_output_v1.json`: worldsteel 월간 발표(최근 13개월) 지역 표·상위 10개국 표 발표값 그대로, (e) 추정 표시. 픽스처 = 2026년 10월 실제 본문.

## 화면 (steel.js v2)
세계 화면 카드 순서: 통관 단가 → 순위 → 조달·판로 검색(AD/CVD 표시를 공고 표 기준으로) → **도착가 계산기** → **국가별 조강 생산** → **세계 통상규제 표** → 확인된 반덤핑 세율·통상규제 소식 → 수요·시황 보고서.
도착가: FOB(노선 통관 단가 자동, 없으면 원산지 평균) + 운임·보험·기본관세·AD/CVD·추가관세·부대비용, 과세가격 미국 FOB/그 외 CIF, 원화 환산. 관세율·운임은 사용자 입력(자료 없음).

## 테스트
- `tests/comtrade/*.test.mjs` + `tests/steel/*.test.mjs`: 86+ pass · `scripts/steel_output/test_build.py` 6 OK · commodity_reports 136 OK.

## TODO
1. EUROFER·JISF·SEAISI·인도 철강부 목록 페이지를 html_list 소스로 (probe의 link_re로 기사 링크 패턴 확인 후).
2. 한국 무역위원회 판정 목록 수집(사이트 200 확인, 목록 구조 probe 필요) → 세계 통상규제 표에 한국 사건 추가. EU는 집행위 trade-defence 뉴스 목록으로 같은 방식.
3. 운임 자료(벌크선 운임 지수) 연결 시 도착가 계산기 운임 기본값.
4. 국가 화면 월별 수출입(월별 파이프라인 등록, 호출 상한 협의).

---

# 3차 (브랜치 `claude/steel-desk-4`) — 남은 기능

- **EU 통상규제**: feed probe가 EU 집행위 통상총국 뉴스 페이지에서 공식 RSS(`node/2/rss_en`, 30건)를 찾았다 → 소스 `eu_dg_trade_news` (철강 창 한정). EU 반덤핑·세이프가드 결정이 품목 창과 통상규제 소식으로 들어온다 (예: 2026-11-16 냉연 반덤핑 → steel_crc).
- **EUROFER**: RSS 없음 → `html_list` 2개 (보도자료, 간행물: 분기 Economic and steel market outlook). 링크 문구가 'Learn More'/'Access'라 제목은 URL 슬러그. 시리즈 `EUROFER_OUTLOOK`.
- **안 된 것과 이유**
  - 한국 무역위원회·EU TRON 판정 목록: 목록이 자바스크립트로만 그려짐(정적 HTML에 기사 링크 없음). 브라우저 렌더링 수집기가 필요 — 별도 작업.
  - SEAISI 뉴스룸: 목록에 페이지 번호만. 인도 철강부: 링크 문구가 PIB 주소 그 자체. JISF: 통계 표 페이지. 한국철강협회·CISA: JS 렌더.
  - 도착가 계산기 운임 기본값: 무료 공개 벌크 운임 지수 자료가 저장소에 없음.
  - 국가 화면 월별 수출입: 월별 수집기(`scripts/commodity_trade`)는 Codex 담당 → TASKS `STEEL-MONTHLY-20261210` 요청 행.

---

# 4차 (2026-12-11, 같은 브랜치) — 도착가 축소 · JS 렌더 사이트 수집 엔진

사용자: "도착가 계산기는 줄이자 / 자바스크립트로 되어 있는 거는 못 해? 엔진 만들어서 돌리면 되잖아".

- **도착가 계산기 축소**: 관세 합계 1칸(기본+AD/CVD+232), 보험 칸 제거(부대비용에 포함), 3열 입력, 결과 1줄 + 접은 계산 내역. 약 700px → 230px.
- **엔진 = feed_probe 렌더 모드 + 전용 수집기**
  - `tools/ops/feed_probe.py`: 렌더 시 페이지의 XHR/fetch 호출 기록, `render_js`(렌더 후 JS 실행·클릭), `post`(폼 POST) 옵션. 이걸로 각 사이트의 내부 API/동작을 찾는다.
  - **EU TRON**: 페이지가 부르는 `investigations/api/eucase/list/ongoing` JSON → `steel_remedies/build.mjs` `tronCases()` (진행 중 철강 조사, R번호=재심, SAFE=SG). in-force 목록 API는 없음.
  - **CISA**: `getIndexArticleList`(POST, JSON 속 HTML) → 보고서 수집기 html_list 확장(`post`, `json_field`, `title_attr`, `keep_query`) + 소스 3개. 홈 차트 `enterprisePriceEcharts`(CSPI)·`crudeSteelEcharts` → `scripts/steel_cn/build.py` → `steel_cn_v1.json` (Accept에 `*/*` 없으면 406). 조강 차트는 단위가 응답에 없어 전년비만 표시.
  - **한국 무역위원회**: 메뉴가 `goMenu(id)` → menuMap → 폼 POST라 URL 없음 → `scripts/steel_remedies/ktc.mjs`가 Actions의 Chrome(playwright-core, channel chrome)으로 「무역구제조사 진행」「종결」 클릭 → 표가 뜰 때까지 대기 → 표 영역 안 페이지 번호로 최대 6쪽. 첫 성공 실행: 진행 15행(철강 5), 종결 30행(철강 7). 실패한 주는 이전 스냅샷의 KR 행 유지.
  - 화면: 통상규제 표에 미국/EU/한국 표기, 「중국 철강 지표」 카드(CSPI 수준·전월·전년, 2년 추이, 중점기업 조강 전년비).
- **불가**: 한국철강협회·SEAISI는 렌더해도 빈 페이지(요청 기록에 데이터 API 없음).

---

# 5·6차 (2026-12-11) — 실패 알림 · 중국 주간 가격표 · 무역위 판정 단계 · 월별 국가 수출입 · 일본/브라질 협회

- **실패 알림** `scripts/steel_health/check.py` → `steel_health_v1.json`: 소스 7개(us_fr, eu_tron, kr_ktc, worldsteel, cisa, jisf, aco_brasil) 마지막 성공일. 14일 초과 → 이슈 "[steel-data] 철강 데스크 수집 중단 소스" 생성/코멘트, 회복 시 자동 종료(main에서만). 화면 카드 하단에 수집일.
- **CISA 주간 품목 가격**: 가격 분류(columnId 17b6a9…)의 「八个品种价格及指数」「主要市场价格」은 PNG 표뿐 → 숫자 OCR 안 함, 원본 이미지·날짜·원문 링크만(`weekly_prices`). 본문 API `viewArticleById`(POST).
- **무역위 판정 단계**: 보도자료 상세에도 세율 없음(첨부 HWP/PDF). 홈 보도자료·입법예고 제목 → `decisionNotices()` → 사건 이력(`attachNotices`). 표 행 툴팁에 이력.
- **월별 국가 수출입**: priority_universe에 철강 9품목(HS 한 줄씩, `bilateral: False`). Preview는 보고국×월×방향 1요청에 모든 HS → 호출 불변. 캐시 키(HS 목록 digest)가 바뀌어 기존 월도 한 번 다시 받음(일일 상한 안에서 며칠). 데이터는 `Monthly commodity trade update` PR(사람 검토) 병합 후 화면에.
- **일본·브라질** `scripts/steel_assoc/build.py` → `steel_assoc_v1.json`: JISF `production_monthly.xls`(최신 월만, 이력은 우리가 누적 24개월), Aço Brasil `Performance-Mensal_YYYY.MM.xls`(2013~ 월별, 13개월 보관). xlrd 2.0.1. 픽스처는 2026-10 실제 행.

---

# 7차 (2026-12-11, `claude/steel-stainless`) — 세계스테인리스협회 분기 생산

- `scripts/steel_stainless/build.py` → `steel_stainless_v1.json`: worldstainless RSS(`/feed/`)에서 제목에 "melt shop production"이 든 최신 보도자료 → 본문의 지역 표(Asia, China, EU, USA, Others, Total · 천 t · 분기/누적 · 전년비) 그대로. 1분기 발표처럼 열이 2개인 형식도 처리. 이전 분기는 기존 출력에서 이어 붙여 최대 8분기.
- 워크플로 단계 `stainless`, 소스 상태 `worldstainless`(14일) 추가 → 소스 8개.
- 화면: 스테인리스 판재 화면에만 「스테인리스 조강 생산」 카드(통관 단가 바로 아래). 추이 스파크라인은 분기 2개 이상 쌓이면 표시.
- 첫 실행: Q3 2026, 세계 16,815천 t(+2.9%), 누적 49,766천 t(+4.2%).
