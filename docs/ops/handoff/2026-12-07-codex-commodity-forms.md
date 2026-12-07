# 인수인계 2026-12-07 — codex-commodity-forms

## 2026-12-07 — codex-commodity-forms

### Goal / summary
농산물·광물 수출통제 8건, 가공조건 4건, 생산규제 5건을 추가했다. 인도네시아 광물의 제품 형태·품위·HS·허가를 모니터에서 품목별로 연결했다.

### Meta
- branch: `codex/commodity-form-controls-20261207`
- head: `d3c27ef8d`

### Files (working tree at handoff time)
```
"New for anti/export-controls.css"
"New for anti/export-controls.js"
"New for anti/public/data/export_controls/agri.json"
"New for anti/public/data/export_controls/minerals.json"
"New for anti/public/data/export_controls/trade_scope.json"
"New for anti/scripts/export_controls/README.md"
"New for anti/scripts/export_controls/open_questions.json"
"New for anti/scripts/export_controls/report.py"
"New for anti/scripts/export_controls/tests/test_controls.py"
"New for anti/scripts/export_controls/validate.py"
scripts/lib/export-controls-toggles.test.cjs
docs/ops/handoff/2026-12-07-codex-commodity-forms.md
```

### Not done / risks
인도네시아 30/2026·31/2026의 관보 공포일은 미확인이다. 31/2026 무역부 등록 PDF는 초안으로 표시된다. 가공조건은 확인된 현행 별표를 근거로 삼았다.

### Next
상품 화면의 연동 시 processing·production의 commodities를 사용한다. 판정·수치·출처는 모니터에 있는 카탈로그를 재사용한다.

### Commands
```bash
./tools/ops/status.sh
git push -u origin codex/commodity-form-controls-20261207
```

---