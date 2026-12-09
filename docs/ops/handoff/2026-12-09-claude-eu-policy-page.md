# 인수인계 2026-12-09 — claude: 정책 › EU 화면 연결

## 요약

사용자 요청("정책에 미국·인도네시아만 있는데 EU도 구현해줘")에 따라, Codex가 만든
EU 품목별 규제 시범 화면(`docs/prototypes/eu-trade-regulations/`, 2026-12-01 검토 기준)을
사이트에 연결했다. 정책 메뉴가 미국 · **EU(beta)** · 인도네시아 순서가 된다.

## 바뀐 것

| 파일 | 내용 |
| --- | --- |
| `New for anti/eu-policy/` (신규) | 프로토타입 5개 파일 사본. 아래 "프로토타입과 다른 점"만 손봄 |
| `New for anti/index.html` | 정책 드롭다운에 `<a href="/policy/eu">EU beta</a>` 추가 (미국과 인도네시아 사이) |
| `_worker.js` | `/policy/eu` → `eu-policy/` 서빙, `/policy/eu/`·`/eu-policy*` → 301. 인도네시아와 같은 방식 |
| `wrangler.jsonc` | `run_worker_first`에 위 경로 추가 (없으면 SPA 폴백이 메인 화면을 돌려준다) |

`site-nav.js`는 메인 `index.html`의 메뉴를 읽어 오므로 수정하지 않았다. 새 항목은 자동으로 뜨고,
현재 경로(`/policy/eu`)와 같은 항목에 `active`가 붙는다.

## 프로토타입과 다른 점 (`eu-policy/` 사본만)

- 자산 경로를 절대경로(`/eu-policy/...`)로 바꿈 — 워커가 `/policy/eu`로 내주기 때문에 상대경로는 깨진다.
- 메인 사이트 상단 메뉴(`site-nav`)와 `auth-config.js` 추가. 메뉴를 못 읽으면 로고만 있는 대체 헤더를 보인다
  (`eu.css` 끝에 그 스타일 추가).
- 지역 탭의 `https://chokemonitor.com/policy/...` 절대주소를 `/policy/us`, `/policy/indonesia`로 바꿈.
- 머리말 "유럽연합 · 로컬 검토판"을 "유럽연합 · beta"로 바꿈.
- **법규 내용·계산 로직·출처 링크는 손대지 않았다** (`products.js`, `regulations.js`, `eu.js` 본문 동일).

## 확인한 것 / 못 한 것

- 확인: 파일을 디스크에서 직접 내주는 Playwright로 `/policy/eu` 형태 경로를 열어 데스크톱(1440)·모바일(390)
  모두 콘솔 오류 0건, 가로 넘침 없음, 상단 메뉴 교체·`EU` 항목 active, 거래 예시(SAP)와 규제 칩(CBAM) 동작 확인.
- **못 함: 실제 워커 라우팅.** `_worker.js`·`wrangler.jsonc` 변경은 인도네시아 블록을 그대로 따른 것이나
  `wrangler dev`나 배포 환경에서 돌려 보지 않았다. 병합 후 `/policy/eu`, `/policy/eu/`(301), `/eu-policy/`(301)를 확인할 것.
- **못 함: 법규 내용 검증.** 규제 판단·세율·날짜는 Codex 검토 그대로이며 Claude는 공식 자료와 다시 대조하지 않았다.
  (이 세션에서 공식 사이트 접근도 불가했다.) 화면 머리말은 "검토 기준 2026.12.01"을 그대로 둔다.
- `_worker.js` 문법 검사(`node --check`)는 도구 정책 때문에 실행하지 못했다. 변경은 기존 인도네시아 블록의 복제다.

## Codex에게 남은 일

1. **정본 위치 결정.** `docs/prototypes/eu-trade-regulations/`는 그대로 남겼다. 이후 수정은
   `New for anti/eu-policy/`에 직접 하거나, 프로토타입을 고친 뒤 사본에 다시 복사하되
   위 "다른 점" 4가지를 유지해야 한다. 두 곳이 어긋나지 않게 한 곳을 정본으로 정할 것.
2. 법규 내용 갱신(검토 기준일 2026-12-01 이후 변경분)은 Codex 담당. UI 껍데기(메뉴·라우트)는 Claude 담당.
3. beta 표기를 걷을 시점은 사용자와 정할 것.
