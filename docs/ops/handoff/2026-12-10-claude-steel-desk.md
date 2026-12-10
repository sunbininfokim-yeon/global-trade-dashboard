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
