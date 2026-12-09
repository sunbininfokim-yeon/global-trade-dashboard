# 인수인계 2026-12-07 — codex-commodity-regulations-view

## 2026-12-07 — codex-commodity-regulations-view

### Goal / summary
기존 수출입 통제 모니터를 일반 원자재 메뉴 32개와 연결. 수출·수입·광물 가공조건·생산규제별 확인 자료, 국가 선택 및 EU 적용, 원문 링크 제공.

### Meta
- branch: `codex/commodity-regulations-view-20261207`
- head: `a69c971a8`

### Files (working tree at handoff time)
```
"New for anti/export-controls.css"
"New for anti/export-controls.js"
"New for anti/public/data/export_controls/trade_scope.json"
scripts/lib/export-controls-toggles.test.cjs
docs/ops/handoff/2026-12-07-codex-commodity-regulations-view.md
```

### Not done / risks
기존 수입 자료 중 품목 연결 근거가 있는 18건에 ID를 추가했다. 품목 범위가 조건부인 항목은 기록의 원산지·세번·예외를 확인한다.

### Next
Node 44건, Python 16건 및 카탈로그 검증 통과. PR 검증 및 운영 배포 확인.

### Commands
```bash
./tools/ops/status.sh
git push -u origin codex/commodity-regulations-view-20261207
```

---