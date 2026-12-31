# 캐나다와 미국 육상: 필요한 주별 공식 자료

이번에 대조하지 않은 곳의 목록이다. 곳 수는 Global Energy Monitor 2026년 3월판 기준이다. 아래 기관 사이트는 이번에 접속해 보지 않았다. 파일 형식, 이용 조건, 접속 허용은 시작할 때 확인해야 한다.

## 캐나다 1,216곳

|주|곳|필요한 자료|기관|
|---|---:|---|---|
|앨버타|523|유전·풀별 매장량(ST98), 시추공별 월 생산량, 유전 경계(ST37·필드 코드)|Alberta Energy Regulator, Petrinex|
|서스캐처원|464|유전·풀별 생산량, 매장량, 시추공 위치|Saskatchewan Ministry of Energy and Resources, Petrinex|
|브리티시컬럼비아|193|시추공별 월 생산량, 유전·풀 경계, 연간 매장량 보고서|BC Energy Regulator|
|뉴펀들랜드 래브라도|20|유전별 월 생산량, 매장량, 발견 허가 구역|C-NLOER(옛 C-NLOPB)|
|매니토바|16|유전·풀별 월 생산량, 시추공 위치|Manitoba Petroleum Branch|

## 미국 육상과 주 정부 해역 1,808곳

|주|곳|필요한 자료|기관|
|---|---:|---|---|
|텍사스|444|유전·리스별 월 생산량, 유전 번호표|Railroad Commission of Texas|
|루이지애나|360|유전별 월 생산량, 시추공 위치(SONRIS)|Louisiana Department of Conservation and Energy|
|뉴멕시코|202|풀·시추공별 월 생산량|New Mexico Oil Conservation Division|
|노스다코타|186|유전별 월 생산량, 유전 경계|North Dakota Industrial Commission|
|와이오밍|179|유전별 월 생산량, 시추공 위치|Wyoming Oil and Gas Conservation Commission|
|오클라호마|141|시추공·리스별 생산량, 유전 경계|Oklahoma Corporation Commission, Oklahoma Tax Commission|
|펜실베이니아|66|시추공별 월 생산량(비전통형 구분 있음)|Pennsylvania DEP|
|콜로라도|65|유전·시추공별 월 생산량|Colorado Energy and Carbon Management Commission|
|캘리포니아|57|유전별 월 생산량, 유전 경계|CalGEM|
|알래스카|38|풀별 월 생산량|Alaska Oil and Gas Conservation Commission|
|웨스트버지니아|38|시추공별 연간 생산량|West Virginia DEP|
|오하이오|29|시추공별 분기 생산량(수평정)|Ohio DNR|
|켄터키|1|유전별 생산량, 시추공 위치|Kentucky Geological Survey|
|주 표기 없음|2|이름과 좌표부터 확인|-|

## 먼저 풀어야 할 것

- Global Energy Monitor는 미국과 캐나다에서 유전이 아니라 ‘유전 × 운영사’ 자산을 적는다. 유전 전체 값과 바로 비교하면 안 된다. 연결 방식은 `us_bsee.py`의 `how: part`를 참고한다.
- 텍사스와 루이지애나는 석유와 가스를 다른 단위(리스, 시추공)로 보고한다. 유전으로 더하는 방법을 먼저 정해야 한다.
- 좌표가 없는 곳은 캐나다 51곳, 미국 육상 108곳이다.
- 이미 보이는 오류: `Bone Spring, West - Jonah Energy`(뉴멕시코)는 경도가 -10.733이다. 대서양 쪽 값이라 위치 검사에서 걸려 지도에 나오지 않는다. 뉴멕시코 자료로 맞는 위치를 확인한 뒤 고친다.
