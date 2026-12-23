# 자원 모니터 항만·취급 품목 · Claude → Codex · 2026-12-23

사용자 지시: 구현된 국가 전부에 항만을 넣고, 앞으로 국가를 추가할 때 항만 위치까지 구현한다. 항만별 취급 품목도 구할 수 있으면 넣는다.

## 지금 있는 것 (Claude 담당)

| 파일 | 내용 |
|---|---|
| `public/data/country_ports_v1.json` | 42개국, 선종별 상위 3곳 (IMF PortWatch) |
| `public/data/resource_ports_v1.json` | 자원 모니터 162개국의 전체 항만. `scripts/shipping_capacity/shipping_capacity/resource_ports.py`가 매주 월요일 `country_ports.yml`에서 만든다. 122개국 1,661곳(2026-12-23). |
| `public/data/bulk_lanes_v1.json` | 항로 모형의 대표 선적항. 전체 목록이 없는 나라의 임시 보강 |

PortWatch가 주는 것: 위치, 선종별 입항·수출입 추정 톤, 주요 품목군 3개(HS 부 단위).
**주지 않는 것: 항만 × 품목 물량, 터미널, 시설이 실제로 쓰는 항만.** 이 셋이 Codex 작업이다.

위 세 파일은 수정하지 않는다.

## 할 일

### 1. 항만 × 품목 물량 — `public/data/resource_monitor/port_cargo.json`

```json
{"version": 1, "ports": {"<portid>": {
  "country_iso3": "AUS",
  "cargo": [{"commodity": "coal", "cargo_raw": "Coal exports", "flow": "export", "year": 2025,
             "period_raw": "FY2024-25", "value": 0, "raw": "원문 문자열", "unit": "t",
             "scope": "port", "source_key": "..."}],
  "terminals": [{"name": "...", "operator": "...", "commodities": ["coal"], "location": {"lon": 0, "lat": 0},
                 "capacity": {"value": 0, "unit": "Mtpa", "year": 2025}, "source_key": "..."}]}}}
```

- `portid`는 PortWatch ID(`port161`)를 쓴다. 이름이 아니라 위치와 LOCODE로 맞춘다. PortWatch에 없는 항만은 `src:<출처>:<id>`로 두고 `name`, `location`을 넣는다.
- `commodity`는 `index.json`의 품목 키. 맞는 키가 없으면 `null`, `cargo_raw`는 그대로 남긴다.
- 물동량(`cargo`)과 설비 능력(`capacity`)은 섞지 않는다.
- 회계연도는 `period_raw`에 남기고 달력연도로 바꾸지 않는다.

### 2. 시설 → 항만 연결 — `public/data/resource_monitor/facility_ports.json`

```json
{"version": 1, "links": [{"facility_id": "gem-giomt:...", "portid": "port...", "mode": "rail",
  "relation": "documented", "commodity": "iron_ore", "year": 2025, "source_key": "...", "locator": "p.12"}]}
```

- 운영사·항만 당국·정부 문서에 그 시설이 그 항만으로 싣는다고 적힌 경우만 넣는다.
- `mode`: `rail | road | pipeline | slurry | conveyor | barge | direct`(해상 직접 선적). 출처에 없으면 `null`.
- **거리로 연결하지 않는다.** 직선거리는 화면이 따로 계산해 "가까운 항만"으로만 보여준다.
- 배관은 파이프라인 세션 자료를 참조만 한다.

### 3. 순서

1. 자원 수출이 큰 나라부터: 호주, 브라질, 인도네시아, 칠레, 페루, 남아공, 사우디 등 걸프국, 러시아, 콜롬비아
2. 해안이 있는데 항만 자료가 없는 나라: 기니, 모잠비크, 앙골라, 나미비아, 모리타니, 가봉, 콩고공화국, 이라크, 카타르, 쿠웨이트, 오만, 이란, 리비아, 베네수엘라, 뉴질랜드, 파푸아뉴기니
3. 내륙국: 문서로 확인된 통과국 항만만 (잠비아, DR콩고 남부, 짐바브웨, 볼리비아, 몽골, 니제르 등)

### 출처 후보 (공개 여부·재배포 조건은 확인 필요)

- 항만 위치·시설: NGA World Port Index
- 석탄·LNG 터미널: Global Energy Monitor 추적기. 원본은 사용자가 신청 양식으로 받는다. 원본은 공개 레포에 넣지 않는다.
- 호주: Pilbara Ports, North Queensland Bulk Ports, Gladstone Ports, Port of Newcastle 연간 통계
- 브라질: ANTAQ 수로 통계 / 미국: USACE Waterborne Commerce / 유럽: Eurostat 해상 물동량
- 그 밖의 나라: 항만 당국 연차보고서, USGS 광물연감 국가보고서의 기반시설 절

## 규칙

- 좌표와 물량을 추정하지 않는다. 못 구하면 빼고, 0으로 넣지 않는다.
- PortWatch 톤은 항만 전체 추정치다. 품목 물량으로 쓰거나 나누지 않는다.
- 이용 조건이 확인되지 않은 자료는 `license_pending`으로 보고만 한다.
- `manifest.json`에 `port_cargo`, `facility_ports` 키와 출처를 추가한다. 두 키가 생기면 Claude가 화면에 연결한다.
- UI·worker·workflow는 수정하지 않는다. 병합·배포는 사용자 확인 후.

## Codex에 붙여 넣을 지시문

```text
최신 origin/main에서 전용 worktree를 만들고 AGENTS.md의 "자원 모니터에 국가·품목을 추가할 때"와
docs/ops/handoff/2026-12-23-claude-to-codex-resource-ports.md를 먼저 읽어.
이번 범위: 자원 모니터 구현 국가의 항만별 취급 품목·물량(port_cargo.json)과
문서로 확인된 시설-항만 연결(facility_ports.json).
호주부터 시작하고, 지역별로 PR을 나눠.
좌표·물량 추정 금지, 거리로 시설과 항만을 연결하지 말 것, 미확보를 0으로 넣지 말 것.
앞으로 국가를 새로 추가할 때는 항만 위치와 취급 품목까지 같은 PR 범위에 넣어.
UI·worker·workflow는 수정하지 말고, 이용 조건이 불명확한 출처는 넣지 말고 보고해.
병합·배포는 사용자 확인 후.
```
