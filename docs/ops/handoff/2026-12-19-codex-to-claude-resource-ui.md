# Claude 인계 · 자원 모니터 화면 연결 및 검증

[아프리카 최신 인계 및 국가별 조회표](2026-12-21-codex-resource-africa-p0-p6.md)에서 시추공, 월간 전망치, 소유주와 보강 후 수치를 먼저 확인한다.

기준은 로컬 `codex/resource-three-region-enrichment`의 1e3d450ba다. d3dbf07f4와 중남미·국경 검토 변경을 포함한다. 아프리카까지 검증할 때는 이 커밋을 포함하는 로컬 `codex/resource-africa`와 [아프리카 데이터 인계](2026-12-19-codex-resource-africa.md)를 함께 사용한다. API·Supabase 없이 `New for anti/public/data/` 아래 정적 JSON을 사용한다. Codex는 데이터와 생성기를 담당한다. 화면 구현과 브라우저 검증은 Claude에게 인계한다. 사용자 확정 전 병합·배포하지 않는다.

| 우선순위 | 화면에서 할 일 | 검증 예시 |
|---|---|---|
| 1 | 국가 생산량에 연·월 전환을 추가한다. `energy_production/national_v1.json`과 `resource_monitor/country_summary.json`의 연간 값, `energy_production/monthly_v1.json`의 countries[ISO3][YYYY-MM]을 분리한다. 월별 값은 [값, 원문, 행 번호]다. | 사우디 원유 2026-08은 6,510천 배럴/일이다. 가스·석탄에 월별 원유를 재사용하지 않는다. 국가 합계를 시설 실적으로 표시하지 않는다. |
| 2 | `oil_refinery` 유형과 범례를 추가한다. oil.count에는 정유소가 포함된다. 통합 필터에서는 고유 유전·가스전 field_count와 refinery_count를 구분한다. | SAU 유전·가스전 29곳, 정유소 10곳. 자잔 ct:3144215는 400,000 BBL per day 설비 용량이다. |
| 3 | 국가를 고른 뒤 개별 유정 레이어를 요청한다. `wells/BRA/index.json`과 `wells/SGC/index.json`의 shards에서 해당 국가 파일을 로드한다. 유정과 유전은 다른 항목이다. | 브라질 9,971곳 중 PRODUZINDO 5,952곳. SGC는 2022년 콜롬비아 24,811곳·베네수엘라 23곳의 기록이다. THA는 map_ready=false라 지도에서 제외한다. |
| 4 | 브라질 유정의 monthly는 2023년 일평균이다. volumes는 2024년 이후 월간 부피다. 각 배열의 첫 값은 원본 행 번호다. 단위와 정의는 index의 columns 필드를 참고한다. | 1-BRSA-313D-AL의 2026-01 원유는 362.8 m³다. ANP의 수반·비수반 가스 단위는 천 m³다. 주 단위 통계는 `energy_production/BRA_states_v1.json`을 사용한다. |
| 5 | detail.projects의 운영사·소유주, parents_raw, operator_history, owner_history에 대상과 기준연도를 표시한다. 상태 미확인, 출처 미수록, 실제 0을 구분한다. | 같은 프로젝트에 연결된 유전의 소유자를 자동으로 채우지 않는다. 추정치와 일반 생산량, 용량과 실제 생산량을 구별한다. |

국가별 자료 가용 여부는 실제 키와 manifest에서 읽는다. 국가 파일이 없어도 국가별 생산량이 있을 수 있다. 위경도 누락과 mismatch는 별도 검토 대상으로 보존한다. 지도를 위해 좌표를 임의로 옮기지 않는다. 리그 수는 기존 파일을 유지하고 송유관·가스관은 별도 작업이다.

[세 지역 보강](2026-12-19-codex-resource-enrichment.md) · [유정 및 월별 자료](2026-12-19-codex-wells-monthly.md) · [생성·검증 방법](../../../New%20for%20anti/scripts/resource_monitor/README.md) · [출처](../../../New%20for%20anti/scripts/resource_monitor/SOURCES.md)

기존 GitHub 점검은 원본 변경과 오류를 매월 보고한다. 새 데이터의 교체와 배포는 별도 검토 대상이다. 1e3d450ba 기준 데이터 테스트 57개와 점검 테스트 4개가 통과했다. 화면을 실행해 검증한 상태는 아니다.
