# 영국 유·가스전: NSTA 원본 대조

`uk_nsta.py`가 만든다. NSTA 유전 등록부(경계, 상태, 연도), 월별 생산량(2026-09까지), 개발 승인 목록을 Global Energy Monitor(GEM) 자료와 비교했다. 이름으로만 연결했고 거리는 쓰지 않았다.

|항목|비교|같음|다름|
|---|---:|---:|---:|
|위치(등록 경계 안이거나 1 km 안)|278|272|6|
|단계|288|243|45|
|발견 연도|232|229|3|
|생산 개시 연도|232|227|5|
|연간 생산량|984|975|9|

- GEM 320곳 중 291곳을 연결했다. 나머지 29곳은 NSTA 등록부와 생산 자료에 이름이 없다. 대부분 개발되지 않은 발견지다.
- NSTA에만 있는 곳은 241곳이다(중단 · 해체 178, 생산 중 62, 개발 중 1).
- 육상 등록부에는 상태와 연도가 없다. 최근 12개월 안에 생산했으면 생산 중으로 적고 그렇게 판단했다고 표시한다.
- GEM의 매장량은 NSTA가 유전별로 공개하지 않아 비교하지 않았다. 단위가 m³가 아닌 GEM 생산량도 비교하지 않았다.

## 위치가 1 km 넘게 벗어난 곳 (GEM 원래 좌표)

|유·가스전|거리|처리|
|---|---:|---|
|Malton|246.4 km|시추공 위치로 바로잡음|
|Cavendish|221.3 km|시추공 위치로 바로잡음|
|Hunter|136.2 km|시추공 위치로 바로잡음|
|Ketch|20.3 km|시추공 위치로 바로잡음|
|Rosebank|5.4 km|그대로 둠|
|Marnock|2.1 km|그대로 둠|

NSTA 등록부에 없어 여기 나오지 않는 Isabella, Murlach, Leverett, Cheviot은 시추공 등록부와 블록으로 확인했다(`site_fixes.py`).

## 단계가 다른 곳

|유·가스전|GEM|NSTA|마지막 생산|
|---|---|---|---|
|Abigail|생산 중|중단 · 해체|2026-03|
|Alba|생산 중|중단 · 해체|2026-07|
|Alder|생산 중|중단 · 해체|2025-10|
|Auk|생산 중|중단 · 해체|2026-05|
|Ballindalloch|생산 중|중단 · 해체|2024-12|
|Bothamsall|중단 · 해체|생산 중 (생산량 기준)|2026-08|
|Braemar|생산 중|중단 · 해체|2025-05|
|Brockham|중단 · 해체|생산 중 (생산량 기준)|2026-08|
|Columba B/D|생산 중|중단 · 해체 (생산량 기준)|2025-06|
|Conwy|생산 중|중단 · 해체|2024-11|
|Crosby Warren|중단 · 해체|생산 중 (생산량 기준)|2026-06|
|Devenick|생산 중|중단 · 해체|2025-05|
|Douglas|생산 중|중단 · 해체|2024-12|
|Douglas West|생산 중|중단 · 해체|2024-12|
|Farleys Wood|중단 · 해체|생산 중 (생산량 기준)|2026-08|
|Gryphon|생산 중|중단 · 해체|2024-12|
|Hamilton|생산 중|중단 · 해체|2025-02|
|Hamilton North|생산 중|중단 · 해체|2023-07|
|Harrier|생산 중|중단 · 해체|2026-03|
|Jackdaw|개발 중|생산 중||
|Kirby Misperton|생산 중|중단 · 해체 (생산량 기준)|2019-11|
|Lancaster|생산 중|중단 · 해체|2026-05|
|Lennox|생산 중|중단 · 해체|2025-07|
|Lyell|생산 중|중단 · 해체|2025-04|
|Maclure|생산 중|중단 · 해체|2024-12|
|Malton|생산 중|중단 · 해체 (생산량 기준)|2018-06|
|Nuggets N1|생산 중|중단 · 해체|2022-08|
|Orion|생산 중|중단 · 해체|2026-01|
|Orlando|생산 중|중단 · 해체|2026-05|
|Pelican|생산 중|중단 · 해체|2024-09|
|Pickering|생산 중|중단 · 해체 (생산량 기준)|2019-11|
|Solan|생산 중|중단 · 해체|2025-04|
|South Cormorant|생산 중|중단 · 해체|2025-03|
|South Sean|생산 중|중단 · 해체|2026-02|
|Stella|생산 중|중단 · 해체|2026-03|
|Strathspey|생산 중|중단 · 해체|2024-12|
|Sycamore|생산 중|중단 · 해체|2025-04|
|Trent|생산 중|중단 · 해체|2020-07|
|Tullich|생산 중|중단 · 해체 (생산량 기준)|2024-12|
|Victory|개발 중|생산 중|2026-09|
|Vorlich|생산 중|중단 · 해체|2026-03|
|West Brae|생산 중|중단 · 해체|2026-09|
|West Firsby|중단 · 해체|생산 중 (생산량 기준)|2026-04|
|Wingate|생산 중|중단 · 해체|2025-03|
|York|생산 중|중단 · 해체|2024-07|

## 연도가 다른 곳

|유·가스전|항목|GEM|NSTA|
|---|---|---:|---:|
|Harding|발견|1987|1988|
|Pierce|발견|1975|1976|
|Rhum|발견|1997|1977|
|Bell (Perenco)|생산 개시|1999|2000|
|Marnock|생산 개시|1995|1998|
|Ravenspurn N|생산 개시|1989|1990|
|Ravenspurn S|생산 개시|1989|1990|
|Schiehallion|생산 개시|2017|1998|

## 연간 생산량이 다른 값

|유·가스전|항목|연도|GEM|NSTA|
|---|---|---:|---:|---:|
|Andrew|associated gas|2023|273,535.0|273,875|
|Arundel|associated gas|2023|931.0|934|
|Balloch|oil|2023|144,118.0|142,119|
|Balloch|associated gas|2023|13,322.0|12,976|
|Cygnus|gas condensate|2023|22,106.17|22,321.1|
|Larch|oil|2023|677.0|0|
|Larch|associated gas|2023|101.0|0|
|Lochranza|oil|2023|73,851.0|66,566|
|Lochranza|associated gas|2023|5,482.0|4,480|

## 연결하지 못한 곳

Achmelvich, Buchan Redevelopment, Cambo, Capercaillie, Cepheus, Cheviot, Clair South, Galapagos Redevelopment, Glendronach, Glengorm, Goddard, Isabella, Laggan-Tormore, Leverett, Liberator, Mustard, Oakwood, Penguins, Penguins Redevelopment Oil and Gas Phase, Pensacola, Perth, Pilot, Serenity, Somerville, Tolmount East, Tornado, Tullich Redevelopment, Verbier, West Franklin

## 지도에 넣지 못한 NSTA 기록

경계가 없는 생산 단위: ALISON CENTRICA, ALISON KX CONOCOPHILLIPS, ARDMORE, ARGYLL, BECKINGHAM WEST, BELL CONOCOPHILLIPS, BOULTON H, BRAE CENTRAL, BRAE NORTH, BURE WEST, CALLISTO NORTH, COLUMBA D, COLUMBA E, CURLEW B D, DONAN MAERSK, DUNCAN, EMERALD, MURDOCH K, NORTHWEST HUTTON, SATURN ANNABEL, SATURN ATLAS HYPERION RHEA, SEDGWICK, SKUA, TRISTAN NW, VIKING

상태와 생산 기록이 모두 없는 육상 유전: BECKERING, CALOW, DOE GREEN, EBBERSTON SOUTH, NOOKS FARM, POTTERIES, REEPHAM
