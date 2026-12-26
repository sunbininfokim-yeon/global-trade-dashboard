# 인수인계 2026-12-26 — claude-cn-export-watch

## 2026-12-26 — claude-cn-export-watch

### Goal / summary
중국 수출통제 자동 감시(watch.py, 매일) + 수출통제 모니터 '미국 vs 중국' 탭 + 재확인 기한 D-30/오래됨 표시. draft PR, 병합·배포는 사용자 지시 대기.

### Meta
- branch: `claude/cn-export-control-watch`
- head: `0fccfb18`

### Files (working tree at handoff time)
```
docs/ops/handoff/2026-12-26-claude-cn-export-watch.md
```

### Not done / risks
_(작성자 보완)_

### Next
_(다음 에이전트/사람 액션)_

### Commands
```bash
./tools/ops/status.sh
git push -u origin claude/cn-export-control-watch
```

---
### 무엇을 했나 (브랜치 `claude/cn-export-control-watch`)

1. **상무부 접속 확인 (Actions 러너, feed_probe 3회)** — 이 세션은 상무부 DNS부터 막혀 있어 러너에서만 확인했다.
   - 상무부 공고 목록 `mofcom.gov.cn/zcfb/blgg/gg/{연도}/index.html`: 200, 링크 60여 개, 제목 옆 날짜.
   - 통제국 `aqygzj.mofcom.gov.cn/`: 일반 요청 연결 재설정, 브라우저 헤더 200. 섹션 index(qdml·zhxx)는 JS라 링크 없음.
   - 관세세칙위(gss.mof.gov.cn 정책문건): 200. 해관총서: 412 차단 → 비활성.
   - `feed_probe.py`에 같은 사이트 순차·`delay`, `headers: browser`, `text`(본문 읽기), `skip` 추가.
   - 발견: 보고서 파이프라인 `cn_mofcom_aqygzj`의 `item_href_re`가 `flzc/gzjgfxwj/`(상무부령·규범성문건)를 놓친다.
     sources.json은 파이프라인 담당 소유라 고치지 않았다 → 담당에게 전달 필요.
2. **감시기** `scripts/export_controls/watch.py` + `watch_sources.json` + `.github/workflows/export_controls_watch.yml`
   (매일 10:41 UTC, 바뀐 날만 `claude/export-controls-watch-record` PR 갱신; claude/ push 시 dry-run).
   카탈로그는 고치지 않고 후보 + `pending_update_draft`만 `watch.json`에 남긴다. 러너 첫 실행: 정상 수집, 후보 0
   (인용됨 11, 감시 시작 전 17).
3. **미·중 카드** `public/data/export_controls/us_china.json` — 사건 34건(원문 확인 32, 목록 제목만 2건 = 「보조 · 원문 확인 전」),
   현행 유예 6건(58호 →2027-01-10, KL 공동안배 →2027-01-10, 301조 예외 →2027-01-09, 59호 →2027-01-27,
   대미 24% 관세 정지·명단 정지는 원문이 "2개월"이라 날짜 미기재). `validate`가 정부 호스트·날짜·대응 순서를 검사.
4. **UI** (`export-controls.js` v15 / `.css` v7, 패치 스크립트 `tools/ops/patches/2026-12-26-us-china-card.py`, 재실행 안전):
   「미국 vs 중국」 탭, 재확인 기한 상자(D-30·오래됨), 행·칩 배지, 감시 상자. 수출통제 모니터 밖에는 붙이지 않았다.
5. 테스트: `test_watch`(13) `test_us_china`(6) 기존 `test_controls`·`test_report`, `tools/ops/tests/test_feed_probe_sites.py`.
   Chromium 스크린샷 확인(CDN은 npm 패키지로 대체 라우팅, 로컬에선 세계 GeoJSON이 막혀 지도는 비어 보임).

### 남은 일

- PR 병합·배포는 사용자 지시 대기. 병합 뒤 `export_controls_watch.yml`이 main에서 매일 돈다(첫 기록 PR 확인).
- 2027-01-10 직전: 58호·KL 후속(재정지·연장) 공고 확인 → 감시기가 「갱신 후보」로 띄우면 원문 읽고
  `chn-rare-earths`의 `review_valid_until`/`verified_at`과 `us_china.json` 갱신. 2027-01-27(59호)도 같다.
- 2개월 정지(관세 24%, 21호 명단, 불가신뢰실체 7호, 상무부령 2025-6호)의 후속 공고 확인.
- 2025년 13·22호(미국 실체 명단)는 본문 미확인 → 원문 읽으면 `primary_text_checked`로.
- 파이프라인 `cn_mofcom_aqygzj` 정규식에 `flzc/(?:[a-z]+/)?art` 반영 요청.
