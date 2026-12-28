# 2026-12-23 · claude · 공식 원문과 보도의 구분

**사용자 지시:** 보도는 보조로 쓰고, 원문이 확인되면 공식으로 올린다.

- 수출통제 행에 `pending_update`를 추가했다. 공식 본문은 그대로 두고 그 아래 「보조 · 원문 확인 전」으로 보인다.
  규칙은 `New for anti/scripts/export_controls/README.md`, 검증은 `validate.py`.
- 적용한 행: `idn-coal-single-gate`, `idn-palm-oil`, `idn-ferroalloys-single-gate` (무역부 규칙 36·37·38/2026).
- 조치 데이터 도구(#1438)도 공식 출처가 없으면 공개할 수 없게 했다.

**남은 일**
- 무역부 규칙 36·37·38/2026과 보도자료 원문을 읽고 본문으로 승격한 뒤 `pending_update` 삭제. 세 행의 재검토 기한은 2026-12-31.
- 원문 접속에 `www.kemendag.go.id`, `peraturan.go.id` 허용이 필요하다.
- 전체 앱 화면은 CDN 차단으로 이 세션에서 띄우지 못했다. 실제 렌더 함수와 CSS로 패널만 확인했다.
