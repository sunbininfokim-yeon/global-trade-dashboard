# 석유·가스 파이프라인 P0 조사 · 2026-12-19

**원본 수령 대기.** GEM은 노선도가 없으면 직선 또는 중간점을 거친 추정 경로도 제공한다.
따라서 GIS에 선이 있다는 사실만으로 지도에 올릴 수 없다. 공개 문서와 배포 코드를 확인했으며 신청서 제출, 원본 수집, 빌드는 하지 않았다.

## 공개 자료에서 확인한 범위

| 대상 | 공개판 근거 | GEM이 발표한 전 세계 규모 | 신청서에서 받을 자료 |
|---|---|---|---|
| [GGIT 가스관](https://globalenergymonitor.org/projects/global-gas-infrastructure-tracker#download) | 2026년 10월판. [요약표 변경 이력](https://docs.google.com/spreadsheets/d/1NbEpGt2K5nY0XTSB_vlOyw9Ug8ZmvvOaRPuO9TgISIw/edit)에서 11월 23일 가스관 표 갱신 확인 | 가스관 4,608건 | Gas Pipelines Excel과 같은 판의 GIS. LNG 터미널·선박은 제외 |
| [GOIT 석유관](https://globalenergymonitor.org/projects/global-oil-infrastructure-tracker#download) | 권장 인용문과 [요약표 6월 22일 변경 이력](https://docs.google.com/spreadsheets/d/1OYH6D7c-D0FsL5GzBGijtkmvQCTkBUclj-UVoOieUFo/edit)은 2026년 6월판 | [석유 1,634개 사업, 천연가스액(NGL) 292개 사업](https://globalenergymonitor.org/research/what-moves-gulf-crude-when-hormuz-strait-cant) | Oil & NGL Pipelines Excel과 같은 판의 GIS. 유종은 구분 유지 |

- 두 신청서 모두 GIS는 GeoPackage 또는 GeoJSON 중 하나면 된다. Excel은 자료 사전과 저작권 고지를 확인하는 데 필요하다.
- GOIT 소개란의 2025년 3월 표기와 2026년 6월판 인용문이 다르다. NGL 거리도 소개란 11,100 km와 6월 발표문 약 111,000 km가 달라 채택하지 않았다. 실제 판은 파일명·내부 고지로 확인한다.
- [GGIT 방법론과 FAQ](https://globalenergymonitor.org/projects/global-gas-infrastructure-tracker)와 [GOIT 방법론과 FAQ](https://globalenergymonitor.org/projects/global-oil-infrastructure-tracker)에 따르면 두 조사 모두 100 km 초과 수송관을 우선하며 단거리 수송관도 일부 포함한다. 집유·집가스관과 배급관은 제외한다. 국가별 누락이 가능하며 휴지·폐쇄 사업과 기존 NGL 운영망의 포괄성에도 한계가 있다.
- 위 숫자는 트래커가 발표한 규모다. 사업 단계·구간, 형상 누락, 상태 필터가 있으므로 고유 노선 수나 지도 표시 건수로 쓰지 않는다. 국가 수, 국경 통과·해저 구간 수, 상태별 건수, 형상 보유율은 미확인이다.

## 라이선스

양쪽 [공식 신청 양식](https://api.globalenergymonitor.org/static/gem-download-form.bundle.js)이 가리키는 원문은
[Creative Commons Attribution 4.0 International Public License](https://globalenergymonitor.org/creative-commons-license)다.
제2~4조는 적용 대상의 복제·공유와 가공, 데이터베이스 재이용을 허용한다. 공개 시 GEM과 지정된 저작자, 트래커명·실제 판, 출처 링크, 제공된 저작권·면책 고지, 라이선스 링크를 유지하고 변경 내용과 기존 변경 표시를 남긴다.
**파일별·필드별 예외와 제3자 권리는 미확인**이다. 수령한 Excel의 `Copyright`와 동봉 문서에서 확인한 뒤 사용 범위를 결정한다. 유료 DB, OSM, GEM Wiki 본문은 사용하지 않는다.

## 공개 배포 코드에서 확인한 항목

아래는 GEM의 검사 기준이다. 전달받을 파일의 실제 열, 값, 누락률은 검증 전이다.

- [배포 코드](https://github.com/GlobalEnergyMonitor/goit-ggit-data-ops/blob/bcef87bf176b8e84b8d55b0daeff97f24c581f64/releases/downloads/pipeline_exports.py#L417-L540)는 `ProjectID`로 GIS `geometry`를 연결한다. `RouteAccuracy`가 `no route`이면 형상을 비운다. 두 트래커 모두 Excel의 Data 시트에서는 형상을 제거한다. [배포 열은 자료 사전에서 선택](https://github.com/GlobalEnergyMonitor/goit-ggit-data-ops/blob/bcef87bf176b8e84b8d55b0daeff97f24c581f64/releases/downloads/pipeline_exports.py#L641-L658)하며 [웹 지도용 변환](https://github.com/GlobalEnergyMonitor/goit-ggit-data-ops/blob/bcef87bf176b8e84b8d55b0daeff97f24c581f64/releases/downloads/pipeline_exports.py#L756-L780)은 형상 없는 행을 제외한다.
- [배포 전 검사](https://github.com/GlobalEnergyMonitor/goit-ggit-data-ops/blob/bcef87bf176b8e84b8d55b0daeff97f24c581f64/releases/qc/README.md)는 Excel·GeoPackage·GeoJSON 행 수 일치, `ProjectID` 고유성, EPSG:4326과 좌표 범위, 형상 유효성을 확인한다. `Fuel`, `Status`(판별로 `idle` 또는 `idled`, 별도 `mothballed`), `Capacity`·`CapacityUnits`, `StartCountryOrArea`·`EndCountryOrArea`·`CountriesOrAreas`도 검사 대상이다. 국가 목록만으로 경유 순서나 해상 경계는 알 수 없다.
- [원천 값 검사표](https://github.com/GlobalEnergyMonitor/goit-ggit-data-ops/blob/bcef87bf176b8e84b8d55b0daeff97f24c581f64/updates/qc/tracker_qc.py#L126-L134)의 `RouteType`은 매핑 여부와 증설 전용·타 ID 포함 등을 구분한다. `RouteAccuracy`는 `very high (within meters)`, `high`, `medium`, `low`, `very low (straight line/schematic)`, `no route`를 구분한다. 매핑 표시는 정확도 보증이 아니다.

## 원본 수령 후 확인할 사항

1. 원본은 저장소 밖에 두고 공개 출처 URL·바이트·SHA256·수집일만 기록한다. 서명 URL과 시크릿은 남기지 않는다. 자료 사전, 고지, 판과 단위를 대조하고 출처 문서에 기록한다.
2. 같은 판의 표와 GIS를 ID별로 대조한다. 실제 선형 유형과 분리된 구간, 형상 근거, 육상·해저 구분 필드와 적용 단위를 확인한다. 노드스트림, 튀르크스트림, 랑겔레드, 메드가스, TAP 등은 구간과 상태를 각각 검증하기 전까지 수록 여부를 단정하지 않는다.
3. 형상 누락·추정·모식도·근거 불명·속성 충돌은 목록과 검토 대기열에만 둔다. 떨어진 구간과 양 끝점을 잇지 않는다. 좌표 수나 곡률만으로 정확도를 판정하지 않는다. 추정 길이와 알려진 길이가 섞이는 `LengthMergedKm`는 실측값으로 쓰지 않는다. 수치 추정·보간·합산은 하지 않는다.
4. 국가 연결은 ISO3 기준이며 `country_crosswalk.json`은 읽기 전용이다. 향후 `New for anti/scripts/pipelines/`와 `New for anti/public/data/pipelines/`만 사용한다. 스키마 확정 전에 Claude와 공유한다. 기존 자원 모니터·UI·워크플로 변경은 없고 병합·배포는 사용자 확정 후 진행한다.

전용 브랜치 `codex/pipelines-p0-20261219` · 시작 main `22e79899a` · 인계 [#1423](https://github.com/sunbininfokim-yeon/global-trade-dashboard/pull/1423) 공통 규칙과 ㄱ, [#1419](https://github.com/sunbininfokim-yeon/global-trade-dashboard/pull/1419) 조사 및 인계.
