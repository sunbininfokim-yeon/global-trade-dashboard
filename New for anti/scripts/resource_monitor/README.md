# 자원 모니터 정적 데이터

[GEM 4종과 ICMM·호주 지질조사기관·IEA·Jasansky 외·USGS·Climate TRACE·Wikidata·GLEIF 자료](SOURCES.md)로 시설 20,477개와 시설 지표 45,392개를 제공한다.
현재 결과는 **검토용**이다. 좌표 불일치 95건과 좌표를 사용할 수 없는 615건을 검토 대기열에 기록했다.

## 실행

Python 3.9 이상에서 이 디렉터리를 기준으로 실행한다. 캐시와 가상환경은 앱 밖에 둔다.

```sh
python3 -m venv "$HOME/.venvs/resource-monitor"
source "$HOME/.venvs/resource-monitor/bin/activate"
python3 -m pip install -r requirements.txt
python3 -B fetch_gem.py --check-updates
python3 -B fetch_gem.py --import-dir "$HOME/Downloads"
python3 -B build.py --draft
python3 -B validate.py --draft --cache "$HOME/.cache/resource_monitor"
python3 -B -m unittest discover -s tests -v
```

- GEM 공개 릴리스 확인은 각 다운로드 페이지의 인용문에 있는 월과 V1 표기를 검사한다. 같은 달에 교체된 파일은 수집 시 해시로 확인한다. GEM 양식 신청과 동의는 자동화하지 않는다.
- 신청 후 받은 여섯 통합문서를 원래 이름으로 지정 폴더에 둔다. GIST는 Plant-level data, Iron unit data, Steel unit data 파일을 사용한다. 승인받은 임시 URL이 있다면 가져오기 대신 `fetch_gem.py --signed-urls-stdin`에 모듈 키별 URL 객체를 표준입력으로 전달할 수 있다. 서명이나 신청자 정보는 저장하지 않는다.
- 수집기는 앱과 동일한 지도를 받고 원본의 크기, SHA256과 통합문서 안의 라이선스를 확인한다. 캐시에는 goget.xlsx, gcmt.xlsx, giomt.xlsx, gist.xlsx, gist_iron.xlsx, gist_steel.xlsx, world.json, ne_10m_admin_0_countries.zip, icmm.xlsx, ga.csv, iea.pdf, mine.zip, sources.json에 지정한 USGS 파일 6개와 Climate TRACE 목록 1개 및 정유소 상세 31개가 필요하다. 공개 금속 자료만 다시 받을 때는 `python3 -B fetch_gem.py --public-only`를 쓴다. 전체 수집에도 포함된다. 공개 파일은 고정 URL의 해시를 대조한다. USGS 후속 판본 탐색은 아래 반복 갱신 절을 참조한다. 원본이 바뀌면 중단한다. 새 릴리스의 시트·정의·라이선스를 확인하고 sources.json, SOURCES.md, 매핑 표, 테스트를 함께 검토한다.
- 캐시 없이 `validate.py --draft`로 정적 결과만 검사할 수 있다. 캐시를 지정하면 원본을 재처리해 모든 파일을 바이트 단위로 대조한다. 캐시 위치 변경은 세 명령의 `--cache`로 지정한다.
- `--draft`는 좌표 불일치 검토본만 허용한다. 일반 빌드 및 검증은 검토 대기 항목이 하나라도 있으면 실패한다. 검토 시 원본 ID와 판정 근거를 남기고 별도 변경으로 반영한다. 좌표를 수동으로 고치지 않는다.

## 반복 갱신

초기 캐시를 만든 뒤 `python3 -B refresh.py`를 실행한다. GEM 릴리스 표기와 공개 자료 43개의 해시를 확인하고 공개 자료를 캐시에 받는다. 기존 GEM 통합문서와 지도는 캐시에서 검증한다. 임시 디렉터리에서 빌드와 원본 재생성 대조를 수행하고 달라진 파일을 출력한다. `--write-draft`를 붙이면 검증을 통과한 변경분을 정적 JSON에 반영한다. 네트워크 없이 재현하려면 `--offline`을 사용한다.

매월 2일 10:23 KST에 GitHub Actions의 Resource monitor source watch가 원본을 점검하고 resource-monitor-watch 이슈로 보고한다. 로컬 예약은 중지했다. 재빌드·배포는 자동 실행하지 않는다. 갱신할 때는 필요한 GEM 원본을 공식 신청서로 받아 저장소 밖에 보관한다. 판본과 해시, 구조를 검토한 뒤 `refresh.py --write-draft`, 검증, PR 순서로 진행한다. 고정 URL의 파일이 바뀌거나 GEM 릴리스가 변경되면 검토를 위해 중단한다. USGS NMIC 후속 판본은 카탈로그에서 찾는다. 나머지 공개 고정 URL의 주소 변경은 별도 확인이 필요하다. 같은 파일을 다시 받아도 원본에 없는 연도의 실적은 생기지 않는다. 일반 빌드의 위치 검토 조건은 그대로다.

## 화면 연동

`public/data/resource_monitor/` 아래의 JSON을 사용한다. 데이터와 이름은 일반 텍스트로 표시한다.

- manifest.json의 sources에서 출처별 citation, 원본 페이지 url, 가공 내역 changes, 저작권과 라이선스 링크를 함께 표시한다. 출처별 기준월은 release다. 기존 보류 금속 4종을 포함한 16개 키를 추가해 deferred_metals는 비워 두었다. country_summary.json은 사우디를 포함한 MENA·동남아·중남미·카리브해·아프리카의 금속·철광석·조강을 제공한다. 출처마다 license와 license_url을 확인한다.
- index.json은 `[ISO3][commodity] = {count, status}`다. 모든 단계의 고유 ID를 세며 좌표 없는 시설도 포함한다. oil과 gas를 동시에 선택하면 `oil.field_count`가 두 품목의 고유 개발 단위 수이고 `oil.both_count`가 양쪽에 속한 수다. 개별 유정 수나 가동 중인 시설 수로 읽지 않는다.
- ok만 count가 있다. 같은 추적기에 주 국가 행이 있으나 품목이 없으면 none_in_source, 추적기에 해당 국가 행 자체가 없으면 not_covered로 두었다. 후자는 이 파일에서 관찰한 범위이며 조사 대상 여부를 단정하지 않는다. 두 경우 모두 count는 null이다. 자료 부재와 라이선스 미확인은 각각 no_public_data, license_pending을 쓴다.
- `manifest.facility_details`에 있는 국가(미국·중국, 값은 조각 수)는 시설 파일이 둘로 나뉜다. `countries/<ISO3>.json`에는 지도와 목록에 쓰는 값만 있고 owners·source·detail과 나머지 metrics는 `facility_details/<ISO3>/<조각>.json`에 시설 ID별로 있다. 목록 파일의 metrics는 품목별 최신 생산량뿐이므로 전체 지표로 쓰지 않는다. 조각 번호는 시설 ID의 FNV-1a 해시를 조각 수로 나눈 나머지다. 화면은 시설을 열 때 한 조각만 읽는다.
- 파이썬에서는 `shards.load()`나 `shards.load_shards()`로 읽는다. 두 파일을 합친 전체 기록을 돌려주고 짝이 맞지 않으면 중단한다. 저장할 때는 `shards.split()`을 거친다. `countries/USA.json`과 `countries/CHN.json`을 직접 읽거나 고치지 않는다. 다른 국가의 목록 파일이 3MB를 넘으면 `validate.py`가 중단하므로 `shards.SPLIT`에 추가한다.
- 해당 국가에 ok가 하나라도 있을 때만 countries/ISO3.json 배열을 요청한다. 원본 국가가 주 키다. 공동 표기는 GOGET About의 Unit Name 규칙에 따라 shared_with에 보존하며 영유권이나 법적 공동개발 계약을 판정하지 않는다. 다른 국가 샤드에 복사하지 않는다.
- 통과 건수에는 ok, near_border, offshore_ok만 포함한다. 화면은 mismatch에 검토 배지를 붙이고, 좌표 없음은 목록과 국가별 안내점으로 표시한다. 국가 안내점은 시설 좌표가 아니다. null 좌표를 숫자 0으로 변환하지 않는다. 지분이 없으면 share_pct는 null이다. 소유사와 운영사는 구별한다.
- 사우디는 GEM 44개, ICMM 광산 11개, 정유소 10개다. GOGET 29개(원유만 12, 가스만 6, 양쪽 11)의 운영사는 모두 Saudi Arabian Oil이다. 철광석 1개, 제철소 14개가 있다. 쿠웨이트 행 7개의 shared_with에 SAU가 들어간다.

## 원본 처리 기준

- GOGET은 Field-level의 Unit ID와 Fuel type을 쓴다. gas and condensate은 gas로 분류한다. 상위 프로젝트를 중복 등록하지 않는다. Quantity 원값과 Units, Fuel description, Reserves classification, Data Year를 사용한다. Data Year는 원본 기준에 따라 자료 연도가 없을 때 문서 연도일 수 있다. EUR, 원시 부존량과 확인 매장량은 서로 다른 개념이므로 반드시 basis를 표시한다.
- GCMT는 같은 GEM Mine ID의 여러 사업 단계를 한 시설로 묶는다. 대표 행은 Operating, Mothballed, Proposed, Shelved, Cancelled, Closed 순이며 동률이면 시트의 첫 행이다. 폐쇄 시트는 시트명으로 Closed를 부여한다. 대표 행의 좌표·소유자·상태를 함께 사용한다. 여러 행의 상태는 phase_statuses와 audit의 coal_phases에 보존하고 각 행의 지표는 시트·행 번호별로 구분한다. 생산량은 Mtpa, 확인·추정 매장량(Proven and Probable)은 Mt다.
- GIOMT는 연도별 실제 철광석 생산량, GIST는 연도·공정별 생산량을 사용한다. ttpa는 연간 천 미터톤이다. GIST는 여러 공정 상태가 섞이면 status_raw에 각 상태를 남기고 단일 시설 상태는 unknown으로 둔다. 상태 변환표는 build.py의 STATUS다.
- 기준연도 또는 정의가 없는 생산량·매장량을 제외하고 연도가 명시되지 않은 설계·명목 용량도 제외한다. 수치 합산·환산이나 결측 보완은 하지 않는다. GEM 지표의 출처는 소속 시설의 source다. 금속 지표는 개별 source_key가 우선한다.

## 좌표 검증

국가명은 country_crosswalk.json의 정확한 문자열로만 연결한다. 신규 표기는 빌드 오류다.
화면과 인덱스 범위는 app.js가 쓰는 johan/world.geo.json을 유지한다. 판정에는 Natural Earth Admin 0 – Countries 1:10m v5.1.1을 사용한다. 두 지도에서 ATA를 제외한다. GDA94는 pyproj로 변환하고 모든 좌표를 WGS84 [경도, 위도]로 읽어 소수점 다섯 자리까지 반올림한다.
GOGET 618건과 GCMT 2건은 원본 좌표가 없다. GCMT의 범위 초과 1건과 형식 오류 3건은 원값을 audit에 보존한다. 나이지리아 5건과 동남아 4건은 별도 USGS 위치 출처와 대조하고 비어 있던 점만 보완했다. 남은 615건은 location.lon, location.lat, geo_check가 null이다.

1. Shapely로 점과 국가 다각형을 대조한다. 자국 안이면 ok, 명시적 해상이면 offshore_ok다. 타국 내부가 우선 검토 대상이며 거리가 가까워도 통과하지 않는다.
2. 바깥 점은 해당 위도에서 경도 차에 cos(위도)를 적용한 국소 평면으로 모든 경계 선분까지의 최단 거리를 비교한다. 날짜변경선에서 경도 차를 감싼다. 장거리 값은 진단용 근사 거리다. 명시적 해상은 자국이 가장 가까워야 offshore_ok다. 해양 관할권 판단에는 쓸 수 없다.
3. 해상으로 명시되지 않고 어느 나라에도 속하지 않으며 자국 경계가 있는 127건 중 5/10/15/20/25/30km 이내는 각각 98/106/113/113/115/115건이다. 기존 **15km**를 유지한다. 육상으로 기록된 시설이 바다에 있어도 해상으로 재분류하지 않는다.
4. audit/geo_check_report.json의 map_exceptions, no_map_feature는 화면 지도 기준이다. boundary_exceptions, no_boundary_feature는 판정 경계 기준이다. 예외 처리 규칙은 SOURCES.md에 있다. NE:로 시작하는 map_id는 ISO3가 아니다.

## 검토 대기열

- `audit/review_queue.json`의 pending과 decided는 시설 ID 기준으로 서로 겹치지 않는다. 좌표 충돌과 좌표 없음의 합집합을 정확히 한 번씩 기록한다. 좌표 오류 4건은 좌표 없음에 포함된다. swap_checks는 두 숫자의 순서를 바꿔 자국에 들어가면 true, 아니면 false, 숫자 두 개로 읽을 수 없으면 null이다. true인 1건만 coords_swapped_candidate다. 원본을 수정하지 않는다.
- first_seen_release는 이 시설이 대기열에 처음 들어간 자료의 판본이다. 재빌드 때 저장소의 기존 대기열에서 이전 값을 읽는다. 기존 파일을 삭제하지 않는다. region은 기존 우선 지역 구분, 중남미·아프리카·러시아, 그 외 NE SUBREGION 순으로 정한다.
- 사람이 편집하는 입력은 `review/decisions.json` 배열이다. 필수 필드는 id, decision, related_iso3(주 국가를 제외한 국가 코드 배열), note(근거), reviewer(공개 가능한 검토자 식별자), decided_at(YYYY-MM-DD 또는 시간대 포함 ISO 시각)이다. 개인 연락처와 원본 신청 정보는 기록하지 않는다.
- owner_ok는 출처 국가 유지, shared는 관련국 명시(최소 1개), relocate_request는 원본 정정 요청, exclude는 제외 검토 결정이다. 결정은 대기열에서 decided로 이동하며 시설 삭제나 좌표 수정, 원본 소유권 변경을 실행하지 않는다. 중복·미등록 ID와 기존 결정의 국가·위치·사유 변경은 검토 후 결정 파일을 정리해야 한다. 보류하려면 해당 결정을 제거하고 다시 빌드한다.
- 국가 파일의 related_iso3는 shared_with, 불일치의 상대 ISO3, 결정에서 지정한 관련국을 합친 중복 없는 목록이다. 주 국가와 NE 전용 코드는 제외한다. 검토를 위한 연결이며 공동 소유를 의미하지 않는다. 기존 UI용 mismatches, shared, missing_points는 유지한다. 통계는 주 국가로만 집계한다.
- manifest.review_required는 pending이 있을 때만 true다. draft도 누락, 중복, 잘못된 결정은 허용하지 않는다. 검토 결정 없이 단순히 출력 목록에서 항목을 지워도 검증이 실패한다.

## 사우디 제외 MENA GEM 상세 · 2026-12-16

이번 범위는 manifest.regional_detail.mena의 18개 국가·지역이다. 이 지역 상세 집계는 사우디와 다른 지역을 제외한다. 보강 순서는 MENA → 동남아 → 중남미 → 아프리카 잔여 국가 → 러시아 → CIS 및 중앙아시아다. 지역별 중복 국가는 먼저 처리한 곳에서 한 번만 보강한다.

**시설을 세는 기준은 그대로다.** 각 시설의 선택 속성 `detail`은 해당 출처의 원문 열을 사용한다. regional.py의 DETAILS가 열 대응표다.

- 유전·가스전 560건에 현지명, 분지, 광구, 발견·최종투자결정·생산 시작 연도 등을 추가했다. 발견 연도 450건, 광구 143건, 생산 시작 연도 309건이 확인된다. Project-level main data의 Units (list of IDs)와 주 국가가 동시에 일치한 86개 단위에 상위 프로젝트 28개의 ID·이름을 연결했다. 별도 위치나 생산량을 부여하지 않는다.
- GOGET 프로젝트 시트에만 있는 Falkland Islands도 명시적으로 FLK에 매핑한다. 시설 파일은 만들지 않는다. MENA 프로젝트 47건 중 자기 ID 참조 34건을 제외했다. 하위 ID가 비었거나 전부 또는 일부가 연결되지 않는 31건은 감사 파일의 unresolved_project_links에 남겼다. 이름으로 추측해 연결하지 않는다.
- 석탄광은 채굴 방식, 탄종, 개폐 연도, 철광석 광산은 행정구역과 가동·중단일을 보강했다. 이란 광산 P100000128558의 원본 S697은 2017.0을 날짜로 서식 지정해 1905-07-09로 읽힌다. 해석이 불명확한 시작일은 null로 두고 date_review에 기록했다.
- 제철소는 현지명·공정·제품 정보와 `detail.units`에 고로(BF), 직접환원철(DRI), 전기로(EAF), 전로(BOF), 유도로(IF)별 ID와 상태를 담는다. source_key로 manifest.sources의 부속 파일을 조회한다. 날짜는 원본이 제시한 연도 또는 ISO 날짜이고 미상은 null이다.
- `audit/geo_check_report.json`의 mena.countries에 시설 수, 위치 검사 통과 건수, 위치 누락·불일치 ID를 분리했다. 레바논은 주 국가 행이 없어 not_covered로 기록했다. 바레인은 화면 지도에 국가 도형이 없지만 GEM 시설 3개 모두 정밀 경계 검사를 통과했다. 팔레스타인의 Gaza Marine은 offshore_ok다.

## 동남아 GEM 원유·가스전 및 광산 · 2026-12-16

manifest의 regional_detail.southeast_asia는 11개 국가 코드, regional_types.southeast_asia는 oil_gas_field, coal_mine, ore_mine을 담는다. 싱가포르는 이 범위에서 not_covered다. 해당 집계는 위 세 유형으로 한정한다. 제철소와 신규 금속 시설은 세계 인덱스와 국가 파일에서 별도로 조회한다.

- **지도** — 대상 924건 중 883건이 위치 검사를 통과했다. 소수점 다섯 자리로 표시한 847개 위치 중 24곳에는 여러 시설 ID가 있다. 국가별 audit.southeast_asia.countries의 coincident_markers에 같은 좌표의 ID를 모두 보존한다. 점 하나에 여러 ID가 연결된 경우 각각의 상세를 볼 수 있어야 한다. approximate는 원본의 근사 위치다. 동티모르에서는 Bayu Undan에 USGS 근사 좌표를 연결했고 Buffalo는 좌표 확인 대기다.
- **유전·가스전** — 250개 중 원유 170개, 가스 222개이며 양쪽에 해당하는 142개는 한 번만 센다. 202개에 광구, 21개에 분지가 있다. 주·도 이름은 원본에 없어 null로 남겼다. 72개 시설에 상위 프로젝트 34개를 연결했다. projects[].country_iso3는 프로젝트 주 국가다. 말레이시아 프로젝트 두 개가 태국·브루나이의 시설을 지목한다. 원본 Project ID, Unit ID, 프로젝트명 끝의 양국 표기를 함께 확인한 두 쌍만 JOINT_LINKS에서 허용한다. 필드 소속과 좌표 판정은 바꾸지 않는다.
- **광산** — 석탄광 628개에 원본 주·도와 district, locality, 탄종, 채굴 방식, 개폐 연도 등을 연결한다. closing_year에는 폐쇄 예정 연도가 포함되므로 가동 여부는 status_raw로 판단한다. 철광석 광산 46개는 현지명, 행정구역과 시작·중단일을 원본이 제공하는 범위에서 표시한다.
- **석탄 생산량** — 광산 432곳의 연간 보고값 1,081건을 metrics에 추가했다. 원본에 명시된 Mt와 Mtpa를 각각 표시한다. 같은 ID·연도에 수치가 서로 다른 235건은 different_output_and_rate에 기록했다. 두 열을 더하거나 한쪽으로 덮어쓰지 않는다. 가령 M0696의 2020년 값은 연간 보고량 0.392 Mt와 기본 시트의 1.62 Mtpa다. 동일 수치가 필요한 비교에는 한 계열만 선택한다.

## 세계 금속 광산과 희토류 가공

- ICMM 원본 ID 하나가 광산군을 나타낼 수 있다. `metal_mine`은 원문 Asset Type에 Mine이 있고 지원 광종이 하나 이상인 항목이다. 석탄·철·철강이 주품목이거나 Steel Plant인 행은 GEM과 중복될 가능성이 있어 제외한다. 철이 주품목이고 REE가 부품목인 Kiruna, Malmberget, Bayan Obo East Mine은 audit.icmm.secondary_ree_excluded에 원본 ID를 남겼다. 임의로 GEM 광산에 연결하지 않는다.
- metals.py의 LABELS에서 원본 주·부·기타 품목을 정확히 대응시킨다. `platinum`은 대시보드의 백금족, `rare_earths`는 REE와 lanthanides다. 지원하는 16개 키에 없는 부산물은 원문으로만 남긴다. ICMM은 detail.primary, secondary, other와 asset_type, confidence를 제공한다. 생산량·가동 여부·소유주를 추론하지 않는다. 모든 ICMM 좌표는 근사 위치로 취급한다.
- index 금속 품목의 types는 시설 유형별 건수다. 복수 품목을 선택하면 ID로 중복을 제거한다. 미수록일 때 ICMM에 해당 국가의 광산 행이 있으면 none_in_source, 없으면 not_covered다. 이 상태는 수록한 시설에만 적용한다. 국가 파일이 없어도 `rare_earths.refinery_reference`가 참이면 manifest.rare_earth_refinery_references[ISO3]의 IEA 문헌 정보를 표시할 수 있다. 여기에는 마커를 부여하지 않는다.
- 기존 희토류 관련 16개 ID 중 광산 8곳, 제련소 2곳, 가공공장 1곳은 ICMM의 detail.rare_earth_role로 primary, secondary, other를 구분한다. Port Pirie와 Ust Kamenogorsk는 납이 주품목이고 기타 가공 품목에 란타넘족이 있는 `smelter`다. 한국 Korean Metals Plant는 `processing_plant`다. 복합 시설도 원본 ID로 한 번만 등록한다.
- 호주 `refinery` 5곳의 계획 4건과 건설 중 1건은 **2026년 4월 자료 기준**이다. status_raw와 제품, 원료, 공정, 주 이름을 함께 확인한다. 현재 상업 가동을 의미하지 않는다.

## MENA·동남아 금속 연간 시계열

- 사우디 제외 MENA와 동남아에서 ICMM 제련소 31개와 가공공장 1개를 보강했다. Mine이 포함된 복합 시설은 광산으로 한 번만 센다. Smelter와 Refinery가 함께 있으면 smelter로 두고 detail.asset_type의 원문도 보존한다. Sorowako와 COR Industri Indonesia는 원본의 ferronickel 표기를 유지하고 별도 채굴·가공 자료에 니켈이 명시된 두 ID만 nickel에 추가했다.
- `production.py`의 LINKS와 `russia.py`의 GEM_HISTORY에 검토한 보고 시설 ID가 228개 있다. 그중 100개는 중남미·카리브해, 55개는 아프리카, 48개는 러시아에 있다. 국가, 원본명, ICMM 시설·그룹명 또는 사전에 대조한 GEM 시설명을 확인한다. PT Smelting, Rio Tuba, Taganito는 그룹명으로 확인했다. 그룹 안 한 시설의 실적을 그룹 전체의 생산량으로 읽지 않는다. `facility_id`는 실적을 보고한 원본 시설이다.
- Jasansky 시계열의 위치 출처는 각 시설의 ICMM 또는 GEM, 생산량 출처는 `manifest.sources[metric.source_key]`다. `manifest.production_reports[metric.report_id]`가 원본이 인용한 보고서명과 URL 목록이다. `row`는 표 이름과 행 ID다. 동일한 facility_id, commodity, basis, unit, reporting_period별로 원본 연도를 정렬한다. 연간 광석 생산량, 금속 함유량, 제련·가공 산출량을 혼합하지 않는다. 결측 연도와 기간 미상(null)을 보간하지 않는다. April-March와 July-June은 종료 연도 기준이다.
- `audit/geo_check_report.json`의 regional_metals에 지역별 시설 유형, 위치 판정, 품목별 수록 연도와 생산 자료 유무가 있다. production_exclusions는 제외 사유별 원본 행 ID다. 자료가 없는 광종은 observations=null과 none_in_source로 둔다. 참고문헌만 있는 희토류 시설은 기존과 같이 처리한다.

## 미국 지질조사국(USGS) 최신 자료 연동

- `fetch_gem.py --check-usgs`는 NMIC 카탈로그와 4개 배포 항목의 6개 파일 정보를 확인한다. `refresh.py`에는 이 검사와 실제 파일 SHA256 검증이 포함된다. 다음 연감이나 MCS 판본, 동일 판본 파일 교체, 라이선스 변경을 발견하면 기존 JSON을 보존한 채 중단한다. 검토 후 sources.json과 연도·필드·ID 매핑·테스트를 갱신한다. 지역 범위는 regional.REGIONS에서 가져온다.
- `country_summary.json[ISO3][commodity]`는 130개 국가·지역에 공통 18개 품목을 제공한다. NAM·NER·RUS는 uranium_ore도 포함한다. 국가 샤드가 없어도 조회할 수 있다. status는 해당 항목에 공개된 자료가 있는지, production_status는 추정 표시가 없는 국가 생산량이 있는지를 나타낸다. production, reserves, source_estimates, facility_refs 배열을 분리했다. 공란과 -999, NA, — 등은 수치로 변환하지 않는다. 원본이 숫자 0을 적은 경우에만 0을 유지한다.
- 생산량 1,978건, 매장량 99건과 출처가 명시한 추정치 1,313건이다. source_estimates는 별도 표기하며 일반 생산량·증감 계산에 넣지 않는다. estimated=false는 해당 표에서 추정 표시를 발견하지 못했다는 뜻이다. 인도네시아 2024년 니켈 채굴량처럼 같은 수치도 MYB와 MCS의 표기가 다를 수 있다. 수치를 합치지 않는다. source는 manifest.sources의 키이고 row는 연감의 ObjectID 또는 MCS의 헤더 포함 논리 레코드 번호다. 품목·정의·단위·출처별로만 연도를 비교한다.
- facility_refs는 1,924개 USGS 시설 ID의 품목별 원본 2,415행이다. 실제 물리적 시설 수와 다를 수 있다. 연결되지 않은 항목도 원본 소재지를 목록으로 확인할 수 있다. linked_id가 있으면 같은 국가 파일의 해당 시설로 연결한다. 같은 자료를 다시 세지 않는다. 운영사 실적은 scope=operator로 표시한다. country_summary와 국가 샤드에 같은 원본 실적을 제공하는 경우 중복 합산하지 않는다.
- USGS 시설 ID 298개는 usgs.LINKS로 기존 ICMM과 연결했다. 추가 43개는 usgs_geo.POINTS에서 연감과 지리 자료를 대조했다. id가 usgs:로 시작하면 시설 정보는 myb_sites, 좌표는 detail.location_source_key에 지정된 indopac, africa_gis 또는 wd_로 시작하는 출처와 location_source_id를 사용한다. E는 정확 위치, A는 근사 위치다. 구판 좌표의 출처 시점과 연감의 상태 표기를 유지한다. IEA 문헌에서 추가 점을 만들지 않는다.
- `source_key=myb_reports` 실적은 facility_id와 row의 줄 번호로 원문을 대조한다. mine, refinery, operator, project의 범위를 구분한다. 모로코 광석 총중량과 제련 금속량, 국가별 표와 기업 실적은 서로 다른 값이다. 국가별 시설표의 설비 용량은 생산 실적에 사용하지 않는다.

## 중남미·카리브해 · 2026-12-19

- `regional.LATAM`은 Natural Earth의 South America, Central America(멕시코 포함), Caribbean과 원본에서 별도로 집계한 프랑스령 기아나(GUF) 47개 국가·지역이다. `manifest.regional_detail.latin_america`와 국가 요약에 범위를 명시했다. 정유소를 포함해 27곳에 시설 파일이 있다. 시설 미수록은 시설 수 0을 의미하지 않는다.
- `audit/geo_check_report.json`의 latin_america에 GEM 프로젝트·제철 설비·석탄 내역과 국가별 검증 결과가 있다. regional_metals.latin_america에서는 금속 시설과 연간 실적을 확인할 수 있다. MENA의 제철 설비 규칙과 동남아의 연간 석탄량 규칙을 함께 적용한다.
- `latin_america.py`에는 고정 판본에서 검토한 ID 쌍만 넣는다. HISTORY_LINKS는 보고 단위 100개, YEARBOOK_LINKS는 USGS ID 146개다. 연감의 여러 ID가 ICMM 광산군 하나에 대응할 수 있다. 연결은 시설 단위이며 USGS 부산물을 ICMM의 주품목으로 간주하지 않는다. 유사 이름이나 근접 좌표만으로 자동 연결하지 않는다.
- 국가별 광물 생산량의 추정 표기 없는 관측 612건, 출처 추정치 278건, 매장량 40건을 분리했다. 광물 생산량과 화합물 총중량, 개별 프로젝트 실적을 합치지 않는다. 아르헨티나 Cauchari-Olaroz 프로젝트의 탄산리튬은 scope=project다. 국가별 에너지 생산량은 별도 파일에서 읽는다.

## 국가 생산량과 월간 점검 · 2026-12-19

기존 GitHub `Resource monitor source watch`가 매월 2일 10:23 KST에 실행된다. 이 변경이 main에 들어간 뒤부터 기존 자료와 정유소 API 1개, EIA 3개, [유정·월별 통계 추가 원본](#monthly-wells)을 점검한다. GitHub 이슈로 원본 변경과 오류를 알린다. 정유소는 2025년 고정 URL이다. ANP 생산량은 새 파일 링크도 감시한다. WFS ZIP은 압축 시각과 DBF 갱신일이 매번 달라질 수 있어 실제 지형·속성·투영 파일의 내용 해시를 대조한다. 정적 검증 보고서에 리그 수 기준월과 두 달 이상 지난 경우 Baker Hughes 내보내기 파일 재확인 안내가 나온다. 리그 기준월만으로 이슈를 열지 않는다.

```sh
python3 -B refresh_external.py                  # 연간·월별 외부 원본 재수집 및 차이 점검
python3 -B refresh_external.py --write-draft    # 검토용 JSON 작성
python3 -B refresh.py --offline --write-draft   # GEM·USGS·Climate TRACE 캐시 재빌드
python3 -B validate.py --draft --cache "$HOME/.cache/resource_monitor"
python3 -B -m unittest discover -s tests
```

- EIA와 ANP는 원본을 임시 폴더에서 처리한다. ANP 좌표 검사는 기존 캐시의 Natural Earth 파일을 사용한다. 오프라인 실행은 `refresh_external.py --offline DIR`로 한다. DIR에는 EIA CSV 3개의 확장자를 .full로 바꾼 파일, wells.zip, prod23-01.zip부터 prod23-12.zip까지와 아래 월별 입력을 둔다. 변경 검토에는 해시와 이용 조건, 신규·누락 ID, 관측 감소, 추정 표시를 포함한다.
- `public/data/energy_production/national_v1.json`은 EIA의 125개 국가·지역 연간 관측 9,344건을 보관한다. 2000년부터 2025년까지의 원유·가스·석탄을 각각 원단위로 쓴다. 출처별 결측 연도가 있다. AIA·BLM·CUW·MAF·SXM은 대응표에서 제외했다. 구 API 스크립트와 출력 경로가 같으므로 재현할 때는 CSV 빌더를 사용한다.
- `index[iso].oil.count`에는 정유소가 포함된다. `oil.field_count`는 유전·가스전 고유 개수이고 `oil.refinery_count`는 정유소다. 정유소만 있는 국가에서는 oil.field_count가 그 국가 파일의 등록 행 중 유·가스전인 행의 수(0)다. oil.field_status가 not_covered이므로 실제 유·가스전 수는 미확보다. 세계 유·가스전 순위에는 이 나라를 넣지 않고 원유 시설 목록에 정유소를 유지한다. `oil_refinery`의 capacity는 모델 입력 용량이다. 가동 여부와 생산량으로 해석하지 않는다. 기준 연도에 이전 공시치가 쓰일 수 있다.
- GOGET의 모회사 원문은 detail.parents_raw에 둔다. 프로젝트의 operator, owners_raw, parents_raw는 프로젝트에만 귀속한다. ICMM 시설의 detail.operator_history는 USGS 2024년 행을 가리킨다. 운영사 표기가 하나인 273곳만 출처 연도를 붙여 operator에 표시한다. detail.owner_history 146건은 141곳의 과거 소유 기록이다. 현재 지분으로 전용하지 않는다.
- `public/data/wells/BRA/index.json`의 shards에 있는 16개 파일을 읽는다. id는 ANP의 고유 POCO에 anp:를 붙인다. 중복되는 CADASTRO는 참고값이다. 조회 시점에 PRODUZINDO로 표시되거나 2023년 이후 월별 기록에 연결된 유정 중 확정 좌표만 제공한다. 상태는 기준 시점으로 필터링해야 한다. monthly[YYYY-MM] 배열에는 원본 CSV 레코드 번호, Óleo (bbl/dia), Gás Natural Total (Mm³/dia)이 순서대로 들어간다. 추정·합산·결측 보충은 하지 않는다.
- 공개 JSON이 바뀌는 작업은 별도 검토가 필요하다. 스케줄은 다운로드 검증과 보고까지만 한다. API 키, 원본, 로컬 자동화를 추가하지 않는다.

<a id="monthly-wells"></a>
## 국가별 월간 생산량과 개별 유정 · 2026-12-19

아래 경로는 `public/data/` 기준이다. 산유국과 유전, 개별 유정의 관측값은 서로 독립적이다. 건수는 레코드 수이고 생산량 합계는 계산하지 않는다.

| 파일 | 조회 방법과 주의점 |
|---|---|
| `energy_production/monthly_v1.json` | countries[ISO3][YYYY-MM]에 EIA 원유 값, 원본 문자열, CSV 레코드 번호를 보관한다. 리스 콘덴세이트 포함 천 배럴/일이다. 125개 국가·지역 월간 관측 34,263건. 일부 과거 월이 빠져 있다. 연간 파일과 합치지 않는다. |
| `energy_production/BRA_states_v1.json` | series[bro 또는 brg].states[주 이름][MAR 또는 TERRA][YYYY-MM]에 ANP 생산량과 행 번호를 보관한다. 11개 주의 석유 m³와 천연가스 천 m³를 구분한다. 해상 유정 보고서가 나온 월로 제한한다. 2026년 11·12월 석유 CSV의 자리표시자 0은 사용하지 않았다. |
| `wells/BRA/index.json` | 9,971곳 중 9,276곳의 volumes[YYYY-MM]은 CSV 레코드 번호, 원유 m³, 콘덴세이트 m³, 수반가스 천 m³, 비수반가스 천 m³ 순이다. volume_sources의 M은 해상, T는 육상이다. monthly는 2023년 일평균 전용이다. 같은 유정이라도 두 배열을 연속 차트에 섞지 않는다. |
| `wells/SGC/index.json` | 콜롬비아 지질조사국의 2022년 기록이다. 국가별 shards에서 COL과 VEN을 구분한다. FID 기준 ID, UWI 별도. status_raw와 operator는 당시 기록이다. 제외 내역은 excluded에 있다. |
| `wells/THA/index.json` | 태국 DMF의 광구·시추공명별 원본 도분초 좌표와 근거 행이다. 기준계 검증 전에는 map_ready=false다. 지도에 직접 표시하지 않는다. |
| `wells/coverage_v1.json` | EIA 월간, 브라질 주별, ANP 목록, SGC 개수 및 페이지별 자료, 태국 파일의 URL·바이트·SHA256·수집일을 기록했다. ANP 유정별 입력은 BRA/index.json에 있다. |

### 갱신

```sh
python3 -B refresh_external.py --monthly-only                  # 차이 확인
python3 -B refresh_external.py --monthly-only --write-draft    # 검토용 파일 교체
python3 -B -m unittest discover -s tests
```

전체 실행에서는 --monthly-only를 뺀다. --offline DIR로 재현할 때는 기존 원본에 wells/coverage_v1.json의 inputs 키와 같은 파일명(eiao, co0~co12, cn, thcsv, brindex, bro, brg)과 BRA/index.json의 inputs에 기록된 14개 추가 CSV를 사용한다. 원본은 앱 밖에 둔다. 기존 월간 GitHub 보고에 외부 자료 49개를 연결했다. 그중 이번 추가분은 33개다. ANP 목록 HTML은 2024년 이후 생산 CSV 링크 집합을 비교해 새 분기와 연도 추가를 알린다. 새 기준·단위·재사용 조건 확인 후 volumes.INPUTS를 갱신한다. 다른 출처는 고정 주소를 점검한다. 변경·누락은 자동 게시하지 않는다. 원본 축소나 과거 관측 누락은 재검토가 필요하다.

## 아프리카 · 2026-12-21

- `regional.AFRICA`는 MENA에서 이미 처리한 DZA·EGY·LBY·MAR·TUN을 제외한 52개 국가·지역이다. EIA가 별도로 보고하는 REU도 포함했다. `index.json`은 지도 피처나 국가별 시설 파일이 없어도 지역 범위에 속한 ISO3를 제공한다. 시설 파일이 있는 곳은 38개 국가·지역이다. `country_summary.json`과 에너지 파일은 시설 유무와 독립적으로 조회한다.
- 1,231개 시설 중 위치 검증을 통과한 곳은 1,098개다. 9개는 국경 판정 불일치, 124개는 좌표 미수록으로 남겼다. `audit/geo_check_report.json`의 africa, regional_metals.africa, mismatches에서 확인한다. 세네갈·모리타니 공동 프로젝트의 국가와 소속 가스전의 국가는 별도로 보존한다.
- `africa.py`는 생산 이력 55쌍, USGS 연감과 ICMM 117쌍, USGS 연감과 GIS 31쌍을 명시한다. Wikidata로 좌표를 확인한 2곳을 포함해 광산 28곳, 가공공장 4곳, 제련소 1곳이다. 좌표는 28곳이 근사, 5곳이 정확으로 분류됐다. 부룬디 Gakara와 마다가스카르 Mandena는 희토류 광산이다. 연감상 비가동 시설도 포함하므로 status_raw와 판본을 표시한다.
- EIA 월별 원유는 2026년 8월까지 14,429건이다. 국가별 연간 관측은 원유 1,181건, 가스 1,325건, 석탄 1,336건이다. 레위니옹의 가스는 2011년, 석탄은 2021년이 마지막 값이다. 표에 없는 연월은 비워 둔다. 월별 건성 천연가스·석탄과 개별 유정의 월별 실적은 확보하지 못했다.

### 아프리카 시추공과 추가 월간 자료

`New for anti/public/data/` 아래에서 조회한다. 월별 국가 통계와 시설별 생산량은 서로 독립적이다.

| 파일 | 화면에서 지켜야 할 구분 |
|---|---|
| `wells/IHFC/index.json`, `wells/IHFC/<ISO3>.json` | 아프리카 33개 국가·지역 802곳과 러시아 육상 145곳·해상 10곳에 과거 탄화수소 탐사 시추 지점이 있다. 기준은 관측소의 ID_parent다. 이 이름은 실제 유정의 공인 식별자와 다를 수 있다. 현재 생산 여부와 생산 유종, 운영사는 미확인이다. 국가별 파일이 없는 경우 점을 그리지 않는다. |
| `energy_production/monthly_v1.json` | EIA International의 리스 콘덴세이트 포함 원유. 천 배럴/일. |
| `energy_production/africa_monthly_v1.json` | steo.countries[ISO3]에서 history와 outlook_only를 구분한다. 백만 배럴/일. 두 EIA 원유 시계열은 정의와 단위가 달라 이어 붙이지 않는다. ngpl은 가스 처리 과정에서 분리하는 액체의 생산량으로 단위는 천 배럴/일이다. 천연가스 생산량 그래프에는 사용하지 않는다. |
| `resource_monitor/countries/<ISO3>.json` | 2018년판 USGS 유전은 africa_gis 접두사를 사용한다. detail.scope가 field_group이면 광구 내 여러 유전이 한 점으로 보고된 경우다. 나이지리아 5건과 동남아 4건은 기존 GEM ID에 detail.location_source_key와 location_source_id를 표시한다. |
| `resource_monitor/country_summary.json` | 광산 지분은 facility_refs의 equity에 있다. 연결된 시설의 detail.equity_history에도 같은 행이 있다. 2024 연감의 시설·품목별 지분이므로 행별로 원본 ID를 확인하고 중복 합산하지 않는다. |
| 정유소 | owners는 Climate TRACE의 공시된 이름·출처 ID다. share_pct와 소유 기준일은 미상이다. detail.historical_refinery는 2017~2018년 이력이다. capacity는 처리 실적과 구분한다. |

```sh
python3 -B refresh_africa.py                     # 시추공, 해역 및 EIA 추가 자료 변경 검사
python3 -B refresh_africa.py --write-draft       # 원본과 기존 관측을 검증한 뒤 초안 작성
python3 -B refresh_africa.py --offline DIR       # 외부 폴더에 heat.zip, sea.json, arctic.json, STEO.zip, eiao 필요
python3 -B refresh.py                            # 시설 및 정유소 소유주 원본 검증과 변경 검사
python3 -B -m unittest discover -s tests
```

기존 월간 GitHub 점검에서 공개 입력과 IHFC 배포 파일 목록을 비교한다. main 반영 후 실행되며 자동 게시하지 않는다. EIA International 원본이 바뀌면 먼저 `refresh_external.py`로 기존 국가 원유 시계열과 새 입력을 검토·재생성하고 `refresh_africa.py`를 실행한다. 같은 날짜의 다른 단위 자료가 섞이지 않도록 기존 원유 파일에 연결된 해시를 대조한다. 정유소 상세 변경 시 같은 출처 ID·국가·이름과 이용 조건을 재확인하고 `refinery_inputs.json`의 해당 SHA256·바이트 수·수집일을 갱신한다. 월간 보고에서 변경이 감지된 자료는 이전 JSON을 유지한 상태로 검토한다.

### 아프리카 기업·사업 자료

`manifest.africa_supply`가 가리키는 `africa_supply.json`은 지역 상세 조회용 파일이다. 국가별 시설 수와 지도 점은 기존 index와 countries에서 읽는다.

- `yearbook_links[facility_ref.row]`에서 운영사와 지분 보유자의 LEI를 찾는다. 지분은 원래 USGS 2024 행의 equity만 사용한다. `linked_id`가 없으면 지도에 표시하지 않는다. 같은 광산의 여러 품목 행을 합산하지 않는다.
- `gem_reported_parents[facility.id]`는 GEM의 모회사 표기다. 기니 시만두 두 광구와 아프리카 유전·가스전에 적용한다. 현지 운영사, 소유주, GEM 모회사와 회계상 연결재무제표 작성 주체는 다른 역할이다.
- `companies[lei]`는 법인명, 등록 관할, 법적 주소 국가, 본사 국가, 등록 상태와 자료 갱신일을 담는다. 국가는 원문 ISO2다. `ultimate_accounting_parent.lei`는 GLEIF가 공시한 최상위 연결 주체다. 공시 예외는 null과 reporting_exception으로 유지한다. 이를 실소유자나 지배 국가로 간주하지 않는다. LAPSED·RETIRED는 등록 상태를 함께 표시한다.
- `projects`에 2024년 10월 당시의 개발 단계를, `events`에 연감의 별도 사건을 기록했다. 개발 계획을 생산 실적이나 현재 가동 상태로 표시하지 않는다. `reported_output`의 combined와 operator 실적은 소속 광산에 배분하지 않는다. 나이지리아의 좌표 대기 ID는 `nga_fields_without_coordinates`에 있다.
- 재생성은 기존 `refresh.py`를 쓴다. 기업 이름과 LEI의 명시적 대응, 응답 크기·해시와 수집일은 `gleif_inputs.json`에 있다. 변경되면 해당 법인과 연결 공시 양쪽의 상태와 식별자를 확인한다. 공개 원본의 갱신은 기존 월간 GitHub 점검에서 감지한다. 변경 검토 후 고정 정보를 갱신하고 검토본을 다시 만든다.

## 러시아 · 2026-12-21

`regional.RUSSIA`는 RUS만 포함한다. 러시아 샤드의 기존 691개 좌표 기록은 보존하고 정유소 38곳, 비철 제련소 13곳, 가공공장 1곳을 추가했다. 시추공과 국가 통계는 이 시설 수에 포함하지 않는다.

- `countries/RUS.json`의 detail에서 유전·가스전 프로젝트, 석탄광의 연간 보고량, 철광석 광산의 모회사, 제철소 설비와 모회사 정보를 확인한다. `country_summary.json`의 RUS에는 19개 품목의 국가 통계·원본별 추정치·시설 참조가 있다. 같은 해에도 단위와 생산 단계가 다른 값은 별도 계열이다.
- `manifest.russia_supply`가 지정한 파일에서 facility_links[시설 ID]와 yearbook_links[USGS 원본 행 ID]를 조회한다. 이름별 법인번호로 companies[LEI]를 찾는다. 법인 등록정보의 갱신 상태와 GEM·Climate TRACE·USGS의 명칭과 역할을 함께 표시한다. relationship_review가 있는 공시는 관계가 만료된 상태다. 지배구조를 확정하지 않는다.
- `processing_references`는 좌표가 없는 솔리캄스크 희토류 추출 근거다. `equity_review`의 우도칸 지분 자료는 출처 간 불일치 때문에 지도와 확정 지분 이력에서 제외한다. 확인 전까지 양쪽 근거를 함께 보관한다.
- 에너지 파일은 `../energy_production`에 있다. national_v1의 원유·건성 천연가스·석탄은 연간, monthly_v1의 리스 콘덴세이트 포함 원유와 russia_monthly_v1의 NGPL은 월간이다. NGPL은 가스 처리 과정에서 분리한 액체다. 천연가스 생산량 그래프에 쓰지 않는다.
- 시추 자료는 `../wells/IHFC/index.json`의 shards에서 RUS.json을 찾는다. 스키마 이름은 ihfc-regional-v1이다. 246개 관측이 155개 지점으로 묶인다. 시추 지점의 이름에 여러 번호가 있어도 개별 유정으로 쪼개지 않는다.
- 일반 시설은 `refresh.py`, 국가별 연간·월별 원유는 `refresh_external.py`, IHFC와 월별 석유 보조 계열은 기존 `refresh_africa.py`가 함께 재생성한다. 월간 GitHub 점검은 고정 원본과 변경 여부를 대조한다. 공개본 변경은 검토 후 각 명령에 `--write-draft`를 붙여 수행한다. GLEIF는 gleif_russia.json, 정유소는 refinery_inputs.json의 대응표와 해시도 함께 확인한다.

### 러시아 생산 이력과 위치 검토

- `source_key=jasansky`인 러시아 시설 생산 기록은 47곳의 보고 ID 48개, 564건이다. ICMM 이외의 GEM 시설에도 붙는다. 시설이 같아도 GEM 연산율·연간 보고량과 출처별로 따로 표시한다. 석탄은 원본 두 행의 값과 근거가 같을 때 `row`와 `paired_row`를 한 건에 보존한다. 원탄·정탄을 따로 더하지 않는다.
- `icmm:ICMM13814`에서 두 제련소의 생산량은 `facility_id`별로 구분하고 `reporting_unit`으로 표시한다. 과거 소유 기록도 동일한 보고 ID에만 연결한다. 철광석은 원광·정광·펠릿을 `basis`별로 구분한다.
- `energy_production/russia_monthly_v1.json`의 `ngpl`, `crude_ngpl_other`, `total_petroleum_liquids`, `other_liquids`, `refinery_gain`은 EIA 원문별 계열이다. 각 `countries.RUS[YYYY-MM]`의 순서는 값, 원문, CSV 레코드 번호다. 단위는 천 배럴/일이다. 합계 계열과 구성 계열은 범위가 겹친다. 정제 공정의 부피 증가는 정유소 처리량으로 쓰지 않는다. 기존 월이 사라지면 갱신을 중단한다.
- `russia_supply.json`의 `location_review[시설 ID]`에서 위치 검토 사유와 참고 문서를 찾는다. 근거 미확보 시 reference와 locator가 null이다. 이 목록은 `review/decisions.json`의 승인과 별개다.

### 러시아 광상·석탄광 위치와 탐사 시추 지점 · 2026-12-21

`resource_monitor/russia_supply.json`에는 시설과 별도로 조회하는 다음 항목이 있다.

- `rare_earth_geology.points[USGS ID_No]`에 희토류 지질 기록 111건이 있다. 원본 분류 `category_raw`가 Deposit인 광상은 23건이다. 나머지는 산출지 또는 광화 징후이며 물음표가 있는 분류는 원문을 유지한다. `production_raw`는 과거 조사 기록이다. 가동 광산 수, 생산량, 광산 입구 위치로 전용하지 않는다. 개별 광상과 상위 복합체가 함께 수록될 수 있다. `held`에는 위치 주석 36건과 경계 충돌 1건이 있다.
- `coal_locations[시설 ID]`는 기존 석탄광의 출처 행정구역과 좌표 대조 결과다. `source_region`은 GEM 원문을 명시적 표로 변환했고 `map_region`은 Natural Earth Admin 1과 대조한 값이다. `ok`는 두 표기가 일치한다. `review`는 불일치, `map_only`는 출처 표기 없음, `no_point`는 좌표 없음이다. 좌표와 국가 판정은 기존 시설에서만 읽는다.
- `rig_count`는 Baker Hughes의 러시아 집계 제외 근거다. 값은 null이며 `not_covered`로 표시한다. `rig_count_v1.json`에 러시아가 추가되면 기존 점검에서 검토를 요청한다.

`wells/IHFC/RUS.json`의 `label_scope`는 원본 이름의 번호 표기만 구별한다. 번호 하나(single_number) 126곳, 여러 번호 또는 범위(multiple_or_range) 28곳, 미분류(unclassified) 1곳이다. `publication_years`는 문헌 연도다. `depth`는 출처의 시추공 측정 깊이(m)다. 육상은 `map_region`, 해상은 `country_basis=VLIZ:5690`으로 근거를 구분한다. 생산 유정·시추 리그 수로 세지 않는다.

재생성 전에 `refresh.py`의 공개 원본 캐시에서 `ne_10m_admin_1_states_provinces.zip`과 `Global_REE_occurrence_database.xlsx`를 확인한다. 오프라인 시추공 빌드는 `wells/IHFC/index.json`에 등록된 별도 북극해 응답 `arctic.json`도 필요하다. IHFC와 북극해 경계가 바뀌면 기존 판본을 검토한 후 교체한다.

### 중남미·카리브해 위치 보강 · 2026-12-21

`public/data/resource_monitor/manifest.json`의 `latin_america_supply`가 지정하는 파일에서 `countries[ISO3]`를 조회한다. 47개 국가·지역을 대상으로 한다.

- `rig_key`가 있으면 `public/data/rig_count_v1.json`의 `by_country[rig_key]`와 `by_country_drill_for[rig_key]`를 읽는다. 월은 국가별 기간 배열을 따른다. 12개국 중 페루는 2026-04의 0이 마지막이며 5월 이후의 값은 없다. 키가 null이면 이 파일에 연결할 국가 계열이 없다.
- `coal_locations`는 기존 GEM 시설 ID로 조회한다. 석탄광 52곳의 출처 행정구역과 지도 위치를 대조했다. 원본 좌표와 정확도는 기존 시설 파일에서 읽는다.
- `rare_earth_geology.points`에서 원본 ID_No별 좌표를 조회한다. 지질 기록 168건 중 Deposit은 37건이다. 물음표가 붙은 범주도 구분한다. 광산 개수와 생산량으로 합산하지 않는다. 위치 주석이 있는 80건과 경계 불일치 24건은 held에 남겼다. null은 이 판본에 해당 지역 참조가 없는 경우다.

시추 자료는 `public/data/wells/latin_america/index.json`의 shards에서 ISO3로 시작하는 경로를 읽는다. 아르헨티나의 `ARG/active-*.json`은 2025-02-04 기준 ACTIVE와 PRODUCING이 일치한 기록이다. `ARG/other-*.json`에는 폐공·관측·일시 중지 등의 다른 상태가 있다. 모든 지점의 위치는 WGS84이며 원본 기하와 속성 좌표가 일치해야 한다. 시추공명은 중복될 수 있으므로 id로 식별한다. source_id는 원본 FAC_ID, row는 해당 OGIM 판본의 fid다. 운영사 정보와 생산량을 구별한다.

멕시코·볼리비아·페루·칠레의 `<ISO3>/ihfc.json`은 과거 탄화수소 탐사 시추 지점이다. 현재 생산 유정 수로 쓰지 않는다. 브라질은 기존 BRA 원본, 콜롬비아·베네수엘라는 SGC, 아르헨티나는 OGIM을 우선하므로 이 4개국에는 IHFC 지점을 중복으로 제공하지 않는다.

```sh
python3 -B refresh.py                            # 기존 시설 및 행정구역·희토류 검증
python3 -B refresh_latin.py                      # 유정·시추 자료 검증과 차이 확인
python3 -B refresh_latin.py --offline DIR        # heat.zip, latin_sea.json, parts/가 있는 외부 캐시
python3 -B refresh_latin.py --write-draft        # 검토한 자료를 초안에 반영
python3 -B -m unittest discover -s tests
```

온라인 빌드는 기본 캐시의 latin_wells 아래에 원본을 둔다. 경계 파일 world.json과 Natural Earth 국가 경계는 기존 시설 캐시에서 읽는다. OGIM은 고정 판본의 필요한 바이트 구간만 원래 오프셋에 배치해 SQLite 읽기 전용으로 조회한다. 다운받은 구간마다 SHA256을 대조하며 임시 파일은 다른 레이어 조회에 사용할 수 없다. 새 판본이 나오면 출처 카탈로그, 라이선스, 연속 FID 범위, 필요한 구간과 상태 분류를 다시 확인한다. 기존 위치의 삭제·이동이나 판본 교체는 검토 대상이다. 기존 월간 GitHub 점검은 새 배포판과 경계 원본 변경을 보고하며 자동 게시하지 않는다.

### 중남미·카리브해 추가 자료와 갱신 후보 · 2026-12-21

기존 GitHub 월간 점검은 공개 원본의 변경 여부와 정적 JSON 정합성을 검사한다. 매월 2일 10시 23분 한국 시간에 실행되며 재빌드와 배포는 하지 않는다. 이 브랜치를 반영하면 정유소 상세 61건은 기존 공개 파일 목록에서 검사하고, NGPL은 원유와 같은 EIA CSV를 사용한다.

다음 명령은 이 디렉터리에서 실행한다. OUT은 저장소 밖의 아직 존재하지 않는 디렉터리다. 오프라인 캐시에는 eiao와 ct-owner-원본번호.json 61개가 필요하다.

```sh
python3 -B latin_draft.py --out "$OUT"
# 같은 명령을 외부 캐시로 재현할 때는 별도 경로를 쓴다
python3 -B latin_draft.py --offline "$CACHE" --out "$OFFLINE_OUT"
python3 -B validate.py --draft
```

- latin_monthly_v1.json은 국가별 NGPL이다. crude_review.json은 원유와 리스 콘덴세이트 대조용이다. 두 계열의 단위는 천 배럴/일이다. 월별 천연가스나 개별 유정 생산량에 대입하지 않는다. 공유 CSV가 바뀌면 기존 원유 및 다른 지역의 EIA 계열도 함께 검토한다.
- ownership_review.json은 정유소별 기존 소유주와 새 소유주, 변경된 원본 메타데이터를 비교한다. 정유소의 이름·국가·좌표 변경, 소유주 전부 누락, 과거 월 삭제는 중단 사유다. 검토 후 refinery_inputs.json에 승인한 핀을 적용하고 refresh.py로 재생성한다. 자동 적용하지 않는다.
- OGIM과 IHFC는 refresh_latin.py로 대조한다. OGIM 새 판본은 구간과 출처를 다시 확인해야 한다. ARG, MEX, PER, BOL의 지점은 OGIM 자료를 먼저 읽는다. MEX, PER, BOL에서 ihfc.json은 과거 탐사 기록 전용이다. 두 자료의 개수를 합쳐 현재 유정 수로 쓰지 않는다.
- 시설 빌드에는 추가로 latin_sea.json이 필요하다. fetch_gem.py의 공개 자료 수집 또는 온라인 refresh.py가 받는다. 검토 대기열의 해상 판정 근거로만 사용한다.

### 중남미 국내 원본 보강 · 2026-12-22

`manifest.json`의 `latin_primary`가 가리키는 `latin_primary.json`에서 BRA, CHL, ECU를 읽는다. 기존 국가 시설·유정·국가 통계 파일은 유지한다. 새 시설 유형이나 원자재 키를 추가하지 않았다.

- BRA.monthly는 ANP가 발표한 월별 전국 원유·천연가스 일평균이다. ANP 표의 원문 단위를 그대로 표시한다. EIA 원유·리스 콘덴세이트 및 NGPL과 별개다.
- BRA.concessions.fields와 BRA.refinery_groups.sites는 기존 GEM·Climate TRACE 시설 ID로 조회한다. 계약 지분, 소속 그룹, 운영사 변경 이력은 각각 의미가 다르다.
- ECU.wells는 살리나스 조사 표본이다. 전체 에콰도르 유정이나 현재 가동 수로 표시하지 않는다. status_raw는 숫자 코드 원문이다.
- CHL.copper.series는 월별 출처 열로 나눈다. 각 항목의 id가 기존 광산 ID다. 같은 광산에도 제품별로 두 열이 있을 수 있다. 보고된 0을 보존하고 누락 월을 보간하지 않는다.

`latin_inputs.json`은 고정 원본 목록, `latin_links.json`은 승인한 시설 ID·표기 대조표다. 월간 점검은 브라질 월보 목록, 칠레 이용 조건과 파일 변경을 검사한다. 신규 월보를 추가할 때 원문 기간, 표의 Total 행과 단위, 실제 페이지, 원본 메타데이터를 검토한다. 브라질 월보는 2025년 12월에 연간 부록이 앞에 붙어 21쪽이다. 다른 이번 판본은 11쪽이다. 새 원본을 승인한 뒤 기존 refresh.py와 validate.py를 사용한다.

```sh
python3 -B refresh.py --cache "$CACHE"
python3 -B refresh.py --cache "$CACHE" --offline --write-draft
python3 -B validate.py --cache "$CACHE" --draft
python3 -B -m unittest discover -s tests
```

유료 원본을 인용한 표, 국가별 자료가 없는 월, 변경된 ID의 미확정 연결은 그대로 보류한다. 공개본 변경은 검토 후 별도 PR로 진행한다.

### 리튬·희토류와 정유소 지분

`latin_materials.py`가 `latin_primary.json`에 다음 항목을 추가한다. 출처 키는 `manifest.sources`를 참조한다.

- `lithium.annual.projects`는 연간 탄산리튬환산량(LCE), `quarterly`와 `issuer_quarterly`는 각각 아르헨티나 정부와 기업이 발표한 분기별 탄산리튬 생산량이다. 같은 기간의 값을 합치지 않는다.
- `rare_earths.years`는 브라질 Pela Ema 광산의 연간 TREO 함유량이다. 확정된 시설 ID가 없으면 지도에 점을 추가하지 않는다.
- `refinery_equity.sites`는 Climate TRACE 대조 결과다. 원본 행 번호는 헤더가 1인 CSV 레코드 순서다. `issuer_disclosures`에는 시설을 명시한 기업 공시만 담는다. `corporate_history`의 기업 지분과 거래는 정유소 자체 지분에 복사하지 않는다.

기존 월간 공개 파일 점검이 PDF 6건의 변경과 Climate TRACE CSV의 개정을 감지한다. PDF는 고정 URL의 변경만 확인한다. 새 호 발간과 SEC 공시 4건은 수동 검토한다. 새 자료 반영 시 원문 기간·표·단위·식별자를 대조한 뒤 `latin_inputs.json`, `latin_materials.py`와 테스트를 함께 갱신하고 위 재빌드 절차를 실행한다. 원본 경로와 출처별 제한은 [SOURCES.md](SOURCES.md)를 참조한다.

### 오세아니아

`regional.OCEANIA`는 유엔 M49의 29개 국가·지역 코드다. `manifest.oceania_supply`에서 지역별 시설 수, 검토 대기 시설 ID, 정유소 ID, 리그 조회 키와 보조 EEZ 판정 파일을 찾는다. 시설 상세는 기존 국가 파일에서 읽는다. 지도에 없는 도서 지역은 ISO3로만 조회할 수 있다. 위치가 없거나 불일치한 시설을 국가 중심점에 놓지 않는다.

`energy_production/national_v1.json`과 `monthly_v1.json`에는 EIA 원본의 국명·코드가 일치한 16개 국가·지역을 추가했다. `energy_production/oceania_monthly_v1.json`은 천연가스에서 분리한 액체(NGPL)를 별도로 제공한다. 기간은 국가와 계열마다 다르다. 마지막 달을 연장하거나 원유와 합치지 않는다.

`wells/oceania/index.json`의 shards에서 해당 ISO3로 시작하는 파일만 읽는다. 호주는 OGIM의 정부기관별 등록 자료, 뉴질랜드와 파푸아뉴기니는 IHFC 탐사 지점이다. 자료 기준일은 각각 index.ogim.agencies 또는 index.ihfc에서 읽는다. 시추공의 상태·운영사는 원본 시점의 정보다. 유전 대표점과 개별 시추공의 수를 분리한다.

기존 공개원본 점검용 캐시를 사용한다. 온라인 실행은 검토된 판본을 다시 받는다. 오프라인 실행 시 외부 폴더에 `parts/`, `heat.zip`, `sea.json`, `eiao`, EIA 연간 원본 3개(`petroleum_annual.full`, `naturalgas_annual.full`, `coal-prod_annual.full`)를 준비한다. 기본 실행은 차이만 보고한다.

```sh
python3 -B refresh_oceania.py --cache "$CACHE"
python3 -B refresh_oceania.py --cache "$CACHE" --offline "$CACHE/oceania" --write-draft
python3 -B refresh.py --cache "$CACHE" --offline --write-draft
python3 -B validate.py --cache "$CACHE" --draft
python3 -B -m unittest discover -s tests
```

오프라인 시설 빌드에는 같은 해양경계 응답이 `$CACHE/oceania_sea.json`으로도 필요하다. 원본 변경 시 먼저 해시와 기관별 자료 범위를 검토한다. 연간·월간 공통 파일에 기존 국가의 관측이 빠지거나 시추 지점이 이동·삭제되면 자동 교체를 중단한다. 월간 GitHub 점검은 변경을 보고하며 원본 반영과 배포에는 별도 검토가 필요하다.

## 미개발 자원과 탐사구역 · 2026-12-22

`manifest.json`의 `prospects`가 가리키는 `prospects.json`은 선택 조회용이다. `additive=false`다. 국가별 시설 수나 생산량에 더하지 않는다.

- `countries[ISO3].by_stage`는 GEM 시설 ID 목록이다. 이름·소유주·위치·출처는 같은 국가의 기존 JSON에서 읽는다. 발견(discovered), 개발 중(in-development), 제안(proposed), 휴지(mothballed), 보류(shelved)를 분리한다. 운영 중인 광산의 확장 계획, 취소, 폐쇄, 미상은 제외한다. `held`는 목록에만 표시한다. 배열이나 국가가 없으면 해당 판본에서 확인된 참조가 없다는 뜻이다.
- `australia_minerals`는 호주 지질조사국의 2025년 12월 기준 자료다. 개발 단계 28건, 관리·휴지 42건, 광상 421건이다. `exact_matches`는 같은 이름과 소수 5자리 좌표의 기존 광산 ID다. 같은 이름만으로 합치지 않는다. 원문에서 +/- 뒤의 광물은 `possible_commodities`로만 표시한다. 지원하지 않는 광물도 `commodities_raw`에서 확인할 수 있다.
- `eastern_mediterranean`은 해상 유·가스전 선별 목록이다. 좌표 표시에는 위의 동일한 held 규칙을 적용한다. `areas`는 별도 구역 자료다. geometry가 있는 경우에만 GeoJSON 도형을 표시하고 중심점을 생성하지 않는다. 자료별 기준일은 manifest의 sources[source_key]에 있다.
- `prospect_inputs.json`은 기존 월간 점검과 빌드에 함께 쓰인다. 변경된 판본은 건수·상태·사용 조건·좌표계를 확인하고 테스트와 함께 갱신한다. 매월 자동으로 현행 개발 단계나 생산량을 추정하지 않는다. 고정된 관보의 확인만으로 후속 허가를 알 수 없다. 원본 응답이 비거나 오류가 나면 기존 공개 파일은 유지한다.

검증은 위의 전체 refresh와 `python3 -B -m unittest discover -s tests -p test_prospects.py`로 실행한다. 자료 갱신 후에도 기존 시설 수와 누락·불일치 판정이 임의로 변하지 않았는지 확인한다.

## MENA와 동남아 보강 · 2026-12-22

기존 MENA 18개 국가·지역에 사우디를 더하고 동남아 11개국을 포함한다. 화면 진입점은 `resource_monitor/manifest.json`의 `mena_sea_supply`다. 이 파일의 well_index, ngpl, steo_crude, thai_series 경로는 public/data 기준이다. 지도 예시와 보류 사유는 [인계 문서](../../../docs/ops/handoff/2026-12-22-codex-resource-mena-sea.md)를 참고한다.

1. 외부 캐시에 기존 GEM·USGS 원본과 지도 파일을 준비한다. `python3 -B refresh.py --cache DIR --offline --write-draft`로 시설과 USGS 보충 좌표를 검증·작성한다.
2. `python3 -B refresh_mena_sea.py --cache DIR`는 시추공, 해양 경계, 월별 자료를 임시 폴더에 수집해 검증하고 차이를 출력한다. 검토본 작성 시 `--write-draft`를 붙인다. EIA 판본 변경 시 공통 monthly_v1.json과 coverage_v1.json을 먼저 검토·갱신한다.
3. 오프라인 실행은 `--offline INPUT_DIR`을 추가한다. 이 폴더에는 heat.zip, eez.json, eiao, STEO.zip, thoil, thgas, thcond 및 각 태국 입력의 이름 뒤에 -catalog.json을 붙인 세 메타데이터 파일이 필요하다. IHFC와 EIA는 기존 공통 검증값을 사용한다. 태국과 VLIZ는 mena_sea_inputs.json에 주소와 검증값이 있다.
4. `python3 -B validate.py --draft --cache DIR`와 `python3 -B -m unittest discover -s tests`로 결과를 검사한다. 기존 월간 점검이 DMF 세 목록과 세 CSV, VLIZ 경계를 감시하고 원본 변경과 실패를 보고한다. 새 판본을 승인할 때 목록의 단위·이용 조건·파일명과 누락 행, 전체 건수, 국가 대응 및 위치 판정을 대조한다. 리그 원본 갱신은 기존 Baker Hughes 내보내기 절차를 사용한다.
5. EIA STEO는 아프리카와 같은 입력과 월간 점검을 사용한다. 갱신 시 국가명, geography, 마지막 실적월, 단위, 이전 월의 누락 여부를 확인한다. 새 기준월이 승인되면 회귀 테스트의 기간과 건수도 함께 검토한다. 태국 block_refs는 csv_records 목록에 있는 행만 연결한다.

## CIS·중앙아시아 1차 · 2026-12-23

- `regional.CIS`는 KAZ UZB TKM AZE KGZ TJK ARM GEO MDA BLR이다. GEM 상세(프로젝트, 연도별 생산, 설비)는 2026-12-24에 채웠다([GEM 상세 보충](#gem-상세-보충--2026-12-24)).
- `cis.py`에 USGS-ICMM 연결 44건과 연도별 이력 연결 14건을 둔다. 두 후보가 있거나 운영사가 충돌하는 시설은 연결하지 않는다.
- `cis_draft.py`는 GEM 통합문서 없이 공개 자료만 갱신한다. 대상은 `STAGED_REGIONS`(CIS, 우크라이나, 몽골, 북미, 동북아, 남아시아)다. ICMM·USGS·Jasansky 연결을 전 세계에서 다시 계산하고, 대상 밖의 국가가 커밋된 JSON과 다르면 중단한다.
- `refresh_cis.py`는 `wells/cis`(IHFC 과거 탐사 시추 지점)와 `energy_production/cis_monthly_v1.json`(STEO 실적 구간, NGPL)을 만든다. STEO 전망 구간은 저장하지 않는다. 해상 지점은 원본의 좌표 오차 0.083도 안에서 국가가 같을 때만 채택한다.

```sh
python3 -B cis_draft.py --cache DIR [--live-refineries DIR]      # 차이만 확인. --write-draft로 저장
python3 -B refresh_cis.py --cache DIR                             # 차이만 확인. --write-draft로 저장
```

`--live-refineries`는 고정된 Climate TRACE 목록을 더는 내려받을 수 없을 때 쓴다. 기존 정유소 248곳의 이름·좌표·처리용량이 같아야 통과한다.

새 지역을 GEM 상세 없이 먼저 올릴 때는 `GEM_PENDING`에 넣는다. 그동안 `audit/geo_check_report.json`의 국가별 status가 `gem_detail_pending`이다. 상세를 채울 때 `GEM_PENDING`에서 빼면 `STEEL_REGIONS`와 `HISTORIES`에는 자동으로 들어간다.

### 2차 · 우크라이나와 몽골

- CIS 회원국이 아니므로 `regional_detail`에 `ukraine`, `mongolia`로 따로 둔다. GEM 상세와 갱신 명령은 1차와 같다.
- `ukr_mng.py`에 몽골의 USGS-ICMM 연결 4건과 오유톨고이 연도별 이력 연결이 있다. 우크라이나 ICMM 3곳은 이름이 맞는 USGS 시설이 없어 연결하지 않았다.
- 시추공과 NGPL은 `wells/ukr_mng`와 `energy_production/ukr_mng_monthly_v1.json`에 있다. 두 지도의 국가가 다른 시추 지점은 제외한다.
- MCS의 `s`는 반 단위 미만이라는 뜻이다. 숫자로도 0으로도 저장하지 않는다.

## 북미 · 2026-12-23

- `regional.NORTH_AMERICA`는 USA CAN GRL이다. 멕시코는 시설과 이력을 이미 읽은 `latin_america`에 그대로 두고 국내 월간 자료만 더했다. 세 나라의 GEM 상세는 2026-12-24에 채웠다([GEM 상세 보충](#gem-상세-보충--2026-12-24)).
- `north_america.py`에 캐나다 USGS-ICMM 연결 44건, 미국·캐나다 연도별 이력 연결 53건, 정유소 연결이 있다. 이름이 정확히 같고 후보가 하나이며 주가 맞는 것만 연결했다. 보류한 이름은 파일 주석에 있다.
- 미국은 광물연감 3권에 없어 상품요약의 미국 표(2021~2025)를 쓴다. `usgs.US_SALIENT`가 채택한 행이다. 재활용, 선철, 알루미나는 넣지 않는다.
- `country_summary.json`의 세 나라에는 `not_published` 배열이 있다. `W`는 비공개, `—`는 출처가 생산 없음으로 적은 표시다. 어느 쪽도 숫자로 바꾸지 않는다.
- 정유소의 `detail.eia_refinery`는 2026-01-01 기준 EIA 처리용량이다. `listed: false`는 그 목록에 없다는 뜻이고 폐쇄 시점을 뜻하지 않는다.
- `refresh_north_america.py`가 만드는 파일은 아래와 같다. 정의와 단위가 국제 통계와 달라 합치지 않는다.

| 파일 | 내용 |
|---|---|
| `energy_production/usa_domestic_v1.json` | 주별 월간 원유(천 배럴/일)와 시장 출하 가스(백만 입방피트), 전국 건성 가스와 석탄, 주별 연간 석탄, 우라늄 정광, 2025년 석탄광 목록 |
| `energy_production/can_domestic_v1.json` | 주별 월간 원유(m³), 판매 가능 가스(천 m³), 석탄(천 톤). `withheld`는 통계청 비공개 달이다. |
| `energy_production/mex_domestic_v1.json` | 월간 금속·석탄·철광석 펠릿 9품목. 공개 파일이 2025-03에서 끝난다. |
| `energy_production/north_america_monthly_v1.json` | EIA NGPL(USA CAN GRL)과 STEO 멕시코 원유 실적 구간 |
| `resource_monitor/port_cargo.json` | 미국 항만 93곳의 2023년 품목별 물량(쇼트톤) |

- `areas[이름]`은 `start`와 값 배열이다. 출처에 없는 기간은 null이다.
- `port_cargo.json`은 이 스크립트만 쓰고 `build.py`는 만들지 않는다. 항만 연결표는 `north_america_ports.json`이다. 공병단 자료에는 LOCODE와 좌표가 없어 항만 이름과 주로 검토했다.
- 석탄광 목록은 좌표가 없어 GEM 시설과 연결하지 않았다.

```sh
python3 -B cis_draft.py --cache DIR --live-refineries DIR   # 북미도 함께 갱신한다
python3 -B refresh_north_america.py [--offline DIR]         # 차이만 확인. --write-draft로 저장
```

EIA 묶음 파일은 거의 매일 바뀐다. 실행하면 새 해시와 수집일을 `north_america_inputs.json`에 적고, 이미 발표한 기간이 사라지면 중단한다.

### 동북아 · 2026-12-23

- `regional.NORTHEAST_ASIA`는 CHN JPN KOR TWN HKG다. 출처의 국가 표기를 ISO3로만 연결한다. 북한은 다음 단계이며 화면과 국가 집계에 없다.
- `northeast_asia.py`에 USGS-ICMM 연결 32건과 연도별 이력 연결 10건을 둔다. USGS의 "Site in 지명" 행은 한 도시에 회사가 여럿이라 연결하지 않는다.
- 한국 5곳과 대만 2곳은 USGS 인도·태평양 지도 자료의 좌표를 쓴다(`usgs_geo.ASIA_POINTS`).
- 중국 희토류의 USGS 연감 값은 정부 할당량이다. 각 값에 `measure: quota`와 `stage`(`mining` 채굴, `smelting_separation` 제련·분리)를 붙인다. 두 단계를 더하지 않는다. 단계의 근거는 연감 국가보고서 본문이며, 본문이 바뀌면 `quota_stages`가 중단한다.
- `resource_monitor/northeast_asia_supply.json`은 USGS 희토류 산출지다. 시설 수나 생산량에 넣지 않는다.
- `energy_production/northeast_asia_monthly_v1.json`에는 EIA NGPL과 대만 정부의 월간 자체 생산(`official.TWN`, 천 석유환산톤)이 있다. 배럴 값과 비교하거나 더하지 않는다.
- `wells/northeast_asia`는 IHFC 과거 탐사 시추 지점이다. 중첩 주장 해역과 공동 수역의 지점은 넣지 않는다.

```sh
python3 -B cis_draft.py --cache DIR --live-refineries DIR   # 동북아도 함께 갱신한다
python3 -B refresh_northeast_asia.py --cache DIR            # 차이만 확인. --write-draft로 저장
```

두 명령 모두 다른 나라 값이 커밋된 JSON과 다르면 중단한다.

북한 자료는 `deferred/PRK.json`에 보관만 한다. 앱과 빌드는 읽지 않는다. `north_korea_deferred.py --offline DIR --cache DIR`로 다시 만든다. USGS가 추정 표시를 하지 않은 철광석·조강 12건은 원출처가 한국은행 북한 추정치라 추정으로 적었다.

## 남아시아 · 2026-12-23

- `regional.SOUTH_ASIA`는 IND PAK BGD LKA NPL BTN AFG다. GEM 상세는 2026-12-24에 채웠다([GEM 상세 보충](#gem-상세-보충--2026-12-24)).
- `south_asia.py`에 USGS-ICMM 연결 33건과 연도별 이력 연결 10건이 있다. 후보가 둘이거나 한 묶음에 운영사가 여럿인 시설, 철자가 다른 이름은 연결하지 않고 주석에 이유를 적었다.
- 인도 회사 보고서의 연도별 실적 124건은 모두 `reporting_period: April-March`다. 달력연도로 바꾸지 않는다. 화면은 연도 아래에 회계연도로 표시한다. 품위로 계산한 금속량은 기존 규칙(`production.UNVERIFIED`)이 제외한다.
- `country_summary.json`의 일곱 나라에도 `not_published`가 있다. 북미와 달리 `NA`(자료 없음)와 `kind`(production 또는 reserves)를 함께 남긴다. 어느 표시도 숫자로 바꾸지 않는다.
- `refresh_south_asia.py`는 `wells/south_asia`(IHFC 과거 탐사 시추 지점)와 `energy_production/south_asia_monthly_v1.json`(NGPL)을 만든다. 두 육지 지도의 국가가 다르면 채택하지 않으므로 분쟁 지역의 지점은 어느 나라에도 넣지 않는다.

```sh
python3 -B cis_draft.py --cache DIR --live-refineries DIR   # 남아시아도 함께 갱신한다
python3 -B refresh_south_asia.py --cache DIR [--offline DIR] # 차이만 확인. --write-draft로 저장
```

## GEM 상세 보충 · 2026-12-24

- `gem_draft.py`는 GEM 통합문서 6개만으로 CIS·우크라이나·몽골·북미·동북아·남아시아·사우디 상세와 동남아 제철소 상세를 채운다. 이미 공개된 이름·좌표·상태·소유주·값이 통합문서와 다르면 중단한다. `GEM_PENDING`은 비었고, 새 지역을 상세 없이 먼저 올릴 때 다시 쓴다.
- 연도별 석탄 생산량은 Output Accuracy가 Reported인 값만 쓴다. Estimated는 `excluded_history`에 식별자와 연도만 남긴다. 중국은 추정 12,383건을 뺐다.
- 미국 M4638(Osaka)은 원본에 두 번 나온다. 값이 같은 해는 한 번만 쓰고, 2021년은 두 값이 달라 쓰지 않는다(`conflicting_history`).
- MENA와 사우디에는 연도별 석탄 생산 행이 없다.
- 전체 빌드와의 대조를 2026-12-24에 마쳤다. 전 세계 GEM 시설의 값이 통합문서와 같다. 결과와 비교하지 못한 원본은 [인계 문서](../../../docs/ops/handoff/2026-12-24-claude-gem-rebuild.md)에 있다.

### 유럽·튀르키예 · 2026-12-24

- `regional.EUROPE` 45개 국가·지역 중 시설이 있는 33곳의 1,424개 시설에 GEM 상세를 채웠다. 탄광 108곳의 연도별 보고 생산량 571건, 제철 설비 408기, 유전·가스전 20곳의 소속 프로젝트가 들어 있다. 추정 생산량 106건은 식별자와 연도만 `excluded_history`에 남겼다.
- `GEM_ONLY`에 있는 동안 국가 요약, USGS 금속 연결, 정유소, 월간 계열은 이 지역을 다루지 않는다. 그래서 `metal_regions`와 `country_summary.regions`에는 `europe`이 없다. 자료가 없다는 뜻으로 읽지 않는다. 해당 자료를 더할 때 `GEM_ONLY`에서 뺀다.
- GEM 석탄광 부록 두 개(2024년 9월, 12월)는 싣지 않는다. 보고값 8,461건 중 8,426건이 통합문서와 같다. 나머지는 통합문서에서 빠졌거나 바뀐 값이어서 최신 통합문서를 따른다. 부록의 중국 값은 대부분 가동률로 계산한 추정이다.

## 동남아 보강 · 2026-12-24

- 검토한 연결은 `southeast_asia.py` 한 곳에 있다. 연결하지 않은 시설과 이유도 같은 파일의 주석에 적었다.
- `POINTS`는 2024년 USGS 연감 시설을 USGS 인도태평양 GIS의 좌표와 잇는다. 이름·운영사·행정구역이 맞는 52곳이다. 철자가 다른 짝은 `DIVISIONS`와 `OPERATORS`에 고정했다. `VNM0008`은 GIS의 품목별 좌표가 약 300m 달라 근사 위치로 표시한다.
- `COAL`은 인도네시아 탄광 36곳의 과거 연간 실적을 GEM 탄광에 잇는다. 채굴량과 Clean coal을 다르게 보고한 회사는 두 계열로 나눈다. GEM의 연간 값과 합치거나 이어 붙이지 않는다.
- 포말라아는 원본이 광산과 제련소를 한 ID로 보고한다. 광석은 광산에, 페로니켈의 니켈 함유량은 제련소에 넣는다(`PROCESSING_SITES`).
- `cis_draft.py --add southeast_asia`는 이미 끝난 지역에 공개 자료를 더할 때 쓴다. 기존 시설의 값·이름·위치·상태가 하나라도 바뀌면 중단한다. 반영된 뒤에는 `--add` 없이도 차이가 0이어야 한다.

```sh
python3 -B cis_draft.py --cache DIR --live-refineries DIR --add southeast_asia   # 차이만 확인. --write-draft로 저장
```

## 항만의 석탄·LNG 터미널 · 2026-12-24

- `port_terminals.py`가 GEM 석탄 터미널(GCTT 2024-12)과 LNG 터미널(GGIT 2026-10)을 같은 나라의 가장 가까운 항만(10km 안)에 연결해 `public/data/port_terminals_v1.json`을 만든다. 거리로 이은 것이며 항만 소속의 확인이 아니다.
- 처리용량은 물량이나 생산량이 아니다. 단계별로 원문 단위 그대로 두고 더하지 않는다. `*`, 빈칸, 0은 미확보다.
- 취소·보류·폐쇄 단계, 좌표나 국가가 없는 행은 넣지 않고 `summary.left_out`에 수만 남긴다. 위치가 근사인 터미널은 `accuracy`로 구분한다.
- 원본은 `~/.cache/resource_monitor/gctt.xlsx`, `ggit_lng.xlsx`에 두고 커밋하지 않는다. `python3 -B port_terminals.py --write`

## 유럽·튀르키예 · 2026-12-24

- 범위는 `regional.EUROPE` 45개국이다. `GEM_ONLY`는 비었다. 코소보(XKX)와 키프로스(CYP)는 각 출처의 국가 표기를 따른다. 북키프로스 표기를 따로 만들지 않는다. EIA에는 코소보 원유 행이 없어 `oil` 키 자체가 없다. 0이 아니다.
- `europe.py`에 USGS-ICMM 연결 95건, 금속 이력 연결 23건, GEM 제철소 이력 연결 14건(`STEEL`)이 있다. 후보가 둘이거나, 한 묶음에 운영사가 여럿이거나, 두 출처의 위치가 다르면 연결하지 않고 주석에 이유를 적었다. 이름이 같은 다른 후보는 좌표가 USGS의 1단계 행정구역 밖일 때만 제외한다(고정판 ne10m_admin1로 대조).
- 국가별 `not_published`는 남아시아처럼 `—`와 NA를 원문 표시로 보존한다. 값이 아니다.
- 우라늄은 체코와 독일만 있다. 체코는 정광과 광석의 U 함유량이 따로 있으며 더하지 않는다.
- `europe_official.py`는 `energy_production/europe_domestic/<ISO3>.json`(Eurostat 월간 국내 생산 35개국, 노르웨이 Sodir 월간)과 `wells/europe/index.json`의 `summaries`(노르웨이·네덜란드 시추공 개수)를 만든다. 빈 달은 null, 출처 비공개는 `withheld`, 잠정·추정·단절 표시는 `flags`에 둔다.
- 시설이 없는 국가(AND EST FRO GIB LIE MCO MLT SMR VAT)는 시설 파일이 없다.

```sh
python3 -B refresh_europe.py --cache DIR [--offline DIR] # 차이만 확인. --write-draft로 저장
python3 -B cis_draft.py --cache DIR --live-refineries DIR # 유럽 금속·정유소도 함께 재생성
```

Eurostat, Sodir, NLOG는 매일 바뀌므로 해시가 고정판과 다를 수 있다. 이미 실린 달이 사라지면 중단한다.

## 지역별 확인 자료 · 2026-12-24

- `updates/<지역>.json`은 회사 보고서와 공식 통계를 직접 확인한 입력이다. `build.py`가 만들지 않는다. 고친 뒤 `python3 -B updates.py --write`로 검사하고 `updates/index.json`을 다시 쓴다.
- 화면은 `resource-monitor-updates.js`가 상태·실적·매장량·발전 연료를 기존 기록 위에 얹는다. `countries/*.json`의 값은 그대로다.

`updates/*.json` 의 `power_fuel` 에서 `coverage` 가 "국가 전체 소비"로 시작하는 행은 발전 외 용도까지 포함한 값이다.
화면은 이 행을 발전용 표가 아니라 "국가 전체 연료 소비"에 따로 보인다.
