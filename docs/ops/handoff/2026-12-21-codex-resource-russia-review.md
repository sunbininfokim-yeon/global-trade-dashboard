# 러시아 자원 모니터 추가 검토 · Claude 인계

로컬 `codex/resource-russia`의 [러시아 1차 인계](2026-12-21-codex-resource-russia.md) 커밋 `cdcacf8f9`에 이어진다. 데이터와 검증기만 변경했다. UI·워크플로·송유관 자료는 그대로이며 원격 반영과 배포는 승인 대기다.

## 기존 43곳에 추가된 연간 실적

`New for anti/public/data/resource_monitor/countries/RUS.json`에 시설 743곳, 지표 2,540건이 있다. 시설 ID·좌표·상태·기존 지표를 모두 유지했다. 새 실적 506건의 범위는 아래와 같다. 기간 중에도 공백이 있다.

| 구분 | 기존 지도 지점 | 추가 관측 | 수록 연도 | 기준 |
|---|---:|---:|---|---|
| 석탄광 | 27 | 288 | 2000~2020 | 원료탄·일반탄·미분류를 구분 |
| 철광석 광산 | 8 | 114 | 2004~2020 | 원광 28, 정광 66, 펠릿 20 |
| 제철소 | 2 | 20 | 2010~2019 | 조강 |
| 알루미늄 제련소 | 6 | 84 | 2008~2019 | 보고 단위 7곳의 1차 알루미늄 |

- GEM 시설에도 `metrics[].source_key == "jasansky"`인 지표가 있다. `manifest.production_reports[report_id]`에서 보고서를 찾는다. 출처·보고 시설 ID·품목·basis·단위·회계기간별로 구분한다. 기존 GEM의 연간 보고량과 합치지 않는다.
- `gem-gcmt:M0779`의 2007년 원료탄 1,203,000 t은 coal:968과 coal:967에 같은 값으로 실려 있다. row와 paired_row를 가진 관측 한 건만 표시한다.
- `icmm:ICMM13814`에서 2019년 Khakas 294,000 t, Sayanogorsk 539,000 t은 각기 다른 `facility_id`와 `reporting_unit`을 쓴다. 추가된 과거 소유 기록 11건도 보고 시설과 연도별로 조회한다.
- `russia_supply.json`의 `location_review`에 보류 6건을 기록했다. Korchagin에는 운영사 설명, Tsentralnoye·Khvalynskoye·Imashevskoye에는 정부 문서 링크가 있다. Kruzenshternskoye 육상 위치 충돌과 Konyukhtinskaya-South 좌표 누락은 미해결이다. 검토 결정 파일은 수정하지 않았다.

## EIA 월별 석유

`New for anti/public/data/energy_production/russia_monthly_v1.json`에 1,232건을 추가했다. 공통 단위는 천 배럴/일이며 각 계열의 countries.RUS 아래에서 월별 값과 원문, CSV 행 번호를 찾는다.

| 키 | 의미 | 기간 | 건수 |
|---|---|---|---:|
| crude_ngpl_other | 원유·NGPL·기타 액체 | 2000-01~2026-08 | 320 |
| total_petroleum_liquids | 석유 및 기타 액체 총량 | 2000-01~2026-08 | 320 |
| other_liquids | 기타 액체 | 2004-01~2026-08 | 272 |
| refinery_gain | 정제 공정의 부피 증가 | 2000-01~2026-08 | 320 |

EIA가 발표한 계열은 범위가 겹치므로 각각 따로 표시한다. 기존 monthly_v1의 원유와 russia_monthly_v1의 ngpl은 각각 224개월이다. 월별 건성 천연가스·석탄, 개별 가동 유정별 실적, 러시아 리그 수는 확보하지 못했다. IHFC의 145곳은 과거 탐사 시추 지점이다.

## 재현과 갱신

[재생성 절차](../../../New%20for%20anti/scripts/resource_monitor/README.md)와 [출처](../../../New%20for%20anti/scripts/resource_monitor/SOURCES.md)를 참조한다. Jasansky·ICMM·EIA 월간 석유 파일을 다시 받아 고정 해시를 대조했다. 시설은 refresh.py, 월별 보조 계열은 refresh_africa.py가 재생성한다. 석탄 원본 두 행이 달라지거나 기존 월이 사라지면 검토를 위해 중단한다. main 반영 후 기존 매월 2일 GitHub 점검이 세 원본 변경을 보고한다. 자료 자동 게시와 로컬 예약은 없다.

데이터 테스트 86개, 점검 테스트 4개와 오프라인 점검을 통과했다. 러시아 파일은 시설 1,044,696바이트, 월별 보조 계열 65,106바이트다. 전체 시설 지표 34,866건 중 출처 누락 0건, 국가 대응 누락 0건이다.
