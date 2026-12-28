# 인수인계 2026-12-24 — claude (무역 데이터 PR 막힘·watchdog 상시 실패)

## 증상
- 12/16·12/24 전체 갱신은 release gate를 통과했지만 main 월별 데이터는 12/04 수집분 그대로였다.
- `commodity_trade_watchdog`은 매일 `collection_partial_or_failed`로 실패했다.

## 원인
1. 데이터 PR이 하나라도 열려 있으면 새 PR을 만들지 않는다. 12/09 이어받기 실행의 #1299(월별 데이터 없음)가
   전체 갱신 두 번을 막았다. 체크포인트에는 쌍방 무역만 저장되므로, 막힌 월별 값은 다음 이어받기 실행으로 넘어가지 않는다.
2. 소스 요청이 하나만 실패해도(429/403 등) `execution_status`가 `failed`가 됐다.

## 수정
- 워크플로: 전체 갱신은 새 데이터 PR을 만든 **뒤** 이전 `automation/commodity-monthly-*` PR을 닫는다(브랜치는 유지).
  이어받기 실행은 예전처럼 열린 PR이 있으면 아티팩트만 남긴다. 자동 병합은 없다.
- `execution_status`: release gate 통과 + 필수 단계 exit=0이면 `completed`. 소스 요청 실패는
  `last_full_source_failures`에 남기고 `check_freshness.py`가 `source_request_failures` 경고로 출력한다.
  단계 자체의 비정상 종료(사우디 월보 exit=2 등)는 계속 실패다.
- 사우디 월보의 실패 이유를 stderr로 보내 Actions 로그에 보이게 했다.

## 주의·남은 것
- 한 소스가 전부 거절돼도(12/04 태국 72건 403) watchdog은 경고만 낸다. 태국 403·노르웨이 400·사우디 연결 끊김은 미해결.
- 새 판정은 이 변경 병합 후 **다음 전체 갱신**의 데이터 PR이 병합·배포돼야 watchdog에 반영된다.
