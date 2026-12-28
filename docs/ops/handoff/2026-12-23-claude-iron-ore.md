## 2026-12-23 — claude

### Goal / summary
철광석을 적재항·하역항별로 나눔, 발레막스 선형 추가

### Meta
- branch: `claude/dry-bulk-iron-ore-179802885717740`
- head: `b50452c91`

### Files (working tree at handoff time)
```
(clean working tree — already committed? list files in PR)
```

### Not done / risks
- 적재항→하역항 물량은 추정(수출국 항만 비율 × 수입국 항만 비율). 근거는 `config/bulk_trade_mix.json`의 `port_splits[].basis_ko`.
- 중국 황화·랴오닝·롄윈강·양쯔강·팡청 비율은 석탄 등이 섞인 PortWatch 관측이라 더 거칠다. 양쯔강은 닝보·저우산 환적과 일부 겹칠 수 있다.
- 발레막스 몫(이타키 80%·투바랑 60%)은 가정값. 모델 필요 선박 약 63척은 보도된 선대(약 120척)보다 적다.
- 시만두(모레바야)는 항구만 넣었다. 2025년 통계에 물량이 없어 항로는 자료가 들어오면 생긴다.
- `test_engine`의 `test_count` 오류 1건은 이 작업 전부터 있던 것.


### Next
PR 검토·병합. 다음 화물은 석탄 → 곡물 → 보크사이트: 엔진은 그대로 두고 `port_splits` 설정을 추가하면 된다.

### Commands
```bash
./tools/ops/status.sh
git push -u origin claude/dry-bulk-iron-ore-179802885717740
```

---