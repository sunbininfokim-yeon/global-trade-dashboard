# 호주 유·가스전: 공식 자료 대조

`au_fields.py`가 만든다. 호주는 주마다 자료의 뜻, 단위, 기준일이 달라 출처별로 따로 비교했다. 이름으로만 연결했고 거리는 쓰지 않았다.

- Global Energy Monitor 186곳 중 145곳을 연결했다: 퀸즐랜드 정부 81곳, 서호주 정부 40곳, 호주 연방(NOPIMS) 24곳. 41곳은 연결하지 못했다.

|항목|비교|같음|다름|
|---|---:|---:|---:|
|서호주 위치(1 km 안)|40|39|1|
|퀸즐랜드 위치(같은 이름 1번 시추공에서 20 km 안)|3|3|0|
|발견 연도|58|53|5|
|생산 유형(퀸즐랜드)|43|43|0|
|단계(퀸즐랜드 생산 기록)|36|33|3|
|연간 생산량(퀸즐랜드)|19|16|3|

- 유형이 비어 있던 38곳은 퀸즐랜드 자료로 전통형 15곳, 탄층가스 23곳으로 확인했다.
- 좌표가 없던 13곳은 유전 이름과 같은 1번 시추공의 좌표를 화면에 쓴다.
- 서호주 등록부는 2019-04-11 추출본이다. 그 뒤에 바뀐 단계를 모르므로 Global Energy Monitor의 단계가 비어 있을 때만 쓴다.
- 퀸즐랜드의 2014~2024년 자료는 회사가 낸 그대로이고 정부가 중복을 고치는 중이다. 모든 칸이 같은 줄 2,175개는 한 번만 셌다. 2025년은 정부가 정리한 자료다.
- 공식 자료에만 있는 407곳을 더했다(서호주 196, 퀸즐랜드 211). 퀸즐랜드의 103개 이름은 같은 이름의 시추공이 없거나 둘 이상이라 지도에 넣지 못했다.

## 국가와 맞지 않는다고 표시됐던 5곳

모두 오류가 아니었다. 호주 본토보다 인도네시아나 애슈모어 카르티에(호주령)에 가까워 그렇게 표시됐다.

|유·가스전|확인|
|---|---|
|Ichthys, Laminaria East, Prelude|서호주 등록부의 좌표와 같다|
|Crux|호주 배타적 경제수역 안에 있고, NOPIMS에 호주 연방 해역(광구 AC/P23)으로 나온다|
|Barossa|호주 배타적 경제수역 안에 있고, NOPIMS에 호주 연방 해역으로 나온다|

Laminaria East의 바닷물은 인도네시아 수역이지만 해저는 1972년 해저 경계에 따라 호주 관할이다.

## 위치가 떨어진 곳

|유·가스전|거리|
|---|---:|
|Dorado|1.2 km|

퀸즐랜드의 거리는 유전 대표점이 아니라 시추공까지의 거리다. 넓은 탄층가스전에서는 멀어도 오류가 아닐 수 있다.

## 발견 연도가 다른 곳

|유·가스전|GEM|공식 자료|
|---|---:|---:|
|Casino/Henry/Netherby|2005|2002 (호주 연방(NOPIMS))|
|Gorgon|1980|1982 (서호주 정부)|
|Manta|2023|1984 (호주 연방(NOPIMS))|
|Perseus|1972|1990 (서호주 정부)|
|Tidepole|1971|1975 (호주 연방(NOPIMS))|

퀸즐랜드의 2024년 이후 보고가 없는 곳은 판정하지 않았다.

## 단계가 다른 곳

|유·가스전|GEM|마지막 생산|
|---|---|---|
|Durham Ranch|생산 중|2023-12|
|Roma|중단 · 해체|2025-12|
|Yawa|생산 중|2024-06|

## 생산 유형이 다른 곳

없음

## 연간 생산량이 다른 값

|유·가스전|항목|연도|GEM|퀸즐랜드 정부|
|---|---|---:|---:|---:|
|Arcadia|gas|2022|1558.99|1045.9326|
|Fairview|gas|2022|4765.71|3168.9353|
|Scotia|gas|2022|1214.02|813.6625|

단위는 원유 백만 배럴, 가스 백만 m³다.

## 연결하지 못한 곳

Arcadia (Fairview)(Queensland), Avond Downs, McNulty (QGC)(Queensland), Barossa(Northern Territory), Barracouta West(Victoria), Brady(Western Australia), Brees(Western Australia), Cameron (QGC)(Queensland), Charlie (BG)(Queensland), Charlie (QGC)(Queensland), Charlotte, Friendship, Scarborough, Golden Grove, Bloodworth (BG)(Queensland), Charlotte, Friendship, Scarborough, Golden Grove, Bloodworth (QGC)(Queensland), Cobia / Tuna(Victoria), Currajong(Western Australia), Dolphin / Perch(Victoria), Enterprise(Victoria), Favre(Western Australia), Fishburne, Borrowdale, Golden Grove, Thackery, Penrhyn (QGC)(Queensland), Fortescue(Victoria), Golden Grove (BG)(Queensland), Goodwyn GH(Western Australia), Juniper(South Australia), McNulty (QGC)(Queensland), Mereenie(Northern Territory), Owen (QGC)(Queensland), Penrhyn, Charlie, Phillip, Arthur, Cameron (QGC)(Queensland), Polaris, Acrux, Cassio (QGC)(Queensland), Portsmouth, Cameron (BG)(Queensland), Portsmouth, Cameron (QGC)(Queensland), Roma (Bronco)(Queensland), Roma (Santos)(Queensland), Roma North(Queensland), South Erregulla(Western Australia), Tillamook(Queensland), Ute(Queensland), West Erregulla(Western Australia), West Glenburnie (PCA116)(Queensland), West Kingfish(Victoria), West Tuna(Victoria), Yellowbank (Denison)(Queensland), Yellowbank(Queensland), Yuranigh (Armour)(Queensland)
