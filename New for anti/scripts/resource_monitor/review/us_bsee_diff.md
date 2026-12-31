# 미국 멕시코만 연방 해역 유·가스전: BSEE·BOEM 원본 대조

`us_bsee.py`가 만든다. 1947년부터 2026-09까지의 시추공별 월 생산량(OGOR-A), 2024년 말 매장량 이력, 구역별 유전 색인, 시추공 좌표를 유전 번호로 묶어 Global Energy Monitor와 비교했다. 번호로만 연결했다.

|항목|비교|같음|다름|
|---|---:|---:|---:|
|위치(그 유전의 생산 시추공에서 10 km 안)|170|166|4|
|단계(유전 하나에 자산 하나인 곳)|120|95|25|
|발견 연도|111|108|3|
|생산 개시 연도|13|11|2|
|연간 생산량(유전 전체나 한 운영사 합계와 2% 안)|321|299|22|
|2019년 말 남은 매장량(1% 안)|208|206|2|

- Global Energy Monitor 자산 201곳 중 181곳을 연결했다. 이 가운데 61곳은 유전의 일부라 단계를 견주지 않았다.
- 유전 1229곳을 더했다. BSEE에만 있는 곳과, 자산 여럿으로 나뉘어 유전 전체 줄이 없던 30곳이다(중단 1111, 생산 중 116, 생산 기록 없음 2).
- 다 더한 2024년 생산량은 원유 하루 1,792,942배럴, 가스 하루 1.88십억 세제곱피트다.
- 생산 유형은 Global Energy Monitor가 46곳에만 적었고 모두 전통형이다. BSEE는 나누지 않는다. 나머지는 유형 미기재로 두며 전통형으로 추정하지 않는다.
- 단계는 최근 12개월 생산 기록으로 판단했다. 폐쇄 여부가 아니다.

## 위치가 10 km 넘게 벗어난 곳

모두 그 자산의 시추공 위치로 옮겼다(`site_fixes.py`). Tiberius(KC964)도 171 km 벗어나 있어 옮겼다. 같은 구역 번호의 BSEE 유전은 2008년에 발견된 Hadrian South라 생산량은 연결하지 않았다.

|자산|거리|
|---|---:|
|Dover (MC612) - Shell|113.5 km|
|Whale (AC772) - Shell|53.5 km|
|Leon (KC642) - LLOG|25.6 km|
|Shenandoah (WR051) - Beacon|10.1 km|

## 단계가 다른 곳

|자산|GEM|BSEE 생산 기록|마지막 생산|
|---|---|---|---|
|Bullwinkle (GC065) - Fieldwood|중단|생산 중|2026-09|
|Clipper (GC299) - Murphy|중단|생산 중|2026-09|
|Dalmatian North (DC004) - Murphy|중단|생산 중|2026-09|
|Dalmatian South (DC134) - Murphy|중단|생산 중|2026-09|
|EC321 - W & T|중단|생산 중|2026-09|
|EI175 - Arena|중단|생산 중|2026-04|
|EI341 - Arena|중단|생산 중|2026-09|
|EW305 - Talos Offshore|중단|생산 중|2026-09|
|Friesian (GC599) - Anadarko|중단|생산 중|2026-09|
|GI043 - GOM Shelf|중단|생산 중|2026-09|
|GI047 - GOM Shelf|중단|생산 중|2026-09|
|Hickory (GI116) - Fieldwood|중단|생산 중|2026-09|
|Hoover (AC025) - Exxon Mobil|생산 중|중단|2024-12|
|MC020 - Ankor|중단|생산 중|2026-09|
|MO827 - Fieldwood|중단|생산 중|2026-09|
|MP061 - Cox|중단|생산 중|2026-09|
|Neptune (AT) (AT575) - BHP Billiton|중단|생산 중|2026-09|
|SM115 - Cox|중단|생산 중|2026-09|
|SP049 - Cox|중단|생산 중|2026-09|
|SS028 - W & T|중단|생산 중|2026-09|
|SS208 - Cox|중단|생산 중|2026-09|
|ST052 - Arena|중단|생산 중|2026-09|
|ST131 - Arena|중단|생산 중|2026-09|
|VR191 - Ankor|중단|생산 중|2026-09|
|Virgo (VK823) - W & T|중단|생산 중|2026-09|

## 발견 연도가 다른 곳

|자산|GEM|BSEE·BOEM|
|---|---:|---:|
|Big Foot (WR029) - Chevron|2009|2005|
|Shenandoah (WR051) - Beacon|2009|2013|
|Spruance (EW921) - Llog Exploration Offshore|2019|1989|

## 생산 개시 연도가 다른 곳

|자산|GEM|BSEE·BOEM|
|---|---:|---:|
|Dome Patrol (MC505) - LLOG|2023|2022|
|Spruance (EW921) - Llog Exploration Offshore|2022|1996|

## 연간 생산량이 다른 값

BSEE 값은 유전 전체다.

|자산|항목|연도|GEM|BSEE|
|---|---|---:|---:|---:|
|(WLDMC943) - Shell Offshore|가스(천 세제곱피트)|2022|2,467,173|2,688,960|
|(WLDMC943) - Shell Offshore|원유(배럴)|2022|3,996,524|4,132,028|
|Cascade (WR206) - Murphy|원유(배럴)|2023|1,004,844|1,126,352|
|Chinook (WR469) - Murphy|원유(배럴)|2023|2,326,158|2,495,264|
|Crosby (MC899) - Shell|원유(배럴)|2023|623,827|719,663|
|Crosby (MC899) - Shell|가스(천 세제곱피트)|2023|617,961|927,890|
|East Anstey (MC607) - BP|원유(배럴)|2023|6,498,083|10,478,124|
|East Anstey (MC607) - BP|가스(천 세제곱피트)|2023|4,003,913|6,921,819|
|Europa (MC935) - Shell|가스(천 세제곱피트)|2023|1,412,681|1,313,119|
|Fourier/Sumter (MC522) - BP|가스(천 세제곱피트)|2023|3,417,503|3,702,863|
|Fourier/Sumter (MC522) - BP|원유(배럴)|2023|3,366,153|3,281,662|
|Front Runner (GC339) - Murphy|가스(천 세제곱피트)|2023|980,644|958,903|
|Longhorn (MC546) - LLOG Offshore|원유(배럴)|2023|4,439,403|5,634,820|
|Longhorn (MC546) - LLOG Offshore|가스(천 세제곱피트)|2023|23,942,453|31,178,188|
|Pompano (VK990) - Talos Petroleum|원유(배럴)|2023|1,732,413|2,127,466|
|Pompano (VK990) - Talos Petroleum|가스(천 세제곱피트)|2023|3,444,166|3,981,686|
|Pompano I (MC029) - Talos Petroleum|원유(배럴)|2023|1,944,913|1,549,860|
|Pompano I (MC029) - Talos Petroleum|가스(천 세제곱피트)|2023|2,899,088|2,361,568|
|PowerNap (MC943) - Shell|원유(배럴)|2023|2,308,376|3,157,175|
|PowerNap (MC943) - Shell|가스(천 세제곱피트)|2023|1,524,282|2,058,113|
|Shenzi (GC654) - Woodside|원유(배럴)|2023|15,469,178|15,817,975|
|Shenzi (GC654) - Woodside|가스(천 세제곱피트)|2023|6,047,471|6,250,451|

## 남은 매장량이 다른 값

|자산|항목|연말|GEM|BOEM|
|---|---|---:|---:|---:|
|SS223 - Cox|가스(십억 세제곱피트)|2019|40.8|4.1|
|SS223 - Cox|원유(백만 배럴)|2019|2.4|0.6|

## 연결하지 못한 곳

Antrim (GC364) - Talos, Blacktip (AC380) - LLOG, Blacktip North (AC336) - LLOG, Coronado (WR098) - Shell, Daenerys - Talos, Gotcha (AC865) - Total, Guadalupe (KC010) - BP, Kaskida (KC192) - BP, Katmai West, Monument (WR316) - Beacon, North Yucatan (WR095) - Beacon, Parmer (GC823) - Apache, Pickerel (MC727) - Hess, Sparta (GB959) - Shell, Sunspear - Talos, Tiber (KC102) - BP, Tiberius (KC964) - Kosmos, Who Dat East (MC509) - LLOG, Who Dat South (MC545) - LLOG, Yeti (WR160) - Equinor

## 좌표가 없는 BSEE 유전

없음
