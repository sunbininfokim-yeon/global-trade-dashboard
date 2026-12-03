# 2026-12-03 · Claude · 미국 → 대만 장 전 방향 예측 v1

## 한 일
- PR #1210 (브랜치 `claude/tw-preopen-f3c251`, 미병합 — 사용자 "배포" 대기)
- 엔진 `New for anti/scripts/market_microstructure/us_to_tw_preopen.py`, 발행기 `publish_tw_preopen.py`,
  동결 모델 `models/shadow/us_tw_preopen_20260930_v1.json` (model_id 2c087bb9…, 2026-09-30까지 학습),
  TWSE 휴장표 스냅샷 `config/twse_holidays.json`, 테스트 `tests/test_tw_preopen.py`(10개 통과), 문서 `TW_PREOPEN.md`
- 공개 JSON `tw_direction_v1.json`, `tw_direction_history_v1.json` (스키마: TW_PREOPEN.md)
- 화면: 시장 미시구조 › 한국 미국 방향성 예측 탭 맨 아래 `미국 → 대만` 섹션 두 개(카드, 예측 vs 실제). 한국 섹션은 손대지 않음.
- 워크플로 `.github/workflows/tw_direction_preopen.yml` (dispatch + 04:20/04:50 KST 대체 cron + 16:00 KST 채점)
- 예약 작업 `tw-preopen-daily-0705` (평일 07:05 KST, jitter로 실제 07:13 전후). 워크플로 dispatch → 실패 시 로컬 실행 후 PR 갱신/생성, 병합 안 함.

## 숫자 (정직하게)
순차 검증 2016-01~2026-09: 가권 시가 76.9%(늘 상승 58.9%), 종가 67.4%(55.5%); TSMC 시가 77.3%(54.9%), 종가 70.7%(53.5%).
동결 뒤 재생 10/1~12/2(사전 예측 아님): 가권 시가 33/42·종가 27/42, TSMC 시가 31/39·종가 26/38.
가권 시가는 30~70% 구간 과신(6~7%p). 하락 포착 약함(가권 시가 57%). 실시간 기록은 아직 0건.

## 남은 일
- PR #1210 병합 전까지 워크플로가 main에 없어 dispatch 불가 → 예약 작업이 로컬 실행 결과를 PR #1210 브랜치에 커밋한다. 병합 뒤엔 워크플로가 main에 직접 커밋.
- 12/4(금)이 첫 실시간 대상. 07:13 실행 결과 확인 필요.
- 브라우저 미리보기는 원격 승인 부재로 못 함(Node 렌더링으로만 확인). 병합 전에 화면 확인 권장.
- 예약 작업 권한 모드가 저장되지 않음(원격 세션에서 생성) → 앱에서 작업 편집으로 모드 지정 또는 "Run now"로 도구 사전 승인 필요할 수 있음.
- 미디어텍·훙하이는 '참고' 접힘 표에만. 실시간 1~2개월 뒤 주 카드 승격 재검토.
- Cloudflare Worker cron(한국판처럼) 연결은 안 함 — 필요하면 `_worker.js` 별도 PR.
