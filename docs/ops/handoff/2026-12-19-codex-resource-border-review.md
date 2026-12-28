# 자원 모니터 정밀 국경 재판정과 검토 대기열 · 2026-12-19

브랜치 `codex/resource-border-review`, 기준 main `a2e53bfcc`. [#1423](https://github.com/sunbininfokim-yeon/global-trade-dashboard/pull/1423) 및 [12월 17일 검토 규칙](2026-12-17-claude-resource-monitor-review-rules.md)의 A·B와 연관된 C·D를 반영했다. 로컬 커밋만 했다. UI, 워크플로, 파이프라인 노선, 배포 설정은 변경하지 않았다.

## 판정 결과

[원본·경계 예외](../../../New%20for%20anti/scripts/resource_monitor/SOURCES.md)와 [재현·결정 절차](../../../New%20for%20anti/scripts/resource_monitor/README.md)를 참조한다. 경계 ZIP만 새로 수집했고 기존 원자료는 고정 해시와 대조했다. 화면과 세계 인덱스는 johan을 유지하고 판정에는 Natural Earth 1:10m v5.1.1을 적용했다. 주 국가와 좌표, 수치, 단위, 출처는 변경하지 않았다.

| 기존 사유 | 이전 불일치 | 해소 | 계속 검토 |
|---|---:|---:|---:|
| offshore_other | 116 | 100 | 16 |
| inside_other | 60 | 45 | 15 |
| outside_tolerance | 58 | 44 | 14 |
| missing_feature | 11 | 11 | 0 |
| 합계 | 245 | 200 | 45 |

사전 조사에서 예상한 39건은 재현되지 않았다. 기존 outside_tolerance 중 14건이 남았다. 예를 들어 Hejre와 Kittiwake는 원본 setting이 onshore이고 해안까지 15km를 넘으므로 해상 예외를 적용하지 않았다. 원본 판정 사유와 새 사유는 다를 수 있다.

기존 통과분에서 50건이 새로 발견됐다. 이전 ok 13건, near_border 1건, offshore_ok 36건이다. 전체 19,292건 중 ok 16,549건, near_border 94건, offshore_ok 1,930건, mismatch 95건, 좌표 사용 불가 624건이다. 해상 최근접국 차이 52건, 타국 도형 안 29건, 허용 거리 초과 14건을 검토한다. GUF의 4건은 국가 단위 판본에서 FRA로 나타나고 호주 해상 3건은 NE:ATC가 최단 거리다. 관할권이나 소유국 오류로 단정하지 않는다.

## 검토와 연동

- [대기열](../../../New%20for%20anti/public/data/resource_monitor/audit/review_queue.json)은 pending 719건, decided 0건이다. 중복 없는 ID로 관리한다. 624건은 원본 공란 620건, 형식 오류 3건, 위경도 반전 후보 1건이다. gem-gcmt:M5576은 순서를 바꾸면 호주 내부지만 좌표를 바꾸지 않았다. 나머지 3건은 위도 칸에 쉼표나 추가 값이 있어 판정 보류다.
- [결정 입력](../../../New%20for%20anti/scripts/resource_monitor/review/decisions.json)은 비어 있다. 실제 판단 없이 대기열을 줄이지 않는다. 재빌드 전 기존 대기열을 보존한다. 검토 결과는 대기열 상태만 바꾸며 원본 삭제·이동이나 UI 숨김을 수행하지 않는다.
- 국가 파일의 related_iso3는 검토할 관련국 목록이다. 공동 소유를 확정하지 않는다. 기존 mismatches, missing_points, shared 필드는 동일한 형식이다. Claude는 향후 결정 상태를 표시할 때 대기열을 참조해야 한다. 기존 화면과 월간 보고서는 감사 파일의 전체 불일치와 누락을 집계한다.
- 12월 16일 수동 온라인 점검은 변경 0건이었다. 로컬 월간 예약의 별도 실행 기록은 확인되지 않았다. 12월 19일 사용자 지시로 해당 예약을 일시 중지하고 GitHub Resource monitor source watch 활성 상태를 확인했다. 매월 2일 10:23 KST에 보고만 하며 수동 재빌드가 필요하다. 국경 파일도 병합 후 공개 파일 해시 점검에 포함된다.
- 검토용 원본 재빌드와 바이트 검증, 데이터 테스트 41개와 월간 점검 테스트 4개, 점검 프로그램의 오프라인 모드 통과. 일반 빌드와 검증은 대기열 때문에 종료 코드 1이다. 기준 main의 모든 시설을 대조해 geo_check와 related_iso3 외 차이가 없고 index, country_summary, country_crosswalk가 동일함을 확인했다.
- 다음 별도 작업은 사우디 EIA 국가 생산량부터다. 합의 전 원격 푸시·병합·배포는 보류한다.

## 불일치 95건 전체

| 구분 | ID | 시설 | 출처 국가 | 경도 | 위도 | 포함·최근접 도형 | 현재 사유 |
|---|---|---|---|---:|---:|---|---|
| 신규 | gem-goget:L100000317041 | Tomboco Oil Field (Angola) | AGO | 11.4349 | -5.4363 | COG | offshore_other |
| 신규 | gem-goget:L100000318588 | Lianzi Oil and Gas Field (Angola, Republic of the Congo) | AGO | 11.2501 | -5.4685 | COG | offshore_other |
| 신규 | gem-goget:L100000312243 | Nosrat Oil Field (United Arab Emirates, Iran) | ARE | 54.4871 | 25.7087 | IRN | offshore_other |
| 신규 | gem-goget:L100000312277 | Falah Oil and Gas Field (United Arab Emirates) | ARE | 54.21 | 25.625 | IRN | offshore_other |
| 신규 | gem-goget:L100000312278 | Fateh Oil and Gas Field (United Arab Emirates) | ARE | 54.443 | 25.613 | IRN | offshore_other |
| 신규 | gem-goget:L100000312293 | Mubarak Oil and Gas Field (United Arab Emirates) | ARE | 55.2623 | 25.842 | IRN | offshore_other |
| 기존 | gem-gcmt:M0056 | Jellinbah Coal Mine | AUS | 148.47 | 22.285 | MNP | outside_tolerance |
| 신규 | gem-goget:L100000310006 | Ichthys Oil and Gas Field (Western Australia, Australia) | AUS | 123.2592 | -13.9123 | NE:ATC | offshore_other |
| 기존 | gem-goget:L100000310067 | Laminaria East Oil and Gas Field (Western Australia, Australia) | AUS | 126.051 | -10.6321 | IDN | offshore_other |
| 신규 | gem-goget:L100000310170 | Prelude Gas and Condensate Field (Western Australia, Australia) | AUS | 123.3406 | -13.8147 | NE:ATC | offshore_other |
| 신규 | gem-goget:L100000310810 | Barossa Gas and Condensate Field (Northern Territory, Australia) | AUS | 130.482 | -9.725 | IDN | offshore_other |
| 신규 | gem-goget:L100000320352 | Crux Gas and Condensate Field (Western Australia, Australia) | AUS | 124.4426 | -12.9646 | NE:ATC | offshore_other |
| 신규 | gem-goget:L100000313927 | Geronggong-Jagus East Oil and Gas Field (Brunei) | BRN | 114.3148 | 5.7737 | MYS | offshore_other |
| 신규 | gem-goget:L100000314095 | Merpati-Meragi Gas Field (Brunei) | BRN | 113.9327 | 5.2002 | MYS | offshore_other |
| 신규 | gem-goget:L100000317089 | Keratau Oil and Gas Field (Brunei) | BRN | 113.8164 | 5.7195 | MYS | offshore_other |
| 신규 | gem-goget:L100000317090 | Kelidang North East Oil and Gas Field (Brunei) | BRN | 113.7917 | 5.8872 | MYS | offshore_other |
| 신규 | gem-goget:L100000318183 | Peragam Oil and Gas Field (Brunei) | BRN | 115.1577 | 5.2113 | MYS | offshore_other |
| 신규 | gem-goget:L100000318188 | Jagus SubThrust Oil and Gas Field (Brunei) | BRN | 114.498 | 5.959 | MYS | offshore_other |
| 신규 | gem-gcmt:M1534 | Rishore Coal Mine | BTN | 91.45144 | 26.85192 | IND | inside_other |
| 신규 | gem-gist:P100000120059 | Algoma steel plant | CAN | -84.37407 | 46.51898 | USA | inside_other |
| 신규 | icmm:ICMM01683 | Los Pelambres | CHL | -70.49244 | -31.7158 | ARG | inside_other |
| 신규 | gem-goget:L100000317562 | Chunxiao/Shirakaba Oil and Gas Field (East China Sea, China, Japan) | CHN | 124.911 | 28.333 | JPN | offshore_other |
| 신규 | icmm:ICMM08816 | Sissingue | CIV | -6.18347 | 10.43138 | MLI | inside_other |
| 기존 | icmm:ICMM07570 | Frontier | COD | 28.47584 | -12.73226 | ZMB | inside_other |
| 기존 | gem-goget:L100000300471 | Aphrodite Oil and Gas Field (Cyprus) | CYP | 33.3423 | 33.1844 | ISR | offshore_other |
| 기존 | gem-goget:L100000300512 | Emlichheim Oil and Gas Field (Germany) | DEU | 6.87 | 52.6457 | NLD | inside_other |
| 기존 | gem-goget:L100000300569 | Nordsee A6/B4 Oil and Gas Field (Germany) | DEU | 3.979 | 55.8007 | DNK | offshore_other |
| 기존 | gem-goget:L100000304900 | Hejre Oil and Gas Field (Denmark) | DNK | 3.9589 | 56.2467 | DNK | outside_tolerance |
| 신규 | gem-goget:L100000304904 | Lulita Oil and Gas Field (Denmark) | DNK | 4.2725 | 56.3722 | NOR | offshore_other |
| 신규 | gem-giomt:P100000128023 | SOMIFER Khanguet Mine | DZA | 8.30281 | 35.39688 | TUN | inside_other |
| 신규 | gem-goget:L100000304628 | Frontera Oil and Gas Field (Ecuador) | ECU | -76.5521 | 0.2485 | COL | inside_other |
| 기존 | gem-goget:L100000323472 | WDDM Phase 11 Gas Phase (Egypt) | EGY | 30.347 | 31.9725 | EGY | outside_tolerance |
| 기존 | gem-goget:L100000301975 | Dalton Oil and Gas Field (United Kingdom) | GBR | -3.7305 | 53.8967 | GBR | outside_tolerance |
| 기존 | gem-goget:L100000302050 | Guinevere Oil and Gas Field (United Kingdom) | GBR | 1.2724 | 53.4195 | GBR | outside_tolerance |
| 기존 | gem-goget:L100000302094 | Kittiwake Oil and Gas Field (United Kingdom) | GBR | 0.4974 | 57.4738 | GBR | outside_tolerance |
| 기존 | gem-goget:L100000302129 | Markham Oil and Gas Field (United Kingdom) | GBR | 2.889 | 53.8342 | GBR | outside_tolerance |
| 신규 | icmm:ICMM00211 | Chantiers Pepita Victoire Babinsky Joyeuse | GUF | -53.29 | 4.83105 | FRA | inside_other |
| 신규 | icmm:ICMM00214 | Crique Animal | GUF | -53.7795 | 4.73161 | FRA | inside_other |
| 신규 | icmm:ICMM00241 | Felix | GUF | -53.37075 | 3.88096 | FRA | inside_other |
| 신규 | icmm:ICMM22730 | Camp Caiman | GUF | -52.20832 | 4.55821 | FRA | inside_other |
| 기존 | gem-goget:L100000313092 | Haimara Oil and Gas Field (Guyana) | GUY | -56.3146 | 7.6418 | SUR | offshore_other |
| 기존 | gem-gcmt:M4483 | DTSA Coal Mine | IDN | 117.23688 | 4.38487 | MYS | inside_other |
| 기존 | gem-goget:L100000312818 | Anoa Oil and Gas Field (Indonesia) | IDN | 105.7272 | 4.7416 | IDN | outside_tolerance |
| 기존 | gem-gist:P100001064479 | Amir Azerbaijan Steel plant | IRN | 46.8437 | 46.8437 | RUS | inside_other |
| 신규 | gem-goget:L100000312196 | Salman Oil and Gas Field (Iran) | IRN | 53.1235 | 25.5506 | ARE | offshore_other |
| 기존 | gem-goget:L100000312200 | Foroozan Oil and Gas Field (Iran, Iran) | IRN | 49.6511 | 28.3995 | SAU | offshore_other |
| 기존 | gem-goget:L100000319022 | Farzad B Gas Field (Iran) | IRN | 49.8325 | 27.715 | SAU | offshore_other |
| 신규 | gem-goget:L100000300648 | Karish North Oil and Gas Field (Israel) | ISR | 34.3397 | 33.2588 | LBN | offshore_other |
| 기존 | gem-goget:L100000304589 | Clara Northwest Oil and Gas Field (Italy) | ITA | 14.2033 | 43.8021 | ITA | outside_tolerance |
| 신규 | gem-goget:L100000318027 | Risha Gas Field (Jordan) | JOR | 39.0358 | 32.5722 | IRQ | inside_other |
| 기존 | gem-goget:L100000312399 | South Umm-Gudair Oil and Gas Field (Kuwait, Saudi Arabia) | KWT | 47.8621 | 28.4473 | SAU | inside_other |
| 기존 | gem-goget:L100000312400 | Humma Oil and Gas Field (Kuwait, Saudi Arabia) | KWT | 47.9248 | 28.2898 | SAU | inside_other |
| 기존 | gem-goget:L100000312402 | North Wafra Oil and Gas Field (Kuwait, Saudi Arabia) | KWT | 47.8621 | 28.4473 | SAU | inside_other |
| 기존 | gem-goget:L100000312404 | Khafji Oil Field (Kuwait, Saudi Arabia) | KWT | 48.8864 | 28.2744 | SAU | offshore_other |
| 기존 | gem-goget:L100000312406 | Lulu Oil and Gas Field (Kuwait, Saudi Arabia, Iran) | KWT | 49.508 | 28.7747 | IRN | offshore_other |
| 기존 | icmm:ICMM07429 | Mines De Zellidja Bou Beker | MAR | -1.70936 | 34.4883 | DZA | inside_other |
| 기존 | gem-goget:L100000302365 | Nobilis Oil and Gas Field (Mexico) | MEX | -94.96 | 25.701 | USA | offshore_other |
| 기존 | gem-goget:L100000302406 | Trion Oil and Gas Field (Federal Offshore, Mexico) | MEX | -95.3853 | 25.7643 | USA | offshore_other |
| 신규 | gem-goget:L100000318190 | Zawtika Phase 2A Gas Phase (Myanmar) | MMR | 95.006 | 14.42 | IND | offshore_other |
| 신규 | gem-goget:L100000312057 | Bunga Orkid Oil Field (Malaysia) | MYS | 104.0 | 7.0 | VNM | offshore_other |
| 기존 | gem-goget:L100000320640 | Bunga Lavatera Oil and Gas Field (Malaysia) | MYS | 104.03573 | 7.11808 | VNM | offshore_other |
| 신규 | gem-goget:L100000300925 | D12-B Oil and Gas Field (Netherlands) | NLD | 2.788 | 54.418 | GBR | offshore_other |
| 신규 | gem-goget:L100000301340 | Q07-B Oil and Gas Field (Netherlands) | NLD | 4.2349 | 52.4842 | NLD | outside_tolerance |
| 신규 | gem-goget:L100000313914 | Sillimanite South Oil and Gas Field (Netherlands) | NLD | 2.788 | 54.418 | GBR | offshore_other |
| 신규 | gem-goget:L100000304508 | Statfjord Oil and Gas Field (Norway) | NOR | 1.8746 | 61.2622 | GBR | offshore_other |
| 신규 | gem-goget:L100000304540 | Blane Oil and Gas Field (Norway) | NOR | 2.4725 | 56.8851 | GBR | offshore_other |
| 기존 | gem-goget:L100000304554 | Utgard Oil and Gas Field (Norway) | NOR | 1.5546 | 58.3705 | GBR | offshore_other |
| 신규 | gem-goget:L100000304556 | Bøyla Oil and Gas Field (Norway) | NOR | 1.8288 | 59.3193 | GBR | offshore_other |
| 신규 | gem-goget:L100000320758 | Eirin Oil and Gas Field (Norway) | NOR | 1.6243 | 58.645 | GBR | offshore_other |
| 신규 | icmm:ICMM13755 | Pucamarca | PER | -69.80993 | -17.8179 | CHL | inside_other |
| 신규 | gem-goget:L100000312458 | Al Bunduq Oil and Gas Field (Qatar) | QAT | 52.6091 | 25.126 | ARE | offshore_other |
| 신규 | gem-goget:L100000312459 | Al Khalij Oil and Gas Field (Qatar) | QAT | 52.6997 | 25.923 | IRN | offshore_other |
| 신규 | gem-goget:L100000312461 | Al-Karkara/A-Structure Oil and Gas Field (Qatar) | QAT | 52.4847 | 25.0811 | ARE | offshore_other |
| 신규 | gem-goget:L100000312466 | Bul Hanine Oil and Gas Field (Qatar) | QAT | 52.7276 | 25.4239 | ARE | offshore_other |
| 신규 | gem-goget:L100000312326 | Korchagin Oil and Gas Field (Russia) | RUS | 48.9165 | 44.9519 | KAZ | offshore_other |
| 신규 | gem-goget:L100000313933 | Tsentralnoye Oil and Gas Field (Russia, Kazakhstan) | RUS | 49.7 | 42.8 | KAZ | offshore_other |
| 기존 | gem-goget:L100000313934 | Imashevskoye Gas and Condensate Field (Russia, Kazakhstan) | RUS | 48.8959 | 46.4824 | KAZ | inside_other |
| 기존 | gem-goget:L100000318575 | Khvalynskoye Oil and Gas Field (Russia) | RUS | 49.2486 | 44.2333 | KAZ | offshore_other |
| 기존 | gem-goget:L100000318923 | Kruzenshternskoye (onshore) Gas and Condensate Asset (Yamalo-Nenets Autonomous Okrug, Russia) | RUS | 65.988 | 71.052 | RUS | outside_tolerance |
| 신규 | gem-goget:L100000313152 | Ahmeyim Oil and Gas Field (Senegal) | SEN | -17.629 | 16.123 | MRT | offshore_other |
| 기존 | gem-goget:L100000317990 | Cakerawala Gas Field (Thailand, Malaysia) | THA | 103.1 | 7.15 | MYS | offshore_other |
| 기존 | gem-gcmt:M7228 | Guzn Coal Mine | TJK | 69.58 | 39.72 | KGZ | inside_other |
| 기존 | icmm:ICMM08937 | Wetar | TLS | 126.32614 | -7.7064 | IDN | inside_other |
| 신규 | gem-goget:L100000310909 | Kapok Gas Field (Trinidad and Tobago) | TTO | -60.484 | 9.873 | VEN | offshore_other |
| 기존 | gem-gcmt:M6272 | Morningstar | USA | -78.97583 | 4.07944 | COL | outside_tolerance |
| 기존 | gem-gcmt:M6787 | Eight-Kay Deep Coal Mine | USA | 81.80944 | 37.7 | CHN | inside_other |
| 기존 | gem-gcmt:M7235 | Hurricane Creek Mine #2 | USA | 83.84389 | 36.53833 | CHN | inside_other |
| 기존 | gem-goget:L100001082439 | Bone Spring, West - Jonah Energy Oil and Gas Asset (New Mexico, United States) | USA | -10.733 | 32.602 | MAR | outside_tolerance |
| 기존 | gem-gist:P100000121001 | Uzmetkombinat steel plant | UZB | 69.29087 | 40.23343 | TJK | inside_other |
| 기존 | gem-goget:L100000320451 | Loran Gas Field (Venezuela) | VEN | -60.3925 | 9.9317 | TTO | offshore_other |
| 기존 | gem-goget:L100000320699 | Cocuina Gas Field (Venezuela) | VEN | -60.2949 | 9.974 | TTO | offshore_other |
| 기존 | gem-goget:L100000320748 | Ibhubesi Gas Field (South Africa) | ZAF | 16.2825 | -30.7549 | ZAF | outside_tolerance |
| 기존 | icmm:ICMM08475 | Lonshi | ZMB | 28.94177 | -13.17256 | COD | inside_other |
| 신규 | icmm:ICMM08482 | Lubambe | ZMB | 27.76191 | -12.29872 | COD | inside_other |
| 기존 | icmm:ICMM07649 | Rezende | ZWE | 32.7096 | -18.8803 | MOZ | inside_other |
