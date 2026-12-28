# 인수인계 2026-12-26 — claude · 해운보험 (전쟁위험 지정 해역·보험 단계)

## 한 줄 요약
해운 › 글로벌 컨테이너 흐름 지도에 JWC 전쟁위험 지정 해역·국가, 클릭 말풍선, 보험 4단계를 붙였다.
**지정 여부·경계·통항·3단계 판정은 매주 자동**, 배경 한 줄과 흑해 단계만 사람이 고친다.

## 배포 상태
| PR | 내용 | 상태 |
|---|---|---|
| #1383 | JWC 수집 + 지도·해운보험 패널 | 머지·배포 |
| #1405 | 인수인계 | 머지 |
| #1413 | 말풍선·단계 범례·현재 기준 설명, 우회로 없는 해협 '통항 감소' | 머지·배포 |
| (이 PR) | 보험 단계 자동 판정 규칙, 호르무즈 3단계, 이 문서 | 사용자 승인 대기 |

## 파일
- 수집기: `New for anti/scripts/shipping_capacity/shipping_capacity/shipping_insurance.py`
- 설정(사람이 고치는 곳): `New for anti/scripts/shipping_capacity/config/shipping_insurance.json`
- 산출물: `New for anti/public/data/shipping_insurance_v1.json`
- 테스트: `New for anti/scripts/shipping_capacity/tests/test_shipping_insurance.py`
- 워크플로: `.github/workflows/shipping_insurance.yml` (deploy.yml workflow_run 목록에 등록됨)
- UI: `New for anti/shipping.js` (`riskAreaCard`, `COVER_TIERS`, `insurancePanel`, `transitLine`), `style.css` (`.gflow-riskpop`, `.gflow-tierkey`)

## 자동으로 갱신되는 것
워크플로 `Shipping insurance data`
- **매주 토 09:37 KST** (실제로는 몇 시간 늦게 돌 때가 있음) + 수동 실행: 전체 수집
  - JWC Listed Areas 페이지 → 최신 회람 PDF(현재 JWLA-035, 2026-09-16)
  - 목록 페이지에서 지정 국가(좌표가 많은 경계 정의 페이지는 제외), 경계 정의 페이지에서 '일부 지역만' 범위와 해역 정의 원문
  - 회랑별 화물가액·우회·PortWatch 1년 대조는 `global_trade_mix_v1.json`에서
  - 실패하면 이전 회람 블록을 `stale`로 유지, 파일이 없으면 아무것도 쓰지 않음
- **main에 `config/historical_events.json` 또는 `config/shipping_insurance.json`이 바뀌면**: `--signals-only`로 회람을 다시 받지 않고 단계만 다시 판정해 커밋
- PR에서는 실수집을 dry-run 하고 결과 JSON을 로그(`BEGIN_INSURANCE_JSON`~`END_INSURANCE_JSON`)에 찍음 — 이 세션처럼 외부 접속이 막힌 곳에서 스냅샷을 만들 때 씀

## 보험 단계 규칙 (`apply_cover_tiers`)
| 단계 | 판정 |
|---|---|
| 1 기본 포함 | JWC 미지정 |
| 2 지정·추가 보험료 | JWC 지정 (회람 자동) |
| 3 고위험·인수 제한 가능 | 지정 + 아래 중 하나 (자동) |
| 4 자동 종료 | **자동으로 정하지 않음** (약관 조항) |

3단계 신호 — 해역의 `signal_chokepoints`(없으면 `corridors`) 기준:
1. `event_active` / `event_recent`: `historical_events.json`의 공식 사건(IMO·JMIC 등)이 진행 중이거나 끝난 지 **365일 이내**
2. `ais_drop`: `shipping_capacity_v1.json › chokepoint_trend`의 PortWatch AIS 7일 평균이 전년 대비 **−50% 아래로 최근 14개 점 내내**
3. `structural_low`: PortWatch 1년 통항 ÷ 최단 항로 모델(`observed_check.vs_baseline`)이 **0.33 미만**

`cover_tier_override`가 있으면 그 값이 이기고 화면에 '편집 판단'으로 나온다. 지금은 **흑해만** override(3): 보스포루스 −38%로 자동 기준 미달이지만 우크라이나 항만이 정부 보증 보험에 기댄다는 보도 기준.

### 현재 판정 (2026-12-26)
| 해역 | 단계 | 근거 |
|---|---|---|
| 페르시아만·오만만 (호르무즈) | 3 자동 | 2026-03-01~06-18 군사적 봉쇄(해제 후 6개월) · AIS 탱커 −96.6% · 1년 통항 모델의 32% |
| 홍해·아덴만 | 3 자동 | 1년 통항(바브엘만데브) 모델의 1/3 미만 — 희망봉 우회 지속 |
| 흑해·아조프해 | 3 편집 | 위 override |
| 동지중해, 소말리아·인도양, 기니만, 베네수엘라, 리비아, 모잠비크 | 2 | 지정만 |

호르무즈 메모: AIS 탱커는 −97% 안팎인데 EIA 3Q26은 하루 910만 배럴. AIS를 끄고 통항하는 배가 많다는 뜻이라 카드에 함께 적는다. AIS 수치만으로 '통항 없음'이라고 쓰지 말 것.

## 사람이 고쳐야 하는 것 (`config/shipping_insurance.json`)
- `background_ko` (배경 한 줄), `risk_types`, `listed_since`(지정 시작 연도 — 확실한 곳만), `cover_note_ko`, `notes_as_of`
- `cover_tier_override` / `cover_tier_override_reason_ko` — 흑해 상황이 바뀌면 지우거나 고친다
- 새 사건은 **`historical_events.json`에 공식 출처와 함께** 넣으면 단계가 자동으로 따라온다 (그 파일은 시뮬레이터 보정에도 쓰이니 형식 유지)
- JWC 회람에 **새 해역**이 생기면: 국가 색칠은 자동이지만 `areas`에 항목(키워드·`countries_iso3`·`sea_polygon`·설명)을 추가해야 클릭 카드와 바다 경계가 생긴다
- 지도 데이터에 국경선이 없는 나라(바레인)는 칠해지지 않는다

## 하지 않은 것 / 주의
- 해협별 실제 전쟁위험 보험료율·P&I 요율: 공개 공식 자료 없음 → 넣지 않음. 손익분기(우회 vs 통과)는 사용자 판단으로 보류.
- 안티그래비티에 단계 판정을 맡기지 않는다 (OWNERS: 문헌 담당, 과거 호르무즈 보고서 주장 미검증). 필요하면 '보험 인수 거절·요율 보도 조사 메모'만 받고 사람이 확인 후 override/사건 기록에 반영.
- 이 세션은 배포 사이트·언론·JWC 사이트 접속이 막혀 있었다. 화면 확인은 해운 화면만 띄운 로컬 미리보기(Playwright)로 했다.
- 캐시 키는 다른 세션이 자주 올린다. 올릴 때는 main 값보다 크게.

## 다음 후보
- `chokepoint_trend`에 컨테이너·전체 지표가 호르무즈에도 생기면 카드에 함께 표시
- 사건 기록 자동 수집(JMIC 권고문·UKMTO 경보) — 지금은 사람이 `historical_events.json`에 넣는다

## 확인 명령
```bash
cd "New for anti/scripts/shipping_capacity"
python3 -m unittest tests.test_shipping_insurance
python3 -m shipping_capacity.shipping_insurance --signals-only   # 단계만 재판정
```
