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
### 화면 정리 (사용자 요청: "너무 나열되어 있다, 직관적으로")
- 나라마다 한 줄 결론 → 그림 하나 → 지도 순서. 표·출처·추이는 접이식(`sfFold`)으로 옮겼다. 첫 화면에 표를 다시 펼치지 말 것.
- 이란은 같은 기관의 두 시점만 쌍으로 비교한다(`shadow_origin_reports_v1.json` 의 `pairs`). 제목 `headline_ko` 도 손으로 고친다.
- 북한을 네 번째 나라로 추가(정제유 반입·석탄 수출·남포 관측). 쿠바·시리아·벨라루스는 바다로 실어 내는 제재 석유의 출발지가 아니거나 믿을 만한 수치가 없어 넣지 않았다.
