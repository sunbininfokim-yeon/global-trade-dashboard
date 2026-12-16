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
- GIST 부속 설비 파일은 MENA의 제철소 상세에만 사용하며 시설 수나 지표에 합치지 않는다. 소비량 파일은 제외한다. 제철소 파일의 생산 유형별 수치를 그대로 구분한다.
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
