# 중남미 자원 모니터 국내 원본 보강 · Claude 인계

[앞선 작업](2026-12-22-codex-resource-latam-enrichment.md)의 로컬 커밋 `b1a844a1c`에 이어 진행했다. 브랜치는 `codex/resource-latam-locations`다. 사용자 요청은 중남미 핵심 공백 보강과 P5까지 확인이다. UI, 배포, 예약 워크플로, 송유관은 변경하지 않았다.

## 화면 연결

`public/data/resource_monitor/manifest.json`의 `latin_primary`가 가리키는 `latin_primary.json`을 읽는다. 새 파일은 178,800바이트다. 출처 키는 manifest.sources와 연결된다. 기존 countries, country_summary, wells 및 energy_production 데이터와 병행한다.

| 순서 | 경로와 범위 | 화면에서 주의할 점 |
|---|---|---|
| P0 | BRA.monthly.months에 2025-01~2026-10 전국 원유·가스 각 22개월 | ANP 일평균 총계 행을 사용했다. 배열은 숫자, 원문 순서다. 단위는 각각 bbl/d와 Mm³/d 원문을 유지한다. 10월 원문은 원유 4.488.458,49와 가스 207.053,83이다. EIA 원유·리스 콘덴세이트 및 NGPL과 이어 붙이지 않는다. |
| P1 | ECU.wells에 에콰도르 살리나스 194곳 | 현지 표본임을 표시한다. 예시 salinas:ACH002. status_raw는 원문 코드이며 상태를 임의 번역하지 않는다. ECU.held에 경도 오류 2건, 중복 좌표 2건, 해안선 검토 30건을 남겼다. |
| P2 | BRA.concessions.fields에 유전 110곳의 계약 참여사 157건 | 기존 GEM 시설 ID로 조회한다. 예시 gem-goget:L100000300002의 ANP 코드는 823이다. 참여 지분과 운영사 표시를 사용하되 기존 owners를 대체하지 않는다. 소유주 미확인 648곳은 유지된다. |
| P3 | 기존 rig_count_v1.json과 latin_america_supply.json의 rig_key | 브라질 등 11개국은 2026-10, 페루는 2026-04가 마지막이다. 새 보고서가 403으로 차단됐다. 중남미 12개국의 마지막 월을 validate.py가 출력한다. |
| P4 | CHL.copper.series에 광산 25곳, 26개 열, 3,978개 관측치 | 2014-01~2026-09. 각 항목 id로 기존 광산을 찾아 months[월]의 값과 원본 행 번호를 읽는다. 천 톤 단위 순동 함량이다. 에스콘디다 9월은 93.832다. Centinela는 황화물·산화물 두 열을 분리하고 합산하지 않는다. Los Pelambres는 기존 좌표 검토 대기 상태를 유지한다. |
| P5 | BRA.refinery_groups.sites 및 operator_changes | 브라질 정유소 13곳의 소속과 운영사 변경 3건을 분리했다. Mataripe는 2021년 Acelen, Manaus는 2022년 Grupo Atem, Clara Camarão는 2023년 3R Petroleum으로 운영사가 바뀌었다. 현재 운영 여부와 소유 지분율은 미확인이다. |

## 남은 공백과 갱신

아르헨티나 정부의 SESCO 원유·가스 월별 자료는 연결 시간 초과였다. 베네수엘라 VE360은 재사용 조건이 확인되지 않아 보류했다. 이번 광산 월별 실적은 칠레 구리로 한정했다. 리튬·희토류의 광산별 생산량과 중남미 전역의 정유소 지분율은 여전히 부족하다.

기존 GitHub 월간 점검이 읽는 목록에 29개 고정 자료와 브라질 신규 월보 목록, 칠레 공개 라이선스 확인을 넣었다. main 반영 후 매월 2일 검사한다. 변경이 감지되면 [원본 기준](../../../New%20for%20anti/scripts/resource_monitor/SOURCES.md)에 따라 승인본을 갱신하고 [재빌드 절차](../../../New%20for%20anti/scripts/resource_monitor/README.md)를 따른다. 자동 반영·배포는 없다.

전체 고정 원본 재빌드와 바이트 대조, 데이터 테스트 109개, 점검 테스트 4개, 오프라인 점검이 통과했다. 원본 전체를 대상으로 한 온라인 GitHub 실행과 브라우저 표시는 아직 검증하지 않았다.
