# 인수인계 2026-12-27 — codex-ru-ua

## 2026-12-27 — codex-ru-ua

### Goal / summary
RU-UA-20261227 · 정치 › 러-우 전쟁 /politics/ru-ua. 재건 피해·건재와 광산·파종면적·투자와 권리·휴전 조건. 지도 데이터는 자원 모니터와 DeepState에서 재생성. 2026-12-26 회색지대 32개, 월별 점령 추정 30개 시점. 최신 관측만 화면 진입 시 재확인. 사료가 없는 날짜의 회색지대는 미수록. Node 정치 모듈 264건 통과.

### Meta
- branch: `codex/ru-ua-rebuild-20261227`
- head: `cff7526fd`

### Files (working tree at handoff time)
```
"New for anti/js/elections/index.js"
docs/ops/TASKS.md
"New for anti/js/elections/ru-ua/"
"New for anti/js/elections/tests/ru-ua.test.mjs"
"New for anti/public/data/ru_ua_map_v1.json"
"New for anti/public/data/ru_ua_study_v1.json"
"New for anti/scripts/ru_ua/"
docs/ops/handoff/2026-12-27-codex-ru-ua.md
```

### Not done / risks
공개 자료에 기초한 개별 사례와 전시 통계다. 지역별 미복구 잔량, 현재 권리 등기 및 수출 허가는 확인되지 않았다. 공개 서비스 반영 전 지도 이용조건 검토. 별도 아프리카 작업과 정치 모듈의 3-way merge 확인.

### Next
휴전 일정과 양측 입장은 ru_ua_study_v1.json의 talks와 sources를 함께 검토하고 기준일을 갱신한다. 회색지대는 DeepState 최신 자료만 공개되어 build.py를 재실행할 때 그 날짜의 자료를 누적한다. 전선 아카이브는 매월 마지막 관측을 선택한다.

### Commands
```bash
./tools/ops/status.sh
(cd "New for anti" && python3 scripts/ru_ua/build.py && node --test js/elections/tests/*.test.mjs)
git push -u origin codex/ru-ua-rebuild-20261227
```

---