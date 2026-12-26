# 2026-12-26 claude: 첫 화면 시작 오류 수정

- 증상: 가끔 첫 화면에서 지도와 "오늘 신호"가 나오지 않음. 새로 고치면 정상.
- 원인: data.js 의 `MacroData` 가 app.js 보다 먼저 도착하면 app.js 앞부분의 `initApp()` 호출이 아직 초기화되지 않은 `signalEls` 를 읽어 스크립트 전체가 중단됨.
- 수정: 시작 호출을 `setView(initialView)` 직전으로 이동. 회귀 테스트 `tests/app-startup/early-macro.test.mjs`.
