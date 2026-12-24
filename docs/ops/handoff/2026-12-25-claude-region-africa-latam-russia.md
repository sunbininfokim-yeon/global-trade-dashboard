# 자원 모니터 아프리카·중남미·러시아: 광산 매장량·자원량

브랜치 `claude/region-africa-latam-russia-reserves`, 초안 PR #1514. 병합·배포하지 않았다.

## 결과

| 지역 | 시설 | 매장량·자원량 있음 | 그중 매장량 있음 | 새로 넣은 광산 | 값 개수 |
|---|---|---|---|---|---|
| 아프리카 | 29 → 45 | 16 → 41 | 37 | 16 | 402 |
| 중남미 | 29 → 49 | 13 → 42 | 40 | 20 | 397 |
| 러시아 | 16 → 19 | 2 → 10 | 8 | 3 | 104 |

앞 세션이 못 연 회사 중 Codelco, Teck, First Quantum, Ivanhoe, Gold Fields, Vale, Rio Tinto(Sangaredi, MRN), Polyus, Nornickel은 채웠다. Anglo American, Antofagasta, Fresnillo, Valterra, CMOC는 못 채웠다.

## 고른 기준

기존 시설 ID와 이름·운영사·국가가 맞고, 상장 대형·중견 생산자의 광산이거나 그 금속의 국가 생산에서 비중이 큰 곳만 골랐다. 새 광산은 모두 2023년 이후 연간 생산 실적이 있다.

- 아프리카: Ahafo South, Akyem, Edikan, Yaouré, Sanbrado, Syama, Fekola, Otjikoto, Tasiast, Motheo, Kolwezi(COMMUS), Bisha, Hotazel, Ngezi(Zimplats), Langer Heinrich, Barberton
- 중남미: Toquepala, Cuajone, Salobo, Sossego, Onça Puma, Serra Norte, Serra Sul, Itabira, Vargem Grande, Peñasquito, Cerro Negro, Merian, Paracatu, Chapada, Mantos Blancos, Mantoverde, Salares Norte, Buriticá, Rosebel, Fruta del Norte
- 러시아: Bystrinsky, 타이미르(Norilsk 사업장), 콜라 사업장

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
| `www.anglogoldashanti.com`, `reports.anglogoldashanti.com` | Geita, Obuasi, Iduapriem, Siguiri, Cerro Vanguardia |
| `implats.co.za` | Impala(Rustenburg), Marula, Two Rivers, Mimosa |
| `www.harmony.co.za`, `www.har.co.za` | Mponeng, Moab Khotsong |
| `s202.q4cdn.com` | IAMGOLD Essakane |
| `s203.q4cdn.com` | Allied Gold Sadiola, Bonikro, Agbaou |
| `s23.q4cdn.com` | Hudbay Constancia |
| `ir.sqm.com` | SQM Salar de Atacama |
| `www.hochschildmining.com` | Inmaculada, San Jose, Mara Rosa |
| `senspdf.jse.co.za` | 허용돼 있으나 사이트가 403으로 거부. Kumba, Northam, Tharisa |

SEC는 `SEC_CONTACT`가 없어 쓰지 않았다. 있으면 AngloGold, Allied, Hudbay, IAMGOLD, SQM, CSN을 채울 수 있다.

## 넣지 않고 남긴 중요한 광산

중남미는 49곳이라 50곳을 넘기지 않으려고 아래는 뺐다. 자료는 이미 허용된 문서에 있다.

| 광산 | 회사 | 이유 |
|---|---|---|
| Mariana, Minas Centrais, Paraopeba, Serra Leste | Vale | 연 6~30백만 톤의 철광석 단지 |
| Carmen de Andacollo | Teck | 매장량 2억 3,480만 톤, 구리 0.30% |
| Cozamin | Capstone | 연 2.5만 톤의 구리 광산 |
| La Coipa | Kinross | 2025년 금환산 23만 온스 |
| Cerro Corona | Gold Fields | 채굴이 끝나 저장 광석만 처리 |
| Aurora(가이아나) | Zijin | 2025년 금 4.5톤 |

아프리카에서는 접속만 되면 Geita, Sishen, Impala, Mponeng, Essakane, Sadiola, Husab을 먼저 넣을 만하다. Simandou는 매장량이 공개됐지만 첫 출하가 2025-12라 연간 실적이 없어 뺐다.

## 총괄 세션이 할 일

- `updates.py --write`로 `updates/index.json`을 다시 만든다. 그때까지 `test_updates.py`의 색인 비교 1건이 실패한다. 나머지 자원 모니터 테스트는 통과했다.
- 화면 이름표가 없는 말: 단위 `kg`, 품위 단위 `ppm U3O8`·`g/t 6E`·`g/t 6PGM`·`% 산가용 Cu`.
- `test_region_south_updates.py`를 고쳤다. 시설 상한 30 → 50, 보고 기준에 SAMREC·GB/T·칠레 법 추가, `unspecified`와 `measured_indicated` 허용, `scope`에 `project` 허용.

## 검증

- 새로 넣은 값을 원문 텍스트와 대조했다. 473묶음 중 461묶음은 톤수·품위·금속량이 원문 한 줄에 함께 있었다. 나머지 12묶음은 표가 여러 줄로 나뉜 Kipushi·Zimplats·South Deep과 단위를 바꾼 Hotazel로, 직접 읽어 확인했다. 어느 광산의 값인지는 표를 보고 옮겼고 자동 대조로는 판정하지 않는다.
- 광석량 × 품위와 공시 금속량이 5% 넘게 다른 값은 모두 원문의 반올림으로 설명된다.
- 원본 보고서와 값을 옮긴 스크립트는 커밋하지 않았다.
