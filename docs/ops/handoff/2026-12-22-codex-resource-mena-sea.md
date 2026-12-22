# MENA·동남아 보강 · Claude 화면 연결

PR #1426에 포함한 자료다. 기준 경로는 `New for anti/public/data/`다. `resource_monitor/manifest.json`의 `mena_sea_supply` 파일에서 조회를 시작한다. 이 보강 범위에는 사우디가 포함된다.

| 조회 항목 | 사우디 포함 MENA | 동남아 |
|---|---:|---:|
| 기존 유·가스전 중 표시 가능 | 538 / 589 | 210 / 250 |
| IHFC 과거 탄화수소 시추 지점 | 779 | 1,226 |
| 정유소 직접 소유주 | 76 / 80 | 31 / 31 |
| 단일 운영사 표시 가능 | 27 | 12 |
| 정유소 과거 소유 비율 기록 | 16 | 10 |
| 2024 USGS 광물 시설 중 지분율이 있는 고유 ID | 120 | 116 |
| 2024 소유관계를 지도에 연결한 고유 시설 | 18 | 20 |

## 화면 검증 순서

1. **시추 지점**. well_index의 shards에서 ISO3별 ihfc.json을 불러온다. 과거 관측 지점 2,005개 중 836개는 해상이다. named_wells.path에는 말레이시아 USGS 탐사정 9개가 더 있다. MYx024는 해상 판정 보류다. 현재 가동 여부와 유정별 생산량은 미확인이다. 태국 DMF 등록부 13,098건은 측지 기준 확인 전까지 목록용이다.
2. **월별 생산**. 기존 energy_production/monthly_v1.json의 원유는 리스 콘덴세이트 포함이며 30개국 모두 2026년 8월까지다. ngpl은 천연가스 처리 액체 생산량 6,005건이다. 바레인·오만·시리아·튀니지는 2016년 12월, 브루나이는 2019년 12월, 나머지는 2026년 8월까지다. 국가별 월간 천연가스·석탄 생산량은 미확보다.
3. **태국**. thai_series 세 파일은 생산지 그룹별 2003년 1월~2026년 3월 기록이다. 원문 단위와 기간을 표시하고 일평균 또는 월 합계를 계산하지 않는다. field_refs는 현지명이 정확히 일치한 Erawan·Funan·Satun·Bualuang이다. 두 시설을 함께 보고한 그룹의 생산량을 배분하지 않는다.
4. **정유소**. countries 파일의 owners는 Climate TRACE 직접 소유주다. 비율은 null이다. operator_records에 운영 기록이 있는 42개 중 Melaka II는 복수 운영사, Ameriya와 MIDOR는 명칭 대조가 필요해 operator_review를 설정했다. detail.historical_refinery.interests는 USGS 과거 소유관계다. 북아프리카는 2018년, 동남아는 기준연도 미확인으로 2024년 배포판을 표시한다. Nghi Son과 Adrar에서 확인한다.
5. **좌표**. Teja·Legundi·Bayu Undan·Ken Bau에 USGS 근사 좌표를 추가했다. Ken Bau는 Block 114만 연결했다. well_index의 field_review에 좌표 누락 61건과 불일치 30건이 남았다. 이 중 단독 수역이 원본 소속에 일치한 14건도 검토 대기다. 기본 지도 좌표로 자동 승인하지 않는다.
6. **광산·제련소**. country_summary 내 facility_refs[].equity와 시설 detail.equity_history는 동일한 2024년 원본 행이다. 자발사이드는 두 주주 각각 50%다. metrics의 scope가 operator인 경우 회사 실적으로 표시한다. 지도에 연결되지 않은 행은 국가 목록에서 조회한다.
7. **미개발 자원**. field_outlines의 GOGET 도형 54건 중 이란 Gardan은 대표점이 없다. 도형만 표시한다. held_outlines는 9건이다. usgs_observations는 북아프리카 108건, 동남아 224건의 과거 탐사·개발·광상 자료로 기존 시설과 중복될 수 있다. 원문 상태와 자료 시점을 표시하고 운영 시설 합계에서 제외한다.
8. **리그**. rig_keys에서 rig_count_v1.json의 by_country와 by_country_drill_for를 조회한다. 21개국 중 19개국은 2026년 10월, 모로코는 2020년 3월, 예멘은 2023년 2월까지다. 나머지 9개국은 null이다.

[재빌드](../../../New%20for%20anti/scripts/resource_monitor/README.md)와 [원본·이용 조건](../../../New%20for%20anti/scripts/resource_monitor/SOURCES.md)을 참조한다. GitHub 월간 점검은 브랜치 반영 후 변경 내역을 보고한다. 데이터 테스트 132건, 점검 도구 4건, 전체 원본 대조, 외부 자료 재생성 차이 0건, 오프라인 점검, 신규 태국 자료와 메타데이터 6건의 실시간 검증을 통과했다. 화면 및 원격 예약 실행은 확인 대기다.

## 배포 시 추가 확인 · 2026-12-22

- mena_sea_supply.steo_crude를 열면 DZA·BRN·IRN·IRQ·KWT·LBY·OMN·MYS·SAU의 월별 원유 기록이 있다. countries[ISO3].history의 값은 [수치, 원문]이다. 2000년 1월부터 2026년 8월까지 2,880건이며 단위는 백만 배럴/일이다. BHR은 원본 국가 코드 충돌로 보류한다. 기존 원유와 이 계열은 정의가 다르므로 각각 표시한다.
- 태국 3개 파일 각각에서 기존 field_refs 4곳 외에 block_refs로 7곳을 추가 조회한다. 이름으로 groups를 연 뒤 각 행의 마지막 열인 CSV record가 csv_records에 포함된 경우에만 id와 연결한다. 파일별 607행이다. 원문 0과 누락을 구분하고 원자료의 생산지 그룹명·단위·월을 보존한다.
- 기존 운영 UI는 연간 실적을 읽는다. 위 월별 계열과 개별 시추 지점은 Claude의 별도 연결이 필요하다. oil_refinery 한글 라벨, 유전 수와 정유소 수 분리, 검토 안내문과 실제 주황 테두리 표시 일치도 점검한다. review_required 상태를 유지하고 미결 710건을 승인한 것으로 보지 않는다.

## 운영 점검 후 유·가스전 집계 보정

#1426 배포에서 운영 도메인 2곳의 JSON 응답 33건이 빌드와 일치했다. 브라우저에서 사우디·태국·말레이시아·호주·브라질·러시아·나이지리아 연간 원유·가스와 사우디 정유소 상세를 확인했다. 세계 유·가스전 순위가 field_count가 없는 국가에서 정유소를 포함한 oil.count를 대신 읽어 12개국 14곳을 잘못 포함했다.

정유소만 있는 국가에서는 oil.field_count가 등록 행 중 유·가스전인 행의 수(0)다. oil.field_status가 not_covered이므로 실제 유·가스전 수는 미확보다. 세계 유·가스전 순위 기준은 99개국 7,746곳이다. 원유 탭에서는 싱가포르 정유소 3곳이 계속 조회되어야 한다. 통합 탭의 시설 상세 필터에 정유소도 함께 나오는 점과 지도 색, 상태별 국가 개수의 해석은 Claude가 확인한다. UI의 oil_refinery 라벨과 좌표 충돌 안내문도 수정 대상이다.
