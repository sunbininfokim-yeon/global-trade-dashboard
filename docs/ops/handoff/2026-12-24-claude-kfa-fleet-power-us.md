# 2026-12-24 — claude — 선대·기단 구성 / 비상장 발전사 / 미국 산업 틀

브랜치 `claude/kfa-fleet-power-us`. **merge·배포는 사용자 "배포" 지시 뒤.**

## 한 일
- `dart_kfa/industry_kpi.py`
  - 해운(50)·항공(51): 선종별/기종별 구성, 용선 형태, 발주·도입 예정. 전력(35): `generation`(설비용량·발전량·이용률·판매단가·연료 매입액).
  - 업종별 버전 `SECTOR_VERSION`/`kpi_version()`: 50·51·35 만 8, 나머지 7 → 전체 2,602곳을 다시 읽지 않는다.
  - 버그 수정: 머리글이 과거→최근 순서인 표를 거꾸로 읽던 것(`_period_years`). 가격·물량·수출·매출 표 공통.
- `tools/ops/build_kfa_operating_assets.py` (새) → `kfa_pecr/operating_assets_v1.json`: 전력거래소 EPSIS 중앙급전 발전기, 항공포털 항공기 대수,
  비상장 수집 대상(위 발전사 + 한국전력공사 사업보고서의 종속·관계기업). 이름을 코드에 적지 않는다. 주간 작업(`kfa_affiliates_weekly`)이 갱신.
- `build_kfa_pecr_snapshots.py`: 위 대상을 매일 작업에 포함, 감사보고서만 내는 곳은 30일마다. 사업보고서는 내지만 OpenDART 재무 API 에 없는
  회사(한수원·발전 5사)는 사업보고서 본문의 연결재무제표를 읽는다(`annual_body`).
- `audit_fs.py`: 주주 표 리더(지분율 합 97~101% 일 때만), 'l. 매출액' 로마자 번호.
- `dart_kfa/sec_industry.py` (새): 10-K companyfacts 로 산업별 틀. `build_kfa_sec_snapshots.py --industry-only` 로 기존 us_ 스냅샷만 갱신.
- 화면: `calculator.js` 카드·구성 막대·검색 별칭('한수원', '발전사', '한전 계열').

## 검증
- 한전 사업보고서 종속기업 표의 별도 자산·매출 = 본문에서 읽은 별도 재무제표 (한수원·발전 5사 일치). SEC 매출 21곳 = 기존 엔진 값.

## 남은 것
- `SEC_USER_AGENT` 시크릿 미등록 → `kfa_sec_snapshots_daily` 가 www.sec.gov 403 으로 계속 실패. 사용자가 등록해야 한다. 우회하지 않았다.
- 기간 순서 버그는 업종 35·50·51 만 바로 다시 읽힌다. 다른 업종은 새 사업보고서 때 또는 `VERSION` 을 올릴 때.
- 정기보고서 발전사 중 전체 스냅샷이 없는 곳은 배포 뒤 매일 작업이 채운다. 한전KDN 등은 DART 에 읽을 감사보고서가 없다.
- 톤수(DWT/TEU)·사선/용선 구분은 대부분 공시 표에 없다. 화면에 '못 찾은 것'으로 적는다.

## 추가 (같은 날)
- 중앙급전 목록에 없는 비상장 발전사 11곳의 설비용량: EPSIS 비중앙급전 발전기(scope=small) 10곳, 감사보고서 본문 '설비용량 N MW'(scope=audit) 현대그린파워 800MW.
- 선박 톤수·사선/용선 보강은 사용자 지시로 보류.
- `app.js` 초기화 순서 오류(매크로 자료가 먼저 준비되면 `signalEls` TDZ 로 멈춤)를 발견, 별도 작업으로 넘김. 이 PR 은 app.js 를 건드리지 않는다.
