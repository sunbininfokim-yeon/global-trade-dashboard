# Claude 인계 — 미국 제120대 의회 당선자 (`elect_120`)

작성: Cursor, as_of 2026-12-02. 브랜치 `cursor/usa-congress-120-elect`.

## 무엇이 생겼나

| 파일 | 역할 |
|---|---|
| `config/sources/usa_2026_results_seed.json` | 사람이 감사 가능한 입력. AP 판정 피드 + 주 인증 URL + 오버라이드 |
| `election_watch/extract_usa_congress_120_elect.py` | 시드 + 현직 명부 → 검증 → 출력 |
| `config/extracted/usa_congress_120_elect.json` | 산출물 (`usa_congress_120_elect_v1`) |
| `election_watch/usa_2026_calls_import.py` | **Cursor 전용.** Fox News(AP 표기) 결과 페이지 → 시드의 `house_calls`/`senate_calls` 갱신 |
| `ci/run_usa_120_elect_weekly.sh`, `ci/elections_120_elect_weekly.yml` | 주간 재검증 초안 |

**현직 명부 `usa_congress.json`(119대)은 건드리지 않는다.** 당선자는 별도 파일이며,
현직 화면에 당선자를 섞어 넣지 말 것.

## Claude 가 할 일

1. `ci/elections_120_elect_weekly.yml` 을 `.github/workflows/elections_120_elect_weekly.yml` 로 복사
   (Cursor 는 `.github/workflows/**` 수정 금지).
2. UI: `countries[USA].ui_ready.congress.elect_120` 를 읽어 "제120대 당선자" 패널 추가 (아래 계약).
3. **2027-01-03 이후** 이 파일은 기록용이다. 워크플로를 제거하고, 패널은 숨기거나
   "기록" 표기로 바꾼다. 현직 명부는 congress.gov 재수집으로 120대가 된다.

## UI 필드 계약 (`ui_ready.congress.elect_120`)

```
schema, as_of, policy_ko, archival_note_ko, validation_ok
summary.house|senate:
  seats_total, seats_up, majority_threshold
  status_counts{certified,ap_call,runoff,rcv_pending,uncalled}, status_labels_ko
  by_party{certified, ap_call, called_incl_certified, leading_not_called}
  continuing_not_up            (senate: 비개선 의원 DEM/GOP/IND, house: null)
  composition_reported         (판정+인증+비개선)
  composition_certified_only   (인증+비개선)
  projected_majority{party, seats, basis_ko, certified}
  flips_gained_by_party, incumbents_defeated_by_party, unresolved_seats[]
summary.certified_states[], certification_reported_unverified[], certification_overdue[],
        stale_seats[], feed_collected_at, feed_stale
seats[]: seat_id, chamber, state, district, senate_class, special, winner_name, party,
         incumbent_bioguide, prior_party, flipped, incumbent_defeated[{name,bioguide,party}],
         redistricted, call_status, call_status_label_ko, called_by, called_at,
         call_source_url, certified_at, certification_source_url,
         runoff_candidates, leader, expected_resolution_date, stale, note_ko
delegates[]: seat_id, state, up_in_2026, winner_name, party, call_status,
             reported_winner{name,party,source_url}, prior_party, prior_member, note_ko
```

### 상태 라벨 (그대로 사용, `call_status_label_ko` 에 들어 있음)

| call_status | 라벨 | 뜻 |
|---|---|---|
| `certified` | 주 인증 | 주 선관위/국무장관 인증 페이지 URL 확보 |
| `ap_call` | AP 판정 | AP 당선 판정(언론 보도). **공식 결과 아님** |
| `runoff` | 결선 | 결선투표 예정 (`expected_resolution_date`) |
| `rcv_pending` | 순위선택 집계 대기 | 알래스카·메인 RCV 집계 전 |
| `uncalled` | 미확정 | 판정 없음. `winner_name` 은 null, 선두는 `leader` |

### 규칙

- `ap_call` 을 "확정"·"공식"으로 표시하지 말 것. 배지는 "AP 판정", 출처는 `call_source_url`.
- 다수당은 `projected_majority.basis_ko` 를 그대로 붙인다 ("보도 기준(AP 판정)" / "주 인증 기준" / "과반 미확정").
  상원 `seats` 는 정당(DEM) 의석만이다. 무소속 2석(코커스)은 `composition_reported.IND` 로 따로 보여 줄 것.
- `uncalled` 좌석에 `leader` 를 당선자처럼 그리지 말 것 ("선두"로만).
- `stale: true` 는 결선·재검표 예정일이 지났는데 시드가 갱신되지 않았다는 뜻 → "갱신 지연" 표시.
- `certification_overdue` 는 법정 인증 기한이 지났는데 공식 URL 이 없는 주. 인증이 안 됐다는 뜻이 아니라
  **우리가 확인하지 못했다**는 뜻이다.
- `certification_reported_unverified` (예: FL, NV)는 보도상 인증됐으나 공식 URL 미확보 → 해당 좌석은 `ap_call` 유지.
- 대표(DC·GU·VI·AS·MP)는 `reported_winner` 만 있고 `call_status: uncalled`. "보도" 표기로만.
- `redistricted: true` 좌석(AL·CA·FL·LA·NC·OH·TN·TX·UT)은 지역구 경계가 119대와 다르다.
  `flipped`/`prior_party` 는 같은 번호 지역구 기준임을 툴팁에 밝힐 것.

## 주간 작업이 하는 일 / 하지 않는 일

한다: 시드 재검증(실패 시 job 실패), 인증 URL 재확인(추출 파일 최상위 `certification_checks`, 보드에는 안 실림, 정보용 — 봇 차단 403/405 는
정상이며 상태를 강등하지 않음), 요약 재계산, `stale`/`feed_stale`(피드 수집 8일 경과)/인증 기한 초과 표시,
`elections_board_v1.json` 재생성.

안 한다: 새 판정·인증 수집. **시드 갱신은 Cursor 가 한다**:

```bash
cd "New for anti/scripts/election_watch"
python -m election_watch.usa_2026_calls_import          # AP 판정 피드 → 시드
# certifications[] 에 주 인증 URL 수기 추가 (URL 없으면 추가 금지)
python -m election_watch.extract_usa_congress_120_elect --check-certifications
```

## 남은 미확정 (as_of 2026-12-02)

- MN-1: 재검표 중, 주 선관위 12/8 재소집 → 인증에서 제외(`excluded_seats`).
- LA-5, LA-6: 12/12 결선.
