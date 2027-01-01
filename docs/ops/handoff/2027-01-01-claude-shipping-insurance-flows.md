# 인수인계 2027-01-01 — claude-shipping-insurance-flows

## 2027-01-01 — claude-shipping-insurance-flows

### Goal / summary
해운 › 화물 흐름: 전쟁위험 보험 표시를 warRiskLayer 로 묶어 컨테이너·벌크가 함께 씀 + '보험만 보기'. 벌크 물량은 벌크 자료(톤), 필터를 따라감. TODO: 2026-12-26 수집에서 jwc.listed_countries 가 null (세계 지도 파일을 못 받은 경우 shipping_insurance.py 의 _countries 가 None 을 저장) — 화면은 해역별 국가로 대신 표시. 수집기에서 같은 회람이면 이전 목록을 유지하게 고치는 일이 남음.

### Meta
- branch: `claude/shipping-insurance-flows`
- head: `ef141e67e`

### Files (working tree at handoff time)
```
"New for anti/index.html"
"New for anti/shipping.js"
docs/ops/handoff/2027-01-01-claude-shipping-insurance-flows.md
```

### Not done / risks
_(작성자 보완)_

### Next
_(다음 에이전트/사람 액션)_

### Commands
```bash
./tools/ops/status.sh
git push -u origin claude/shipping-insurance-flows
```

---