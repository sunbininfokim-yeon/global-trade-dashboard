# 아프리카 자원 모니터 인계 · 2026-12-19

[아프리카 최신 인계 및 국가별 조회표](2026-12-21-codex-resource-africa-p0-p6.md)에서 시추공, 월간 전망치, 소유주와 보강 후 수치를 먼저 확인한다.

로컬 `codex/resource-africa`는 [Claude 화면 인계](2026-12-19-codex-to-claude-resource-ui.md)를 포함한 3d4e23a7c에서 분기했다. 이 변경은 검토용 데이터와 생성기만 포함한다. 화면·워크플로·송유관·가스관은 변경하지 않았다. 사용자 확인 전 원격 푸시·병합·배포는 진행하지 않는다.

## Claude 화면 검증

[세 지역 화면 인계](2026-12-19-codex-to-claude-resource-ui.md)와 함께 아래를 확인한다. 파일 경로는 `New for anti/public/data/` 기준이다.

| 대상 | 확인할 내용 |
|---|---|
| 나이지리아 NGA | `resource_monitor/countries/NGA.json` 시설 300개 중 유전·가스전은 265개다. Dangote `ct:712785`의 650,000 BBL per day는 정유 설비 용량이다. 국가 원유는 `energy_production/monthly_v1.json`의 2026-08 원문 1698.2377088130천 배럴/일이다. 리스 콘덴세이트를 포함한다. |
| 콩고 두 나라 | 2026-08 월간 원유는 COD 14, COG 283천 배럴/일이다. 수단 SDN 30, 남수단 SSD 130도 별개다. |
| 세네갈·모리타니 | Greater Tortue Ahmeyim 프로젝트 L100000313150의 주 국가는 SEN이다. Tortue 유전·가스전 L100000313151의 주 국가는 MRT다. 프로젝트 위치를 별도 점으로 만들지 않는다. |
| 부룬디·마다가스카르 | Gakara `usgs:BDI0024`와 Mandena `usgs:MDG0040`는 희토류 광산이다. 두 곳 모두 좌표는 근사값이다. 연감의 상태 원문과 시설 출처 myb_sites, 위치 출처 `detail.location_source_key`의 africa_gis를 함께 표시한다. Gakara는 연감상 Inactive다. |
| 레위니옹 REU | 국가 시설 파일이 없다. 국가 통계는 별도 조회한다. 가스는 2011년, 석탄은 2021년까지다. 원본 0을 유지하고 그 이후는 결측으로 표시한다. |
| 남아공 ZAF | 시설 303개다. 개별 유정 좌표의 재배포 조건은 미확인이다. 유전·가스전 중심점을 유정 레이어에 복제하지 않는다. |

## 적용 범위와 한계

- `manifest.regional_detail.africa`에 52개 국가·지역이 있다. MENA에서 처리한 알제리·이집트·리비아·모로코·튀니지는 중복 집계하지 않는다. 시설 파일 37개에 기존 세계 자료를 포함해 총 1,147곳이 있다. 이번에 추가된 시설 ID는 정유소 31개, ICMM 제련·가공 15개, USGS 22개다.
- 유전·가스전 443곳 중 운영사가 있는 곳은 410곳, 소유주가 있는 곳은 402곳이다. 상위 프로젝트 연결은 74건이다. 일부 연결 ID를 확인하지 못한 프로젝트 38건은 감사 파일에 남겼다. 소유주 이력 44행, 운영사 이력 168행은 소속 연도와 함께만 사용한다.
- 석탄광 205곳, 철광석 광산 74곳, 금속 광산 349곳, 제철소 26곳, 제련소 14곳, 가공공장 5곳이 있다. 제철 설비 80개는 제철소 하위 항목이다. 석탄 연간 보고치 334건, 금속 생산 이력 614건은 국가별 실적과 구분한다.
- EIA는 52곳에 월별 원유 14,429건을 제공한다. 이번 판본은 2026-08까지다. 가스·석탄은 연간 자료로 제공한다. USGS는 26곳에 추정 표기 없는 국가별 생산량 592건을 제공한다. 매장량 28건과 출처 추정치 526건을 분리했다. 모든 품목에 실적이 있는 것은 아니다.
- 시설 미수록 15곳은 COM·CPV·DJI·ESH·GMB·GNB·GNQ·LSO·MUS·REU·SHN·SOM·STP·SYC·TGO다. 생산이 없다는 의미는 아니다. 시설이 없는 지역도 통계를 찾도록 index에 아프리카 7곳과 기존 카리브해 15곳의 누락 키를 보완했다. 기존 시설·생산량은 바꾸지 않았다.

## 위치 검토

아프리카에서 ok 804건, near_border 4건, offshore_ok 201건이다. 좌표 미수록 129건과 아래 불일치 9건은 기존 대기열에 유지했다. 좌표와 국가를 수동 수정하지 않았다. 기준은 Natural Earth 10m이며 해상 판정은 가까운 국가와 대조한 결과다.

| 출처 국가 | 원본 ID | 시설 | 지도 대조 | 사유 |
|---|---|---|---|---|
| SEN | gem-goget:L100000313152 | Ahmeyim | MRT | offshore_other |
| ZAF | gem-goget:L100000320748 | Ibhubesi | ZAF | outside_tolerance |
| AGO | gem-goget:L100000318588 | Lianzi | COG | offshore_other |
| AGO | gem-goget:L100000317041 | Tomboco | COG | offshore_other |
| COD | icmm:ICMM07570 | Frontier | ZMB | inside_other |
| ZWE | icmm:ICMM07649 | Rezende | MOZ | inside_other |
| ZMB | icmm:ICMM08475 | Lonshi | COD | inside_other |
| ZMB | icmm:ICMM08482 | Lubambe | COD | inside_other |
| CIV | icmm:ICMM08816 | Sissingue | MLI | inside_other |

## 재현과 운영

[생성·검증 방법](../../../New%20for%20anti/scripts/resource_monitor/README.md)과 [출처 및 제외 기준](../../../New%20for%20anti/scripts/resource_monitor/SOURCES.md)을 참고한다. 원본 파일은 저장소 밖에 보관한다.

- `refresh_external.py --offline DIR --write-draft`와 `refresh.py --cache DIR --offline --write-draft` 실행 후 원본 재생성 대조 통과. 전체 시설 19,564개, 지표 33,564개, 미대응 국가명 0건, 출처 누락 지표 0건이다. 위치 대기 719건이 남아 일반 배포용 검증은 보류 상태다.
- 데이터 테스트 62개, 월간 점검 테스트 4개, 오프라인 점검 및 USGS 실제 카탈로그 대조 통과. 기존 에너지 72개국·지역, 광물 요약 77개국·지역의 값과 기존 지역 시설 파일이 이전 커밋과 동일하다.
- 세계 index는 220,620바이트다. 가장 큰 국가 파일 5개는 USA 3,053,707, CHN 2,522,257, CAN 1,084,286, IDN 830,492, IND 747,933바이트다.
- main 반영 후 기존 GitHub 점검이 매월 2일 10:23 KST에 새 USGS 지도 등 원본 변경을 보고한다. 변경 시 재검토 후 데이터를 생성한다. 자동 배포와 중복 로컬 예약은 없다. 다음 지역은 러시아, 이후 CIS·중앙아시아다.
