# 2026-12-03 · Claude · 미국 → 대만 장 전 방향 예측 v1

## 한 일
- PR #1210 (브랜치 `claude/tw-preopen-f3c251`, 미병합 — 사용자 "배포" 대기)
- 엔진 `New for anti/scripts/market_microstructure/us_to_tw_preopen.py`, 발행기 `publish_tw_preopen.py`,
  동결 모델 `models/shadow/us_tw_preopen_20260930_v1.json` (model_id 2c087bb9…, 2026-09-30까지 학습),
  TWSE 휴장표 스냅샷 `config/twse_holidays.json`, 테스트 `tests/test_tw_preopen.py`(10개 통과), 문서 `TW_PREOPEN.md`
- 공개 JSON `tw_direction_v1.json`, `tw_direction_history_v1.json` (스키마: TW_PREOPEN.md)
- 화면: 금융 › 매크로 모니터 › 지도에서 대만 클릭 → 국가 패널 맨 위(헤더 바로 아래, 지표 탭 위)에 `미국 → 대만` 블록 두 개(카드, 예측 vs 실제). 사용자 지시(2026-12-03)로 시장 미시구조 탭에서 옮김 — 그 탭은 main과 같다.
  그리는 코드는 `market-microstructure.js`의 `window.TwDirection`(load/html), `macro.js`의 `mmOpenCountry`가 TWN일 때만 JSON 두 개를 지연 로드, 스타일 `.mm-tw-dir`(style.css 끝).
- 워크플로 `.github/workflows/tw_direction_preopen.yml` (dispatch + 04:20/04:50 KST 대체 cron + 16:00 KST 채점)
- 예약 작업 `tw-preopen-daily-0705` (평일 07:05 KST, jitter로 실제 07:13 전후). 워크플로 dispatch → 실패 시 로컬 실행 후 PR 갱신/생성, 병합 안 함.

## 숫자 (정직하게)
순차 검증 2016-01~2026-09: 가권 시가 76.9%(늘 상승 58.9%), 종가 67.4%(55.5%); TSMC 시가 77.3%(54.9%), 종가 70.7%(53.5%).
동결 뒤 재생 10/1~12/2(사전 예측 아님): 가권 시가 33/42·종가 27/42, TSMC 시가 31/39·종가 26/38.
가권 시가는 30~70% 구간 과신(6~7%p). 하락 포착 약함(가권 시가 57%). 실시간 기록은 아직 0건.

## 남은 일
- PR #1210 병합 전까지 워크플로가 main에 없어 dispatch 불가 → 예약 작업이 로컬 실행 결과를 PR #1210 브랜치에 커밋한다. 병합 뒤엔 워크플로가 main에 직접 커밋.
- 12/4(금)이 첫 실시간 대상. 07:13 실행 결과 확인 필요.
- 브라우저 미리보기는 원격 승인 부재로 못 함. 매크로 패널은 `/api/macro-monitor` 워커가 있어야 열려 로컬 정적 서버로는 확인 불가 → Node에서 `mmOverlay()`를 TWN/JPN으로 렌더링해 확인(TWN만 탭 위에 블록, JPN은 없음). 병합 전 배포 미리보기에서 화면 확인 권장.
- 예약 작업 권한 모드가 저장되지 않음(원격 세션에서 생성) → 앱에서 작업 편집으로 모드 지정 또는 "Run now"로 도구 사전 승인 필요할 수 있음.
- 미디어텍·훙하이는 '참고' 접힘 표에만. 실시간 1~2개월 뒤 주 카드 승격 재검토.
- Cloudflare Worker cron(한국판처럼) 연결은 안 함 — 필요하면 `_worker.js` 별도 PR.

## 2026-12-04 추가 (PR #1234, 미병합)
- #1210은 12/3 병합됨. 그런데 워크플로 커밋 단계가 `data/forecasts/tw_direction` 없을 때 exit 128 → 대만 데이터가 main에 한 번도 커밋 안 됨. #1234에서 수정.
- 12/4 07:05 예약 작업은 13:00 KST에야 실행(맥 잠자기 추정) → 개장 뒤라 설계대로 건너뜀. 실시간 기록 아직 0건.
- 화면: 참고(미디어텍·훙하이) 접힘 표 삭제, 그 자리에 동결 뒤 누적 적중(가권 시가 35/44·종가 27/44, TSMC 33/41·26/40, 전부 재생).
