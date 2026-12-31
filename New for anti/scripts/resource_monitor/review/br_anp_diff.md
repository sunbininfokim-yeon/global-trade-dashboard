# 브라질 유·가스전: 석유청(ANP) 원본 대조

`br_anp.py`가 만든다. ANP의 유전 목록, 등록 경계, 1941년부터 2026-10까지의 시추공별 월 생산량을 유전별로 더해 Global Energy Monitor와 비교했다. 이름으로만 연결했다.

|항목|비교|같음|다름|
|---|---:|---:|---:|
|위치(등록 경계 안이거나 1 km 안)|137|135|2|
|단계|142|122|20|
|생산 개시 연도|114|104|10|
|2024년 하루 평균 생산량(2% 안)|181|37|144|

- Global Energy Monitor 164곳 중 153곳을 연결했다. 11곳은 ANP에 그 이름이 없다.
- ANP에만 있는 284곳을 더했다(생산 중 185, 중단 · 반납 87, 개발 중 11, 다른 유전에 합쳐짐 1).
- ANP의 ‘생산 단계’는 계약 단계다. 실제로 생산하는지는 최근 12개월 생산 기록으로 판단했다.
- Global Energy Monitor가 비전통형으로 적은 29곳은 대부분 심해 암염층 아래 유전이다. ANP는 전통형과 비전통형을 나누지 않으므로 공식 분류로 확인되지 않는다.
- 생산량이 다른 144개 중 141개는 Global Energy Monitor 값이 똑같이 5.17% 크다. 2024년 생산량을 366일이 아니라 348일(29일×12)로 나눈 값과 같다. Global Energy Monitor가 실제로 그렇게 계산했는지는 확인하지 못했다.
- 다른 유전에 합쳐져 단계를 비워 둔 곳: Baleia Azul → Jubarte(2019-04 뒤), Baleia Franca → Jubarte(2019-04 뒤), Boa Vista → Benfica(2020-11 뒤), Brava (non-contracted area) → Espadim(2023-11 뒤), Cachalote → Jubarte(2019-04 뒤), Pirambu → Jubarte(2019-04 뒤), Sururu → Berbigão(2024-12 뒤).
- 육상·해상이 ANP와 다른 곳: Macau. ANP는 유전 하나에 한 가지만 적으므로 바꾸지 않았다.
- 매장량은 ANP가 유전별로 이 자료에 싣지 않아 비교하지 않았다. Global Energy Monitor의 ‘volume in place’는 회수 가능량이 아니다.
- 이름이 같은 유전이 두 주에 있으면 ANP 파일은 같은 시추공을 두 주에 모두 적는다. 시추공 번호의 주와 다른 106,872줄을 뺐다(Brejinho, Fazenda Belém, Fazenda Boa Esperança). 다 더한 2024년 생산량은 원유와 콘덴세이트 하루 3,356,469배럴이다.

## 위치가 1 km 넘게 벗어난 곳

Agulhinha는 옆 유전 안이라 등록 경계 안으로 옮겼다(`site_fixes.py`). Canapu는 그대로 두었다.

|유·가스전|거리|
|---|---:|
|Agulhinha|5.6 km|
|Canapu|2.7 km|

## 단계가 다른 곳

|유·가스전|GEM|ANP|마지막 생산|
|---|---|---|---|
|Agulha|생산 중|중단 · 반납(반납 중)|2020-03|
|Agulhinha|발견|개발 중(개발 단계)|없음|
|Agulhinha Oeste|발견|개발 중(개발 단계)|없음|
|Aratum|생산 중|중단 · 반납(계약 상태 없음)|2021-04|
|Azulao Oeste|생산 중|중단 · 반납(계약 상태 없음)|2024-04|
|Bacalhau Norte|발견|생산 중(개발 단계)|2026-10|
|Badejo|생산 중|중단 · 반납(생산 단계)|2016-05|
|Bicudo|생산 중|중단 · 반납(생산 단계)|2016-01|
|Camarupim|생산 중|중단 · 반납(생산 단계)|2015-02|
|Camarupim Norte|생산 중|중단 · 반납(생산 단계)|2015-02|
|Canapu|생산 중|중단 · 반납(생산 단계)|2019-03|
|Caxaréu|발견|중단 · 반납(개발 단계)|2024-12|
|Gaviao Belo|개발 중|생산 중(개발 단계)|2026-03|
|Neon|발견|개발 중(개발 단계)|없음|
|Palombeta|발견|개발 중(개발 단계)|없음|
|Tambaqui|발견|개발 중(개발 단계)|없음|
|Tambaú|생산 중|중단 · 반납(생산 단계)|2024-12|
|Ubarana|생산 중|중단 · 반납(생산 단계)|2020-03|
|Uruguá|생산 중|중단 · 반납(생산 단계)|2024-12|
|Wahoo|발견|생산 중(개발 단계)|2026-10|

## 생산 개시 연도가 다른 곳

|유·가스전|GEM|ANP|
|---|---:|---:|
|Atlanta|2016|2018|
|Buzios|2018|2015|
|Itapu|2023|2016|
|Lapa|2007|2016|
|Mero|2022|2017|
|Noroeste de Sapinhoá|2013|2018|
|Sepia|2021|2015|
|Sepia Leste|2015|2021|
|Sudoeste de Sapinhoá|2013|2018|
|Sul de Tupi|2017|2019|

## 하루 평균 생산량이 다른 값(348일로 설명되지 않는 것)

|유·가스전|항목|연도|GEM|ANP|
|---|---|---:|---:|---:|
|Itapu|원유(배럴/일)|2024|81,475.0|149,818.272|
|Itapu|가스(백만 m³/일)|2024|1.07|1.975|
|Mexilhão|원유(배럴/일)|2024|2,126.1|2,057.998|

## 연결하지 못한 곳

Budiao Sudeste, Bumerangue, Cavala, Iracema, Jupiter, Lapa South-West, Naru, Norte de Sururu, P-84, Pao De Acucar, Sagitario

## 지도에 넣지 못한 ANP 기록

경계가 없는 유전: ACAUÃ LESTE, ALAGAMAR, ALBATROZ, ARACUÃ, ÁREA DO ALS032, ÁREA DO BAS-48, ÁREA DO BAS-60, ÁREA DO BAS-85, ÁREA DO BAS-86, ÁREA DO BAS104, ÁREA DO CES066, ÁREA DO PAS-011, ÁREA DO RJS-150, BAUNA SUL, CAÇÃO, CARACATU, CARAPIA, CARAPICU, CARAPÓ, CARATAÍ, CARAÚNA, CARAVELA, CARNAUBAIS, CARNAUBAIS VELHO, CATUÁ, CAVALO-MARINHO, CHOPIM, CIDADE DE PIRAMBU, CIDADE DE SEBASTIÃO FERREIRA, CONCEIÇÃO DA BARRA, CORAL, CORRUIRA, CURRAL DE FORA, ESTRELA DO MAR, FAZENDA AZEVEDO OESTE, FAZENDA IMPÉRIO, FAZENDA NOVA, GAMBOA, GUAIAMÁ, GUAIUBA, JACARANDÁ, LAGOA DAS PIABAS, LAGOA DO DOUTOR, LAGOA PACAS, LOBATO, MARITACA, MUTUM, NOROESTE DO MORRO ROSADO, PIRACUCÁ, PIRAPITANGA, PITANGA, PONTAL DA BARRA, POVOAÇÃO, QUIAMBINA, RÊMORA, RIO PERUÍPE, RIO UNA, ROBALO, SALEMA BRANCA, SÃO MANOEL, SEBASTIÃO FERREIRA, SUBAÚMA MIRIM, SUL DE SAPINHOÁ, TAINHA, TATUI, TUBARÃO, TUBARÃO AREIA, TUBARÃO GATO, TUBARÃO TIGRE, XERELETE, XERELETE SUL

유전 목록에 없는 생산 이름: ANC ARGONAUTA ME1, ANC FORNO, ANC JUBARTE NORDESTE, ANC JUBARTE SUDOESTE, ANC NORTE ATAPU, ANC TARTARUGA VERDE, ANDORINHA SUL, AREA DO BAS 37 LICITADO, AREA DO RNS 36, AREA DO SES 2, BAIXA DO JUAZEIRO, BAIXO VERMELHO, BARRINHA, BIGUA, BOA VENTURA, BOM DESCANSO, BREJINHO BA, CAIPE VELHO, CANARIO DA TERRA, CANCA LESTE, CARAPANAUBA, CARDEAL BA, CARMOPOLIS NOROESTE, CIDADE DE CORURIPE, CIDADE DE ENTRE RIOS, CIDADE DE SAO MIGUEL DOS CAMPOS, CORREGO CEDRO NORTE, CORREGO CEDRO NORTE SUL, CORREGO DAS PEDRAS, CRISTO REDENTOR, CUPIUBA, DIAS D AVILA, DOM JOAO MAR, FAZENDA BOA PAZ, FAZENDA BOA VISTA, FAZENDA CEDRO NORTE, FAZENDA FLORESTA, FAZENDA GAMELEIRA LICITADO, FAZENDA JUNCO, FAZENDA MAMOEIRO, FAZENDA QUEIMADAS, FAZENDA QUEIMADAS OESTE, FAZENDA RIACHUELO, GAIVOTA, GUAMARE SUDESTE, GURIATA, GURIRI, IGARAPE CUIA, JACUMIRIM LICITADO, JACUTINGA NORTE, JANDAIA, JANDAIA SUL, JAPUACU, LAGOA BONITA, LAGOA DO DOUTOR LICITADO, LAGOA PIABANHA, LAMARAO, MANDACARU, MAPELE, MARECHAL DEODORO, MARIRICU, MARIRICU NORTE, MATO GROSSO NOROESTE, MATO GROSSO NORTE, MATO GROSSO SUDOESTE, MATO GROSSO SUL, MERO AL, MORRINHO, MOSQUEIRO, MURIQUI, NORTE DE AREIA BRANCA, NORTE DE PESCADA, PA 1 GOP 1A BA REC T 107, PA 1ALV1BA REC T 129, PA 1ALV8DBA REC T 182, PA 1AURI27RN POT T 573, PA 1AURI3A POT T 302, PA 1BGM1ES EST T 476, PA 1BRSA1025RN POT T 699, PA 1BRSA1083SES SEAL M 426, PA 1BRSA1240ES 1BRSA1241ES 4BRSA1176ES E, PA 1BRSA1291DES SEAL T 420, PA 1BRSA1300DBA RECT T 70, PA 1BRSA258 BT ES 12, PA 1BRSA373DES ES T 495, PA 1BRSA452 1BRSA453 POT T 661, PA 1BRSA504DES BT ES 15, PA 1BRSA513DAL BTSEAL2, PA 1BRSA543RN POTT701, PA 1BRSA558 1BRSA675 POT T 744E745, PA 1BRSA568DBA REC T 265, PA 1ENV25DAM AM T 84 AM T 85, PA 1GALP42RN POT T 743, PA 1GPK4DBA REC T 128, PA 1GREN1DBA REC T 108, PA 1PGN1MA PN T 48 BT PN 4, PA 1PSY4RN POTT352, PA 3BRSA523ES ET T 381 ES T 390, PA 3BRSA956RN 3BRSA1074RN POT T 744, PA AURI4 AURI5 AURI6 RNPOT T 432, PEDRA D AGUA, PEO 1BRSA1146RJS IARA ENTORNO CCO, PIRACABA, POCO XAVIER, POJUCA, POJUCA NORTE, PRJ FSP, PRJ OC, PRJ PM, QUIXABA, QUIXABEIRINHA, REDONDA PROFUNDO, RIACHO AGUA BOA, RIACHO DA BARRA, RIO DA SERRA, RIO PIPIRI, RIO POJUCA, RIO PRETO OESTE, RIO PRETO SUDESTE, RIO PRETO SUL, RIO SAO FRANCISCO, RIO SAO MATEUS, RIO SAUIPE, SAO MATEUS, SAO MIGUEL, SAO MIGUEL DOS CAMPOS, SERIEMA, SERRA, SIRIRIZINHO SUL, SOCORRO EXTENSAO NORTE, SOLEDADE LICITADO, SUL DE FAZENDA ALEGRE, SURUCUCU, TAPIRANGA, TARTARUGA MESTICA, TLD 1BRSA456RN POT T 700, TLD 1BRSA502BA BT REC 7, TLD 1QG4BA BT REC 8, VARZEA REDONDA. 2024년 액체 생산량의 0.05%다.
