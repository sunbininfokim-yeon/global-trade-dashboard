# 인수인계 2026-12-04 — claude (무역 전체 갱신 release_gate 실패)

브랜치: `claude/trade-refresh-gate` · 데이터 PR #1206, 석탄 HBA PR #1200은 손대지 않음 · Supabase 쓰기 없음

## 증상

- `commodity_trade_refresh.yml` 전체 갱신(16·24·28일)이 10/16, 10/24, 10/28, 11/16, 11/24, 11/28 여섯 번 연속
  `release_gate: exit=1`로 실패. 그 전 단계(`global_sources` 포함)는 모두 exit=0.
- 스케줄은 10/14에 시작됐고 **첫 전체 갱신(10/16)부터 한 번도 통과한 적이 없다.** 회귀가 아니라
  처음부터 깨져 있던 경로다.
- 실패하면 “Validate and retain candidate release” 이후 단계가 건너뛰어져 후보 데이터 아티팩트도 남지 않는다.
  그래서 `commodity_trade_monthly_v1.json`은 10/18 수동 보정 이후로, 실제 소스 재수집은 8월 이후로 갱신되지 않았다.

## 원인 (확정 — 로컬 재현)

`build_monthly.py`는 `align_sector_to_board()`에서 보드에 없는 품목을 `supplemental_commodities`로 옮긴다.
그런데 `annotate_monthly_payload()`는 `commodities`만 돌며 `normalized`(kg)·`series_quality`·`comparison_policy`를
붙이고, **supplemental은 건너뛴다.** `validate_release.py`는 supplemental을 포함해 모든 point를 검사하므로
KTONS/kg point에 `normalized.unit == 'kg'`가 없어서

```
ValueError: legacy monthly invalid: factors=0, bad_mass=N
```

로 거절한다. 빌드 쪽 `_validate_monthly_contract()`는 `commodities`만 보므로 빌드는 exit=0으로 통과한다.

해당 supplemental 품목:
- 에너지(JODI): `crude_ngl_other`, `gasoil_diesel`, `motor_gasoline`, `jet_kerosene`, `residual_fuel_oil`, `lpg`
- 광물(브라질): `manganese`, `nickel_mattes`, `nickel_unwrought`
- 농산물(브라질): `soybean_oil`

main 데이터가 통과하는 이유: 10/18 커밋 `9826b7229`가 `repair_source_scopes.py`로 저장된 파일을 사후 보정했는데,
이 스크립트는 supplemental도 따로 주석한다(`annotate_monthly_payload({'extra': …supplemental…})`).
build 경로에는 같은 호출이 없었다.

재현: 7개 소스 로더를 합성 응답으로 바꿔 `build_monthly.main()`을 실제로 돌리고, 결과를 main의 나머지 공개 자산과 함께
`validate_release.validate()`에 넣었다. 수정 전 코드에서 `bad_mass=192`(에너지 6×2개국×12 + 광물 3×12 + 대두유 12)로
거절, 수정 후 `pass`.

## 수정

1. `build_monthly.py`: `annotate_supplemental()` 추가 — `quality_contract` 계산 직후 supplemental 품목도
   `annotate_monthly_payload()`로 주석. 원본 value/unit/month는 그대로.
2. `refresh_pipeline.py`: `stderr_tail(raw, lines=6)` 추가. 실패 단계(exit ≠ 0, 124)는
   `{name}: exit={code}` 바로 뒤에 `{name} stderr: {줄}`을 Actions 로그에만 출력.
   `(api_key|service_key|token|secret|subscription_key|authorization)=값`과 `?쿼리스트링`은 `***`로 가린다.
   공개 status JSON에는 저장하지 않는다.
3. 테스트
   - `tests/test_stage_stderr.py` (3): 마스킹 / 실패 단계는 출력하되 status에 텍스트 없음 / 성공·타임아웃은 출력 없음
   - `tests/test_full_refresh_gate.py` (2): 새 빌드의 supplemental이 kg로 주석되는지, 새 빌드가 release gate를 통과하는지.
     수정 전 코드에서 둘 다 실패하는 것 확인.
   - 무역 파이프라인 단위 테스트 196개 OK, gateway 노드 테스트 10개 OK.

## 확인 못 한 것 / 가설

- **실제 소스 응답으로는 재현하지 않았다**(이 세션에서 소스 사이트 접속 불가, 체크포인트 아티팩트 다운로드도
  blob 호스트가 막혀 있음). 위 원인은 모든 전체 갱신에서 반드시 걸리는 결정적 실패라 확정으로 본다.
  다만 이걸 고친 뒤 **실데이터에서만 드러나는 두 번째 거절**이 있을 수 있다(가설). 그때는 이번에 넣은 stderr 로그에
  `release_gate stderr: ValueError: …`로 이유가 찍힌다.
- `saudi_bulletin: exit=2`(10/28): GASTAT 원천 미게시/역행 시 기존 파일을 보존하는 fail-closed 경로. 게이트 거절 원인은 아님(가설, 코드상).
- `bilateral: exit=3`(11/24): rate limit 중단 코드. 체크포인트로 이어받으며 게이트 거절 원인은 아님(가설, 코드상).
- 미리보기 게시 메타데이터: `build_comtrade_priority_monthly.py`가 쓰기 직전 `annotate_preview_series`를 거치므로 원인 아님(코드상).

## 남은 TODO

- [ ] 이 PR 병합(사용자 확정) 후 `workflow_dispatch`(mode=full, batch=0)로 한 번 수동 실행해 release_gate 통과 확인.
      실패하면 로그의 `release_gate stderr:` 줄로 다음 원인 확인.
- [ ] 통과하면 새 `Monthly commodity trade update` PR이 열린다. 단 #1206이 열려 있으면 새 PR 대신 아티팩트만 남긴다
      (워크플로 규칙) — #1206 처리는 사용자 결정.
- [ ] `commodity_trade_watchdog`의 `last_full_collection_failed_or_missing`은 다음 전체 갱신이 성공해야 풀린다.
- [x] `_validate_monthly_contract()`가 supplemental도 검사하고, KTONS뿐 아니라 kg 환산 가능한 모든 단위의 정규화를 확인한다.
      주석이 빠지면 이제 게이트가 아니라 `build_monthly.py`가 곧바로 실패한다 (주석 호출을 빼면 빌드가 실패하는 것 확인).
- [x] 실데이터 검증(아래 결과 절 참고). 참고: 소스 호스트 6개를 허용한 개인 환경 `global-trade-dashboard`를 만들었다 (이 세션은 이동 불가).
      그 환경의 하위 세션에서 실제 소스로 build_monthly → validate_release 를 돌린다. 결과는 PR #1229 코멘트/이 파일 갱신으로 남긴다.

## 실데이터 검증 결과 (2026-12-04, PR #1229 병합 후)

사용자 확정으로 #1229를 병합(`50779b09`)하고 `workflow_dispatch`(full, batch 0) run `47355060658` 실행 → **성공**.

- 전 단계 exit=0, `release_gate: exit=0` (10/16 이후 첫 전체 갱신 통과)
- 게이트 출력: `monthly_bad_mass_normalization: 0`, JODI scope point 5,664개 검사, 쌍방 683 parts / 6,948 partner rows / 14개국,
  priority coverage 27개국 중 월별 17, 사우디 월보 최신 2026-09
- `check_freshness` 경고(수집 공백)는 기존과 같은 비차단 경고
- #1206이 열려 있어 새 데이터 PR은 만들지 않고 후보를 아티팩트 `commodity-trade-candidate-47355060658`(30일 보관)로 남김

남은 것:
- [ ] #1206 처리(사용자 결정). 닫거나 병합하면 다음 실행이 새 데이터로 `Monthly commodity trade update` PR을 연다.
- [ ] watchdog `last_full_collection_failed_or_missing`은 새 status가 main에 들어가야 풀린다 (데이터 PR 병합 시).
