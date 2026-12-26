# 인수인계 2026-12-26 — codex-europe-energy

## 2026-12-26 — codex-europe-energy

### Goal / summary
유럽 산업 규제 화면과 EU 출판국 통합본 날짜 조회 모듈. /policy/eu#eu/energy, #de/steel 등 5개 관할 × 6개 섹터. #fuel, #steel 등 기존 링크 유지. 원문 저장 없이 EU 통합본 일자만 조회하고 국가별 공식 페이지로 이동. 계산식과 적용 판정은 별도 검토 대상.

### Meta
- branch: `codex/europe-energy-regulations`
- head: `850b79327`

### Files (working tree at handoff time)
```
"New for anti/eu-policy/eu.css"
"New for anti/eu-policy/eu.js"
"New for anti/eu-policy/index.html"
"New for anti/eu-policy/products.js"
"New for anti/eu-policy/regulations.js"
"New for anti/eu-policy/directory.mjs"
"New for anti/eu-policy/laws.mjs"
docs/ops/handoff/2026-12-26-codex-europe-energy.md
scripts/europe_policy/
```

### 통합 전 확인

- 공용 경로는 담당자 통합 또는 이번 작업의 범위 승인 대기 중이다. 소유권 규칙은 수정하지 않았다.
- 공용 메뉴 `New for anti/index.html`에서 `/policy/eu` 문구를 유럽으로 바꾸고, `_worker.js`에서 아래 모듈을 가져와 URL 파싱 직후 분기한다. 기존 `/api/*` 경로로 동작한다.

```js
import { europeanVersions } from './scripts/europe_policy/versions.mjs';
// fetch(request, env, ctx) 안에서
if (url.pathname === '/api/europe/law-versions') return europeanVersions(request);
```

- 공용 연결을 포함한 별도 조립본에서 EU 출판국의 9개 통합본 일자를 확인했다. Chrome 1440px·390px에서 30개 조합, 품목 판정과 조회 실패 시 원문 유지까지 검증했다. 프랑스 Légifrance는 자동 접속에 403을 반환해 검색 색인에서 조문을 대조했다.
- `node --test scripts/europe_policy/europe.test.mjs scripts/lib/policy-worker.test.js` 23건 통과.
- 연결 전에는 EU 통합본 자동 조회를 사용할 수 없다. 통합 후 운영에서 `/api/europe/law-versions`와 `/policy/eu#eu/metals`를 확인한다.

### 신규 법령과 세율 조회 추가

동일한 Worker 연결을 사용한다. feed=recent는 최근 30일 문서일 기준 영문 제목으로 EU 규정·지침·결정 후보를 분류한다(최대 150건). 법적 적용 여부를 자동 확정하지 않는다. feed=cbam은 EU 집행위의 2026년 분기별 가격을 읽고 실패 시 기존 공표값임을 표시한다. feed=taric&code=10자리로 한국산의 일반·특혜 종가세를 확인한다. 단일 세율이 확인될 때만 선택할 수 있다. SAP는 C766의 송장 조건과 C999를 함께 확인해야 계산한다. 국가별 신규 수집과 2027년 주간 가격은 범위 밖이다.

Node 27건 통과. 별도 조립본에서 실제 응답으로 법령 후보 7건, CBAM 3개 분기, 무연탄·알루미늄·SAP 관세를 조회하고 1440px·390px에서 계산과 입력 초기화를 확인했다.
