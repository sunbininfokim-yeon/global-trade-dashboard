# 인수인계 2026-12-08 — codex-lda-api-pagination

## 2026-12-08 — codex-lda-api-pagination

### Goal / summary
LDA 공식 API의 무필터 2페이지 HTTP 400을 실제 응답으로 확인했다. 게시일 범위와 신고 연도를 사용해 각각 50행의 실제 API 응답을 정규화했다. 등록 화면도 다시 열렸으며 익명 API 연결이 동작한다.

### Meta
- branch: `codex/lda-api-pagination-20261208`
- head: `38f65820f`

### Files (working tree at handoff time)
```
scripts/lobbying/README.md
scripts/lobbying/core.py
scripts/lobbying/structure.mjs
scripts/lobbying/sync.py
scripts/lobbying/tests/structure.test.mjs
scripts/lobbying/tests/test_core.py
docs/ops/handoff/2026-12-08-codex-lda-api-pagination.md
```

### Not done / risks
200만 건 전체 수집 및 구조화 완료와 분리한다. 2021-02-14까지 신고서 전체의 기관을 이슈 단위 연결에서 제외하며 원문 JSON에는 그 값을 보존한다.

### Next
병합 후 `source=lda` 운영 수집과 `/api/us/lobbying/coverage`에서 기존 25건을 넘어 저장되는지 확인한다.

### Commands
```bash
./tools/ops/status.sh
git push -u origin codex/lda-api-pagination-20261208
```

---
