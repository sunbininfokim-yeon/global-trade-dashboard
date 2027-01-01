# 자원 모니터의 CCUS·석유가스 탐사생산 연구

자원 모니터 > 세계 탐사·저장 지도와 CCUS · E&P 연구 자료, 자원 모니터 > 정책 자료와 월보, 자원 모니터 > 탄소 감축 근거에서 열 수 있다. 시설의 기존 상태와 지도를 바꾸지 않고 출처를 덧붙인다. 경제성 평가는 이번 범위에서 제외했다. 현재 운영 배포와 정기 발송은 설정하지 않았다.

## 어디까지 연결됐나

|기존 지도 분류|지도 ID 수|이번에 확인한 자료|다음 확인 항목|
|---|---:|---|---|
|발전소|7,258|Boundary Dam 3호기 포집량, Parish 석탄 8호기 처리 범위, 보령·하동 포집 실증|발전량·검증 배출량·포집 설비 가동률과 정지 사유|
|유·가스전|7,066|노르웨이 7개 전의 판매 가능 순생산량 13개월, 그중 2개 가스 처리·저장 설명과 해외 유·가스전 20곳의 사업 근거|광구·탐사정·발견·개발 승인·생산 개시·폐쇄 이력|
|정유소|727|Mongstad 대규모 포집 계획 중단 자료|정유사·수소 생산설비·포집 프로젝트의 범위와 사업자 대조|
|제철소|1,290|포항제철소의 2021년 CO₂ 재활용 실증 착수 발표|완공·가동·활용량에 관한 후속 자료|
|항만·파이프라인|별도 자료|기존 좌표·시설 연결 구조 점검|CO₂ 전용 터미널, 선적·하역 계약과 실제 운항 증거 확보|

지도 ID는 points/power.json, oil_gas.json, steel.json의 행이다. 복합 발전단지가 연료별로 나뉠 수 있다. 위 숫자는 전 세계 CCUS 적용 시설 수나 고유 사업장 수가 아니다. 기존 원유·가스전 분류에는 다양한 생산 방식이 섞일 수 있다. 전통형 여부는 출처에서 확인한 경우에만 별도 분류한다.

## 자동화 순서

|우선순위·주기|수집 후보|확인 기준 및 현재 상태|
|---|---|---|
|1 · 월간|[노르웨이 해양청 FactPages](https://www.sodir.no/en/facts/data-and-analyses/open-data/)|개별 유전 ID·기준월·순생산량. CSV 수집과 7개 ID 검증 구현. 국가 잠정치는 분리|
|1 · 분기|[SaskPower BD3](https://www.saskpower.com/about-us/our-company/blog/2026/bd3-status-update-q3-2026)|3호기 분기별 포집량과 발표일, 수치가 명시된 설비 가용률과 배출 강도를 추출한다. 정기 정비 설명을 원문과 연결한다. 2026년 1~3분기 검증. 이후 분기는 게시 확인 후 대상 분기를 지정|
|2 · 주간|[노르웨이 해양청 RSS](https://www.sodir.no/en/whats-new/news/rss/), [미국 BOEM](https://www.boem.gov/oil-gas-energy/leasing/big-beautiful-gulf-3-bbg3-oil-gas-lease-sale)|시추 허가·탐사 결과·생산 속보 3개 피드 수집. 시추정 번호가 같고 앞선 허가가 하나일 때만 연결. BOEM은 선별 자료|
|2 · 주간|[미국 연방관보](https://www.federalregister.gov/), [EPA Class VI](https://www.epa.gov/uic/current-class-vi-projects-under-review-epa), 주정부, EU 법령, 인도네시아 ESDM|EPA 관할 이양 관련 최근 검색 결과 20개 중 제목에 Class VI와 Primacy가 있는 자료 수집. 규칙안과 최종 규칙을 구분한다. 개별 주입정 허가·다른 국가 법령은 선별 자료|
|2 · 주간|[Northern Lights](https://norlights.com/feed/), [미국 EIA](https://www.eia.gov/rss/todayinenergy.xml)|사업자 발표와 원유·가스 생산 관련 EIA 제목을 수집한다. RSS의 최근 자료에 한정되며 누적 실적이나 전체 기사 수로 해석하지 않는다.|
|2 · 월간 변경 점검|[IEA CCUS Projects Database](https://www.iea.org/data-and-statistics/data-product/ccus-projects-database)와 [Explorer](https://www.iea.org/data-and-statistics/data-tools/ccus-projects-explorer)|2026-03-27 파일, CC BY 4.0. 직접 요청 403으로 통합문서 미확보. 원본 확보 후 시트·헤더·단위·중복·개정 내역 검사. 탐색기와 별도 건수로 더하지 않음|
|3 · 연간|[WEO](https://www.iea.org/reports/world-energy-outlook-2026), [Global Status of CCS](https://www.globalccsinstitute.com/global-status-of-ccs/)|전망 시나리오와 기준일별 상업 프로젝트 통계를 분리. 보고서 본문 재배포 없이 원문·요약만 사용. WEO 부록 라이선스 별도 확인|

전력 MW로 포집량이나 배출량을 환산하지 않는다. 미국 Parish의 가스발전 ID와 석탄발전 ID는 좌표가 같다. 포집 대상 배출원은 [미국 에너지부 공개 자료 4쪽](https://hgeo.energy.gov/archives/cslf/sites/default/files/documents/Champaign2019/Update-on-Petra-Nova-Project_TG-Meeting-April-2019.pdf#page=4)을 근거로 석탄 8호기만 연결했다. 가스전과 지하 저장층도 구분한다. [노르웨이 정부의 설명](https://www.norskpetroleum.no/en/environment-and-technology/carbon-capture-and-storage/)에 따라 Sleipner Vest 가스 처리와 Utsira 저장층을 구별한다. 유전별 실적에서는 연결된 7개 시설만 표시하며 국가 합계를 산출하지 않는다.

## 나중에 월간 보고서에 연결하는 방식

2026년 이후 피드 제목·날짜·원문을 수집한다. 저장된 과거 제목은 피드에서 밀려나도 유지한다. 최초 피드 연결 시 72건 가운데 2건이 기존 링크와 일치했다. 새로 추가된 70건은 과거 자료가 포함된 초기 수집분이다. 자료의 발행 월과 수집 월을 구분한다. Rav의 원문 날짜 12/2/2026은 RSS의 12월 2일로 바로잡았다. 날짜가 수동 입력과 충돌하면 다음 갱신을 중단한다.

changes는 지난 결과 대비 추가 키와 수정 전후 값을 저장한다. 기사 제목·기준일·요약·수치와 생산량 변화가 대상이다. 본문만 바뀐 정정은 탐지하지 않는다. 수집 대상 원본 중 다운로드·파싱이 실패하면 이전 공개 파일을 유지한다. 재실행은 캐시의 파일을 일괄 사용한다. 월별 검토 자료는 보도·통계와 수집본 수정 이력을 구분하며, 운영 예약과 외부 발송은 하지 않는다.

- sources의 id는 자료 키, date는 자료 기준일이다. 발표일, 행사일, 법령 채택일, 입찰일 등이 섞여 있다. 상시 자료는 null이고 날짜가 월까지만 확인된 자료는 일자를 만들지 않는다. 월별 필터는 자료 기준 월이다.
- 분기 실적은 period, metric, value, date, facilities로 연결한다. 10월 발표된 3분기 실적은 10월 뉴스와 3분기 실적으로 구분한다. 월별로 나누지 않는다. 수집 시각과 원문 해시는 receipts에 보관한다.
- 월별 생산은 sites의 sodir_id와 monthly에서 불러온다. 단위는 monthly_columns에 기재했다. 비교는 동일 전·동일 지표·같은 달 기준으로 한다. 누락은 null로, 공표된 0과 음수는 부호 그대로 둔다. 13개 관측월만 유지하므로 월보 가동 전 원본 스냅샷과 정정 이력 보존이 필요하다.
- 후속 자동화는 기존 resource_monitor_watch.yml의 변경 점검과 별도로 운영한다. 보도·사업자 발표·법적 상태를 구별하고 원문 URL, 발표일, 효력일, 실적기간, 정정일을 각각 보존한다. 후보 연결은 검수 전 지도에 표시하지 않는다.
- 발전소·제철소·유전의 원천 ID, 별도 프로젝트 ID, 프로젝트 단계, 역할(배출원·포집·활용·수송·주입)을 다대다로 연결한다. 포집과 주입을 더하지 않는다. 거리만으로 저장소나 선적 항만을 지정하지 않는다.

## 로컬 재현

New for anti 디렉터리에서 실행한다. 캐시 파일은 앱 바깥에 두며 원본 페이지와 CSV를 커밋하지 않는다. 현재 로컬 경로는 ../../../output/ccus-ep-study 이다.

```sh
python3 -B scripts/resource_monitor/ccus_ep/build.py ../../../output/ccus-ep-study --refresh --through 2026Q3
python3 -B -m unittest discover -s scripts/resource_monitor/ccus_ep
python3 -B scripts/resource_monitor/ccus_ep/monthly.py 2026-12 ../../../output/ccus-ep-study
python3 -B scripts/resource_monitor/ccus_ep/check_preview.py ../../../output/ccus-ep-study/ccus-ep.html
python3 -B scripts/resource_monitor/ccus_ep/check_panel.py
```

기존 캐시를 사용할 때는 --refresh를 생략한다. 4분기부터는 다음 해에 발표된 페이지의 URL과 문장 형식을 확인한다. 원문 구조나 ID가 다르면 출력을 중단한다. 공개용 JSON은 public/data/ccus_ep.json, 미리보기는 캐시의 ccus-ep.html이다. 화면 검사는 Playwright와 Chrome을 사용하며 지도 호스트와 우측 기사 패널은 대역으로 실행한다.

## 탐사·저장 지도와 에너지 탄소 화면

이 버전은 경제성 평가를 제외한다. 자료를 갱신할 때는 scripts/resource_monitor/requirements.txt에 있는 openpyxl과 pyproj가 필요하다. 이 작업 환경의 pyproj 설치 위치는 ../../../output/ccus-ep-study/geo_lib 이므로 위 빌드 명령 앞에 PYTHONPATH=../../../output/ccus-ep-study/geo_lib 를 붙인다. 모든 오프라인 단위 검사는 python3 -B -m unittest discover -s scripts/resource_monitor/ccus_ep 로 실행한다.

- [노르웨이 해양청](https://www.sodir.no/en/facts/data-and-analyses/open-data/)의 NLOD 공개 자료에서 탐사와 CO₂ 저장 시추공을 별도로 수집한다. ED50 좌표를 노르웨이 해상 62도 기준 남쪽 24번, 북쪽 23번 연산으로 WGS84로 변환한다. 미리보기 해안선은 [Natural Earth 1:50m](https://www.naturalearthdata.com/) 국가 경계의 일부다.
- 탐사 범위는 2026년 이후 착수한 시추공, 착수일 미확인·허가 발표가 있는 시추공이다. 전통형 자원 여부가 확인된 분류는 아니다. 폐공 기록과 저류층 평가를 구분한다. 발견정 또는 저장 적합성 발표가 있는 사례만 후보로 표시한다. 미검토 신규 저장 평가 결과는 검토로 분류하고 근거와 번호를 확인해 areas.py의 STORAGE에 추가한다. 시간에 따른 분류 변화는 changes에 기록한다. 처음 적재한 자료를 신규 발견 건수로 계산하지 않는다.
- Mongstad는 기존 정유소 위치를 대표점으로 사용하는 계획 중단 사례다. [노르웨이 정부 예산서](https://www.regjeringen.no/no/dokumenter/prop-1-s-20132014/id741408/?ch=2)에서 중단 배경을 확인했다. 새 항만이나 CO₂ 운송 경로를 추정하지 않는다.
- 배출권 가격(EEX EUA, KRX KAU)은 수집하거나 저장하지 않고 원문으로만 연결한다. EEX는 공개 화면 게시에 별도 미디어 라이선스를 두고, KRX 배출권 시세의 재배포 허용 조건은 확인하지 못했다. 허가를 확인하기 전에는 다시 넣지 않는다.

## 해외 시설과 탐사 기록

10개국 지도에는 114건의 근거가 있다(ccu.json 11건 별도). 112건은 위치를 표시하고 한국 동해가스전과 호주 CTSCo는 좌표 검증 전까지 해당 국가의 전체 지역에서 문서로 보여 준다. 동일 좌표의 여러 시추공과 과거 발표가 포함돼 있다. 지도 기록 수와 별도로 기존 시설 32곳에 문서를 연결했다.

- [BSEE 탐사공](https://www.data.bsee.gov/Well/Borehole/Default.aspx) 원본은 BoreholeRawData.zip이다. 멕시코만 G 구역에서 2026년 이후 착수한 유형 E를 읽는다. 지표 좌표를 NAD27에서 WGS84로 변환한다(EPSG 15856). API 번호로 구분하고 폐공을 건공으로 간주하지 않는다. 월별 자료에는 착수일을 사용한다.
- [EPA GHGRP](https://www.epa.gov/ghgreporting/ghg-reporting-program-data-sets) 2023년 배포본의 Geologic Sequestration of CO2 시트에서 2023년 저장 보고량이 있는 19곳을 읽는다. 2016~2023년 보고된 값의 부호를 유지한다. 미보고는 생략한다. CO2 Injection 시트의 인수량과 합산하지 않는다. 연도 교체 시 시트와 헤더, 시설 ID를 재검토한다.
- [미국 에너지부](https://www.energy.gov/hgeo/petra-nova-wa-parish-project)의 사업 설명에 따라 Parish와 West Ranch를 상호 연결했다. 두 지점 사이에 추정 관로를 그리거나 발전소에 유전의 저장 실적을 배분하지 않는다.
- pacific.json, atlantic.json, asia.json은 정부와 기업 발표를 검토한 자료다. 시설 ID에 해당하는 기존 대표점 또는 출처에 명시된 좌표만 사용한다. 고르곤은 가스를 공급하는 유전이며 주입지 대표점으로 사용할 수 없다. 사업 단계는 자료 시점 기준이다. 미국과 노르웨이의 원자료를 갱신해도 선별한 발표 내용은 자동 갱신되지 않는다.
- 아시아 4개국 및 영국·브라질·캐나다의 자료 정리, 시설 연결 검증은 6.2 Sol에 분리했다.

## 주변 탐사 기록과 탄소 실적 확인

선택한 지점에서 반경 100 km 안에 있는 같은 국가의 전체 기록을 좌표 간 구면거리 순서로 표시한다. 이 범위는 인근 사례를 찾기 위한 화면 기본값이다. 국가별 수록 시점과 조사량이 달라 국가 간 발견 성공률 계산에 사용할 수 없다. 같은 위치에 평가정과 주입정이 있으면 각각의 기록을 보존한다.

Boundary Dam 3호기는 발표 월에 해당 분기 자료를 한 번 수록한다. 2026년 1분기는 정량 가용률이 미확인이다. 2분기와 3분기의 배출 강도 단위는 tCO₂/GWh다. 전 분기 대비 증감률은 같은 해 직전 분기의 양수 포집량이 있을 때 표시한다. Parish 발전소와 West Ranch 저장 보고량의 관계는 DOE 사업 설계에 따라 표시한다.

## 정책 화면 월보 초안

자원 모니터에서 정책 자료와 월보를 열고 기준 월을 고른다. 선택한 국가와 주제에 해당하는 발표를 기관, 실적 기간, 요약, 원문 링크와 함께 Markdown으로 저장한다. 관련 시추 허가는 참고 링크로만 넣는다. 발표 월이 확인되는 자료가 있는 경우에 다운로드가 활성화된다. 자료 파일은 public/data/ccus_ep.json이다. 자원 모니터 시설 데이터 갱신과 독립적으로 관리한다.

## CO₂ 사용처

co2_use.json이 CCUS 기록마다 사용처(제품 전환, 공정 재투입, EOR, EGR, 저장 전용, 용도 미확인)와 근거 주소를 담고 co2_use.py가 areas에 붙인다. 빠진 기록이 있으면 빌드가 멈춘다. 미국 시설은 EPA Subpart RR 문서로 나눴다. 2026-12-31에 시설별 문서를 직접 열어 확인했다. 30-30과 Bowie는 산성가스 처분, Barnett RDC는 원유 회수 사업이 아닌 주입정이다. 기록별 결과는 `../review/ccus_ep_check.md`에 있다. 

제품 전환 9건과 온실 직접 공급 2건은 ccu.json에 있다. 세계 대표 사례만 골랐으며 전체 목록이 아니다. 시설 좌표를 찾지 못해 GeoNames(CC BY 4.0) 도시 대표점을 쓰고 approx로 표시한다. output의 값은 대부분 설비 용량이며 kind로 실적과 구분한다. 원문 대조 결과는 `../review/ccus_ep_check.md`에 있다. SABIC, AVR, 코베스트로는 원문을 열지 못했다. 미국 Searles Valley(소다회)는 공식 수치를 확인하지 못해 넣지 않았다.

## 두 축: 전통 유·가스전 E&P와 CCU

사용자가 정한 방향이다(2026-12-30). CCU에는 CO₂를 원료로 쓰는 제품 전환과 원유 회수 증진(EOR)을 모두 넣고 서로 따로 표시한다. 순수 저장(CCS)은 비교용이다.

첫 단계는 노르웨이 전통 유·가스전이다. resource-monitor-fields.js가 기존 countries/NOR.json(Global Energy Monitor)에서 전통형 139곳을 읽어 발견·미개발, 개발 중, 생산 중, 중단·해체로 나눈다. 별도 자료 파일은 만들지 않았다. 2026년 시추공은 등록부에 적힌 발견명이 유·가스전 이름과 같을 때만 연결하고 거리로 연결하지 않는다.

해양청 원본은 `../norway_sodir.py`가 받아 `public/data/norway_fields_sodir.json`으로 만든다. 139곳 중 138곳을 이름, 발견 시추공 번호, 검토한 근거로 연결했다. 거리로는 연결하지 않는다. 대조 결과는 `../review/norway_sodir_diff.md`에 있다.

```sh
python3 -B scripts/resource_monitor/norway_sodir.py <저장소 밖 캐시 폴더> --refresh
```

- 단계, 연도, 생산량, 매장량은 해양청 값을 먼저 보여 주고 Global Energy Monitor와 다르면 두 값을 함께 적는다. 원래 `countries/NOR.json`은 바꾸지 않는다.
- Global Energy Monitor에 없는 36곳은 `extra`에 해양청 자료만으로 넣는다. 위치는 등록 경계 안의 한 점이고, 경계가 없거나 겹치면 발견 시추공이다. 노르웨이 화면에만 나온다. Global Energy Monitor가 나중에 넣으면 이름으로 연결돼 `extra`에서 빠진다.
- 연간 생산량은 월별 표를 더해 만든다. 해양청 연간 표는 합계가 0인 해를 대부분 빼고, 2026년 GIMLE와 SINDRE는 월별 표와 다르다(2026-12-30 확인).
- 자원 표는 음수를 괄호로 적는다. 다른 발견이나 유·가스전에 포함된 발견은 자기 생산량이 없다.
- 새 이름이 연결되지 않거나 연도가 어긋나면 스크립트가 멈춘다. `REVIEWED`나 `UNLINKED`에 근거를 적고 다시 실행한다.
- 매달 25일 `.github/workflows/norway_fields_refresh.yml`이 다시 받아 만들고, 바뀐 것이 있으면 PR을 올린다. main에는 직접 쓰지 않는다. 이름이나 표가 달라져 멈추면 이슈를 연다.
- 갱신할 때 `ccus_ep.json`의 노르웨이 시추공도 등록부와 비교해 PR 본문에 적는다. 그 파일은 사람이 확인하고 고친다.
- Global Energy Monitor가 같은 이름의 다른 곳에 찍은 위치(Carmen, Othello)는 `../site_fixes.py`가 바로잡는다. 원래 좌표는 `detail.location_raw`에 남긴다.

## 영국 유·가스전

`../uk_nsta.py`가 NSTA의 유전 등록부(경계, 상태, 발견과 생산 개시 월), 1975년부터의 월별 생산량, 개발 승인 목록을 받아 `public/data/uk_fields_nsta.json`으로 만든다. 이름으로만 연결하고, 표기가 다르거나 한 유전의 일부인 곳은 `REVIEWED`에 적는다. 결과는 `../review/uk_nsta_diff.md`에 있다.

```sh
python3 -B scripts/resource_monitor/uk_nsta.py <저장소 밖 캐시 폴더> --refresh
```

- 생산량은 NSTA 단위(원유·콘덴세이트 m³, 가스 천 Sm³) 그대로 둔다. NSTA가 비운 달은 0이 아니라 null이다.
- 육상 등록부에는 상태가 없다. 최근 12개월 안에 생산했으면 생산 중으로 적고 `stage_from`으로 표시한다.
- NSTA의 `Offshore fields in production` 엑셀은 등록부가 생산 종료로 적은 곳(Hewett, Tern 등)도 담고 있어 쓰지 않는다.
- 위치 8곳과 육상·해상 구분 10곳은 `../site_fixes.py`가 바로잡는다. 원래 값은 `detail.location_raw`와 `detail.setting_raw`에 남긴다.
- 화면은 `resource-monitor-fields.js`가 노르웨이, 영국 등 여러 나라를 함께 그린다. 나라를 더할 때는 `COUNTRIES`에 넣고 그 나라 원본의 뜻에 맞는 상세 화면을 만든다. 나라마다 단계 기준일, 생산량의 뜻과 단위가 달라 합치거나 순위를 매기지 않는다.

## 호주 유·가스전

`../au_fields.py`가 퀸즐랜드·서호주 정부와 호주 연방 자료를 받아 `public/data/au_fields_official.json`으로 만든다. 결과는 `../review/au_fields_diff.md`에 있다.

```sh
python3 -B scripts/resource_monitor/au_fields.py <저장소 밖 캐시 폴더> --refresh
```

- 주마다 뜻과 단위가 달라 합치지 않는다. 기록마다 `agency`가 있다.
- 퀸즐랜드는 2024년 이후 보고가 빠진 유전이 많다. 보고가 없다고 생산이 끝났다고 보지 않는다. 최근 1년 안에 보고가 있을 때만 단계를 정한다.
- 서호주 등록부는 2019년 4월 추출본이라 Global Energy Monitor의 단계를 바꾸지 않는다.
- 빅토리아, 남호주, 노던준주의 유전 파일은 받지 못했다.

## 브라질 유·가스전

`../br_anp.py`가 석유청(ANP)의 유전 목록, 등록 경계, 시추공별 월 생산량을 받아 `public/data/br_fields_anp.json`으로 만든다. 결과는 `../review/br_anp_diff.md`에 있다.

```sh
python3 -B scripts/resource_monitor/br_anp.py <저장소 밖 캐시 폴더> --refresh
```

- 단위는 ANP 그대로다(원유·콘덴세이트 m³, 가스와 주입 CO₂ 천 m³). ANP의 `Mm³`는 백만이 아니라 천 m³다.
- ANP 파일의 함정: 2022년과 2023년 파일 이름이 같다. 2018~2021년 파일 일부는 줄 전체가 따옴표로 묶여 있다. 이름이 같은 유전이 두 주에 있으면 같은 시추공이 두 번 나온다.
- ‘생산 단계’는 계약 단계다. 실제 생산 여부는 최근 12개월 기록으로 정한다.
- 다른 유전에 합쳐진 곳은 시추공 번호를 따라가 확인하고 생산 종료로 적지 않는다.
- ANP는 전통형과 비전통형을 나누지 않는다. 비전통형 29곳은 Global Energy Monitor의 분류다.

## 미국 멕시코만 유·가스전

`../us_bsee.py`가 BSEE 공개 파일을 받아 `public/data/us_gulf_fields_bsee.json`으로 만든다. 결과는 `../review/us_bsee_diff.md`에 있다.

```sh
python3 -B scripts/resource_monitor/us_bsee.py <저장소 밖 캐시 폴더> --refresh
```

- Global Energy Monitor는 유전이 아니라 운영사별 자산을 적는다. 이름 속 유전 번호로 연결하고, 한 유전에 자산이 여럿이면 유전 전체 값임을 적는다.
- 번호가 같아도 다른 유전일 수 있다. Tiberius(KC964)는 Hadrian South와 다르므로 `APART`에 넣어 뺐다.
- `countries/USA.json`에는 상세 항목이 없다. 화면에 필요한 상세 값은 `fields[id].gem`에 함께 넣는다.
- 단계는 최근 12개월 생산 기록으로 정한다. 중단은 폐쇄가 아니다.
- 육상과 주 정부 해역은 없다. 필요한 주별 자료 목록은 `../review/onshore_sources.md`에 있다.

## 포집지와 유전의 연결

links.json이 사업별로 CO₂가 나오는 곳, 수송, 유·가스전과 계획·실적을 담고 links.py가 지도 위치를 붙여 public/data/co2_links.json을 만든다. 화면은 resource-monitor-links.js다.

- 기관이나 사업자가 CO₂의 행선지를 밝힌 경우만 연결한다. 거리로 연결하지 않는다.
- 계획 대비 비율은 계획과 실적이 같은 것을 1년 단위로 잰 경우만 계산한다. 포집량과 저장량, 연간 값과 누적 값은 나누지 않는다.
- checked가 search인 값은 검색 결과에 나온 내용으로만 확인했다. 원문을 대조하면 source로 바꾼다. 화면에는 "원문 대조 전"으로 나온다.
- ccus_ep.json이나 시설 위치가 바뀌면 links.py를 다시 실행한다. test_links.py가 어긋난 파일을 잡는다.
