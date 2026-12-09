# 인수인계 2026-12-06 — codex-commodity-trade-controls

## 2026-12-06 — codex-commodity-trade-controls

### Goal / summary
수출통제 모니터에서 주요 생산·수입시장 56개 품목군·92개 관할, 수입 조치 29건, 광물 가공조건 11건을 조회하도록 연결했다. 희토류·대미 광물 유예, 러시아 제트연료, 코발트, 팜유와 미국 232조·301조를 갱신했다. 카탈로그 검증, Python 12개, Node 39개, 390px Chrome 미리보기를 통과했다.

### Meta
- branch: `codex/commodity-trade-controls-20261206`
- head: `ee884ac0a`

### Files (working tree at handoff time)
```
"New for anti/export-controls.css"
"New for anti/export-controls.js"
"New for anti/public/data/export_controls/agri.json"
"New for anti/public/data/export_controls/energy.json"
"New for anti/public/data/export_controls/manifest.json"
"New for anti/public/data/export_controls/minerals.json"
"New for anti/public/data/trade_policy/us_tariffs_v1.json"
"New for anti/scripts/export_controls/README.md"
"New for anti/scripts/export_controls/open_questions.json"
"New for anti/scripts/export_controls/tests/test_controls.py"
"New for anti/scripts/export_controls/universe.json"
"New for anti/scripts/export_controls/universe.py"
"New for anti/scripts/export_controls/validate.py"
scripts/lib/export-controls-toggles.test.cjs
scripts/lib/us-trade-policy-cards.test.cjs
scripts/trade_policy/preview.py
"New for anti/public/data/export_controls/trade_scope.json"
docs/ops/handoff/2026-12-06-codex-commodity-trade-controls.md
```

### Not done / risks
조사 범위 밖의 품목·관할에는 별도의 확인이 필요하다. 수입 조치와 가공조건은 출처 및 기준일을 함께 표시한다. 미국 관세 카드의 설명은 통관 계산 규칙으로 쓰이지 않는다.

### Next
PR 검토 뒤 배포된 화면에서 수입 조치 필터와 미국 관세 탭을 확인한다. 콩고 코발트 재개 공고와 중국 두 유예 기한은 기존 주간 조사에서 확인한다.

### Commands
```bash
./tools/ops/status.sh
git push -u origin codex/commodity-trade-controls-20261206
```

---