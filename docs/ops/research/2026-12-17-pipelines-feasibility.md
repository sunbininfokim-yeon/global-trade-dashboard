# 파이프라인 흐름 화면 — 데이터 가능성 조사 (2026-12-17, claude)

조사 방식: 세션 네트워크가 막혀 `tools/ops/pipelines_probe.py` 를 Actions
(`.github/workflows/pipelines_probe.yml`, 브랜치 `claude/pipelines-probe`)에서 4회 실행.
출력만 하고 아무것도 커밋하지 않는다. 아래 수치는 그 로그에서 옮긴 것.

## 1. 노선·용량 — Global Energy Monitor (GGIT 가스 / GOIT 석유)

- 라이선스: GEM 페이지 기준 CC BY 4.0 (출처 표기 필요).
- 받는 법: 트래커 페이지의 Download Data 양식 (reCAPTCHA + 이메일). Excel + GeoJSON/GPKG/SHP.
  양식 번들은 Supabase 함수(`presign`, `mint_submission`)로 서명 URL 을 발급 — 자동화 불가, 사람이 받아야 함.
- GEM 지도(`globalenergymonitor.github.io/maps/trackers/ggit`, `GOIT`) 설정에 공개 GeoJSON 주소가
  있으나(ggit 2026-02-20, goit 2025-04-09) 조사 시점 둘 다 404, 버킷 목록도 막힘 → 안정적 출처 아님.
- 결론: 릴리스(연 1~2회)마다 사용자가 한 번 내려받아 넘겨 주면, 국경을 넘는 운영 중 노선만 골라
  단순화해 커밋. 파일 크기·필드는 받은 뒤 확인(이번엔 실물 미확보).

## 2. 국가쌍 연간 육상 물동량

### 2a. 파이프라인 가스 — Comtrade HS 271121 (기체 천연가스), max(수출 신고, 수입 미러)

2025 상위(톤 → bcm 은 0.73 Mt/bcm 가정):

| 수출→수입 | Mt | bcm | $bn | 비고 |
|---|---|---|---|---|
| USA→MEX | 68,336 | — | 7.48 | **멕시코 신고 단위 오류(×1000)**. 미국 신고 9.8 Mt 도 과소 |
| 비공개(_X)→DEU | 47.1 | 64.5 | 27.8 | 독일이 상대국 숨김(노르웨이 등) |
| NOR→DEU | 32.7 | 44.8 | 20.2 | |
| NOR→GBR | 22.7 | 31.0 | 13.0 | |
| DZA→ITA | 14.5 | 19.9 | 8.2 | 2025 알제리 미신고 → 미러 |
| BEL→DEU | 14.4 | 19.7 | 8.3 | 재수출(통과) |
| CAN→USA | 14.0 | 19.2 | 9.6 | $684/t → 중량 3~4배 과소 의심 |
| RUS→CHN | 13.8 | 18.9 | 9.4 | 중량 과소: 금액÷가격 ≈ 38 bcm (Kpler 39.2) |
| TKM→CHN | 12.3 | 16.8 | 8.4 | |
| NOR→BEL / NOR→FRA | 11.1 / 10.9 | | | |
| AZE→ITA / AZE→TUR | 7.2 / 7.1 | | | TAP / TANAP |
| RUS→HUN / RUS→SVK / RUS→GRC | 4.8 / 2.8 / 2.5 | | | TurkStream 경유 |
| MMR→THA / BOL→BRA / ARG→CHL | 4.0 / 3.5 / 2.7 | | | |
| MMR→CHN / KAZ→CHN / UZB→CHN | 2.3 / 1.7 / 1.1 | | | |

- 미신고(미러로만 보임): RUS, NOR, TKM, UZB, DZA(2025), MYS, NLD, PER.
- 중량 품질 문제가 커서 그대로 못 쓴다: 국가쌍마다 $/t 를 지역 가격(헨리허브·TTF·중국 수입가)과 비교해
  벗어나면 금액÷기준가격으로 환산, 그리고 USA→MEX 같은 단위 오류는 하드 필터.
- 운송수단(motCode) 분해: 파이프라인 코드(9100/9110) 신고국은 약 20개(대부분 유럽)뿐이고,
  국경 통과 수단 기준이라 독일 원유 'pipeline' 에 트리에스테 해상 도착분(LBY·USA·IRQ)이 섞임 → 전 세계 판별엔 못 씀.
  유용한 값: 원유 RUS→HUN 4.8, RUS→SVK 4.2, RUS→CZE 2.7, KAZ→DEU 5.9(CPC+TAL) Mt (2024).

### 2b. 원유·석탄·곡물 육상분 — `bulk_trade_mix_v1.json` (PR #1384 브랜치, 읽기만)

`pairs[].sea_share<1` 국가쌍의 육상분 = t × (1 − sea_share). 73쌍, 품목별 합계(Mt):
원유 341.1 · 석유제품 115.5 · 석탄 150.5 · 곡물 62.3 · 철광석 32.9 · LPG 18.5.

| 품목 | 쌍 | 육상 Mt | 규칙 |
|---|---|---|---|
| 원유 | CAN→USA | 226.5 | 해상 0% (파이프라인+철도 구분 없음) |
| 석탄 | MNG→CHN | 83.4 | 해상 0% (트럭·철도) |
| 원유 | RUS→CHN | 40.3 | 해상 60% 가정 (ESPO 지선 3,000만t + 아타수 1,000만t) |
| 석탄 | RUS→CHN | 40.3 | 해상 50% 가정 (철도) |
| 곡물 | USA→MEX | 36.0 | 해상 0% (보수적 가정) |
| 원유 | NLD→BEL | 33.0 | 인접국 0% (RAPL·바지) |
| 원유·제품 | USA→CAN | 22.2 / 21.7 | |
| 제품 | CAN→USA / NLD→DEU | 19.7 / 16.6 | |

한계: 규칙표 가정치(파이프라인·철도·바지 미구분), 47개국 범위라 드루즈바(RUS→HUN/SVK/CZE),
BTC·CPC(육상 후 해상), 이라크→튀르키예 등 빠짐. 파이프라인 화면엔 "육상(추정)" 으로만 표기 가능.

## 3. 실측 흐름

| 지역 | 출처 | 접근 | 주기·지연 | 이용 조건 |
|---|---|---|---|---|
| 유럽(EU+UK·스위스·우크라·몰도바 국경점) | ENTSOG TP API `operationalData` Physical Flow | 키 없음. 하루 약 980행(kWh/d), 지점 좌표는 지도 픽셀(tpMapX/Y) | 일별, D+1~3. 5년 초과분은 아카이브 | T&C 상 명시적 오픈 라이선스 없음 — 출처 표기·집계값 게시로 |
| 노르웨이 | Gassco UMM | 면책 동의 페이지, 공개 API 확인 안 됨 | 실시간(5분) | 표기만 — 대신 ENTSOG 의 Dornum·Emden·Easington·St Fergus·Dunkerque·Zeebrugge 진입점으로 충분 |
| 미국 | EIA API v2 `natural-gas/move/poe1·poe2` (국경 지점별 파이프라인 수출입) + `EIA-StatetoStateCapacity.xlsx` (주 간 용량, 4 MB) | 무료 키(DEMO_KEY 도 응답) | 월별(약 2~3개월 지연), 용량 연 1회 | 퍼블릭 도메인 |
| 캐나다 | CER 오픈데이터 CSV (Keystone, Enbridge Mainline, Trans Mountain, Cochin, Foothills, Alliance, Westcoast, NGTL) | 키 없음, 지점 위경도 포함 | 가스 일별, 원유 월별(최신 2026-09) | Open Government Licence – Canada |
| 중국 | 해관 | stats.customs.gov.cn 봇 차단(412). 국가별 파이프라인 가스는 **금액만** 공개, 물량은 중단 | 월별 | 금액÷가격 추정만 가능 |
| 러시아·중앙아시아·중동·남미·동남아 | — | 노선별 실측 공개 없음 | — | Comtrade 연간 미러 + 금액 환산만 |

## 4. 결정 (2026-12-17, 사용자)

자원 모니터(원자재 › 모니터링, #1415)의 레이어로 붙이고 해저 구간을 포함한다. 데이터는 Codex, UI는 Claude —
인계 `docs/ops/handoff/2026-12-17-claude-pipelines-to-codex.md`. 아래 '제안'의 SVG 지도·새 메뉴안은 폐기.

## 5. 처음 제안 (폐기)

- 1단계 화면 '파이프라인 모니터': GEM 국경 통과 노선(가스·원유 색 구분) + 국가쌍 연간 물동량(가스=Comtrade 보정,
  원유 등=bulk 규칙표 '추정') + 실측 패널 2개(유럽 ENTSOG 역외 진입점 일별 90일, 북미 CER·EIA 국경 지점).
- 메뉴: 원자재 › 모니터링 열(작황 모니터·수출통제 모니터 옆) 추천. 대안: 해운 › 화물 흐름에 '육상' 토글.
