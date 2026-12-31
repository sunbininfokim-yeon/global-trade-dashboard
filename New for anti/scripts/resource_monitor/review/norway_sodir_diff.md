# 노르웨이 유·가스전: Global Energy Monitor와 해양청 대조

`norway_sodir.py`가 만든 표다. 손으로 고치지 않는다.

해양청 2026-12-30 동기화, 생산 2026-10까지. Global Energy Monitor 2026-03판.

- 전통형 139곳 중 138곳 연결: 유·가스전 106곳, 발견 32곳
- 같은 정의·연도·단위로 비교한 값 795개 중 780개 일치, 15개 차이. 비교하지 않은 값 134개
- 발견 연도가 다른 곳: 30/2-5 S (Atlantis)(Global Energy Monitor 2024, 해양청 2020)

## 단계가 다른 곳

|이름|Global Energy Monitor|해양청|해양청 상태 시작일|
|---|---|---|---|
|Øst Frigg|development|Shut down|1997-12-22|
|Alve Nord|development|Producing|2026-08-26|
|Eirin|development|Producing|2026-05-03|
|Symra|development|Producing|2026-04-01|
|Ørn|development|Producing|2026-09-01|

## 생산 개시 연도가 다른 곳

해양청 생산 상태의 시작일과 생산량이 처음 기록된 달은 다를 수 있다.

|이름|Global Energy Monitor|해양청 생산 상태 시작|해양청 첫 생산량|
|---|---|---|---|
|Balder|1991|1999|1991-05|
|Oseberg|1986|1988|1986-09|
|Heimdal|1986|1985|1986-02|
|Veslefrikk|1990|1989|1990-01|
|Grane|1996|2003|1996-07|
|Maria|2018|2017|2018-01|
|Sigyn|2003|2002|2003-01|
|Alve Nord|없음|2026|2026-08|
|Eirin|없음|2026|2026-05|
|Symra|없음|2026|2026-04|
|Ørn|없음|2026|2026-08|

## 생산량·잔여 매장량이 다른 값

|이름|항목|연도|Global Energy Monitor|해양청|단위|
|---|---|---|---|---|---|
|Johan Castberg|oil / remaining reserves|2025|89|88.84|million Sm³|
|Solveig|NGL / production|2023|0|0.12478|million Sm³/y|
|Alvheim|oil / production|2024|2.34|2.32545|million Sm³/y|
|Gullfaks Sør|oil / production|2024|1.27|1.25416|million Sm³/y|
|Gullfaks|oil / production|2024|1.27|1.2871|million Sm³/y|
|Heidrun|oil / production|2024|2.22|2.21233|million Sm³/y|
|Ekofisk|gas / production|2024|0.45|0.47123|billion Sm³/y|
|Eldfisk|gas / production|2024|0.33|0.34174|billion Sm³/y|
|Tor|gas / production|2024|0.07|0.0805|billion Sm³/y|
|Bøyla|oil / production|2024|0.34|0.33412|million Sm³/y|
|Ærfugl Nord|oil / production|2024|0.03|0.03683|million Sm³/y|
|Tommeliten A|gas / production|2024|1.28|1.2467|billion Sm³/y|
|Tommeliten A|NGL / production|2024|0.12|0.1261|million Sm³/y|
|Tommeliten A|oil / production|2024|1.04|1.05125|million Sm³/y|
|Tyrving|oil / production|2024|0.42|0.42892|million Sm³/y|

## 위치가 다른 발견

발견 시추공에서 50 km 넘게 떨어진 발견이다. 화면은 해양청 시추공 위치를 쓴다.

|이름|발견 시추공|거리|
|---|---|---|
|35/10-10 S (Carmen)|35/10-10 S|539.3 km|
|Othello|2/6-7 S|83.6 km|

## 발견의 자원 등급

Global Energy Monitor는 2023년, 해양청은 2025-12-31 값이라 자원량은 비교하지 않았다. 해양청 공개 표에는 최신 값만 있다.

|이름|Global Energy Monitor 등급|해양청 등급|해양청 상태|
|---|---|---|---|
|Warka|7F|없음|Production is unlikely|
|31/1-2 S (Røver Nord)|5F|4F|Production in clarification phase|
|Lunde|5F|4F|Production in clarification phase|
|Swisher|5F|4F|Production in clarification phase|
|16/1-34 S (Lillefix)|7F|없음|Production not evaluated|
|30/5-4 S (Oswig)|7F|없음|Production is unlikely|
|35/10-7 S (Toppand)|5F|4F|Production in clarification phase|
|35/10-8 S (Kveikje)|5F|4F|Production in clarification phase|
|6406/3-10 A|없음|7F|Production not evaluated|
|6507/2-6 (Storjo)|5F|4F|Production in clarification phase|
|35/10-10 S (Carmen)|2F, 7F|4F|Production in clarification phase|
|6406/9-1 Linnorm|4F|5F|Production likely but unclarified|
|Grosbeak|5F|4F|Production in clarification phase|
|30/2-5 S (Atlantis)|4F|4F, 7F|Production in clarification phase|
|7220/11-1 (Alta)|4F|4F, 5F|Production in clarification phase|
|34/6-2 S (Garantiana)|4F|5F, 4F, 7F|Production in clarification phase|
|Othello|없음|7F|Production not evaluated|

## 등록부와 달라진 노르웨이 시추공

`ccus_ep.json`의 시추공을 등록부와 비교했다. 그 파일은 자동으로 고치지 않는다.

없음

## 투자 결정(FID)과 개발·운영 계획(PDO) 승인

서로 다른 사건이라 차이로 세지 않는다.

|이름|투자 결정 연도(Global Energy Monitor)|첫 계획 승인일(해양청)|
|---|---|---|
|Hanz|2013|2013-05-21|
|Johan Castberg|2017|2018-06-11|
|Breidablikk|2020|2021-06-29|
|Dvalin North|2023|2023-06-29|
|Øst Frigg|2025|1984-12-14|
|Berling|2023|2023-06-28|
|Halten Øst|2022|2023-02-13|
|Tommeliten A|2022|2022-07-08|
|Tyrving|2023|2023-06-05|
|Hugin|2022|2023-06-27|
|Fulla|2022|2023-06-27|
|Munin|2022|2023-06-27|
|Alve Nord|2023|2023-06-28|
|Eirin|2024|2024-01-16|
|Fenris|2022|2023-06-28|
|Irpa|2023|2023-06-28|
|Symra|2023|2023-06-28|
|Verdande|2022|2023-06-28|
|Ørn|2023|2023-06-28|
|7120/12-2 (Alke Sør)|1981|없음|

## 다른 곳에 포함된 발견

해양청은 생산량을 포함된 곳 전체로만 낸다.

|이름|포함된 곳|Global Energy Monitor 생산량|
|---|---|---|
|Ærfugl|SKARV||
|16/4-13 S|SOLVEIG|2024년 값이 포함된 곳 전체와 같음(중복)|
|Dvalin North|DVALIN||
|7220/7-4 (Isflak)|JOHAN CASTBERG||
|7220/8-2 S (Snøfonn Nord)|JOHAN CASTBERG||
|31/1-3 S (Røver Sør)|31/1-2 S (Røver Nord)||

## 이름 말고 다른 근거로 연결한 곳

|이름|해양청 이름|근거|
|---|---|---|
|Sleipner West|SLEIPNER VEST|Sleipner Vest(노르웨이어)와 Sleipner West(영어)는 같은 이름|
|34/4-15 S & A|34/4-15 S (Dugong)|시추공 34/4-15 S의 발견(Dugong). 34/4-15 A의 발견은 등록부가 여기에 포함|
|Lunde|6507/5-9 S (Shrek)|개발계획 기록에 ‘Lunde, 이전 이름 Shrek’으로 적혀 있음|
|6406/3-10 A|6406/3-10 A (Åre)|발견 시추공 번호 일치|
|6507/2-6 (Storjo)|6507/2-6 (Kaneljo)|발견 시추공 번호 일치|
|7220/7-4 (Isflak)|7220/7-4 Isflak|발견 시추공 번호 일치|

## 연결하지 못한 곳

- Countach: 등록부에는 Countach S2(7122/8-1 S)와 Countach S3(7122/8-2 S)가 따로 있어 하나로 정할 수 없음

## 해양청에만 있는 유·가스전

화면에는 해양청 자료만으로 넣었다.

ALBUSKJELL(Approved for production), ATLA(Shut down), BESTLA(Producing), BRYNHILD(Shut down), BYRDING(Producing), COD(Shut down), EDDA(Shut down), ENOCH(Producing), FLYNDRE(Shut down), FRIGG(Shut down), FRØY(Shut down), GAUPE(Shut down), GIMLE(Producing), GLITNE(Shut down), GYDA(Shut down), HUGIN SATELLITTER(Approved for production), HULDRA(Shut down), IDUN NORD(Producing), ISLAY(Producing), JETTE(Shut down), JOTUN(Shut down), LILLE-FRIGG(Shut down), MIME(Shut down), MURCHISON(Shut down), NORDØST FRIGG(Shut down), ODIN(Shut down), OSELVAR(Shut down), REV(Producing), SINDRE(Producing), TAMBAR ØST(Producing), TOMMELITEN GAMMA(Approved for production), TROLL BRENT B(Shut down), VARG(Shut down), VEST EKOFISK(Approved for production), VOLVE(Shut down), YTTERGRYTA(Shut down)
