# 자원 모니터 입력 검증 · 2026-12-16

GEM 공식 다운로드 양식으로 받은 XLSX 4종의 About 또는 README에서 **CC BY 4.0**을 각각 확인했다.
[라이선스 전문](https://globalenergymonitor.org/creative-commons-license)에 따라 공개 화면에 아래 표기, 원본 링크, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)과 가공 내역을 함께 표시한다.
원본 객체 주소에서 만료 서명은 제거했다. 새 다운로드는 각 절의 프로젝트 링크에서 신청한다.
표의 개수는 헤더·빈 행 제외, 국가/지역은 주 국가 열의 고유 표기다. 사우디는 같은 열에서 Saudi Arabia와 일치하는 행이다.

| 릴리스 | 시설 시트 | 행 | 고유 ID | 국가/지역 | SAU | 좌표 / 정확도 |
|---|---|---:|---:|---:|---:|---|
| GOGET 2026-03 | Field-level main data | 7,673 | 7,673 | 95 | 29 | Latitude, Longitude / Location accuracy |
| GCMT 2026-08 | Non-closed mines + Closed mines | 7,144 | 6,914 | 70 | 0 | Latitude, Longitude / Location Accuracy |
| GIOMT 2026-09 V1 | Main Data | 980 | 980 | 77 | 1 | Coordinates / Coordinate accuracy |
| GIST 2026-12 V1 | Plant data | 1,293 | 1,293 | 91 | 14 | Coordinates / Coordinate accuracy |

- GOGET의 359개 상위 프로젝트(61개국·지역, SAU 4행)는 별도 집계하지 않는다. 618개 단위의 좌표가 비어 있다. 사우디 29행은 모두 좌표가 있고 운영사는 Saudi Arabian Oil이다. 쿠웨이트 주 국가 7행이 이름에 사우디를 함께 적었다.
- GCMT는 미폐쇄 5,390행(64개국·지역)과 폐쇄 1,754행(39개국·지역)이다. 폐쇄 시트에서 좌표 누락 2행, 형식·범위 오류 4행을 확인했다. 사우디 행이 없다는 사실만 확인할 수 있다.
- GIST 부속 설비 파일은 MENA·중남미·카리브해의 제철소 상세에만 사용하며 시설 수나 지표에 합치지 않는다. 소비량 파일은 제외한다. 제철소 파일의 생산 유형별 수치를 그대로 구분한다.
- 릴리스는 원본이 밝힌 월까지 기록한다. 아래는 각 통합문서의 시설·지표 시트 전체 헤더다. 설명·변경 이력은 제외했다. GEM Wiki 본문, 지도용 대체 좌표, 유료 DB 및 OSM은 사용하지 않았다.

## [Global Oil and Gas Extraction Tracker](https://globalenergymonitor.org/projects/global-oil-gas-extraction-tracker)

**About** · 2026-03 · 2026-12-16 확인

> Copyright © Global Energy Monitor. Global Oil and Gas Extraction Tracker, 2026 release. Distributed under a Creative Commons Attribution 4.0 International License.

권장 표기 (다운로드 페이지)

> Global Oil and Gas Extraction Tracker, Global Energy Monitor, March 2026 Release.

[원본 객체](https://nyc3.digitaloceanspaces.com/data-release-hub/Oil-and-Gas-Program/GOGET-oil-and-gas-extraction/Official-data-download/2026-03/Global-Oil-and-Gas-Extraction-Tracker-March-2026.xlsx) · 5,393,993 bytes · SHA256 `10ed7bc007e47895c2f387449365c20d0a87679cb8c69be678d0cc60df4d1aa5`

**Field-level main data** · 7,673행 · 27열

`Unit ID`, `Unit Name`, `Unit name local script`, `Fuel type`, `Country/Area`, `Subnational unit`, `Production Type`, `Status`, `Status detail`, `Status year`, `Discovery year`, `FID Year`, `Production start year`, `Operator`, `Owner(s)`, `Parent(s)`, `Government unit ID`, `Wiki URL (project)`, `Wiki URL (field)`, `Name Other`, `Latitude`, `Longitude`, `Location accuracy`, `Onshore/Offshore`, `Field outline (WKT)`, `Basin`, `Block(s)`

**Field-level production data** · 11,834행 · 9열

`Unit ID`, `Unit Name`, `Country/Area`, `Fuel description`, `Quantity (original)`, `Units (original)`, `Quantity (converted)`, `Units (converted)`, `Data Year`

**Field-level reserves data** · 7,060행 · 10열

`Unit ID`, `Unit Name`, `Country/Area`, `Fuel description`, `Reserves classification`, `Quantity`, `Units`, `Quantity (converted)`, `Units (converted)`, `Data Year`

**Project-level main data** · 359행 · 28열

`Project ID`, `Project Name`, `Project local script`, `Fuel type`, `Country/Area`, `Subnational unit`, `Production Type`, `Status`, `Status detail`, `Status year`, `Discovery year`, `FID Year`, `Production start year`, `Operator`, `Owner(s)`, `Parent(s)`, `Government unit ID`, `Units (list of IDs)`, `Wiki URL (project)`, `Name Other`, `Latitude`, `Longitude`, `Location accuracy`, `Project location type`, `Onshore/Offshore`, `Project outline (WKT)`, `Basin`, `Block(s)`

**Project-level reserves data** · 431행 · 8열

`Project ID`, `Project Name`, `Country/Area`, `Fuel description`, `Reserves classification`, `Quantity (converted)`, `Units (converted)`, `Data source type`

**Project-level production data** · 331행 · 7열

`Project ID`, `Project Name`, `Country/Area`, `Fuel description`, `Quantity (converted)`, `Units (converted)`, `Data source type`

## [Global Coal Mine Tracker](https://globalenergymonitor.org/projects/global-coal-mine-tracker)

**README** · 2026-08 · 2026-12-16 확인

> Copyright © Global Energy Monitor. Global Coal Mine Tracker, August 2026 release. Distributed under a Creative Commons Attribution 4.0 International License.

권장 표기 (README)

> Global Energy Monitor, Global Coal Mine Tracker, August 2026 release.

[원본 객체](https://nyc3.digitaloceanspaces.com/data-release-hub/Coal-Program/GCMT-coal-mine/Official-data-download/2026-08/Global%20Coal%20Mine%20Tracker%2C%20August%202026.xlsx) · 3,085,251 bytes · SHA256 `9aa804479c4b76456678fa02f1b5b9af826e12fa57d98cbcade35f4ee0417d43`

**Non-closed mines** · 5,390행 · 76열

`GEM Mine ID`, `MSHA ID`, `Country / Area`, `Mine Name`, `Mine Name AKAs`, `Mine Name (Non-ENG)`, `Complex Name`, `GEM Wiki Page (ENG)`, `GEM Wiki Page (Non-ENG)`, `Status`, `Status Detail`, `Project Type`, `Project Phase`, `Owners`, `Owners GEM Entity ID`, `Owners (Non-ENG)`, `Parent Company`, `Company HQs`, `Capacity (Mtpa)`, `Production (Mtpa)`, `Year of Production`, `Coal Output (Annual, Mst)`, `Mine Type`, `Mining Method`, `Mine Size (Km2)`, `Mine Depth (m)`, `Depth Accuracy`, `Workforce Size`, `Workforce Accuracy`, `Coal Type`, `Coal Grade`, `Percentage of Met Coal`, `Percentage of Thermal Coal`, `Accuracy Rating`, `Reported Year of Percentage Split`, `Total Reserves (Proven and Probable, Mt)`, `Year of Total Reserves Recorded`, `Total Resource (Inferred, Indicated, Measured)`, `Reserve to Production Ratio (R/P)`, `Opening Year`, `Closing Year`, `Reported Life of Mine`, `Reported Year of Mine Life`, `Coalfield`, `Location`, `Prefecture, District`, `State, Province`, `Location (Non-ENG)`, `Subregion`, `Region`, `Latitude`, `Longitude`, `Location Accuracy`, `Primary Consumer, Destination`, `Primary Consumer, Destination Name`, `Primary Consumer, Destination GEM Wiki`, `Gas-level Rating`, `Gas-level Rating Appraisal Year`, `Reported Coal Mine Methane Emissions (thousand tonnes CH4)`, `Reported Coal Mine Methane Emissions (thousand tonnes CO2 equivalent)`, `Year of Reported Coal Mine Methane Emissions`, `Reference Type`, `Source ID`, `Has mine boundary and methane emissions sources data`, `Has associated plume data`, `Has associated CMM mitigation data`, `Measurement Based Emission Estimate (kt/year)`, `Emissions Calculation Detail`, `Measurements Methodology`, `GEM Coal Mine Methane Emissions Estimate (MCM/yr)`, `GEM Coal Mine Methane Emissions Estimate (M tonnes/yr)`, `Methane Gas Content (m^3/tonne)`, `Methane Emissions Factor`, `CMM Emissions (CO2e 20 years)`, `CMM Emissions (CO2e 100 years)`, `ISO Code`

**Closed mines** · 1,754행 · 49열

`GEM Mine ID`, `MSHA ID`, `Country / Area`, `Mine Name`, `Mine Name AKAs`, `Mine Name (Non-ENG)`, `Owners`, `Owners (Non-ENG)`, `Parent Company`, `Company HQs`, `Capacity (Mtpa)`, `Production (Mtpa)`, `Year of Production`, `Mine Type`, `Mining Method`, `Mine Size (Km2)`, `Mine Depth (m)`, `Depth Accuracy`, `Workforce Size`, `Workforce Accuracy`, `Coal Type`, `Coal Grade`, `Opening Year`, `Closing Year`, `Reason for Closure`, `Mine Site Status`, `Coalfield`, `Location`, `Prefecture, District`, `State, Province`, `Subregion`, `Region`, `Latitude`, `Longitude`, `Location Accuracy`, `Primary Consumer, Destination`, `Primary Consumer, Destination Name`, `Primary Consumer, Destination GEM Wiki`, `Reported Coal Mine Methane Emissions (thousand tonnes CH4)`, `Reported Coal Mine Methane Emissions (thousand tonnes CO2 equivalent)`, `Year of Reported Coal Mine Methane Emissions`, `Reference Type`, `Source ID`, `Has mine boundary and methane emissions sources data`, `Has associated plume data`, `Has associated CMM mitigation data`, `Measurement Based Emission Estimate (kt/year)`, `Emissions Calculation Detail`, `Measurements Methodology`

**Historic Production (2018-2025)** · 3,708행 · 34열

`GEM Mine ID`, `MSHA IDs`, `Country`, `Mine Name`, `Mine Name AKAs`, `Mine Name (Non-ENG)`, `Status`, `Coal Output (Annual, Mt) 2025`, `Coal Output (Annual, Mst) 2025`, `Output Accuracy`, `Coal Output (Annual, Mt) 2024`, `Coal Output (Annual, Mst) 2024`, `Output Accuracy`, `Coal Output (Annual, Mt) 2023`, `Coal Output (Annual, Mst) 2023`, `Output Accuracy`, `Coal Output (Annual, Mt) 2022`, `Coal Output (Annual, Mst) 2022`, `Output Accuracy`, `Coal Output (Annual, Mt) 2021`, `Coal Output (Annual, Mst) 2021`, `Output Accuracy`, `Coal Output (Annual, Mt) 2020`, `Coal Output (Annual, Mst) 2020`, `Output Accuracy`, `Coal Output (Annual, Mt) 2019`, `Coal Output (Annual, Mst) 2019`, `Output Accuracy`, `Coal Output (Annual, Mt) 2018`, `Coal Output (Annual, Mst) 2018`, `Output Accuracy`, `Coal Output (Annual, Mt) 2017`, `Coal Output (Annual, Mst) 2017`, `Output Accuracy`

## [Global Iron Ore Mines Tracker](https://globalenergymonitor.org/projects/global-iron-ore-mines-tracker)

**About** · 2026-09 · 2026-12-16 확인

> Copyright © Global Energy Monitor. Global Iron Ore Mines Tracker, September 2026 (V1) release. Distributed under a Creative Commons Attribution 4.0 International License.

권장 표기 (About)

> Global Energy Monitor, Global Iron Ore Mines Tracker, September 2026 (V1) release.

[원본 객체](https://nyc3.digitaloceanspaces.com/data-release-hub/Heavy-Industry-Program/GIOMT-iron-mine/Official-data-download/2026-09/Global%20Iron%20Ore%20Mines%20Tracker%20-%20September%202026%20-%20Standard%20Copy%20%28V1%29.xlsx) · 278,163 bytes · SHA256 `21ba8b4c69a42ec4ff7c19f590fa58db4037500daad8618381f6536ec5ff3c5e`

**Main Data** · 980행 · 25열

`GEM asset ID`, `Asset name (English)`, `Asset name (other language)`, `GEM wiki page`, `Coordinates`, `Coordinate accuracy`, `Municipality`, `Subnational unit`, `Country/area`, `Region`, `Production 2025 (ttpa)`, `Production 2024 (ttpa)`, `Production 2023 (ttpa)`, `Production 2022 (ttpa)`, `Design capacity (ttpa)`, `Total reserves (proven and probable, thousand metric tonnes)`, `Total resource (inferred, indicated and measured, thousand metric tonnes)`, `Operating status`, `Start date`, `Stop date`, `Owner (English)`, `Owner GEM Entity ID`, `Owner (other language)`, `Parent (English)`, `Parent GEM entity ID`

## [Global Iron and Steel Tracker](https://globalenergymonitor.org/projects/global-iron-steel-tracker)

**About** · 2026-12 · 2026-12-16 확인

> Copyright © Global Energy Monitor. Global Iron and Steel Tracker, December 2026 (V1) release. Distributed under a Creative Commons Attribution 4.0 International License.

권장 표기 (About)

> Global Energy Monitor, Global Iron and Steel Tracker, December 2026 (V1) release.

[원본 객체](https://nyc3.digitaloceanspaces.com/data-release-hub/Heavy-Industry-Program/GIST-iron-and-steel/Official-data-download/2026-12/Plant-level%20data%20-%20Global%20Iron%20and%20Steel%20Tracker%20-%20December%202026%20%28V1%29.xlsx) · 884,436 bytes · SHA256 `deac49f47df6756a28d58ee7ebe8aee28989e640d21a32deba6ad42e706af95b`

**Plant data** · 1,293행 · 44열

`GEM plant ID`, `Plant name (English)`, `Plant name (other language)`, `Other plant names (English)`, `Other plant names (other language)`, `Owner`, `Owner (other language)`, `Owner GEM entity ID`, `Owner PermID`, `SOE status`, `Parent (English)`, `Parent GEM entity ID`, `Parent PermID`, `Location address`, `Location address (other language)`, `Municipality`, `Subnational unit`, `Country/area`, `Region`, `Coordinates`, `Coordinate accuracy`, `GEM wiki page`, `Plant age`, `Announced date`, `Construction date`, `Start date`, `Pre-retirement announcement date`, `Idled date`, `Retired date`, `Ferronickel capacity (ttpa)`, `Sinter plant capacity (ttpa)`, `Coking plant capacity (ttpa)`, `Pelletizing plant capacity (ttpa)`, `Category steel product`, `Steel products`, `Steel sector end users`, `Workforce size`, `ISO 14001`, `ISO 50001`, `ResponsibleSteel certification`, `Main production equipment`, `Power source`, `Iron ore source`, `Met coal source`

**Plant capacities and status** · 1,840행 · 16열

`GEM plant ID`, `Plant name (English)`, `Plant name (other language)`, `Country/area`, `Main production equipment`, `Status`, `Start date`, `Nominal crude steel capacity (ttpa)`, `Nominal BOF steel capacity (ttpa)`, `Nominal EAF steel capacity (ttpa)`, `Nominal IF steel capacity (ttpa)`, `Other/unspecified steel capacity (ttpa)`, `Nominal iron capacity (ttpa)`, `Nominal BF capacity (ttpa)`, `Nominal DRI capacity (ttpa)`, `Other/unspecified iron capacity (ttpa)`

**Plant production** · 1,393행 · 10열

`GEM plant ID`, `Plant name (English)`, `Type of production`, `2019`, `2020`, `2021`, `2022`, `2023`, `2024`, `2025`

## MENA 보강에 사용한 GIST 부속 원본

2026-12-16에 [GIST 공식 다운로드](https://globalenergymonitor.org/projects/global-iron-steel-tracker)에서 받은 두 파일의 About에서 같은 문구와 권장 표기를 각각 확인했다.

> Copyright © Global Energy Monitor. Global Iron and Steel Tracker, December 2026 (V1) release. Distributed under a Creative Commons Attribution 4.0 International License.

> Global Energy Monitor, Global Iron and Steel Tracker, December 2026 (V1) release.

두 파일 모두 설비 ID, 소속 제철소 ID, 국가·지역, 설비명, 상태, 가동 시작일, 은퇴일을 사용한다. 설비별 좌표와 위치 정확도 열은 없다. 원본 제철소 좌표를 설비 좌표로 복사하지 않는다. 설비 개수는 연간 생산량 또는 용량이 아니다.

### Iron unit data · 2026-12 V1

[원본 객체](https://nyc3.digitaloceanspaces.com/data-release-hub/Heavy-Industry-Program/GIST-iron-and-steel/Official-data-download/2026-12/Iron%20unit%20data%20-%20Global%20Iron%20and%20Steel%20Tracker%20-%20December%202026%20%28V1%29.xlsx) · 448,994 bytes · SHA256 `ed5e15140af7eff9326c44658c46e681e4af8f0faaf49df1b9afb8fe1a753b3b`

설비 2,309행 · 국가·지역 72곳 · 사우디 10행(보강 제외). 고로 개수 이력(Blast furnace relinings)은 제외한다.

**Blast furnaces** · 1,659행

`GEM plant ID`, `GEM unit ID`, `Unit name`, `GEM wiki Page`, `Country/area`, `Unit status`, `Announced date`, `Construction date`, `Start date`, `Unit age (years)`, `Pre-retirement announcement date`, `Idled date`, `Retired date`, `Furnace manufacturer`, `Furnace model`, `Current capacity (ttpa)`, `Current size (m3)`, `CCS/CCUS`, `Most recent relining`

**Direct reduced iron furnaces** · 650행

`GEM plant ID`, `GEM unit ID`, `Unit name`, `GEM wiki page`, `Country/area`, `Unit status`, `Announced date`, `Construction date`, `Start date`, `Unit age`, `Pre-retirement announcement date`, `Idled date`, `Retired date`, `Furnace manufacturer`, `Furnace model`, `Furnace type`, `Current capacity (ttpa)`, `Furnace height`, `Furnace diameter`, `CCS/CCUS`, `Current or initial Reductant`, `Gas reductant`, `Current or initial hydrogen reductant color`, `Hydrogen reductant status`, `Future hydrogen reductant color`, `Hydrogen reductant conversion date`

### Steel unit data · 2026-12 V1

[원본 객체](https://nyc3.digitaloceanspaces.com/data-release-hub/Heavy-Industry-Program/GIST-iron-and-steel/Official-data-download/2026-12/Steel%20unit%20data%20-%20Global%20Iron%20and%20Steel%20Tracker%20-%20December%202026%20%28V1%29.xlsx) · 566,996 bytes · SHA256 `723fbab32588823a0bf1a0183b442a8fefbac71966738ff5f96762bc1c9fd85c`

설비 3,554행 · 국가·지역 90곳 · 사우디 25행(보강 제외). 고로 개수 이력(Blast furnace relinings)은 제외한다.

**Electric arc furnaces** · 1,406행

`GEM plant ID`, `GEM unit ID`, `Unit name`, `GEM wiki page`, `Country/area`, `Unit status`, `Announced date`, `Construction date`, `Start date`, `Unit age`, `Pre-retirement announcement date`, `Idled date`, `Retired date`, `Furnace manufacturer`, `Furnace model`, `Current capacity (ttpa)`, `Current size (tonnes)`, `Scrap-based`, `% scrap`, `% DRI`, `% HBI`, `% sponge iron (unknown if DRI or HBI)`, `% basic/merchant pig iron`, `% granulated pig iron`, `% pig iron (unknown if basic/merchant or granulated)`, `% other iron`, `% known total`

**Basic oxygen furnaces** · 1,533행

`GEM plant ID`, `GEM unit ID`, `Unit name`, `GEM wiki page`, `Country/area`, `Unit status`, `Announced date`, `Construction date`, `Start date`, `Unit age`, `Pre-retirement announcement Date`, `Idled date`, `Retired date`, `Furnace manufacturer`, `Furnace model`, `Current capacity (ttpa)`, `Current size`, `Current size unit`

**Induction furnaces** · 605행

`GEM plant ID`, `GEM unit ID`, `Unit name`, `GEM wiki page`, `Country/area`, `Unit status`, `Announced date`, `Construction date`, `Start date`, `Unit age`, `Pre-retirement announcement date`, `Idled date`, `Retired date`, `Furnace manufacturer`, `Furnace model`, `Current capacity (ttpa)`, `Current size (tonnes)`, `Scrap-based`, `% scrap`, `% DRI`, `% HBI`, `% sponge iron (unknown if DRI or HBI)`, `% basic/merchant pig iron`, `% granulated pig iron`, `% pig iron (unknown if basic/merchant or granulated)`, `% other iron`, `% known total`

**Open hearth furnaces** · 10행

`GEM plant ID`, `GEM unit ID`, `Unit name`, `GEM wiki page`, `Country/area`, `Unit status`, `Announced date`, `Construction date`, `Start date`, `Unit age`, `Pre-retirement announcement Date`, `Idled date`, `Retired date`, `Furnace manufacturer`, `Furnace model`, `Current capacity (ttpa)`, `Current size`, `Current size unit`

## 동남아 보강에 사용한 원본 열 · 2026-12-16

위 GOGET, GCMT, GIOMT의 동일한 SHA256 원본을 재사용했다. GOGET의 필드와 프로젝트는 Units (list of IDs)로 연결한다. 국가가 다른 두 쌍은 Block A-18의 L100000324152 → L100000317990, Gumusut-Kakap Geronggong-Jagus East의 L100000324254 → L100000313927이다. 프로젝트명에 두 국가가 명시되어 있으며 소유권 비율은 추정하지 않는다.

GCMT의 Historic Production (2018-2025) 시트에는 제목과 달리 2017년 열도 있다. 실제 열 이름에서 연도를 읽고 각 연도마다 Coal Output (Annual, Mt), Coal Output (Annual, Mst), Output Accuracy 순서를 확인한다. 첫 번째 열이 숫자이고 해당 연도의 정확도가 Reported일 때만 원값을 사용한다. Estimated 4건과 수치가 빈 칸은 제외했다. 기본 시트의 Production (Mtpa)는 별개로 보존했다.

## 금속 광산 및 희토류 가공 · 2026-12-16 확인

아래 세 공개 파일은 각각 CC BY 4.0이다. 각 출처와 라이선스 링크, 선별·분류·국가 매핑·좌표 변환 및 검증 내역을 함께 표시한다. 원본은 앱 밖에서만 보관한다.

| 출처 | 원본 범위 | 채택 | 국가·지역 | 사우디 | 좌표·정확도 |
|---|---|---|---|---|---|
| ICMM 2026-11 | Dataset Version 2의 7,270행 | 광산 2,382, 제련소 33, 가공공장 2 | 원본 129, 채택 109 | 원본 14, 채택 11 | Latitude, Longitude · WGS84. Confidence Factor는 출처 신뢰도 |
| Geoscience Australia 2026-04 | CSV 293행, ENO 293개 | 정제시설 5 | 호주 | 없음 | LONG_GDA94, LAT_GDA94 · 정확도 미제공 |
| IEA 2026-04 | 30쪽 본문 | 5개국 소유사 참고 | 말레이시아·미국·베트남·프랑스·에스토니아 | 해당 문장에 없음 | 시설 ID와 좌표 없음 |

### [ICMM Global Mining Dataset v2](https://www.icmm.com/global-datasets/mining-metals-facilities)

> This Dataset is published by ICMM under a Creative Commons Attribution 4.0 International Licence (CC BY 4.0).

출처 표기 — ICMM Global Mining Dataset Version 2 (November 2026), © ICMM 2026, licensed under CC BY 4.0.

About의 Licence and citation과 How to cite를 확인했다. ICMM은 기초 자료별 조건도 참조하도록 안내한다. About은 WAPHA, GEM, Jasansky 등, Skarn Associates 및 협회·회원사 기여를 설명한다. ICMM의 내부 검증에 쓰인 S&P 전용 4,402개 자산은 공개판에서 제외됐다. 이 파이프라인은 공개판 Dataset Version 2만 읽고 상용 DB를 조회하거나 결합하지 않는다. ICMM이 파생 결과를 검증했다는 의미는 없다.

필드는 ICMMID, Confidence Factor, Mine Name, Group Names, Latitude, Longitude, Asset Type, Country/region, Region, Primary Commodity, Secondary Commodity, Other Commodities다. 그룹 대표 좌표는 ICMM이 제공한 값을 사용한다. 원본 신뢰도 High 1,370건, Moderate 431건, Very Low 616건을 보존한다. 위치 검사를 통과해도 가동 상태나 정밀 위치가 입증되는 것은 아니다.

[공개 파일](https://www.icmm.com/website/data/2026/global-mining-dataset-2.xlsx) · 767,755 bytes · 2026-12-16 · SHA256 `297d729142f046c654b93d51896921884998699ad1e8b5b5b1c74d011fc22384`

### [Australian Mineral and Mining Processing Plants](https://ecat.ga.gov.au/geonetwork/srv/api/records/c4ea24b9-5dda-439d-9645-c229b8910fbe)

> Creative Commons Attribution 4.0 International Licence

출처 표기 — Australian Mineral and Mining Processing Plants dataset, April 2026. © Commonwealth of Australia (Geoscience Australia) 2026. https://doi.org/10.26186/151084. CC BY 4.0.

Geoscience Australia 카탈로그의 MD_LegalConstraints를 확인했다. DOI [10.26186/151084](https://doi.org/10.26186/151084). ENO, PLANT_NAME, PLANT_TYPE, OWNERS, PLANT_STATUS, STATE, LONG_GDA94, LAT_GDA94, FEEDSTOCK_SOURCE, COMMODITIES_PROCESSED, PROCESSING_TYPE, PROCESSING_PRODUCTS, REMARK, PLANT_LOCATION이 원본 열이다. GDA94(EPSG:4283)를 WGS84(EPSG:4326)로 변환했다. ENO 575722·929571·929584·929587·929589는 원문에서 refinery로 분류한다. Minhub는 정광이 제품이다. 제품 순도나 실제 생산량은 추론하지 않는다.

[공개 파일](https://d28rz98at9flks.cloudfront.net/151084/151084_00_0.csv) · 69,501 bytes · 2026-12-16 · SHA256 `731b5fd07a234b11305055db28d80908f25dde5112d14d0eef650a8826544973`

### [IEA Rare Earth Elements](https://www.iea.org/reports/rare-earth-elements)

> IEA. CC BY 4.0.

출처 표기 — IEA (2026), Rare Earth Elements, IEA, Paris, p. 30. https://www.iea.org/reports/rare-earth-elements. Licence: CC BY 4.0

보고서 30쪽 바닥글과 본문의 정제시설 소유사·국가·명시적 명칭만 확인한다. 시설을 새로 만들거나 광산과 연결하지 않는다. 제3자 도표나 상용 데이터는 사용하지 않는다.

[공개 파일](https://iea.blob.core.windows.net/assets/88d2b060-4c5b-46cc-8727-c60576cb937d/RareearthelementsPathwaystosecureanddiversifiedsupplychains.pdf) · 7,783,414 bytes · 2026-12-16 · SHA256 `17c0d0d7f6d1112e17a56738952d53cf2da80f605398d5cdc76df00a3d3577fd`

## MENA·동남아 연간 광산 및 가공 자료 · 2026-12-16 확인

[Zenodo 1.0.2](https://zenodo.org/records/7368443) · 2022-11-16. Zenodo 메타데이터의 라이선스 ID는 `cc-by-4.0`이다. [저자 논문](https://www.nature.com/articles/s41597-023-01965-y)의 Code availability 및 자료 설명도 확인했다.

> Creative Commons Attribution 4.0 International (CC BY 4.0)

출처 표기 — Jasansky, S., Lieber, M., Giljum, S., & Maus, V. (2022). Open database on global coal and metal mine production (1.0.2). Zenodo. https://doi.org/10.5281/zenodo.7368443. CC BY 4.0.

Zenodo 직접 다운로드가 HTTP 403을 반환했다. [공개 보관본](https://raw.githubusercontent.com/eliu043/cdp-critical-grounds/main/data/raw/open-mine-production/1.0.2/open_database_mining.zip)을 받아 Zenodo의 1.0.2 파일 크기 898,645바이트와 MD5 `45730f6a97beb53eb4ad5a7f51002523`을 대조했다. 수집일 2026-12-16, SHA256 `b6c0071be6b083157567622d29920b13b1873c368f06f870e4f1e420b3311599`. 이전 판본인 1.0.2로 고정했다. 1.0.3은 이번 추출에 쓰지 않았다. 원본 표를 선별해 ICMM ID에 연결하고 광종 및 단위 표기를 정리했다.

| 원본 | 행 | 사용 열과 범위 |
|---|---:|---|
| facilities.gpkg | 2,413 | facility_id, facility_name, country. 원본 80개국, 사우디 3행. 하위 시설 포함. 지오메트리와 행정 경계 열은 읽지 않는다. |
| minerals.csv | 12,292 | type이 Ore mined인 행의 material, value_tonnes |
| commodities.csv | 9,426 | material, commodity, value_tonnes. 원료 내 금속 함유량 |
| processing.csv | 3,979 | output, output_value_tonnes. 가공제품 산출량 |
| material_ids.csv | 294 | material_id, material_name |
| source_ids.csv | 2,483 | source_id, sources, source_urls. 채택한 출처 ID 83개 |

세 수치 표의 공통 열은 id, facility_id, year, reporting_period, source_id, comment다. variables_descriptions.xlsx의 정의를 기준으로 한다. 저자들이 일부 결측을 보완한 자료다. 출처 또는 주석에 추정·대리값·계산·조정 표시가 있으면 그 행 전체를 보수적으로 제외한다. 품위만 추정한 경우도 제외한다. 원본에 기록된 연간 단위로만 사용하며 개별 기업 공시를 모두 재검증한 값은 아니다. 25개 연결 대상에서 이 기준으로 93행, 지원 품목이 아니거나 ICMM 품목과 연결되지 않는 36행을 제외했다. 판매량과 처리 투입량을 채굴량으로 바꾸지 않는다.

다른 후보인 [Lithium Atlas](https://lithiumatlas.org/)는 S&P 자료를 사용해 제외했다. [말레이시아 Lynas 사례 자료](https://data.mendeley.com/datasets/pb5x28knbc/1)는 규제 관련 문서로 시설별 연간 생산량에 쓰지 않았다.

## 미국 지질조사국 공개 자료 · 2026-12-16

[2024 국제 광업 연감](https://doi.org/10.5066/P1KEQASH)과 [2026 광물 상품 요약](https://doi.org/10.5066/P1WKQ63T)의 ScienceBase Rights에서 아래 문구를 각각 확인했다. [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) 원본을 선별해 국가·품목을 연결하고, 추정치를 분리하고, 시설·좌표 ID를 교차 대조했다.

> This work is marked with the Creative Commons Zero v1.0 Universal (CC0-1.0) public domain dedication

[인도태평양 지리 자료](https://doi.org/10.5066/P13YRCDU)는 USGS 제작물의 [공개 이용 규정](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits)을 확인하고 배포본의 INDOPAC_Mineral_Facilities.xml 사용 조건을 검토했다.

> There are no use limitations for this data compilation.

| 입력 | 원본 범위 | 읽은 필드 및 처리 |
|---|---|---|
| MYB 생산량 | 18,855행, 168개 국가·지역 표기, 사우디 210행 | ObjectID, Country (Short Form) or Locality, Level 2~5, Descriptor, Commodity Unit, Time Period, Timeframe, Data Type, Value, Unit, Value Notes, Other Notes, Source 1·2 |
| MYB 시설 | 14,752행, 173개 표기, 사우디 149행 | Global Entry, USGS Facility ID, Country (Short Form) or Locality, Facility Name, Feature Type, Level 2·5, Facility Status, Major Operating Company, Location Description, First-Level Administrative Division Name, Data Source 1·2. 위경도 미제공 |
| MYB 국가별 원문 | The Mineral Industry of 형식의 제목 151개 | 검토한 문장 패턴이 정확히 한 번 일치할 때만 실적 12건을 추출한다. 줄 번호·시설 ID·범위·단위·연도를 보존한다. 아르헨티나·이집트·인도네시아·말레이시아·모로코·필리핀에 한정했다. |
| MCS 2026 | 8,886행, World 표의 Country 117개 표기(집계 포함), 사우디 32행 | MCS chapter, Section, Commodity, Country, Statistics, Statistics_detail, Unit, Year, Value, Notes, Other notes. 국가별 생산량과 매장량만 사용한다. |
| INDOPAC | 시설 레이어 1,573행, FeatureUID 1,269개, 19개 국가·지역, 사우디 없음 | FeatureUID, Country, FeatureNam, DsgAttr01, ADM1, OperateNam, Longitude, Latitude, LocConf, 출처 열. EPSG:4326, 2024년 3월 공개. 석유·가스 등 다른 레이어는 읽지 않는다. |

자료에 표시된 추정값은 국가별 source_estimates에만 보존했다. 우리 측 계산이나 추정은 없다. 유료 DB 또는 OSM 관련 출처가 확인된 행은 제외했다. VNM028의 위치는 S&P 출처를 포함하고 VNM176은 품목별 위치가 달라 두 좌표 모두 제외했다. 미얀마 연감의 278개 희토류 ID에는 탱크 좌표나 대표 위치를 대입하지 않았다. [BGS 통계별 조건](https://www.bgs.ac.uk/mineralsuk/statistics/world-mineral-statistics/bgs-mineral-statistics-terms-and-conditions-ipr/)은 제3자 제공 시 원저작자 허가 확인을 요구하므로 제외했다.

### 인용과 원본 확인값

- National Minerals Information Center (NMIC), 2026, 2024 Minerals Yearbook, volume III, Area Reports — International: country reports, global production, and global mineral facilities: U.S. Geological Survey data release, https://doi.org/10.5066/P1KEQASH.
- National Minerals Information Center, 2026, U.S. Geological Survey Mineral Commodity Summaries 2026 Data Release: U.S. Geological Survey data release, https://doi.org/10.5066/P1WKQ63T.
- Trimmer, L.M., Neustaedter, E.R., Chung, J., DeCarlo, K., Moon, J.W., Fierro, E., Jafari, Z., Agyepong, L., Wolfe, E.R., Padilla, A.J., Freeman, P.A., Trippi, M.H., Dicken, C.L., Hammarstrom, J.M., Berina, J.P., and Foeppel, J., 2024, Compilation of Geospatial Data (GIS) for the Mineral Industries of Select Countries in the Indo-Pacific: U.S. Geological Survey data release, https://doi.org/10.5066/P13YRCDU.

- [2024MYBv3_Production_table.csv](https://www.sciencebase.gov/catalog/file/get/6a8490171ba49b3133cd8055?f=__disk__dc%2Fde%2Fe2%2Fdcdee2cc3de8311e6245db9cb11b1d09459a8065) · 2026-08 · 4,285,468 bytes · 2026-12-16 · SHA256 `a7e8e80bbac49c40182e03055495340f1478d488a251d203deafd481ddb7ee27`
- [2024MYBv3_Facilities_table.csv](https://www.sciencebase.gov/catalog/file/get/6a8490171ba49b3133cd8055?f=__disk__81%2F38%2Feb%2F8138ebd0356ad02efcda21627f8d94f7ef108ae7) · 2026-08 · 7,724,775 bytes · 2026-12-16 · SHA256 `2d6848d75544feca715843a47a031f593bd3310c1cff865deb967486b901f10b`
- [2024MYBv3_Country_reports.txt](https://www.sciencebase.gov/catalog/file/get/6a8490171ba49b3133cd8055?f=__disk__d5%2F21%2Fce%2Fd521ce6637e21dbcab0699097a1637db8b4c8952) · 2026-08 · 1,659,312 bytes · 2026-12-16 · SHA256 `0d42d9cf9db1e920961237a7f20996f82ebf08d079fa52a852be04143f6d6fcd`
- [MCS2026_Commodities_Data.csv](https://www.sciencebase.gov/catalog/file/get/696a75d5d4be0228872d3bf8?f=__disk__eb%2F4d%2Fd1%2Feb4dd129d4f08cfba010a8b11cbbd2d88bbefdcb) · 2026-02 · 3,189,010 bytes · 2026-12-16 · SHA256 `582a0aa231aea53d8a97dc8d1cd3dfa5f885cf3760353e3d029d7f0ae4fbaaf5`
- [INDOPAC_GIS.gdb.zip](https://www.sciencebase.gov/catalog/file/get/65caa1aed34ef4b119cb3427?f=__disk__7e%2F39%2Fc4%2F7e39c456982e2fd5f0d58e3b806e2fcde3b0cc1b) · 2024-03 · 40,056,082 bytes · 2026-12-16 · SHA256 `1d7bccb8ab34340672f95cd12f43af2b38c2e386b5e0d80a49bcb4871ce48e7b`

## 위치 판정용 국경 · 2026-12-19

[Natural Earth Admin 0 – Countries 1:10m](https://www.naturalearthdata.com/downloads/10m-cultural-vectors/10m-admin-0-countries/) v5.1.1, [고정 ZIP](https://naturalearth.s3.amazonaws.com/5.1.1/10m_cultural/ne_10m_admin_0_countries.zip), 4,930,492 bytes, SHA256 `ce1ac7036499a0edd641fbc093cd209a98f96a49d2eca8480aaacad35138a7f6`. [이용 조건](https://www.naturalearthdata.com/about/terms-of-use/)은 public domain이다. 표기 문구는 “Made with Natural Earth.”다.

EPSG:4326의 258개 도형에서 남극을 제외한다. ADMIN, ADM0_A3, ISO_A3, SUBREGION과 경계 도형만 읽는다. 이집트 도형의 자체 교차는 Shapely make_valid로 판정 메모리 안에서만 처리한다. 사실상 통제 경계이며 영유권이나 해양 관할권을 판정할 수 없다. 시설 좌표와 화면 지도는 바꾸지 않는다.

ISO_A3가 -99인 22건은 audit.boundary_exceptions에 남긴다. 프랑스와 노르웨이는 FRA, NOR, 코소보는 기존 관용 코드 XKX로 연결한다. 나머지는 NE: 뒤에 ADM0_A3를 붙여 보존한다. NE:SOL, NE:CYN, NE:ATC 등을 국가 코드로 해석하지 않는다. 국가 단위 판본에서 프랑스령 기아나(GUF)는 FRA에 포함된다. 해당 시설의 출처 국가는 그대로 유지하고 검토 대상으로 둔다.

## 중남미·카리브해 원본 대조 · 2026-12-19

위에서 수집한 고정 파일을 재사용했다. 재수집일로 변경하지 않았다. URL·바이트·SHA256·수집일은 sources.json에 있다.

- GOGET Project-level main data의 156, 190, 198행은 양국을 명시한 Kapok-Dorado, Loran-Manatee, Manakin-Cocuina 프로젝트다. 주 국가 VEN과 트리니다드토바고(TTO) 가스전의 하위 ID를 대조했다. 소유권이나 가스전의 주 국가를 바꾸지 않는다.
- GCMT는 시트 이름과 연도 열의 범위가 다르다. 열에 명시된 연도를 따르고 Reported만 취한다. GIOMT와 GIST는 기존 MENA 상세 규칙을 사용한다. 설비 186기는 별도 제철소로 세지 않는다.
- ICMM 제련소 26곳, 가공공장 6곳을 추가했다. 위에서 설명한 Jasansky 자료 중 2000~2020년 1,404건을 연결했다. 출처의 계산·추정 표기, 미검토 주석, 제3자 광석, 금 환산량 등은 제외했다. 중남미의 주석은 공란과 run-of-mine production만 허용한다. 쿠바 Moa Project(COM00828.00)의 니켈·코발트에는 캐나다 정제량을 사용한 근사치 주석이 있어 해당 연결을 제외했다. 미국 지질조사국의 국가별 추정치는 별도의 source_estimates에만 둔다.
- USGS 2024 연감 시설 609행의 ID는 443개다. 이 중 146개 ID를 ICMM 137곳과 연결하고 297개 ID는 목록으로 유지했다. 광산군은 위치가 근사값이며 여러 하위 시설을 가질 수 있다. 불명확한 경우(예: 칠레 Los Bronces의 복수 후보)는 연결하지 않았다. 아르헨티나 ARG0049의 2024년 탄산리튬 25,400 t는 국가 보고서 158행에 명시된 프로젝트 생산량이다. 같은 해 국가 탄산리튬 69,515 t와 구별한다.

## 세 지역 보강 · 2026-12-19 확인

- [EIA 재사용 안내](https://www.eia.gov/about/copyrights_reuse.php)와 [국제 통계 CSV](https://www.eia.gov/international/data/csv/)를 사용한다. 출처 표기는 “Source: U.S. Energy Information Administration, International Energy Statistics”. EIA가 배포한 연간 통계 중 FIPS 코드와 국가명, 단위, 활동, 품목이 일치한 행을 사용했다. 각 행에 origin과 원문 수치, 행 번호를 남겼다. 원유는 리스 콘덴세이트 포함 천 배럴/일, 가스는 건성 천연가스 십억 입방피트, 석탄은 천 쇼트톤이다. 원본 메타데이터는 national_v1.json의 sources.eia_intl.inputs에 있다.
- [Climate TRACE 이용 조건](https://climatetrace.org/terms)의 “Creative Commons Attribution 4.0 International License (CC BY 4.0), with the exception of external datasets listed below.”를 확인했다. 정유소 메타데이터는 열거된 예외에 해당하지 않았다. [방법론](https://github.com/climatetracecoalition/emissions-methodology/tree/main/Sector-Methodologies/1-Sectors/fossil-fuel-operations/oil-and-gas-refining) 표의 비미국 정유소 위치·용량 출처를 확인했다. “Climate TRACE, Oil and gas refining, 2025, accessed 2026-12-19. Selected and rounded centroids.”로 표시한다. v7 /sources의 2025년 728개 중 44개국·지역 172개에 대해 이름, ID, 국가, SRID 4326 중심점, capacity, capacityUnits만 사용했다. 2025년 용량 입력값에 더 오래된 공시가 섞일 수 있다. 활동량과 배출량 모델값은 제외했다. SAU 10곳 중 자잔은 ID 3144215, 경도 42.38259 위도 17.28603, 400000 BBL per day이다. sources.json의 ct를 참조한다.
- [ANP 기술자료](https://www.gov.br/anp/pt-br/assuntos/exploracao-e-producao-de-oleo-e-gas/dados-tecnicos/acervo-de-dados)와 [유정별 생산량](https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/producao-de-petroleo-e-gas-natural-por-poco)은 브라질 연방정부의 공개 데이터다. [Decreto 8.777/2016 제2조·제4조](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2016/decreto/d8777.htm)에 따라 출처 ANP Brasil을 표시한다. 웹페이지나 지도 타일은 사용하지 않았다. 유정 기준점은 SIRGAS 2000에서 WGS84로 변환했다. land/sea와 POCO가 일치해야 한다. 2023년 Mar와 Terra만 사용하고 중복되는 Pré-sal과 복수 행 3,114개 유정·월은 제외했다. 2024년 이후 CDP는 CAPTCHA가 필요하다. 별도 ANP 공개 자료로 월간 부피를 연결했다. 원본 메타데이터는 wells/BRA/index.json의 inputs에 있다.
- USGS MYB와 MCS의 위 CC0 판본에서 Iron ore와 Raw steel을 추가했다. 선철은 제외했다. 철 함유량, 사용 가능 광석, 원광 매장량과 생산량은 단위·기준별로 분리한다. 운영사와 과거 소유주는 기존 USGS 시설표 및 Jasansky ownership.csv에서 명시적으로 연결했다.
- [Baker Hughes](https://rigcount.bakerhughes.com/rig-count-faqs)의 월간 보고서에 대한 기존 rig_count_v1.json을 읽는다. 공식 배포 페이지 요청이 403을 반환하여 새 보고서는 가져오지 않았다. 기존 값의 합계나 결측을 다시 계산하지 않았다.

## 개별 유정과 최신 월간 자료 · 2026-12-19

- [EIA 국제 월간 석유 원본](https://www.eia.gov/international/data/csv/petroleum_monthly.csv)에서 production, crude oil including lease condensate, M, MBPD를 선택했다. 2000년 이후 원본이 EIA 자체 출처로 표시한 관측만 사용한다. [공공 데이터 재사용 안내](https://www.eia.gov/about/copyrights_reuse.php)를 따르며 원문 표기는 U.S. Energy Information Administration이다. EIA 파일에 포함된 IEA 행도 월별 자료에서는 제외했다. 원본의 0은 유지한다.
- [브라질 ANP 개발·생산 자료](https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/fase-de-desenvolvimento-e-producao)의 Produção em mar, Produção em terra 공개 CSV를 사용한다. ANP가 직접 제공하는 별도 경로다. [육상 정의](https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/arquivos/arquivos-fase-de-desenvolvimento-e-producao/arquivos-producao-de-petroleo-e-gas-natural-nacional/metadados-terra.docx)와 [해상 정의](https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/arquivos/arquivos-fase-de-desenvolvimento-e-producao/arquivos-producao-de-petroleo-e-gas-natural-nacional/metadados-mar.docx)에서 Mm³는 천 m³를 뜻한다. 엑셀 지역 형식의 소수점과 천 단위 구분자를 읽되 단위를 변환하지 않는다. [주별 통계](https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/producao-de-petroleo-e-gas-natural-por-estado-e-localizacao)는 원유와 콘덴세이트를 별도 산술 처리하지 않고 원본의 PETRÓLEO와 GÁS NATURAL 기준을 유지한다. 위 브라질 연방정부 공개 데이터 재사용 근거를 적용한다.
- [Servicio Geológico Colombiano, Banco de Información Petrolera: Pozos](https://www.arcgis.com/home/item.html?id=55f871d861624b9996e865349ef67253) [원본 메타데이터](https://www.arcgis.com/sharing/rest/content/items/55f871d861624b9996e865349ef67253?f=json)의 “licencia de Creative Commons Reconocimiento 4.0 Internacional”에 따라 선별하고 소수 다섯 자리로 표기했다. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). 프로젝트 위치나 소유 지분은 추정하지 않았다. 국가와 관정 ID는 원본 그대로 대조했다. SGC 서비스가 변환한 WGS84 지형과 속성 경위도가 어느 한 축에서라도 0.00001도를 초과해 차이 나는 행을 제외했다.
- [태국 DMF 시추 원본](https://catalog.dmf.go.th/en/dataset/exploration-well)은 Open Data Common으로 표시된다. [태국 정부의 공개 데이터 재사용 안내](https://data.go.th/en/pages/about-open-data)에 따라 출처를 표시하고 블록·공명과 원좌표를 선별했다. 시추 기록 24,554행에 같은 명칭이 여러 번 나온다. 광구·공명이 같아도 좌표나 육해상 표기가 충돌하는 194개 조합과 형식 오류 6개 조합은 제외했다. 원자료의 기준계가 확인되지 않아 WGS84로 해석하지 않았다.

## 아프리카 추가 확인 · 2026-12-19

[USGS Africa GIS](https://doi.org/10.5066/P97EQWXP)는 2021-08-13 공개 자료다. [ScienceBase 원본](https://www.sciencebase.gov/catalog/item/607611a9d34e018b3201cbbf)의 Africa_GIS_Metadata.xml에서 접근 제한과 이용 제한이 모두 “None”임을 확인했다. [USGS 저작권 안내](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits)에 따라 USGS가 작성한 광물 시설 표만 사용한다. Padilla et al. (2021)의 전체 인용문과 다운로드 URL, 바이트 수, SHA256, 확인일은 sources.json의 africa_gis에 기록했다. 기존 GitHub 월간 점검에서 ZIP 해시, 동일 파일의 교체, 새 GIS 판본과 카탈로그 이용 문구 변경을 확인한다.

- Africa_GIS.gdb.zip에서 `AFR_Mineral_Facilities` 2,408행의 속성만 읽는다. EPSG:4326의 Longitude·Latitude, LocConfid, LocSource1, FeatureUID, FeatureNam, DsgAttr02, Country, ADM1, OperateNam을 대조한다. 도로 등 다른 레이어는 사용하지 않는다. SNL을 인용한 모잠비크 MOZ001·MOZ002와 OSM 출처는 제외한다.
- USGS 2024 연감의 시설 ID와 GIS의 구판 ID를 `africa.GIS_LINKS`에 고정했다. 이름·품목·국가와 검토한 운영사·행정구역 변경 쌍을 확인하며, 미등록 조합은 빌드를 중단한다. 연감 행 여러 개가 동일 시설에 해당할 경우 원본 참조는 유지하고 점은 한 번만 표시한다. 광산별 실적을 국가 생산량으로 환산하지 않는다.
- EIA의 연간 원유·건성 천연가스·석탄 및 [월간 원유](https://www.eia.gov/international/data/csv/petroleum_monthly.csv)는 기존 원본과 재사용 조건을 유지한다. `../energy_production/eia_codes.json`에 원본 코드와 명칭 52쌍을 추가했다. 콩고공화국과 콩고민주공화국, 수단과 남수단을 분리한다.
- 남아공 DFFE의 [개발](https://screening.environment.gov.za/server/rest/services/OC_MSP/3_11_NDIR_Minerals/MapServer/2)·[탐사](https://screening.environment.gov.za/server/rest/services/OC_MSP/3_11_NDIR_Minerals/MapServer/3) 유정 레이어는 각각 376행을 반환했다. 두 목록의 중복 여부는 미확인이다. 레이어의 저작권 필드가 비어 있고 [정부 보고서](https://www.dffe.gov.za/sites/default/files/reports/research/oceans/marinespatialplanning_nationaldata.pdf)에서도 해당 좌표의 재배포 허가를 확인하지 못했다. `license_pending`으로 보류하고 공개 JSON 및 월간 다운로드 대상에서 제외했다.

## 아프리카 시추공·광산·정유소 추가 점검 · 2026-12-21

- [USGS Africa GIS](https://doi.org/10.5066/P97EQWXP)의 동일 광물 시설 레이어에서 Oil and Gas Fields로 분류한 2018년 자료만 선별했다. 기존 GOGET 표와 광구·개별 유전의 이름을 검토하고 명시한 ID 73개를 추가했다. 콩고민주공화국의 Well 명칭 8건은 유전 분류를 유지한다. 나이지리아 Amenam-Kpono, Dibi, Idu, Meren, Obagi는 좌표가 모두 비어 있던 GEM 행에 별도 위치 출처로 연결했다. NGA004의 복수 유전 가스 행은 제외했다. COG031은 국경 불일치로 채택하지 않았다. 지도의 시설 분류는 탄화수소 시추공 자료와 독립적이다.
- [Global Heat Flow Data Assessment Group et al. (2024), GFZ Data Services, v2026.03](https://doi.org/10.5880/fidgeo.2024.014)의 텍스트 헤더에서 “Creative Commons Attribution 4.0 International”을 확인했다. [IHFC 데이터 구조](https://www.heatflow.world/fileadmin/downloads/Fuchs_etal._2023_Quality_IHFC.pdf)의 WGS84 위경도를 사용한다. explo_method가 Drilling이고 explo_purpose가 Hydrocarbon인 행만 사용한다. 해저 열류 관측점과 목적 미상 시추공은 제외한다. 1,345개 관측 행을 ID_parent로 묶은 802개 지점이다. 서로 다른 ID가 같은 좌표를 쓰거나 같은 ID 내 위치가 다르면 보류한다. 5자리 반올림 전후에 같은 국가·해역인지 확인한다.
- [Flanders Marine Institute (VLIZ) Marine Regions](https://www.marineregions.org/webservices.php)의 EEZ WFS를 [CC BY 조건](https://www.marineregions.org/disclaimer.php)에 따라 사용한다. 해상은 200NM 단독 영역 1곳과 최근접 국가가 일치할 때만 채택한다. 육상은 Natural Earth 10m에서 단일 영역에 들어간 지점만 사용한다. 국가 표시는 위치 대조 결과다. 법적 관할권·광권을 의미하지 않는다. 응답 시간과 피처 순서는 정규화하고 원본 해시도 기록한다. 출처 URL, 바이트, SHA256, 수집일은 wells/IHFC/index.json에 있다.
- [EIA International](https://www.eia.gov/international/data/csv/petroleum_monthly.csv)과 [STEO](https://api.eia.gov/bulk/STEO.zip)는 [EIA 재사용 안내](https://www.eia.gov/about/copyrights_reuse.php)를 적용한다. STEO는 원본에 copyright=None인 COPR 월간 6종만 수록한다. lastHistoricalPeriod 이후 값은 과거 실적에서 분리하고 당월 이후를 제외한다. COG와 GAB의 원문 단위 오자 barrles는 unit_raw에 보존한다. NGPL은 액체이며 건성 천연가스가 아니다. [JODI 이용 조건](https://www.jodidata.org/terms-of-use.aspx)에서 공개 JSON 재배포 허가를 확인하지 못해 제외했다.
- USGS MYB 2024 시설표에서 Equity Owner 1~8 및 각 지분을 원본 행과 함께 수록했다. -999는 결측이다. 동일 연감의 국가별 보고서에서 Mutanda의 구리·코발트, Sentinel의 구리, Kansanshi의 음극동, Kamoa-Kakula의 정광 내 구리를 선택했다. 가공능력과 추정치 및 다수 광산의 운영사 합계는 제외한다. 후자는 시설표 FAC_COD0031_01에만 연결하고 이름이 비슷한 제련소에 귀속하지 않는다.
- 마다가스카르 흑연 광산 MDG0031·MDG0032는 USGS GIS의 MDG023·MDG008과 연결했다. Graphmada의 운영사 표기 변경은 [Greenwing 연차보고서](https://announcements.asx.com.au/asxpdf/20210929/pdf/4511216fchvxvq.pdf)와 대조했다. 광상·탐사구역을 광산이나 제련소로 세지 않았다.
- [Climate TRACE API](https://api.climatetrace.org/v7/sources/712785)의 정유소 31개 상세 응답에서 owners의 이름과 ID만 가져왔다. [이용 조건](https://climatetrace.org/terms)의 CC BY 4.0 메타데이터에 해당한다. 상세별 해시는 refinery_inputs.json에 둔다. 소유주가 비어 있는 6곳은 null이다. USGS 옛 운영사·소유주는 별도 이력으로 제공한다. API의 모델 기반 activity와 capacityFactor를 실측 처리량이나 가동률로 사용하지 않는다.

## 아프리카 광산과 기업 추가 확인 · 2026-12-21

- [USGS Minerals Yearbook 2024](https://doi.org/10.5066/P1KEQASH)의 시설·국가 생산 표와 보고서 본문을 사용했다. 나미비아와 니제르의 uranium_ore는 채광 단계의 우라늄 함유량(U content)이다. 광석 총중량으로 바꾸지 않는다. [USGS Africa GIS](https://doi.org/10.5066/P97EQWXP)의 ZMB003은 동명 지역의 여러 시설에 쓰인다. Chambishi Copper Smelter 명칭과 USGS Global GeoDB 출처가 일치하는 행만 쓰고 공통 지점임을 고려해 근사로 표시했다. SNL 행은 제외했다.
- [Wikidata 이용 조건](https://www.wikidata.org/wiki/Wikidata:Licensing)에 따라 구조화 자료만 CC0으로 사용했다. [Kamoa-Kakula](https://www.wikidata.org/wiki/Q138158169)와 [Sandawana](https://www.wikidata.org/wiki/Q123515707)는 P17 국가, 영문 표기와 지구상의 단일 P625를 확인했다. 독립 측량 근거가 없어 두 위치 모두 근사로 분류한다. 식별자·리비전·원본 URL과 해시는 sources.json과 산출물에 남긴다. 좌표는 시설 단지 기준이다.
- [USGS Fact Sheet 2024-3029](https://pubs.usgs.gov/publication/fs20243029/full)의 표 1과 3에서 국가·사업·운영사·당시 단계만 사용했다. [USGS 저작권 안내](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits)의 “USGS-authored or produced data and information are considered to be in the U.S. Public Domain.”에 따라 사용했다. Credit: U.S. Geological Survey. 원표의 계획 연도·추정 용량과 제3자 자료는 가져오지 않는다.
- [GLEIF Open Data](https://www.gleif.org/en/about/open-data)의 “The data on GLEIF’s website is provided under a Creative Commons (CC0) license.”를 확인했다. [Level 2](https://www.gleif.org/en/lei-data/access-and-use-lei-data/level-2-data-who-owns-whom)의 관계가 ACTIVE이고 등록이 PUBLISHED인 최상위 회계 연결 공시만 사용한다. 2024년 연감과 2026년 법인 자료는 기준일이 다르다. 등록번호 529900ABI5CBFXD01Q05는 DUPLICATE여서 GLEIF가 지정한 후속 번호 836800JRNL2393Z2I561을 썼다. CMOC Group Limited는 등록 자료의 이전 명칭 China Molybdenum Co., Ltd.와 대조했다.
- 공개 응답마다 원본 주소·바이트·SHA256·수집일을 manifest.sources에 기록했다. 매번 달라지는 배포 정보와 이메일 보호 토큰을 제외하기 위해 GLEIF는 JSON의 data 전체, USGS 사업 표는 두 표의 전체 행을 정렬 키와 공백 없는 JSON으로 직렬화한 data_sha256을 추가 비교한다. 고정한 원본 본문은 저장소 밖에 둔다.

## 러시아 · 2026-12-21 확인

기존 승인 원본의 이용 조건을 유지한다. 별도 취득한 38개 정유소 응답과 법인 10개의 등록·관계 응답은 각각 refinery_inputs.json과 gleif_russia.json에 고정했다. 원본 URL, 수집일, 바이트 수와 SHA256은 manifest.sources에 있다.

- [Climate TRACE](https://climatetrace.org/terms)의 CC BY 4.0 자료에서 2025년 정유소 목록과 개별 상세 자료를 ID·국가·이름·업종으로 대조했다. [옴스크 예시](https://api.climatetrace.org/v7/sources/1753742)의 소유 법인 표기는 원문 그대로 두며 용량은 BBL per day 기준이다. 정유소별 처리량·소유 비율·현재 가동 여부는 미확인이다.
- [USGS 2024 연감](https://doi.org/10.5066/P1KEQASH)의 139개 시설 ID와 172개 품목 행 중 13개 시설 ID를 ICMM과 연결했다. 러시아 자료에서 도시명만 일치하거나 복수 후보가 있으면 연결하지 않는다. 노보쿠즈네츠크의 비슷한 두 제련소는 합치지 않았다. 우도칸은 4470행의 2024년 동 정광 생산만 연결했다. 같은 행의 USM Holding과 시설표 RUS0067의 RMK 표기는 검토 대상으로 보류했다. 4490–4491행에 명시된 솔리캄스크의 로파라이트 처리와 희토류 추출은 시설표 RUS0200에 연결했다. 마그네슘 행의 처리 능력을 희토류 물량으로 해석하지 않는다.
- [GLEIF CC0](https://www.gleif.org/en/about/open-data) 원문의 법인명과 LEI를 명시적으로 대응했다. RUSAL은 아프리카에서 확인한 동일 법인번호를 재사용한다. [Gazprom Neft의 연결 공시](https://api.gleif.org/api/v1/lei-records/253400KXA9P2AN72P004/ultimate-parent-relationship)는 관계 상태가 ACTIVE이지만 등록 상태가 LAPSED여서 최상위 연결 주체를 비워 뒀다. Rosneft·Gazprom·LUKOIL의 자회사 명칭을 모회사와 자동 매칭하지 않는다.
- [EIA International](https://www.eia.gov/international/data/csv/petroleum_monthly.csv)에서 FIPSCODE RS와 Russia를 함께 확인했다. [STEO](https://api.eia.gov/bulk/STEO.zip)의 STEO.COPR_RS.M은 이름이 Russia인데 geography가 SRB여서 싣지 않았다. 월별 원유·NGPL 이외의 월별 건성 천연가스·석탄은 확인하지 못했다. 국가 리그 파일에도 러시아 계열이 없다.
- [IHFC 2024, v2026.03](https://doi.org/10.5880/fidgeo.2024.014) CC BY 4.0 자료에서 Drilling과 Hydrocarbon이 명시된 육상 지점만 채택했다. 북위 40도 이상 후보의 좌표는 원본 정밀도와 소수 다섯 자리 모두 Natural Earth 10m 및 앱 지도에서 단일 RUS에 포함돼야 한다. 해상 시추 기록과 소속 불명 지점은 제외했다. 감사 파일의 북부 제외 수에는 다른 국가 후보도 포함된다. 이 자료에는 현재 생산 여부나 개별 유정 생산량에 관한 판정이 없다.

### 러시아 시설·월별 시계열 추가 검토 · 2026-12-21

- [Jasansky 외 1.0.2](https://zenodo.org/records/7368443) CC BY 4.0 원본의 보고 ID 44개를 기존 GEM 37곳과 ICMM 6곳에 추가로 연결했다. 이름·국가·대상 ID의 명시적 대응표는 russia.py에 둔다. 데이터베이스의 좌표를 복사하지 않는다. 주석에 계산·추정 또는 미검토 조건이 있는 값은 제외한다. 보고서 표제와 URL은 manifest.production_reports에서 report_id로 확인한다.
- 매칭된 coal.csv의 시설·연도·석탄 종류별 648쌍은 행 ID와 단계명 외 모든 열이 동일했다. 단계가 하나라도 누락되거나 값이나 근거가 달라지면 검토를 위해 중단한다. 빈 값과 출처 필터를 적용한 후 288건을 채택했다. minerals.csv에서 철광석 원광·정광, processing.csv에서 철광석 펠릿·조강·1차 알루미늄을 각각 구분했다.
- [미국 에너지정보청(EIA) 월간 석유 자료](https://www.eia.gov/international/data/csv/petroleum_monthly.csv)와 [재사용 안내](https://www.eia.gov/about/copyrights_reuse.php)를 적용했다. RS, Russia, M, MBPD, production 및 EIA 자체 출처를 함께 요구한다. IEA 출처는 제외한다. 4개 추가 계열의 값은 모두 CSV에 제공된 값이며 자체 집계가 없다. 원본 메타데이터는 russia_monthly_v1.json의 inputs.eiao에 있다.
- 검토 전용 링크로 [카스피해 의정서 제2·4·5조](https://old.adilet.zan.kz/rus/docs/Z020000356_)의 Tsentralnaya 구조 및 Khvalynskoye, [Imashevskoye 공동 탐사 협정 자료](https://old.adilet.zan.kz/eng/docs/P1000001346), [LUKOIL의 Korchagin 해역 설명](https://www.lukoil.com/PressCenter/Pressreleases/Pressrelease/lukoil-begins-exporting-oil-from-yu-korchagin)을 연결했다. 이 문서에서 좌표·수치·지분을 가져오지 않는다. 공동 개발 관련 언급만으로 지도 경계와 시설 귀속을 바꾸지 않는다.

### 러시아 지도 보강 · 2026-12-21 확인

- Orris, Seo, Briggs, Dunlap & Cocker, [Global rare earth element occurrence database](https://doi.org/10.5066/F7DR2TN4). [USGS 배포 안내](https://www.usgs.gov/data/global-rare-earth-element-occurrence-database)에 “This work is marked with CC0 1.0 Universal”이 명시돼 있다. 배포 안내는 2022년이며 [ScienceBase 원본](https://www.sciencebase.gov/catalog/item/5a0c5a0de4b09af898cd15d2)의 Publication Date는 2018-03-22다. Global_REE_metadata.txt의 기준은 WGS 1984다. 엑셀의 ID_No와 원문 분류·이름·좌표만 선별하고 금액·매장량·품위·수량을 옮기지 않는다. 추정 위치나 시내 대표점을 포함할 수 있는 Loc_Note가 있는 행을 일괄 보류했다. 두 국가 지도 및 행정구역 경계를 원본 정밀도와 반올림 후 모두 검사한다.
- [Natural Earth Admin 1, 1:10m, v5.1.1](https://www.naturalearthdata.com/downloads/10m-cultural-vectors/10m-admin-1-states-provinces/)은 [public domain](https://www.naturalearthdata.com/about/terms-of-use/)이다. Made with Natural Earth. 러시아 석탄광과 탐사 시추 지점의 행정구역은 경계가 한 곳으로 정해질 때만 기록했다. ICMM08000은 Konyukhtinskaya Yuzhnaya를 포함한 광산군이다. 개별 석탄광 M5660에 이 그룹의 좌표를 부여하지 않는다.
- [IHFC 2024 v2026.03](https://doi.org/10.5880/fidgeo.2024.014), CC BY 4.0. 러시아 해상 탐사 시추 지점 10개는 Khutorskoy 외(2013)와 Khutorskoy·Polyak(2014)의 관측을 수록한 IHFC 원본에서 추출했다. 해상 검증에는 [Flanders Marine Institute (2023), Maritime Boundaries and Exclusive Economic Zones (200NM), v12, MRGID 5690](https://www.marineregions.org/gazetteer.php?id=5690&p=details), [CC BY](https://www.marineregions.org/disclaimer.php)를 사용했다. WFS 범위는 동경 40~68도, 북위 68~77도다. 육지·중첩·공동 구역을 배제하고 두 지도에서 가장 가까운 국가가 RUS인지 확인했다. Peschanoozerskoye_19는 육지 충돌로 제외했다. 번호나 거리만으로 유전을 연결하지 않는다.
- IHFC 자료 설명의 P10 total_depth_MD 단위는 m이다. Dolinovskaya-2와 Nizhnekvakchinskaya-3에만 채택했다. GCS_RUSSIA_2011은 단일 번호가 없고 수직 깊이가 측정 깊이보다 커서 보류했다. [OGIM 3.1](https://zenodo.org/records/24505991) 출처 목록에서 러시아 전용 SRC_ID 181은 HAS_WELLS=0이다. 여러 나라를 함께 다루는 SRC_ID 22는 원 출처가 폐쇄돼 검증하지 못했다. OGIM 시설과 좌표는 가져오지 않았다.
- [Baker Hughes FAQ](https://rigcount.bakerhughes.com/rig-count-faqs)는 국제 리그 수에서 러시아를 제외한다고 명시한다. 개별 기업의 소유 장비 수나 시추공 수는 월별 가동 리그 수와 기준이 달라 사용하지 않는다.

### 중남미·카리브해 시추 및 광상 재검토 · 2026-12-21

- [Oil and Gas Infrastructure Mapping (OGIM) database v3.1](https://doi.org/10.5281/zenodo.24505991), Environmental Defense Fund 및 MethaneSAT, LLC, 2026-11-24. [Zenodo 메타데이터](https://zenodo.org/api/records/24505991)의 라이선스 식별자는 “cc-by-4.0”이다. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)에 따라 원본 기하와 속성을 대조하고 일부 열과 기록을 선별해 국가별 JSON으로 변환했다.
- OGIM에서 요청한 인용 문헌은 O’Brien, M.A., Omara, M., Himmelberger, A., Weatherby, K., Ramachandran, N., Irvin, J.A., Gautam, R. (2026), *A global update to the oil and gas infrastructure mapping database for methane emissions assessment – OGIM v3* (배포 메타데이터상 심사 중) 및 Omara, M. 외 (2023), [Developing a spatially explicit global oil and gas infrastructure database for characterizing methane emission sources at high resolution](https://doi.org/10.5194/essd-15-3761-2023)이다.
- [아르헨티나 에너지부](https://datos.energia.gob.ar/dataset/c846e79c-026c-4040-897f-1ad3543b407c/archivo/3fcda0c5-68aa-4f33-bbe2-0180e6dbeebe) 원 서버 연결이 만료돼 OGIM의 정부 자료 SRC_ID 105만 채택했다. Oil_and_Natural_Gas_Wells에서 2025-02-04자 FID 22164~106643의 84,480건과 앞뒤 행을 대조했다. OGIM_ID와 FAC_ID는 각각 고유하다. 모든 포인트는 EPSG:4326으로 기하와 속성의 좌표가 같다. 다른 유형·유형 미상 38,443건, 동일 좌표 8,007건, 육상 경계 360건과 해상 경계 2건을 제외했다. 석유·가스정 37,668곳의 운영 상태는 해당 판본 기준이다.
- 원본은 3,794,464,768바이트다. `ogim_argentina.json`에 배포처의 전체 파일 체크섬과 검증한 24개 구간(41,914,368바이트)의 시작점·크기·SHA256을 구분했다. 전체 파일의 SHA256을 계산하지 않았다. [최신판 메타데이터](https://zenodo.org/api/records/24505991/versions/latest)의 배포 ID·파일 식별자·라이선스를 월간 점검한다. 원본 데이터는 저장소에 넣지 않는다.
- [IHFC 2024, v2026.03](https://doi.org/10.5880/fidgeo.2024.014), CC BY 4.0에서 지정 범위의 Drilling·Hydrocarbon 기록만 추출했다. 314개 ID_parent 중 기존 원본 우선 187곳, 범위 밖·경계 판정 보류 8곳, 좌표 중복 2곳을 제외했다. [VLIZ Marine Regions EEZ](https://www.marineregions.org/webservices.php), [CC BY](https://www.marineregions.org/disclaimer.php)에서 서경 120~32도, 남위 57~북위 34도 구역의 단독 200NM 영역을 두 국가 지도와 대조했다. 멕시코 SENER 직접 다운로드는 HTTP 403으로 검증하지 못했다.
- [USGS 희토류 데이터](https://www.usgs.gov/data/global-rare-earth-element-occurrence-database) CC0와 [Natural Earth](https://www.naturalearthdata.com/about/terms-of-use/) public domain 원본은 러시아와 같은 판본이다. 희토류 272건을 국가·행정구역·위치 주석으로 검토했다. GEM 석탄광 52곳은 좌표와 행정구역을 대조했으며 기존 위치를 변경하지 않았다. 리그는 기존 Baker Hughes 파일의 국가명에 명시적으로 대응했다.

### 중남미 추가 대조 · 2026-12-21

**정유소** — [Climate TRACE 이용 조건](https://climatetrace.org/terms) CC BY 4.0. 기존 정유소 61곳을 API v7 sources 개별 ID와 대조했다. 라이선스, URL, 인용과 접근일, 바이트 수, SHA256은 manifest.json의 ct_owner_ 항목과 refinery_inputs.json에 있다. 국가·시설명·세부 업종·EPSG 4326 중심점이 일치한 61건에서 소유주 관계 85건을 읽었다. 소유 지분율, 운영사, 소유 기준일은 응답에 없다. 정제 용량 기준연도와 소유 기준일을 구분한다.

**유전** — 기존 GEM GOGET 2026-03의 Field-level main data에 있는 Government unit ID 원문 482건을 연결했다. Owner(s)가 없는 648곳을 재검토 대상으로 분리했다. 정부 식별자가 있는 미확정 225곳도 소유주를 추정하지 않았다. 광구 참여사나 권역 배출량을 개별 유전에 옮기지 않는다. 좌표가 없고 Field outline (WKT)가 있는 5건은 존재 여부만 기록했다.

**유정** — 위 [OGIM v3.1](https://doi.org/10.5281/zenodo.24505991) CC BY 4.0 인용과 변환 기준을 따른다. ogim_argentina.json은 이번 판본의 공통 구간 명세로 확장했다. 총 34구간 61,906,944바이트를 별도로 두 번 받아 각각 SHA256을 대조했다. 각국 Data_Catalog의 GOVERNMENT 분류, 지점 레이어, SRC_REF_ID, 날짜와 조회 구간 양끝 외부 행을 검사한다.

| 원출처 | ID | 원출처 기준일 | FID 범위 | 검사 | 수록 | 해상 |
|---|---|---|---|---:|---:|---:|
| 멕시코 Comisión Nacional de Hidrocarburos | 223 | 2025-02-02 | 1996129–2030402 | 34,274 | 32,740 | 2,414 |
| 페루 Perupetro | 133 | 2022-01-01 | 3157509–3174425 | 16,917 | 12,972 | 619 |
| 볼리비아 GeoBolivia | 121 | 2024-07-11 | 169049–171042 | 1,994 | 1,457 | 0 |

지점 키는 OGIM_ID다. 원출처 FAC_ID 미기재는 null이다. 새 세 국가에서는 중복 이름·식별자, 손상된 이름, 기존 탐사 자료와 같은 좌표, 중복 좌표 및 경계 보류를 제외했다. 운영사 표기가 손상된 경우 이름을 복원하지 않았다. 현장 유형은 원문을 유지하며 개발·탐사·주입·폐공 등을 포함한다. 멕시코 운영사는 미기재이고 페루와 볼리비아의 상태는 미기재다. 제외 건수는 wells/latin_america/index.json의 각 출처별 excluded에 있다.

**월별 자료** — [EIA International petroleum monthly](https://www.eia.gov/international/data/csv/petroleum_monthly.csv), [재사용 조건](https://www.eia.gov/about/copyrights_reuse.php). 12월 21일 다시 받은 원본이 기존 monthly_eiao와 일치했다. EIA 자체 생산 계열에서 NGPL 10,896개 관측치, 42개 국가·지역을 추출했다. 원문 숫자와 CSV 레코드 번호를 같이 보존한다. [브라질 ANP](https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/fase-de-desenvolvimento-e-producao)의 해상 2026 CSV도 동일했고 육상은 3분기까지 목록에 있었다. [아르헨티나 Capítulo IV](https://www.datos.gob.ar/es/dataset/energia-produccion-petroleo-gas-por-pozo-capitulo-iv/archivo/energia_fb7a47a0-cba9-4667-a004-6f6c1c346c23)의 2026 CSV는 원본 서버 연결 시간 초과로 수록하지 않았다.

**희토류와 위치 검토** — [USGS MYB III 2024](https://doi.org/10.5066/P1KEQASH) CC0 시설표에서 FAC_BRA0246_01과 FAC_BRA0288_01의 운영사, 지분, 용량 기준과 원문 상태를 구분했다. 용량 코드 E를 출처 추정치로 표시하고 실제 생산량에 넣지 않는다. 두 시설 모두 좌표는 비워 두었다. [VLIZ Marine Regions](https://www.marineregions.org/disclaimer.php)의 동일한 EEZ와 Natural Earth 행정구역은 검토 대기열을 설명하는 부가 자료다. 표시 국가나 좌표를 바꾸지 않았다.

### 중남미 국내 원본 2차 검토 · 2026-12-22

수집일은 한국 시간 기준이다. URL, 바이트 수, SHA256, 판본, 사용 조건 및 출처는 latin_inputs.json에 기록했다. 미국 EIA 월간 석유 통계에 포함된 NGPL과 브라질 천연가스 통계를 구분한다.

| 원본 | 선택한 행과 사용 방법 |
|---|---|
| [브라질 ANP 월보](https://www.gov.br/anp/pt-br/centrais-de-conteudo/publicacoes/boletins-anp/boletim-mensal-da-producao-de-petroleo-e-gas-natural) | 2025년 1월~2026년 10월 22개 판본. Produção de petróleo e gás por estado의 Total 행에서 Petróleo와 Gás Natural을 가져왔다. 원문 bbl/d와 Mm³/d를 보존했다. 주나 유역 수치에서 계산하지 않았다. |
| [에콰도르 Salinas](https://doi.org/10.17632/bw2bgtjw98.1) | Freire, D. 외 4인, Mendeley Data v1, 2026-04-13, CC BY 4.0. 정부 자료와 현장 확인을 바탕으로 작성한 조사다. CSV와 GeoPackage에서 Well ID, 경위도, EPSG 4326 지오메트리를 대조했다. 반올림 전후 두 지도에 포함되는 194건만 수록했다. 소재지 외 사회·환경 지표와 다른 레이어는 사용하지 않았다. ZIP 재생성 시 내부 두 파일의 배포자 SHA256과 크기를 대조한다. |
| [ANP 브라질 유전 계약 자료](https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/fase-de-desenvolvimento-e-producao) | extracao-campo.csv와 extracao-campo-concessionarios.csv를 CODIGO_CAMPO로 연결하고 국가, 이름, 주, 분지, 육·해상을 확인했다. 코드와 GEM ID의 명시적 대응표만 허용한다. 기존 Government unit ID와 ANP 코드는 별도 체계다. 참여사 157건의 원문 지분율과 운영사 표기를 보존했다. |
| [칠레 COCHILCO](https://www.cochilco.cl/web/historico-produccion-de-cobre-y-molibdeno/) | [정부 공개 목록](https://datos.gob.cl/dataset/historico-produccion-de-cobre-y-molibdeno)에 CC0로 표시된 월별 구리 XLSX. 2014년 1월~2026년 9월의 광산별 판매 가능 구리 생산량을 순동 함량 천 톤 단위로 수록했다. 원본 제공 업체의 정기 보고치다. 국가·회사 합계와 연간 행은 제외했다. 명칭이 중복되거나 기업과 광산을 구별할 수 없는 열은 보류했다. |
| [ANP 2026 연감](https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/anuario/anuario-estatistico-2026-dados-abertos) | 표 2.35의 정유소와 시·주를 [경제주체 목록](https://www.gov.br/anp/pt-br/centrais-de-conteudo/publicacoes/anuario-estatistico/arquivos-anuario-estatistico-2026/outras-pecas-documentais/lista-de-agentes-economicos-2026.pdf) 6~7쪽과 대조했다. PERTENCENTE À를 당시 소속으로 기록했다. |
| [브라질 에너지연구원 EPE](https://www.gov.br/mme/pt-br/assuntos/secretarias/petroleo-gas-natural-e-biocombustiveis/gt-rcnpe-10-2024/subgrupos/subgt02/ne-epe-dpg-sdb-2025-81_cnpe_10_subgt_02_aviacao.pdf) | 2025년 10월 24일자 기술자료 12쪽에서 세 정유소의 운영사 변경 사실과 연도만 기록했다. 항공유 생산 비중과 소유 지분율을 구분한다. |

브라질 연방정부의 직접 공개 데이터는 [Decreto 8.777/2016 제4조](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2016/decreto/d8777.htm)에 따라 출처를 표시했다. PDF 원본·도표·제3자 조사표는 재배포하지 않는다.

[아르헨티나 SESCO](https://datos.gob.ar/dataset/energia-produccion-petroleo-gas-sesco)는 두 정부 서버의 ZIP 및 원유·가스 CSV 연결 시간 초과로 보류했다. 베네수엘라 VE360의 Pozos 레이어는 재사용 허가가 확인되지 않았다. [Baker Hughes 국제 보고서](https://rigcount.bakerhughes.com/intl-rig-count)는 2026년 12월 4일 게시본의 다운로드가 HTTP 403을 반환했다. 기존 리그 자료를 유지한다. EIA가 인용한 Oil & Gas Journal 유료 조사표는 배제했다.

## 중남미 리튬·희토류·정유소 지분 근거 (2026-12-22)

[아르헨티나 정보공개법 제2조](https://www.argentina.gob.ar/normativa/nacional/ley-27275-265949/actualizacion)와 [브라질 연방 공개데이터령 제4조](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2016/decreto/d8777.htm)를 확인했다. 아래 연방기관 자료에서 공표된 사실과 수치만 사용했다. 출처별 문서 정보는 latin_inputs.json에 있다.

| 원문 | 추출 범위 |
|---|---|
| [EITI Argentina 제4차 보고서](https://www.argentina.gob.ar/sites/default/files/eiti_reporte_argentina_2022-2023.pdf#page=78) | 78쪽 표 47의 리튬 프로젝트 3곳, 2022·2023년 Tn LCE. 아르헨티나 광업 당국이 기업 분기 보고서를 바탕으로 작성했다. 원문의 점은 천 단위 구분자다. 다음 표의 금 생산 자료는 제외했다. |
| [광업부 2024-08-16](https://www.argentina.gob.ar/sites/default/files/informe_semanal_de_coyuntura_minera_-_foco_local_semana_del_16-8-24.pdf#page=2) 및 [2025-11-14](https://www.argentina.gob.ar/sites/default/files/informe_semanal_coyuntura_minera_foco_local_14.11.25.pptx.pdf#page=2) | 각 2쪽의 카우차리올라로스 탄산리튬 생산량. 2024년 2분기와 2025년 3분기 실적만 추출했다. 연간 전망과 설계 용량은 제외했다. |
| [ANM Sumário Mineral Brasileiro 2026](https://www.gov.br/anm/pt-br/assuntos/economia-mineral/publicacoes/sumario-mineral/sumario-mineral-brasileiro-2026/terras-raras-.pdf#page=5) | 5쪽의 세라베르데 혼합 희토류 탄산염 농축물에 함유된 총희토류산화물(TREO) 중량과 11쪽의 Pela Ema 식별 정보를 확인했다. |
| [CNDC IM8](https://www.argentina.gob.ar/sites/default/files/im_8_2.pdf#page=25) | 2023년 12월 7일자 자료 25·29쪽에 Refinor S.A.의 주주별 지분이 각각 명시됐다. |
| [Cade 2026 연료시장 보고서](https://cdn.cade.gov.br/Portal/centrais-de-conteudo/publicacoes/estudos-economicos/cadernos-do-cade/Cadernos%20do%20Cade%20-%20Mercados%20de%20distribui%C3%A7%C3%A3o%20e%20varejo%20de%20combust%C3%ADveis%20l%C3%ADquidos%20atualiza%C3%A7a%C3%A3o_VDEE_limpo%202%20%281%29.pdf#page=53) | 53쪽 사건 08700.006512/2021-37. 2022년 심사한 마나우스 정유 법인 주식 전부 인수 건이다. 심사 연도만 기록했다. |

[Climate TRACE 데이터](https://climatetrace.org/data)의 [CC BY 4.0 조건](https://climatetrace.org/terms)에 따라 Climate TRACE v5.13.0의 세계 정유 부문 소유 관계 CSV를 대조했다. 보관용 ZIP의 생성일은 2026-11-30이다. 전체 3,144행 중 201행이 중남미 61곳과 시설 ID, 국가, 명칭이 일치한다. 경로 182건은 최종 지분이 미상이고 19행은 경로가 없다. 전체 201행의 overall_share_percent가 비어 있다. 최초 ZIP과 내부 CSV 각각의 크기 및 SHA256을 보존한다. 재다운로드 때 바뀔 수 있는 ZIP 생성 시각과 임시 URL은 비교에서 제외한다. 전 세계 범위, 부문, 버전, 내부 경로를 검사하고 CSV 해시를 검증한다.

[SEC의 EDGAR 공시 재사용 조건](https://www.sec.gov/about/webmaster-frequently-asked-questions)을 확인했다. “All Government-created content on sec.gov and EDGAR public filing content are free to access and reuse.” 다음 네 공시는 SEC 웹 원문에서 수기로 대조했다. 자동 내려받기에 HTTP 403이 발생해 내려받은 파일과 해시가 없으며 manual_edgar로 구분한다.

- Lithium Argentina의 [2026년 1분기](https://www.sec.gov/Archives/edgar/data/1440972/000119312526218128/lar-ex99_2.htm), [2분기](https://www.sec.gov/Archives/edgar/data/1440972/000162828026055476/lar-20260630xexx992mda.htm), [3분기](https://www.sec.gov/Archives/edgar/data/1440972/000162828026072491/lar-20260930xexx992mda.htm) MD&A 부속서 99.2의 Exar 생산량 행에서 당기와 비교 분기 수치를 읽었다. 프로젝트 전체 기준이다. 같은 분기의 정부 발표와 기업 공시가 달라도 두 계열을 병기한다.
- [YPF 2025 회계연도 20-F](https://www.sec.gov/Archives/edgar/data/904851/000119312526126363/d95578d20f.htm)의 정유 부문에서 실명으로 열거한 세 시설의 전액 소유를 확인했다. 별도의 Refinor 주식 매입 주석에서 2025-10-28 법인 지분 100%를 확인했다. 수송관 표에 나오는 비율은 제외했다.

## 오세아니아 (2026-12-22)

- [UN M49](https://unstats.un.org/unsd/methodology/m49/overview/)의 009에 속하는 29개국·지역을 사용한다. 지도에서 누락된 도서 지역을 주변국으로 합치지 않는다. [EIA 국제통계](https://www.eia.gov/international/data/world) CSV에는 국명과 FIPS 코드가 일치하는 16곳을 연결했다. 미크로네시아 등의 연간·월간 공통 식별자가 없는 곳과 U.S. Pacific Islands 집계는 보류한다. EIA 원문에 있는 0은 유지하고 미보고 월은 건너뛴다. [EIA 재사용 조건](https://www.eia.gov/about/copyrights_reuse.php)을 적용한다.
- 기존 GEM GOGET·GCMT·GIOMT·GIST 원본에서 시설별 소유·프로젝트·지역 정보, 연간 석탄 실적(Reported), 제철 하위 설비를 연결했다. [Climate TRACE](https://climatetrace.org/data) CC BY 4.0의 2025년 정유소와 전 세계 소유 관계 CSV v5.13.0을 ID·시설명·국가로 대조했다. immediate_source_owner와 기관 ID가 일치하는 행을 한 주체로 묶었다. 직접 지분율, 실제 가동 여부는 미확인이다.
- 기존 ICMM 2026-11 자료와 [Jasansky 등 공개 광산 데이터](https://doi.org/10.5281/zenodo.7368443)의 동일 국가·명칭 및 명시적 ID 대응 47건, [USGS MYB 2024](https://doi.org/10.5066/P1KEQASH) 시설 ID 대응 24건을 oceania_links.py에 기록했다. 리튬 광석과 산화리튬 함량을 구분한다. USGS 2024년 지분은 시점이 명시된 별도 이력이다. 호주 우라늄은 U 함유량 기준이다. 호주 희토류 국가 생산량의 추정치 표시는 유지한다.
- [O’Brien 등 OGIM v3.1](https://doi.org/10.5281/zenodo.24505991), Environmental Defense Fund 및 MethaneSAT, LLC, CC BY 4.0. 호주 원본은 2025년 1월 연방 NOPTA(108), 2월 퀸즐랜드(240), 사우스오스트레일리아(104), 웨스턴오스트레일리아(107)다. ogim_oceania.json에 공개 원본 크기, 카탈로그 체크섬과 실제 수집한 바이트 구간별 SHA256을 기록했다. GeoPackage 좌표계, 원본 좌표 속성, 점 지오메트리, 정부기관 분류, 국가와 기준일을 대조한다. 탐사·평가·개발 시추를 포함하고 관측·용수·주입정과 불명확한 유형은 제외한다. 기관 범위 안의 PNG 표기 48행은 국가를 변경하지 않고 보류한다.
- [IHFC 2024 v2026.03](https://doi.org/10.5880/fidgeo.2024.014), CC BY 4.0. 동경 110~180도, 남위 48~1도 범위에서 탄화수소 시추 관측을 원본 ID_parent로 구별한다. 두 지도에서 국가가 일치하고 해상의 경우 [VLIZ Marine Regions EEZ](https://www.marineregions.org/webservices.php) 단독 200해리 수역에 속하는 경우만 채택했다. [VLIZ 이용 조건](https://www.marineregions.org/disclaimer.php)은 CC BY 4.0이다. 호주는 정부기관 원본을 우선해 과거 관측점을 중복 수록하지 않는다. 해양경계는 공간 검토에만 쓰고 지점 좌표를 수정하지 않는다.

## 개발 단계와 탐사구역 · 2026-12-22 확인

[입력 목록](prospect_inputs.json)에 실제 다운로드 주소, 바이트 수, SHA256, 수집일과 표기를 기록했다. 사용 중인 GEM 원본의 status_raw와 ID를 그대로 참조한다. 발견 여부만으로 경제성·사업 성공 확률·가채량을 부여하지 않는다.

| 자료 | 기준과 사용 범위 | 이용 조건과 출처 |
|---|---|---|
| [Australian Critical Minerals Map 2025](https://doi.org/10.26186/150802) | [MapServer](https://services.ga.gov.au/gis/rest/services/AustralianCriticalMineralsOperatingMinesAndDeposits/MapServer) 5, 6, 7의 비가동 세 분류. 2025년 12월 기준. 개발에는 긍정적 타당성 조사, 개발 개시, 전면 승인 중 어느 하나가 포함된다. | © Commonwealth of Australia (Geoscience Australia) 2026. “This product is released under the Creative Commons Attribution 4.0 International Licence.” [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). GeoJSON 원점 좌표 반올림, 상태와 광종 분류. |
| [Marine Regions MRGID 21796](https://www.marineregions.org/eezdetails.php?mrgid=21796) | 한일 공동개발구역의 지도용 경계. WFS EPSG:4326 MultiPolygon 한 건만 선택해 소수 5자리로 반올림. 수집 월을 표시한다. | Flanders Marine Institute (VLIZ), Marine Regions. [CC BY 4.0](https://www.marineregions.org/disclaimer.php). 응답 시각을 제외한 내용 해시를 별도 대조한다. 법적 경계 판정에는 사용하지 않는다. |
| [그리스 정부 공고 C/2025/3335](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A52025XG03335) | 2025-06-12 관보 1쪽 South of Crete 1·2. WGS 1984 도분초를 십진도로 바꿔 원 순서로 폐합한다. | © European Union 2025. [EUR-Lex 이용 조건](https://eur-lex.europa.eu/content/legal-notice/legal-notice.html?locale=en). “Unless otherwise specified, you can re-use the legal documents published in EUR-Lex for commercial or non-commercial purposes.” |

[한국석유공사 주1](https://www.knoc.co.kr/sub03/sub03_1_2.jsp)에 따르면 한일 공동탐사구역에는 제7광구 대부분과 제4·5광구 일부가 포함된다. [한일 협정 제2조 및 합의의사록 2항](https://treaties.un.org/doc/Publication/UNTS/Volume%201225/volume-1225-I-19778-English.pdf)의 기준은 일본 해상보안청 1955년 12월 해도 210호다. 협정의 좌표를 WGS84로 간주해 옮기지 않았다. 제7광구 자체의 별도 검증 좌표는 없다.

[키프로스 허가 현황](https://hydrocarbons.gov.cy/en/licensing/granted-licences)과 [튀르키예 에너지부 발표](https://enerji.gov.tr/haber-detay?id=31895)는 추가 확인용 링크다. 기사 본문이나 미확인 시추 좌표를 전재하지 않는다. 튀르키예 흑해 시설은 동지중해 목록에서 제외했다.

## MENA 및 동남아 추가 자료 · 2026-12-22 확인

- [태국 Department of Mineral Fuels](https://catalog.dmf.go.th/)의 [원유](https://catalog.dmf.go.th/en/dataset/production-oil), [천연가스](https://catalog.dmf.go.th/en/dataset/production-natural-gas), [콘덴세이트](https://catalog.dmf.go.th/en/dataset/production-condensate) 목록의 license_title은 “Open Data Common”이다. [태국 정부 개방 데이터 안내](https://data.go.th/en/pages/about-open-data). 2026-06-04 수정본. 원문 단위는 원유와 콘덴세이트가 배럴, 가스가 백만 입방피트다. 불기 연도를 서기로 변환하고 원문 생산지 그룹·광구·일수·수치 문자열·행 번호를 보존했다. 일평균 여부가 명시되지 않아 rate_basis는 null이다. 자료별 11,635행 중 그룹명과 수치가 모두 없는 2행을 제외했다. 월 중 복수 행도 그대로 유지한다. [검증값](mena_sea_inputs.json).
- [EIA International](https://www.eia.gov/international/data/)의 petroleum_monthly.csv에서 미국 에너지정보청 자체 제공 NGPL production, MBPD만 사용한다. [EIA 재사용 안내](https://www.eia.gov/about/copyrights_reuse.php). 기존 원유 파일과 입력 해시를 공유한다. EIA의 월별 천연가스·석탄 CSV 후보 주소는 HTTP 404였다. [JODI Gas](https://www.jodidata.org/gas/database/data-downloads.aspx)는 재배포 조건 확인 대기다.
- [IHFC 2024, v.2026.03](https://doi.org/10.5880/fidgeo.2024.014), [VLIZ Marine Regions](https://www.marineregions.org/disclaimer.php), GEM GOGET 및 [Climate TRACE](https://climatetrace.org/terms)의 CC BY 4.0과 기존 인용문을 적용한다. IHFC에서 Drilling 및 Hydrocarbon 표기, 이름, 원본 ID, 위치 중복을 점검했다. 해상은 육지 두 지도와 VLIZ 단독 수역을 대조했다. VLIZ 자료 해시는 응답 시각만 제외하고 피처 순서를 정규화한다. 원본 두 번 수집 결과가 일치했다. GEM 외곽선은 소수 5자리로 반올림하고 대표점과 불일치하거나 반올림 후 무효인 경우 보류했다.
- [USGS Indo-Pacific](https://doi.org/10.5066/P13YRCDU) 및 [Africa](https://doi.org/10.5066/P97EQWXP)의 공개 GIS에서 Facilities·Exploration·Development·Deposits의 해당 레이어를 사용했다. [USGS 이용 조건](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits). 과거 명칭과 상태, 연도, 좌표를 발췌했다. 원본 ID와 레이어를 함께 사용한다. 정유소는 [대응표](mena_sea_refineries.json)로 연결했다. USGS OwnerName의 대괄호 속 비율만 표로 옮겼다. 운영사에 대한 소유관계가 포함될 수 있다. 말레이시아 MYS089의 51.02%와 49%도 원문 그대로 유지한다. [아람코 이용 조건](https://www.aramco.com/en/terms-and-conditions)에 따라 아람코 웹사이트의 연차보고서 수치는 공개 JSON에서 제외했다.
- USGS 2024 Minerals Yearbook의 기존 myb_sites·myb_reports(CC0) 원본에서 시설별 지분과 운영사 실적을 대조했다. 사우디 자발사이드의 65,000 t은 2024년 Ma'aden Barrick Copper Co.가 생산한 정광의 구리 함유량이다. 필리핀 금·은 6건은 운영사 기준이며 USGS 원문 4218·4219행을 사용한다.

### MENA·동남아 월별 생산량 대조 · 2026-12-22

- [미국 EIA STEO](https://api.eia.gov/bulk/STEO.zip) 12월 8일 판의 COPR 월별 계열을 사용했다. 출처는 U.S. Energy Information Administration, Short-Term Energy Outlook이다. 위의 [EIA 재사용 기준](https://www.eia.gov/about/copyrights_reuse.php)과 원본 copyright 필드를 확인했다. 기존 africa_steo 입력의 수집일·크기·SHA256을 함께 기록한다. 국가명과 계열 코드가 일치하고 geography가 비었거나 ISO3와 일치하는 9개국만 포함했다. BA의 Bahrain은 BIH와 충돌해 제외했다. 단위는 원문 million barrels per day이며 2026년 8월 이후 전망은 제외했다. 리스 콘덴세이트 포함 EIA International 자료와 별개다.
- 태국 DMF의 SOURCE_GROUP 원문과 GEM GOGET 시설 이름을 수동 대조한 7곳은 refresh_mena_sea.py의 BLOCKS에 고정했다. 태국어 원문, 광구 번호, 육상·해상, GEM ID와 영문명을 모두 검증한다. 같은 B12/27에 속하는 Pailin과 North Pailin은 서로 다른 원문명으로 구분한다. 지점 연결은 국가 합계나 현재 생산 여부를 의미하지 않는다.

## CIS·중앙아시아 1차 · 2026-12-23

| 자료 | 사용 범위 | 이용 조건 |
|---|---|---|
| [EIA International](https://www.eia.gov/international/data/world) 연간·월간 CSV | 원유(리스 콘덴세이트 포함)·건성 천연가스·석탄 2000~2025, 월간 원유와 NGPL. 해시는 기존 고정판과 같다. 우즈베키스탄 월간 원유는 2017년부터 원출처가 IEA라서 2016-12까지만 쓴다. | 미국 정부 저작물 |
| [EIA STEO](https://www.eia.gov/outlooks/steo/) | AZE, KAZ 월간 원유. `lastHistoricalPeriod`까지만 | 미국 정부 저작물 |
| [USGS MYB III 2024](https://doi.org/10.5066/P1KEQASH), [MCS 2026](https://doi.org/10.5066/P1WKQ63T) | 국가 생산량, 매장량, 시설 참조와 지분. 카자흐스탄·우즈베키스탄 우라늄은 U 함유량 | CC0 1.0 |
| [ICMM Global Mining Dataset v2](https://www.icmm.com/global-datasets/mining-metals-facilities) | 카자흐스탄 제련소 6곳 추가, 집단명 | CC BY 4.0 |
| [Climate TRACE](https://climatetrace.org/terms) | 정유소 12곳의 처리용량과 소유주. 2026-12-19 고정 목록은 더는 제공되지 않아 2026-12-23 목록을 썼다. 기존 248곳의 이름·좌표·처리용량은 같다. 소유 기준일과 지분율은 없다. | CC BY 4.0 |
| [Jasansky 외](https://zenodo.org/records/7368443) | 광석 채굴량, 구리 음극 생산량과 보고된 금 생산량 85건. 품위로 계산한 금속량은 제외 | CC BY 4.0 |
| [IHFC 2024 v2026.03](https://doi.org/10.5880/fidgeo.2024.014) | 과거 탄화수소 탐사 시추 지점 7곳 | CC BY 4.0 |
| [VLIZ Marine Regions](https://www.marineregions.org/disclaimer.php) | 카스피해·흑해 해상 지점의 위치 대조. 법적 경계 판단이 아니다. | CC BY 4.0 |

발카쉬 제련소의 2007~2014년 실적은 자체 원료와 구매 원료가 다른 행이라 합산하지 않고 보류했다.
투르크메니스탄 20곳과 아제르바이잔 3곳의 유전 좌표는 USGS ScienceBase에서 재배포 가능한 자료를 찾지 못했다. IHFC의 Neftianye kamni 지점은 시추 지점이고 오차가 0.083도라 유전 좌표로 옮기지 않았다.

### 2차 · 우크라이나와 몽골

1차와 같은 고정 원본과 이용 조건을 쓴다. Climate TRACE 정유소는 우크라이나 6곳이며 가동 상태와 소유 기준일은 출처에 없다. IHFC 시추 지점은 우크라이나 267곳, 몽골 0곳이다. 우크라이나 NGPL은 2017년부터 원출처가 EIA가 아니라서 2016-12까지만 쓴다. EIA STEO에는 두 나라의 월간 원유가 없다.

## 북미 · 2026-12-23

| 자료 | 사용 범위 | 이용 조건 |
|---|---|---|
| [EIA International](https://www.eia.gov/international/data/world), [STEO](https://www.eia.gov/outlooks/steo/) | 연간 원유·가스·석탄 2000~2025, 월간 원유와 NGPL, 멕시코 STEO 실적 구간. 해시는 기존 고정판과 같다. 캐나다 연간 석탄은 26개년 중 25개년의 원출처가 IEA이고, 월간 NGPL은 EIA가 원출처인 2008년부터만 쓴다. | 미국 정부 저작물 |
| [EIA 묶음 자료](https://www.eia.gov/opendata/bulkfiles.php) PET·NG·COAL·TOTAL, [석탄광 목록](https://www.eia.gov/coal/data.php) | 미국 국내 통계. 가스는 2025년부터 주별 값이 줄어 일부 주가 비어 있다. | 미국 정부 저작물 |
| [EIA Refinery Capacity Report](https://www.eia.gov/petroleum/refinerycapacity/) | 정유소 124곳의 상압증류 용량과 회사, 2026-01-01 기준 | 미국 정부 저작물 |
| [Climate TRACE](https://climatetrace.org/terms) | 정유소 152곳의 위치와 처리용량, 소유주(v5.14.0). 지분율과 기준일은 없다. 운영사 열은 캐나다에서 경쟁사 정유소까지 한 회사로 적혀 있어 쓰지 않았다. | CC BY 4.0 |
| [Statistics Canada](https://www150.statcan.gc.ca/) 25-10-0063, 25-10-0055, 25-10-0046 | 캐나다 월간 원유·가스·석탄 | [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/reference/licence) |
| [INEGI EIMM](https://www.inegi.org.mx/programas/indminero/) | 멕시코 월간 광물 | [INEGI 자유 이용 조건](https://www.inegi.org.mx/inegi/terminos.html). Fuente: INEGI, Estadística de la Industria Minerometalúrgica |
| [USACE Waterborne Commerce 2023](https://publibrary.sec.usace.army.mil/) | 미국 항만·품목별 물량 | 미국 정부 저작물 |
| USGS MYB III 2024, MCS 2026, ICMM, Jasansky 외 | 기존 고정판 | 기존과 같음 |

넣지 않은 자료:

- **항만**: 밴쿠버(2022~2024 품목별 물량)는 이용 조건 페이지를 열 수 없었고 프린스루퍼트는 모든 권리 보유로 적혀 있다. 멕시코 datos.gob.mx는 자동 접속을 거부했다.
- **시추공**: IHFC의 미국 육상 지점은 5곳, 캐나다와 그린란드는 0곳이다. USGS의 시추 집계와 EIA의 생산 유정 수는 원자료가 IHS Markit과 Enverus라 이 저장소의 제외 규칙에 걸린다.
- **주석(멕시코)**: INEGI가 전 기간 0으로 적었으나 생산이 없다는 뜻인지 설명이 없어 뺐다.

## 동북아 · 2026-12-23

| 출처 | 쓰는 것 | 이용 조건 |
|---|---|---|
| EIA International | 연간 원유·가스·석탄, 월간 원유와 NGPL | 미국 정부 저작물 |
| USGS MYB III 2024, MCS 2026 | 금속·희토류·흑연·우라늄·철광석·조강, 시설 목록 | CC0 |
| [USGS 인도·태평양 GIS](https://www.sciencebase.gov/catalog/item/65caa1aed34ef4b119cb3427) | 한국 5곳, 대만 2곳의 좌표 | 미국 정부 저작물 |
| [USGS 희토류 산출지](https://www.sciencebase.gov/catalog/item/5a0c5a0de4b09af898cd15d2) | 중국 69곳, 일본 4곳, 한국 8곳 | CC0 |
| [Climate TRACE](https://climatetrace.org/terms) | 정유소 181곳의 위치·처리용량·소유주. 지분율과 기준일은 없다. | CC BY 4.0 |
| IHFC R2024, VLIZ 해양 경계 | 과거 탐사 시추 지점 172곳 | CC BY 4.0 |
| [대만 경제부 에너지서 월간 에너지 공급](https://data.gov.tw/dataset/11765) | 원유·천연가스 자체 생산, 2007-01~ | [정부자료개방 라이선스 1.0](https://data.gov.tw/license). CC BY 4.0과 호환된다고 명시 |

넣지 않은 자료:

- **EIA STEO**: 동북아 국가의 원유 생산 계열이 없다. 중국은 액체연료 전체 공급(`PAPR_CH`)만 있어 정의가 다르다.
- **일본 경제산업성 월간 통계**: 사이트가 자동 접속을 모두 403으로 거부해 이용 조건 원문과 파일을 확인하지 못했다.
- **중국 국가통계국**: 검색 결과로 본 이용 조건은 출처 표시 후 사용을 허용하지만 2013년 문답은 상업적 사용을 막는다. 두 문구가 달라 보류했다.
- **한국 월간 생산**: 이용 조건이 확인되는 국내 원유·가스·석탄 월간 생산 자료를 찾지 못했다.
- **텅스텐**: USGS 값은 있으나 화면 품목 키가 없다.
- **유료 원자료를 인용한 USGS 시설 행**: 기존 제외 규칙에 따라 뺐다. 한국 납 제련 실적 문장도 같은 이유로 뺐다.

## 남아시아 · 2026-12-23

| 자료 | 사용 범위 | 이용 조건 |
|---|---|---|
| [EIA International](https://www.eia.gov/international/data/world) 연간·월간 CSV | 원유·건성 가스·석탄 2000~2025, 월간 원유와 NGPL. 해시는 기존 고정판과 같다. 인도 월간 원유는 2007년까지 원출처가 IEA라서 2008-01부터 쓴다. 파키스탄 가스 2014·2015·2018년은 Cedigaz 값이라 비워 두었다. 아프가니스탄 가스는 2020년에서 끝난다. | 미국 정부 저작물 |
| [USGS MYB III 2024](https://doi.org/10.5066/P1KEQASH), [MCS 2026](https://doi.org/10.5066/P1WKQ63T) | 국가 생산량, 매장량, 시설 참조와 지분. 인도 우라늄은 U 함유량이다. | CC0 1.0 |
| [ICMM Global Mining Dataset v2](https://www.icmm.com/global-datasets/mining-metals-facilities) | 인도 제련소 15곳과 가공 시설 2곳 추가, 집단명 | CC BY 4.0 |
| [Climate TRACE](https://climatetrace.org/terms) | 정유소 30곳의 처리용량과 소유주. 지분율과 기준일은 없다. CPCL Cauvery Basin의 용량 0은 출처 값이다. | CC BY 4.0 |
| [Jasansky 외](https://zenodo.org/records/7368443) | 인도 10곳의 회계연도 실적 124건 | CC BY 4.0 |
| [IHFC 2024 v2026.03](https://doi.org/10.5880/fidgeo.2024.014) | 인도의 과거 탄화수소 탐사 시추 지점 6곳 | CC BY 4.0 |
| [VLIZ Marine Regions](https://www.marineregions.org/disclaimer.php) | 해상 지점의 위치 대조. 법적 경계 판단이 아니다. | CC BY 4.0 |

EIA STEO에는 일곱 나라의 월간 원유가 없다. 스리랑카·네팔·부탄·아프가니스탄의 원유 0은 EIA가 0으로 보고한 값이다.
USGS는 인도 광물 가운데 티타늄·지르코늄에만 회계연도 주석을 달았다. 이 화면의 품목에는 그 주석이 없다.

넣지 않은 자료(2026-12-23에 이용 조건 원문을 읽었다):

- **석탄부** [Website Policy](https://coal.gov.in/website-policy): "Contents of this website may not be reproduced partially or fully, without due permission from the Ministry of Coal". 월간 석탄 통계를 싣지 않았다.
- **PPAC**: [Website Policies](https://ppac.gov.in/website-policies)는 "may be reproduced free of charge after taking proper permission by sending a mail to us", [Terms & Conditions](https://ppac.gov.in/terms-conditions)는 "may be reproduced free of charge"다. 두 문서가 달라 엄격한 쪽을 따랐다.
- **data.gov.in**: PPAC가 올린 [월간 원유 생산](https://www.data.gov.in/resource/monthly-indigenous-crude-oil-production)(회사별, 천 톤, 잠정치 포함)은 Government Open Data License - India다. 파일 직접 내려받기는 HTTP 403이고 robots.txt가 모든 자동 접속을 막는다. 내려받기 양식과 API 키가 필요하며 대신 제출하지 않았다.
- **인도 광산국(IBM)**: 월간 광물 생산 통계(MSMP)는 내려받을 수 있다. [자료 공유 정책](https://ibm.gov.in/IBMPortal/pages/Data_Sharing_Policy_of_IBM)은 공개 원칙만 적고 재배포를 명시하지 않으며 사이트에 모든 권리 보유 표시가 있다. 값은 당월 잠정치이고 다음 달에 수정된다.

## 동남아 보강 · 2026-12-24

모두 기존 고정판이며 새로 받은 원본은 없다.

| 자료 | 사용 범위 | 이용 조건 |
|---|---|---|
| [Jasansky 외](https://zenodo.org/records/7368443) | 인도네시아 탄광 36곳(2000~2020)과 금속 시설 5곳의 연간 실적 486건. Mt Muro는 2009년부터 7월~6월 회계연도다. | CC BY 4.0 |
| [USGS MYB III 2024](https://doi.org/10.5066/P1KEQASH) | 시설 참조 93개 ID 추가 연결, 2024년 운영사와 지분 | CC0 1.0 |
| [USGS Indo-Pacific GIS](https://doi.org/10.5066/P13YRCDU) | 52곳의 좌표. S&P 자료를 인용한 행은 제외했다. | 미국 정부 저작물 |

넣지 않은 자료:

- **태국 갈탄 월간**: 태국 에너지정책기획국(EPPO) 목록에 `Open Data Common`으로 올라 있다는 것까지 검색으로 확인했다. 접속이 허용되지 않아 원문을 읽지 못했다.
- **말레이시아**: 통계청 공개 자료의 광물 생산은 연간이다. 월간 물량 자료는 찾지 못했다.
- **인도네시아 석탄·니켈**: 이용 조건이 적힌 월간 자료를 찾지 못했다.
- **베트남**: 통계청 사이트는 저작권 보유와 출처 표시만 적고 재배포를 허가하지 않는다. 검색 결과로만 확인했다.
- **좌표 없는 유·가스전 29곳**: USGS 인도태평양 GIS 전체에서 이름을 찾았으나 맞는 유전이 없었다. GeoNames, Wikidata, 호주 정부 자료는 접속이 허용되지 않아 확인하지 못했다.
- **시추공(BRN LAO MMR SGP)**: IHFC에 채택할 지점이 없다. USGS의 미얀마 기록 33건은 광구 대표점이라 시추공으로 쓰지 않았다.

## 유럽·튀르키예 · 2026-12-24

| 자료 | 사용 범위 | 이용 조건 |
|---|---|---|
| [EIA International](https://www.eia.gov/international/data/world) 연간·월간 CSV | 원유·건성 가스·석탄 40개국, 월간 원유 39개국, NGPL. 기존 고정판과 해시가 같다. 노르웨이·영국은 2008-01부터 쓴다. 그 이전과 네덜란드·덴마크 일부 달은 원출처가 IEA라서 비웠다. | 미국 정부 저작물 |
| [USGS MYB III 2024](https://doi.org/10.5066/P1KEQASH), [MCS 2026](https://doi.org/10.5066/P1WKQ63T) | 국가 생산량, 매장량, 시설 참조와 지분 | CC0 1.0 |
| [ICMM Global Mining Dataset v2](https://www.icmm.com/global-datasets/mining-metals-facilities) | 제련소 47곳과 가공 시설 2곳 추가, 집단명 | CC BY 4.0 |
| [Climate TRACE](https://climatetrace.org/terms) | 정유소 98곳의 처리용량과 소유주. 지분율과 기준일은 없다. 10곳의 용량 0은 출처 값이다. | CC BY 4.0 |
| [Jasansky 외](https://zenodo.org/records/7368443) | 금속 시설 23곳 318건과 제철소 14곳 161건의 연도별 실적. 미국 기업 보고서의 raw steel은 원문 표기를 유지한다. | CC BY 4.0 |
| [IHFC 2024 v2026.03](https://doi.org/10.5880/fidgeo.2024.014) | 16개국의 과거 탄화수소 시추 지점 751곳 | CC BY 4.0 |
| [VLIZ Marine Regions](https://www.marineregions.org/disclaimer.php) | 해상 지점의 위치 대조. 법적 경계 판단이 아니다. | CC BY 4.0 |
| [Eurostat nrg_cb_oilm, nrg_cb_gasm, nrg_cb_sffm](https://ec.europa.eu/eurostat/help/copyright-notice) | 월간 국내 생산(IPRD) 35개국. 원유·석탄은 천 톤, 가스는 백만 m³. | "Reuse of statistical data ... for commercial or non-commercial purposes is authorised provided the source is acknowledged." |
| [Sodir FactPages](https://factpages.sodir.no/) | 노르웨이 대륙붕 전체 월간 판매 가능량 2000-01~2026-10, 시추공 개수. 유·가스전별 상태, 생산량, 매장량, 개발 승인일과 발견별 자원 등급(`norway_fields_sodir.json`), Carmen과 Othello의 위치(`site_fixes.py`) | [NLOD](https://data.norge.no/nlod/en). Contains data under the Norwegian licence for Open Government data (NLOD) distributed by the Norwegian Offshore Directorate. |
| [NSTA](https://open-data-ukcs-transition.hub.arcgis.com/) | 영국 유·가스전의 상태, 발견·생산 개시 월, 월별 생산량, 경계 안의 한 점, 개발 승인(`uk_fields_nsta.json`). 시추공 등록부의 좌표로 8곳의 위치를 바로잡음(`site_fixes.py`) | NSTA Open User Licence. Contains information provided by the North Sea Transition Authority and/or other third parties. |
| [퀸즐랜드 정부](https://www.data.qld.gov.au/dataset/petroleum-gas-production-and-reserve-statistics) | 유·가스전별 반기 생산량, 2025년 말 매장량, 같은 이름의 1번 시추공 좌표(`au_fields_official.json`, `site_fixes.py`) | CC BY 4.0. © State of Queensland. |
| [미국 BSEE Data Center](https://www.data.bsee.gov/Main/RawData.aspx) | 멕시코만 연방 해역의 시추공별 월 생산량(OGOR-A), 유전별 매장량 이력(BOEM), 구역 색인, 시추공 좌표(`us_gulf_fields_bsee.json`, `site_fixes.py`) | 미국 연방정부 공개 자료. |
| [브라질 석유청(ANP) 공개 자료](https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/fase-de-desenvolvimento-e-producao) | 유전 목록, 등록 경계, 1941년부터의 시추공별 월 생산량(`br_fields_anp.json`, `site_fixes.py`) | 연방 공개 데이터 정책(Decreto 8.777/2016)에 따라 출처를 밝히고 자유롭게 쓴다. ANP 공개 데이터 페이지가 이 법령을 근거로 든다. 웹사이트 글 자체는 CC BY-ND 3.0이라 옮기지 않는다. 원본 파일은 저장소에 넣지 않는다. |
| [서호주 정부 DMIRS-089](https://catalogue.data.wa.gov.au/dataset/oil-and-gas-fields-dmirs-089) | 유·가스전 대표점, 상태, 발견 연도. 2019-04-11 추출본 | CC BY 4.0. © State of Western Australia. |
| [호주 연방 NOPIMS](https://public.neats.nopta.gov.au/) | 연방 해역 시추공의 착수일, 관할, 광구. 좌표는 목록에 없음 | © Commonwealth of Australia. 사실 정보만 사용. |
| [NLOG 시추공 목록](https://www.nlog.nl/en/data-overview/gis-data-live-datalinks/) (`www.gdngeoservices.nl`) | 네덜란드 석유·가스 시추공 개수 요약. 암염·지열·석탄 등은 제외했다. | [Disclaimer](https://www.nlog.nl/en/disclaimer): "Provided that the source is acknowledged, the information and/or design may also be copied, reproduced or modified." |

넣지 않은 자료(2026-12-24에 이용 조건 원문을 읽었다):

- **Eurostat의 영국·코소보**: EU·EFTA·가입 후보국이 아닌 나라의 자료는 비상업적 이용만 허용한다("may not be reused for commercial purposes"). 싣지 않았다.
- **영국 NSTA**: [User Agreement](https://www.nstauthority.co.uk/media/u51lhvio/nsta-user-agreeement-june-2023.pdf)는 "exploit the Information non-commercially"만 허용한다. 목록 API는 로그인을 요구했고 자료 서버에는 연결되지 않았다.
- **튀르키예 MAPEG**: `www.mapeg.gov.tr`이 두 번 다 응답하지 않아(연결 끊김, 504) 이용 조건과 통계를 읽지 못했다. 월간 생산은 Eurostat로 실었다.

## 도·주 경계

[Natural Earth 1:10m Admin 1](https://www.naturalearthdata.com/downloads/10m-cultural-vectors/) (public domain). `provinces.py`가 나라별로 자르고 단순화해 `public/data/resource_provinces/`에 쓴다. 참고용 경계이며 법적 경계가 아니다. 크림과 세바스토폴은 ISO 3166-2 코드(UA-43, UA-40)에 따라 우크라이나에 둔다.

## 유망 구역 (지질 구역 단위) · 2026-12-25

`prospective.py`가 원본을 `~/.cache/resource_monitor/prospective/`에 받아 `public/data/resource_prospective/`에 쓴다. 확인된 자원과 미발견 추정치는 다른 방법으로 얻은 값이라 따로 싣고 더하지 않는다. 분위는 초과 확률이다. p90은 "그 양 이상일 확률이 90%"이므로 p95가 가장 작고 p5가 가장 크다.

| 자료 | 사용 범위 | 이용 조건 |
|---|---|---|
| [USGS SIR 2010-5090-Z](https://pubs.usgs.gov/publication/sir20105090Z) (Dicken 외, 2016), [GIS](https://pubs.usgs.gov/sir/2010/5090/z/sir20105090z_gis.zip) | 반암 구리 구역 192곳, 퇴적암형 구리 구역 48곳의 경계, 확인 자원, 미발견 추정치 | 접근 제한 없음(메타데이터 `accconst: None`). 보고서 원문: "this information product, for the most part, is in the public domain". 출처 표시를 권하고, 고친 내용을 밝혀야 하며, USGS가 승인한 것처럼 보이면 안 된다. "not meant to be used or displayed at any scale larger than 1:1,000,000" |
| [USGS DDS 69-FF](https://pubs.usgs.gov/publication/ds69FF) (2013)의 `GIS.zip`, `tabtables.zip` | 석유·가스 평가 단위 339곳(세계 270, 북극 69)의 경계와 추정치. 경계는 [doi 10.5066/P94Z7QC2](https://doi.org/10.5066/P94Z7QC2)와 같은 자료다. | 메타데이터 원문: 접근 제한 `none`, 이용 제한 `none`. USGS는 정확성과 용도 적합성을 보증하지 않는다. |

- 원본은 커밋하지 않는다. SHA256: 구리 GIS(69,609,908 bytes) `37c57c2d9b1ff6b07b65eaf6556ad514c85a4e35ac886dbe62a48c29d853af21`, 석유·가스 GIS(3,229,721) `119989548760b89b7fcb49bcb9a9585f493dafb5d9a4eb568c676cad9369eba5`, tabtables(923,449) `84f6fc05e94095b929a3f83e45dd56b0a9b7c14b30098098040925e164c79353`.
- 가공: 경계 단순화(구리 약 0.03도, 석유·가스 약 0.02도), 소수 3자리, 0.002제곱도 미만 섬과 0.004제곱도 미만 구멍 제외. 북극 도형은 극 투영에서 WGS84로 바꾸고 날짜변경선에서 나눴다.

### 금속·광물 (구리 제외) · 2026-12-25

`prospective_metals.py`(인쇄된 표는 `deposit_tables.py`)가 같은 폴더에 쓰고 목록은 `index.metals.json`에 둔다. 읽는 법과 한계는 `docs/ops/handoff/2026-12-25-claude-resource-prospective-metals.md`에 있다.

| 자료 | 사용 범위 | 이용 조건(원문) |
|---|---|---|
| [USGS SIR 2010-5090-Q](https://pubs.usgs.gov/publication/sir20105090Q) (2014) | 남아공·짐바브웨 백금족 구역 6곳 | `accconst: None`. "not meant to be used or displayed at any scale larger than 1:1,000,000" |
| [USGS SIR 2010-5090-S](https://pubs.usgs.gov/publication/sir20105090S) (2014), [AA](https://pubs.usgs.gov/publication/sir20105090AA) (2016), [BB](https://pubs.usgs.gov/publication/sir20105090BB) (2017) | 칼륨 구역 84곳 | "There are no use limitations for this item." AA와 BB는 `accconst`와 `useconst` 모두 None |
| USGS 애팔래치아 리튬 [남부](https://doi.org/10.5066/P13VBE4Q), [북부](https://doi.org/10.5066/P1B8UATM) (2026) | 평가 영역 6곳과 등급 구역 5개 | CC0 1.0 |
| [USGS Earth MRI focus areas 2.0](https://doi.org/10.5066/P9DIZ9N8) (2024) | 미국 구역 851곳 | `accconst: None`. 출처 표시를 권하고 자료를 왜곡하지 않아야 한다 |
| [USGS·캐나다·호주 납·아연 격자](https://doi.org/10.5066/P970GDD5) (2023) | 미국, 캐나다, 호주 | `accconst: None`. 보증 없음 |
| 캐나다 천연자원부 유망도 격자 5종 ([니켈](https://open.canada.ca/data/en/dataset/2b2a4b5f-46bf-b535-bb97-e849f879c21f), [납·아연](https://open.canada.ca/data/en/dataset/a80d8df7-0f44-c350-ed6d-005eb00b6b1e), [흑연](https://open.canada.ca/data/en/dataset/b9c088d0-d514-bca5-afff-89d246b4913e), [리튬](https://open.canada.ca/data/en/dataset/b4d667c1-27db-d36a-e038-f8d93309b15f), [희토류](https://open.canada.ca/data/en/dataset/3d1019fd-ced9-f38e-7c36-b4e5bbdb57ab)) | 캐나다 | [Open Government Licence – Canada](https://open.canada.ca/en/open-government-licence-canada). 화면에 "Contains information licensed under the Open Government Licence – Canada."를 표시한다 |
| 광상 점 여섯 자료: [OFR 2005-1294](https://pubs.usgs.gov/of/2005/1294/), [F7GH9GQR](https://doi.org/10.5066/F7GH9GQR), [F7DR2TN4](https://doi.org/10.5066/F7DR2TN4), [OFR 2011-1058](https://pubs.usgs.gov/of/2011/1058/), [OFR 2009-1297](https://pubs.usgs.gov/of/2009/1297/), [P13YWFSF](https://doi.org/10.5066/P13YWFSF) | 알려진 광상 3,375곳 | OFR 2005-1294, 2009-1297, 2011-1058은 "this report is in the public domain"이고 남의 저작물이 든 부분만 예외다. F7GH9GQR과 F7DR2TN4는 접근 제한 없음, P13YWFSF는 CC0 1.0. |

- 원본은 커밋하지 않는다. SHA256 앞 16자리: q_gis.zip `dc1aab446bc945b7`, potash_gis.zip `3cb4b000142f86e5`, aa_gis.zip `43d756a6b917aa4a`, bb_gis.zip `d84f756250846211`, li_sapp.zip `b737d8e11c76f9b6`, li_napp.zip `12673b7244b18903`, li_napp_sim.zip `c6925622dedd5afd`, emri_gdb.zip `cfdee368bd606678`, na_mvt.zip `6f9ff44552f08f20`, aus_mvt.zip `ee248ffd89205d92`, na_cd.zip `af586c6378e119eb`, aus_cd.zip `1d995513c15be939`, ca_ni.zip `41c61c23fef80a3b`, ca_mvt.zip `0063a91ff192a2a0`, ca_graphite.zip `ec170e08a5156d91`, ca_li.gpkg `e0fb63d4fa377833`, ca_ree.gpkg `3cf569152f85a20d`, ofr1294a.pdf `5981c8fb0efa05e2`, ofr1294b.pdf `236c1d7f3b4dd8fc`, ofr1294d.pdf `e240f1d68eacb4cb`, ofr1294e.pdf `e23225344ac4d93f`, ofc.zip `79f0708a1388d871`, critmin_shp.zip `441b009107c1e7f3`, ree_shp.zip `52bea477ebe2230f`, nico_shp.zip `6f91736cf1aff878`, of1297.pdf `afc8e28a472a4f20`, lipeg.csv `d3a65ace82db6191`.

### 에너지 (석유·가스 339구역 이후) · 2026-12-25

`prospective_energy.py`가 같은 폴더에 쓰고 목록은 `index.energy.json`에 둔다. 읽는 법과 한계는 `docs/ops/handoff/2026-12-25-claude-resource-prospective-energy.md`에 있다. 원본은 커밋하지 않는다.

| 자료 | 사용 범위 | 이용 조건(원문) |
|---|---|---|
| USGS 국가·세계 석유·가스 평가: [미국 결과표](https://doi.org/10.5066/P1S3OZWX)(2026), [평가별 도형과 결과](https://www.sciencebase.gov/catalog/item/59cab03de4b017cf314094df), [예전 도형](https://www.sciencebase.gov/catalog/item/601c5893d34e94a4b9fc2742), [1995년 자료](https://www.sciencebase.gov/catalog/item/664dfafad34e702fe8743ae3), DDS-69-[Z](https://pubs.usgs.gov/dds/dds-069/dds-069-z/), [HH](https://pubs.usgs.gov/dds/dds-069/dds-069-hh/), [II](https://pubs.usgs.gov/dds/dds-069/dds-069-ii/), [JJ](https://pubs.usgs.gov/dds/dds-069/dds-069-jj/), Fact Sheet 8건의 표 | 미국 재래형 359곳, 해외 재래형 315곳, 비재래형 357곳 | 결과표는 CC0 1.0. 평가별 자료는 `accconst: none`, 최근 것은 CC0. 예전 것은 "should acknowledge the U.S. Geological Survey as the source" |
| [EIA/ARI World Shale Resource Assessments](https://www.eia.gov/analysis/studies/worldshalegas/) Attachment A (2014-12-29) | 분지·지층 157행의 표 | "U.S. government publications are in the public domain", 출처 표시 |
| USGS 석탄 분포: OFR [01-104](https://pubs.usgs.gov/publication/ofr01104)(옛 소련), [2008-1257](https://pubs.usgs.gov/publication/ofr20081257)(남북 아메리카), [2008-1258](https://pubs.usgs.gov/publication/ofr20081258)(아프리카), [2011-1296](https://pubs.usgs.gov/publication/ofr20111296)(인도·방글라데시), [2012-1205](https://pubs.usgs.gov/publication/ofr20121205)(미국), [2014-1219](https://pubs.usgs.gov/publication/ofr20141219)(중국), [2015-1144](https://pubs.usgs.gov/publication/ofr20151144)(몽골) | 경계, 탄질, 지질 시대 832곳 | 접근 제한 없음. 아프리카와 아메리카: "should not be used beyond the source scale (approx. 1:5,000,000)". 인도, 중국, 몽골: "must acknowledge USGS as source" |
| [VLIZ Maritime Boundaries v12](https://doi.org/10.14284/632) (2023) | 해역 구역의 나라 코드, 분쟁 해역 이름과 겹침 비율. 경계는 싣지 않는다 | [원문](https://www.marineregions.org/disclaimer.php): "licensed under CC-BY since Maritime Boundaries version 11 (2019)". 원본 재배포는 삼가 달라고 요청한다. "The data has no legal value whatsoever" |

- SHA256: 미국 결과표 `8dda041f9b4d8e8ab465f1eee8f7be8b081a669eebfca780a2df05e463890ff5`, 1995년 자료 `7d12fd0d48aeb49dee133fa4f9b69f490ddd9fcfc4cb8fb60fce0088ed7a6ced`, EIA 표 `ee9b2f8c9f64653db7b14274da1cb6e9d0571f6d250a4ec838214be6e59affea`, 경제수역 `b2659a0365516db7758083e732801c4d597f165a13238c5f890486d08c0df8b2`(서버가 요청마다 압축해 값이 달라질 수 있다).
- 가공: 경계 단순화(미국·비재래형·석탄 약 0.03도, 해외 약 0.02도), 소수 3자리. NAD83은 WGS84로 보았다(차이 약 1m). 베이징 1954, Indian 1975, Krasovsky 좌표는 변환했다. 옛 소련 석탄은 날짜변경선에서 나눴다.

## 에너지 믹스·수입 상대국·해협

`supply_risk.py`가 `public/data/resource_supply_v1.json`을 쓴다. 매월 `bulk_trade_mix.yml`이 다시 만든다.

- 에너지 믹스: Energy Institute Statistical Review(1차 에너지, 79개국)와 Ember(발전, 205개국). [Our World in Data](https://github.com/owid/energy-data) 가공본(CC BY 4.0). 원자료 권리는 각 기관에 있다.
- 수입 상대국과 해협: 해운 화면이 쓰는 `bulk_trade_mix_v1.json`(UN Comtrade)과 `bulk_lanes_v1.json`(모형 항로). 비중은 신고된 수입 중 비중이며 소비 중 비중이 아니다.
- 최근 통항: `chokepoint_regimes_v1.json`(IMF PortWatch). 화면이 직접 읽는다.

## 러시아 석탄 철도 노선

`rail_russia.py`가 `public/data/resource_rail/russia_coal_v1.json`을 쓴다. 기사 목록 `news_v1.json`은 손으로 고른다.

- 철로·도시·지역 경계: [Natural Earth](https://www.naturalearthdata.com/about/terms-of-use/) 10m v5.1.2(퍼블릭 도메인). 원본은 커밋하지 않고 SHA256을 JSON의 `source.sha256`에 적는다.
- 가공: 정해 둔 도시를 차례로 잇는 최단 경로, 0.01도 단순화. 다른 나라 땅 위의 철로는 뺐고, 크림은 ISO 코드대로 우크라이나로 본다.
- OpenStreetMap은 쓰지 않았다. ODbL 1.0이라 출처 표시("© OpenStreetMap contributors")가 필요하고, 가공한 데이터베이스를 공개하면 그 데이터베이스도 ODbL로 내놓아야 한다. 쓰게 되면 다른 자료와 섞지 않고 별도 파일로 두는 편이 안전하다.

## 중국·몽골·호주·브라질 철도 노선

`rail_regions.py`가 `asia_oceania_v1.json`과 `brazil_v1.json`을 쓴다. 규칙과 함수는 `rail_africa.py`의 것이다. 지배구조와 기사는 `rail_asia_oceania_inputs.json`, `rail_brazil_inputs.json`에 손으로 적는다.

- 철로·도시: 러시아와 같은 Natural Earth 10m v5.1.2. SHA256은 JSON의 `source.sha256`에 있다.
- 다른 철도로 돌아가야만 이어지는 구간은 그리지 않는다(다친선 동쪽, 이타과이항 앞).
- 지배구조: 회사 공시와 거래소 자료. 원문을 열지 못한 항목은 `verified: false`이고 지분율이 없다.

## 중국 석탄 전용선과 러시아 엘가 철도 선형 (OpenStreetMap, ODbL)

`rail_osm.py`가 `resource_rail/china_osm_tracks_v1.json`과 `russia_osm_tracks_v1.json`을 쓴다. 2026-12-30 사용자가 규정을 지키는 조건으로 허락했다.

- 원본: HDX [Railways of China](https://data.humdata.org/dataset/hotosm_chn_railways)(HOT 내보내기, OSM 2026-10-09 시점), [Railways of Russian Federation](https://data.humdata.org/dataset/hotosm_rus_railways)(2026-10-17 시점). [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). 원본은 커밋하지 않고 SHA256을 JSON에 적는다.
- 지킬 것: 화면에 "© OpenStreetMap contributors"를 표시한다(지도 범례, 목록, 상세). 가공한 선은 이 두 파일에만 두고 같은 ODbL로 공개한다. 다른 JSON에 옮기거나 합치지 않는다. 화면이 노선 키로 이어 붙인다.
- 다친선은 원본 가운데가 비어 있어 동쪽만 OSM이고 서쪽은 Natural Earth다. 두 선은 다른 파일에 있다.

## 원자재 철도: 유라시아 국경 연결과 궤간

- `rail_regions.py eurasia`가 `eurasia_v1.json`(13개 노선)을 쓴다. 손으로 적는 입력은 `rail_eurasia_inputs.json`. 규칙은 다른 지역과 같다.
- 궤간은 `rail_gauge.py`에 노선 키별로 손으로 적는다. 출처는 [CIA World Factbook: Railways](https://www.cia.gov/the-world-factbook/about/archives/2023/field/railways)와 노선별 공개 자료. 값이 둘이면 중간에 궤간이 바뀌거나 두 궤간을 함께 놓는 노선이다. 러시아 노선은 전부 1,520 mm다.
- OSM 선은 `eurasia_osm_tracks_v1.json`과 `africa_osm_tracks_v1.json`에만 있다. 원본은 HOT의 러시아·중국·카자흐스탄·몽골·라오스·기니 철도 내보내기(ODbL 1.0)이고, 파일별 SHA256을 JSON에 적는다.
- 퉁장 다리 노선은 나라별 내보내기가 국경에서 끝나 두 토막(`path`, `more`)이다. 만나는 곳은 `rail_osm.py`의 `SPLIT` 상자로 정한다. 상자가 없으면 철도가 없는 하바롭스크 쪽에서 가장 가까운 점을 고른다.

## 원자재 철도: CIS·우크라이나·조지아

- `rail_regions.py cis`가 `cis_v1.json`(17개 노선)을 쓴다. 손으로 적는 입력은 `rail_cis_inputs.json`. 기사와 소유 자료는 검색 결과로만 봐서 전부 `원문 미확인`이고 수치가 없다.
- `cis_osm_tracks_v1.json`의 원본은 HOT의 카자흐스탄·우즈베키스탄·투르크메니스탄·키르기스스탄·조지아·벨라루스·우크라이나·러시아 철도 내보내기(ODbL 1.0)다.
- `rail_osm.py`는 노선이 지나는 나라의 내보내기만 쓴다. 합쳐 쓰면 이웃 나라로 질러가는 선이 나온다.
- 자나타스·치아투라·솔리고르스크는 위치가 OSM 역에만 있어 `cis_v1.json`에 좌표를 넣지 않았다. 역 위치는 `rail_osm.py`의 `STARTS`.

## 원자재 철도: 아프리카 추가분과 중남미

- `rail_regions.py africa_more`(14개 노선)와 `latin`(11개 노선)이 쓴다. 손으로 적는 입력은 `rail_africa_more_inputs.json`, `rail_latin_inputs.json`. 기사와 소유 자료는 전부 `원문 미확인`이고 수치가 없다.
- 선은 전부 OSM이다. `africa_more_osm_tracks_v1.json`, `latin_osm_tracks_v1.json`(HOT 나라별 철도 내보내기, ODbL 1.0).
- 광산 전용선은 국가 철도망과 떨어져 있어, 이름을 정하지 않은 노선은 가장 큰 철도망이 아니라 양 끝에 가장 가까운 철도망을 쓴다.
- 역에서 시작하는 노선의 위치는 `rail_osm.py`의 `STARTS`, PortWatch에 없는 페펠 부두는 `STOPS`에 있다.

## 트럭·강 운송과 점선 구간

- `rail_haul.py`가 `haul_v1.json`(철도 없는 경로, `legs`)과 `links_v1.json`(철도 노선의 빈 끝을 무엇으로 나르는지, `connect`)을 쓴다. 손으로 적는 입력은 `rail_haul_inputs.json`.
- 점선은 화면(`resource-monitor-rail.js`의 `linksOf`)이 그린다. 철로 자료가 5 km 이상 빈 곳은 모두 두 끝을 곧게 잇고, `links_v1.json`에 근거가 없으면 「수단 미확인」으로 적는다. OSM 선의 끝점이 필요해 데이터 파일에는 좌표를 넣지 않는다.
- 트럭·컨베이어는 직선이다. 강은 [Natural Earth 10m Rivers](https://www.naturalearthdata.com/downloads/10m-physical-vectors/10m-rivers-lake-centerlines/)(퍼블릭 도메인)를 따라간다. 제티 위치는 자료에 없다.

## 원자재 철도: 남아시아·동남아시아와 중동

- `rail_regions.py asia_south`(7개 노선)와 `mideast`(6개 노선). 입력은 `rail_asia_south_inputs.json`, `rail_mideast_inputs.json`. 선은 전부 OSM(`*_osm_tracks_v1.json`, ODbL 1.0). 기사와 소유 자료는 전부 `원문 미확인`.
- 트럭 경로 2개(인도 람푸라 아구차, 요르단 시디야)는 `rail_haul_inputs.json`에 있다.

## 기존 지역 보강 (2027-01-01)

- `brazil_osm_tracks_v1.json`을 새로 쓰고, 아프리카·중국(몽골·호주 포함)·CIS·중남미·중동·러시아 파일에 노선을 더했다. 원본은 모두 HOT 철도 내보내기이고 ODbL 규칙은 위와 같다.
- Natural Earth 선을 OSM 선이 통째로 갈음하는 노선이 생겼다(`adds_to_line: false`인데 원래 파일에도 `path`가 있음). OSM 파일을 못 읽으면 원래 선이 보인다.
- 항만 쪽만 채우는 노선은 `rail_osm.py`의 `PORT_SIDE`이고, 파일에는 `base_to`로 나온다.
- 노릴스크~두딘카는 OSM 내보내기에 광산 쪽 일부만 있어 Natural Earth 선을 쓴다. 카라자스도 OSM 선이 중간에 끊겨 그대로 뒀다.
- 트롬베타스와 주루치 철도는 궤간을 적은 자료를 찾지 못해 `mm`을 비우고 화면에 미확인으로 적는다.
