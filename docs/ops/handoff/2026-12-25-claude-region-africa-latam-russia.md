# 자원 모니터 아프리카·중남미·러시아·중동: 광산 매장량·자원량

브랜치 `claude/region-africa-latam-russia-reserves`, 초안 PR #1514. 병합·배포하지 않았다.

## 결과

| 지역 | 시설 | 매장량·자원량 있음 | 그중 매장량 있음 | 새로 넣은 광산 | 값 개수 |
|---|---|---|---|---|---|
| 아프리카 | 29 → 50 | 16 → 46 | 42 | 21 | 470 |
| 중남미 | 29 → 50 | 13 → 43 | 41 | 21 | 404 |
| 러시아(금속) | 16 → 19 | 2 → 10 | 8 | 3 | 104 |
| 중동·북아프리카 | 3 → 5 | 1 → 3 | 3 | 2 | 22 |

러시아 석탄은 넣은 값이 없다. 아래 표와 `not_confirmed`에 정리했다.

앞 세션이 못 연 회사 중 Codelco, Teck, First Quantum, Ivanhoe, Gold Fields, Vale, Rio Tinto(Sangaredi, MRN), Polyus, Nornickel은 채웠다. Anglo American, Antofagasta, Fresnillo, Valterra, CMOC는 못 채웠다.

## 고른 기준

기존 시설 ID와 이름·운영사·국가가 맞고, 상장 대형·중견 생산자의 광산이거나 그 금속의 국가 생산에서 비중이 큰 곳만 골랐다. 새 광산은 모두 2023년 이후 연간 생산 실적이 있다.

- 아프리카: Ahafo South, Akyem, Edikan, Yaouré, Sanbrado, Syama, Fekola, Otjikoto, Tasiast, Motheo, Kolwezi(COMMUS), Bisha, Hotazel, Ngezi(Zimplats), Langer Heinrich, Barberton, Geita, Obuasi, Siguiri, Mponeng, Essakane
- 중남미: Toquepala, Cuajone, Salobo, Sossego, Onça Puma, Serra Norte, Serra Sul, Itabira, Vargem Grande, Peñasquito, Cerro Negro, Merian, Paracatu, Chapada, Mantos Blancos, Mantoverde, Salares Norte, Buriticá, Rosebel, Fruta del Norte, SQM 아타카마 염호
- 러시아: Bystrinsky, 타이미르(Norilsk 사업장), 콜라 사업장
- 중동·북아프리카: Zgounder(모로코), Sukari(이집트)

## SEC 공시로 채운 곳

총괄 세션이 받아 둔 표(`claude/sec-mine-filings-data`)에서 옮겼다. SEC에는 직접 접속하지 않았고, 출처는 표에 적힌 SEC 원문 주소다. 원문 화면과는 대조하지 않았다.

| 광산 | 공시 | 읽을 때 주의 |
|---|---|---|
| Sukari | AngloGold Ashanti 20-F 2025 | 매장량은 **지분 50% 몫**, 생산량 50만 온스는 광산 100% |
| Siguiri | 같은 공시 | 매장량은 **지분 85% 몫**, 생산량은 광산 100% |
| Geita, Obuasi | 같은 공시 | 원문이 귀속분 기준이라고 적음. 지분율 표기는 없음 |
| Mponeng | Harmony 20-F, 2026-06 결산 | 원문이 귀속분 기준이라고 적음. 금속량 단위는 t |
| Essakane | IAMGOLD 40-F 2025 | 광산 100%(지분 85%). 자원량에 매장량이 포함됨. Gossey 광상은 뺐음 |
| SQM 아타카마 염호 | SQM 20-F 2025 | 광석 톤수가 아니라 **염수 부피**(백만 m3)와 리튬 무게 비율. 생산량은 탄산리튬 |

- 앞 세션은 아타카마 염호를 이름이 겹친다는 이유로 비워 두었다. `icmm:ICMM13792`는 이름, 나라, 운영사(SQM Salar)가 모두 맞아 SQM 값만 넣었다. Albemarle 값은 넣지 않았다.
- ArcelorMittal 라이베리아(`gem-giomt:P100000128592`)는 매장량 7억 5,600만 t이 표에 있으나 추출본에 기준일과 지분 조정 여부가 없어 뺐다.
- Southern Copper의 La Caridad는 광산과 제련소를 가리지 못해 이번에도 넣지 않았다.

## 값을 읽을 때

- 지분 몫인 곳은 Tarkwa(90%), South Deep(90.181%), Merian(75%), Salobo·Sossego·Onça Puma(90%)다. Barberton은 원문이 귀속분이라고만 적고 지분율이 없다. 나머지는 광산 100% 기준이다. Merian은 생산량이 100%, 매장량이 75% 몫이라 바로 나누면 안 된다. 앞 세션이 넣은 Barrick 값도 지분 몫이다.
- 자원량은 회사마다 매장량을 포함하거나 뺀다. `basis`에 적었다. 두 값을 더하지 않는다.
- Codelco는 사업부 합계만 공개해 `category`가 `unspecified`다. 보고 기준은 회사 발표 자료에 적힌 칠레 법 20.235호다. 매장량 표 문서에는 기준이 적혀 있지 않다.
- Zijin 광산 5곳(Akyem, Kolwezi, Bisha, Buriticá, Rosebel)은 금속량만 공개한다. 기준은 회사가 환산한 중국 국가표준 `GB/T 17766-2020`이라 JORC 값과 바로 비교하지 않는다.
- 타이미르와 콜라는 시설 자체가 여러 광산을 묶은 점이라 `scope`를 `project`로 두었다. 러시아 GKZ 등급 값은 넣지 않았다. 기준일은 2026-01-01이다.
- Vale 철광석 톤수는 수분을 포함하고 품위는 건조 기준이다. Chapada의 기준일은 2024-12다.
- Motheo, Sanbrado, Syama, Hotazel, Mantoverde 등은 광체나 광석 종류별로 줄이 나뉜다. 줄끼리 더하지 않았다.
- Kinross의 생산량은 은을 환산해 더한 `gold_equivalent`다. Perseus의 생산량은 광산별 값이 있는 2023-07~2024-06 회계연도다.
- Bystrinsky 구리 생산량은 원문 표에 단위가 t로 적혀 있으나 다른 수치(정광 함유 7만 톤 수준)와 맞지 않아 천 톤으로 읽었다.
- IRC 연차보고서는 K&S 추정 매장량의 철 함유량을 요약표 86.8, 세부표 84.2로 다르게 적었다. K&S는 두 광산 합계라 넣지도 않았다.

## 중동·북아프리카

- **Zgounder**: 2025년 은 483만 온스. 매장량 7,300만 온스(기준일 2025-09), 자원량 1억 온스(2025-06). 연 문서에 광석량이 없어 금속량만 넣었다.
- **사우디**: Ma'aden 광산 9곳(Mansourah, Ad Duwayhi, Mahd Adh Dhahab, Al Amar, Sukhaybarat, Bulghah, As Suk, Al Ba'itha, Zabirah)은 보고서 저장소가 막혀 있다. Mansourah는 회사 보도자료에 자원량 1억 1,600만 t, 2.8 g/t, 1,040만 온스가 있으나 기준·기준일·구분이 없어 넣지 않았다. 검색에는 SRK의 추정 매장량 7,096만 t, 2.36 g/t, 540만 온스(2025-12-31)가 나온다(원문 미확인).
- **이란**: Sarcheshmeh, Sungun, Miduk, Gol Gohar, Chadormalu를 찾아봤다. 보고 기준과 기준일이 없는 보도뿐이라 넣지 않았다. 나머지 광산은 찾아보지 않았다.
- **Sukari**: SEC 공시로 채웠다. 2024년 값은 인수 뒤 4만 온스뿐이라 넣지 않았다.
- **오만**: 우리 목록의 금속 시설은 Sohar 하나이고 제련소다.
- **OCP 인광석 광산**은 우리 시설 목록에 없다. 새 시설은 만들지 않았다.
- 알제리·튀니지·리비아의 철광산은 찾아보지 않았다.

## 러시아 석탄

탄광별 매장량이나 생산량을 원문으로 확인한 곳은 없다. 아래 수치는 모두 검색 결과에 나온 보도로, **원문 미확인**이며 화면 자료에 넣지 않았다. 기존 시설 자료(`countries/RUS.json`)에는 탄광별 생산량이 이미 일부 있다.

회사 합계(탄광 값으로 쓰면 안 됨):

| 회사 | 값 | 연도 | 원탄·세척탄, 용도 | 출처 |
|---|---|---|---|---|
| SUEK-Krasnoyarsk | 3,760만 t | 2025 | 구분 없음 | kommersant.ru/doc/8313960 |
| SUEK-Khakassia | 1,500만 t 초과 | 2025 | 구분 없음 | vg-news.ru/news/economy/117392 |
| SUEK 전체 | 매장량 59억 t | 2011 | 기준 미상, 너무 오래됨 | 검색 결과 |
| Kuzbassrazrezugol | 3,770만 → 3,720만 t | 2024 → 2025 | 구분 없음 | ngs42.ru (2026-07-08) |
| Kuzbasskaya Toplivnaya | 530만 → 490만 t | 2024 → 2025 | 구분 없음 | ngs42.ru (2026-07-08) |
| Raspadskaya | 1,850만 t | 2025 | 원탄 | 검색 결과 |
| Raspadskaya | 매장량 18.6억 t | 연도 미상 | "JORC 상당"이라는 표현 | 검색 결과 |
| Mechel | 1,090만 → 730만 t | 2024 → 2025 | 구분 없음 | interfax.ru/business/1080204 |
| Kolmar | 1,040만 t 또는 1,080만 t | 2025 | 보도끼리 다름 | 검색 결과 |
| Elga | 3,510만 t | 2025 | 구분 없음 | nedradv.ru |
| SDS-Ugol | 2025년 값을 찾지 못함 | | | |

탄광 한 곳의 값으로 보도된 것:

| 탄광 | 시설 ID | 값 | 출처 |
|---|---|---|---|
| Chernogorsky | `gem-gcmt:M0790` | 925만 t (2025) | vg-news.ru/news/economy/117392 |
| Izykhsky | `gem-gcmt:M1347` | 180만 t (2025) | 같은 기사 |
| Borodinsky | `gem-gcmt:M0780` | 2,480만 t 넘게 출하. 2024년인지 2025년인지 불분명 | dela.ru 298766 |
| Tugnuisky | `gem-gcmt:M0783` | 710만 t (2023) | 검색 결과 |
| Chernigovets | `gem-gcmt:M0787` | 530만 → 440만 t (2024 → 2025) | ngs42.ru (2026-07-08) |
| Berezovsky(크라스노야르스크) | 목록에 없음 | 889만 t (2025) | dela.ru 298766 |

지역 합계(회사나 탄광 값으로 쓰면 안 됨):

| 지역 | 항목 | 값 | 기준 시점 | 출처 |
|---|---|---|---|---|
| 케메로보주(쿠즈바스) | 생산 | 1억 9,070만 t, 전년보다 3.9% 감소 | 2025년 | 주 석탄산업부 발표를 옮긴 [smart-lab](https://smart-lab.ru/blog/news/1257659.php) |
| 케메로보주(쿠즈바스) | 생산 | 1억 6,960만 t, 약 490만 t 감소 | 2026년 1~11월 | [Prime](https://1prime.ru/20261216/dobycha-876085565.html) |
| 케메로보주(쿠즈바스) | 위 생산 중 노천 / 지하 | 1억 1,670만 t / 5,290만 t | 2026년 1~11월 | 검색 결과. 기사별 확인 필요 |
| 케메로보주(쿠즈바스) | 국가 대장 매장량 | 역청탄 674억 t, 갈탄 527억 t | 기준일 미상(2024-08 보도) | [RIA](https://ria.ru/20240801/kuzbass-1963357638.html) |
| 극동 연방관구 | 생산 | 1억 2,790만 t, 3.8% 증가 | 2025년 | [neftegaz.ru](https://neftegaz.ru/news/dobycha/919505-zasedanie-kollegii-minenergo-rossii-po-itogam-2025-goda-dobycha-nefti-snizilas-ugolnyy-eksport-vyros/) |
| 야쿠티야(극동에 포함) | 생산 | 약 4,200만 t | 연도 불분명 | [profile.ru](https://profile.ru/news/economy/obem-dobychi-uglya-v-rossii-k-2050-godu-planiruetsya-dovesti-do-662-mln-t-v-god-1904628/) |

- 이 표도 모두 검색 결과이고 **원문 미확인**이다. 화면 자료에 넣지 않았다. 주 석탄산업부 사이트(`www.mupk42.ru`)는 막혀 있다.
- 국가 대장 매장량은 러시아 분류 기준이다. JORC 등 회사 보고 기준으로 바꾸거나 더하지 않는다. 다른 자료에는 687억 t(2022-01-01, 러시아 대백과)도 나온다.
- 크라스노야르스크, 하카시야, 부랴티야, 자바이칼은 2025년 연간 합계를 찾지 못했다.
- 기존 시설 자료의 케메로보 탄광 117곳 중 2025년 생산량이 있는 곳은 14곳이다. 더해도 지역 합계가 되지 않는다.

- `not_confirmed`에 SUEK, Kuzbassrazrezugol, Kuzbasskaya Toplivnaya, Mechel, Raspadskaya, SDS-Ugol, Kolmar, Elga의 탄광을 넣었다. Severny Kuzbass(M0833, M4243)와 다른 회사는 찾아보지 않았다.
- 기존 자료에서 소유주 이름에 SUEK가 든 시설은 20곳이고 운영 15곳, 폐광 5곳이다. 전달받은 16곳·4곳과 다르다. Tugnuisky, Kharanorsky, Pravoberezhny 등은 이름은 다르지만 모회사 칸이 SUEK 탄광들과 같다.
- Mechel의 Lenin(M2344)과 Olzherasskaya-Novaya(M0823)는 가동을 멈췄다는 보도가 있다(interfax.ru/business/1065116, 원문 미확인). Lenin은 우리 자료에 아직 운영으로 돼 있다.

## 못 찾은 곳

| 광산 | 이유 |
|---|---|
| Quellaveco, Los Bronces, Barro Alto | Anglo American 매장량 보고서가 회사 사이트에만 있음 |
| Los Pelambres, Centinela | Antofagasta 연차보고서가 회사 사이트에만 있음 |
| Fresnillo, Herradura | 거래소 공시에는 그룹 합계만 있음 |
| Mogalakwena | Valterra 매장량 보고서가 회사 사이트에만 있음 |
| Tenke Fungurume, Kisanfu | CMOC 연차보고서에 톤수와 품위는 있으나 보고 기준과 확정·추정 구분이 없음 |
| La Caridad | 값은 있으나 같은 이름의 시설 둘 중 어느 쪽이 광산인지 정하지 못함 |
| Olaroz | Rio Tinto 값이 가중 지분 기준이고 생산량은 Fenix와 합산 |
| K&S(Kimkan, Sutara), Luanshya | 회사가 싣는 단위가 우리 시설과 맞지 않음 |
| Boffa | Chalco 2025 연차보고서를 찾지 못함 |
| Goulamina | Ganfeng 자료에 보고 기준과 구분별 톤수가 없음 |
| Udokan, Albazino | 기준이 있는 최신 원문을 찾지 못함 |
| Polyus 5곳 | 매장량은 넣었으나 광산별 생산량이 자료에 없음 |

제련소(Mozal, RUSAL 8곳)는 매장량이 해당되지 않는다.

## 필요한 호스트

허용 요청은 하지 않았고 우회도 하지 않았다.

| 호스트 | 채울 수 있는 것 |
|---|---|
| `www.angloamerican.com` | Quellaveco, Los Bronces, Barro Alto, Minas-Rio, Sishen, Kolomela |
| `www.antofagasta.co.uk` | Los Pelambres, Centinela, Antucoya, Zaldívar |
| `www.fresnilloplc.com` | Fresnillo, Herradura, Saucito, Juanicipio |
| `reports.valterraplatinum.com` | Mogalakwena, Unki |
| `implats.co.za` | Impala(Rustenburg), Marula, Two Rivers, Mimosa |
| `s203.q4cdn.com` | Allied Gold Sadiola, Bonikro, Agbaou |
| `www.hochschildmining.com` | Inmaculada, San Jose, Mara Rosa |
| `axvpvthrjz64.compat.objectstorage.me-jeddah-1.oraclecloud.com` | Ma'aden 광산 9곳의 생산량과 매장량 |
| `www.managemgroup.com`, `www.ammc.ma` | Bou Azzer, Imiter, Guemassa |
| `www.saudiexchange.sa` | Al Masane |
| `www.suek.ru`, `www.kru.ru`, `www.mechel.ru`, `www.raspadskaya.ru`, `www.sds-ugol.ru` | 러시아 탄광별 생산량과 매장량(주소는 확인 필요) |
| `www.mupk42.ru`, `1prime.ru`, `ria.ru`, `neftegaz.ru` | 러시아 지역별 석탄 합계 |
| `www.kommersant.ru`, `www.interfax.ru`, `ngs42.ru`, `vg-news.ru`, `dela.ru`, `nedradv.ru` | 위 석탄 표의 보도 원문 |
| `senspdf.jse.co.za` | 허용돼 있으나 사이트가 403으로 거부. Kumba, Northam, Tharisa |

SEC에는 `SEC_CONTACT`가 없어 직접 접속하지 않았다. 필요한 표는 총괄 세션이 받아 두었다.

## 넣지 않고 남긴 중요한 광산

아프리카와 중남미가 모두 50곳이라 아래는 이름만 남긴다. 자료는 이미 받은 문서나 SEC 표에 있다.

| 광산 | 회사 | 남긴 까닭 |
|---|---|---|
| Yanacocha | Newmont | 2025년 금 51만 5천 온스. 중남미에서 가장 먼저 넣을 곳 |
| Constancia | Hudbay | 매장량 4억 8,710만 t, 구리 0.240% |
| Cuiabá, Cerro Vanguardia | AngloGold Ashanti | 매장량 131만 온스, 70만 온스(92.5% 몫) |
| Cerro Lindo | Nexa | 아연 광산. 매장량은 지분 83.55% |
| Uchucchacua, El Brocal | Buenaventura | 은과 구리 |
| Peña Colorada, Las Truchas | ArcelorMittal | 철광석. 라이베리아와 같은 이유로 기준 확인 필요 |
| Iduapriem | AngloGold Ashanti | 가나. 매장량 215만 온스 |
| Moab Khotsong, Doornkop, Tshepong | Harmony | 남아공 금광. Moab Khotsong 매장량 100 t |
| Marikana, Rustenburg | Sibanye-Stillwater | 받은 표에 광산별 매장량이 없고 시설 이름도 맞지 않음 |

앞서 뺀 중남미 광산:

| 광산 | 회사 | 이유 |
|---|---|---|
| Mariana, Minas Centrais, Paraopeba, Serra Leste | Vale | 연 6~30백만 톤의 철광석 단지 |
| Carmen de Andacollo | Teck | 매장량 2억 3,480만 톤, 구리 0.30% |
| Cozamin | Capstone | 연 2.5만 톤의 구리 광산 |
| La Coipa | Kinross | 2025년 금환산 23만 온스 |
| Cerro Corona | Gold Fields | 채굴이 끝나 저장 광석만 처리 |
| Aurora(가이아나) | Zijin | 2025년 금 4.5톤 |

아프리카에서는 접속이 되면 Sishen, Impala, Sadiola, Husab을 먼저 볼 만하다. 다만 50곳이 찼으니 상한이나 다른 광산을 조정해야 한다. Simandou는 매장량이 공개됐지만 첫 출하가 2025-12라 연간 실적이 없어 뺐다.

## 총괄 세션이 할 일

- `updates.py --write`로 `updates/index.json`을 다시 만든다. 그때까지 `test_updates.py`의 색인 비교 1건이 실패한다. 나머지 자원 모니터 테스트는 통과했다.
- 화면 이름표가 없는 말: 단위 `kg`, 품위 단위 `ppm U3O8`·`g/t 6E`·`g/t 6PGM`·`% 산가용 Cu`.
- `test_region_south_updates.py`를 고쳤다. 시설 상한 30 → 50, 보고 기준에 SAMREC·GB/T·칠레 법 추가, `unspecified`와 `measured_indicated` 허용, `scope`에 `project` 허용.

## 검증

- 새로 넣은 값을 원문 텍스트와 대조했다. 앞 단계의 473묶음 중 461묶음은 톤수·품위·금속량이 원문 한 줄에 함께 있었다. 나머지 12묶음은 표가 여러 줄로 나뉜 Kipushi·Zimplats·South Deep과 단위를 바꾼 Hotazel로, 직접 읽어 확인했다. 어느 광산의 값인지는 표를 보고 옮겼고 자동 대조로는 판정하지 않는다.
- 광석량 × 품위와 공시 금속량이 5% 넘게 다른 값은 모두 원문의 반올림으로 설명된다.
- SEC에서 옮긴 7곳은 받은 표의 한 줄과 값이 모두 일치하는지 자동으로 대조했다.
- Zgounder는 원문을 직접 읽어 확인했다. 위 473묶음에는 들어 있지 않다.
- 원본 보고서와 값을 옮긴 스크립트는 커밋하지 않았다.
