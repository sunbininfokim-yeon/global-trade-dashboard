# 인수인계 2027-01-01 — claude-shadow-origins

## 2027-01-01 — claude-shadow-origins

### Goal / summary
그림자 선대 화면에서 러시아·이란·베네수엘라를 골라 보고, CREA 막대를 누르면 도착국 상세가 열린다. 남은 일: 병합 뒤 첫 실행에서 EIA 월별 값이 들어오는지 확인(2026-07 701, 2026-08 655천 b/d 와 대조), shadow_origin_reports_v1.json 보도 수치는 손으로 갱신.

### Meta
- branch: `claude/shadow-fleet-iran-venezuela`
- head: `ef141e67`

### Files (working tree at handoff time)
```
.github/workflows/shadow_fleet.yml
"New for anti/index.html"
"New for anti/shipping.js"
"New for anti/style.css"
"New for anti/public/data/shadow_origin_flows_v1.json"
"New for anti/public/data/shadow_origin_reports_v1.json"
"New for anti/scripts/shipping_capacity/shipping_capacity/shadow_origins.py"
"New for anti/scripts/shipping_capacity/tests/shadow-fleet-ui.test.cjs"
"New for anti/scripts/shipping_capacity/tests/test_shadow_origins.py"
docs/ops/handoff/2027-01-01-claude-shadow-origins.md
```

### Not done / risks
_(작성자 보완)_

### Next
_(다음 에이전트/사람 액션)_

### Commands
```bash
./tools/ops/status.sh
git push -u origin claude/shadow-fleet-iran-venezuela
```

---