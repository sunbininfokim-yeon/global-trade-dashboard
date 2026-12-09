# 인수인계 2026-12-07 — codex-production-controls

## 2026-12-07 — codex-production-controls

### Goal / summary
인도네시아 RKAB를 비롯해 5개국 7건의 생산·채굴 규제를 대시보드 및 주간 점검에 추가했다.

### Meta
- branch: `codex/production-controls-20261207`
- head: `36ab5eaf8`

### Files (working tree at handoff time)
```
"New for anti/export-controls.css"
"New for anti/export-controls.js"
"New for anti/public/data/export_controls/trade_scope.json"
"New for anti/scripts/export_controls/README.md"
"New for anti/scripts/export_controls/report.py"
"New for anti/scripts/export_controls/tests/test_report.py"
"New for anti/scripts/export_controls/validate.py"
scripts/lib/export-controls-toggles.test.cjs
docs/ops/handoff/2026-12-07-codex-production-controls.md
```

### Not done / risks
2027년 인도네시아 니켈·석탄의 공개 보도 범위는 목표 또는 당국자 발언으로 표시했다. 보크사이트 전국 총량과 광산별 승인량은 미확인 상태다.

### Next
기존 주간 점검에서 인도 2026년 광산계획 지침 시행일과 인도네시아 2027년 RKAB 승인·공고를 확인한다.

### Commands
```bash
./tools/ops/status.sh
git push -u origin codex/production-controls-20261207
```

---