# 자원 모니터 남쪽 다섯 지역 보강 (중남미·오세아니아·아프리카·러시아·중동)

브랜치 `claude/region-south-updates`. 병합·배포하지 않았다. 화면에는 아직 연결되지 않았다(총괄 세션 담당).

## 넣은 것

`New for anti/public/data/resource_monitor/updates/`에 지역별 파일 다섯 개.

| 지역 | 가동 상태 확인 | 연간 생산 실적 있음 | 발전소 상태 | 연료 소비 |
|---|---|---|---|---|
| 중남미 | 29 | 27 | 0 | 49 |
| 오세아니아 | 30 | 26 | 0 | 8 |
| 아프리카 | 29 | 27 | 18 | 67 |
| 러시아 | 16 | 11 | 0 | 0 |
| 중동·사우디 | 3 | 3 | 0 | 29 |

- 광산·제련소는 회사 보고서 원문 표에서 읽었다. 지역마다 최대 30곳까지만 했다.
- 연료 소비의 대부분은 EIA의 **국가 전체 소비**(2024년)다. 발전용만의 값이 아니며 `coverage`에 적었다. `fuel_consumption_v1.json`에 이미 있는 47개국은 넣지 않았다. EIA 값은 소수 자리만 반올림했다.
- 발전용 실적은 남아공 Eskom(석탄, 가스터빈 경유·등유, 2024/25·2025/26 회계연도)뿐이다.
- 발전소 상태는 Eskom 발전소 목록에 있는 18곳만 확인했다.

## 매장량·자원량

광산 51곳(중남미 13, 오세아니아 19, 아프리카 16, 러시아 2, 사우디 1)에 `reserves`를 넣었다. 매장량(`reserves`)이 있는 곳은 41곳이고, 나머지 10곳은 자원량(`resources`)만 있다.

- 광석량(`ore`)과 금속 함유량(`contained_metal`)은 따로 한 줄씩이다. 함유량은 원문에 있을 때만 넣었고 품위로 계산하지 않았다. `grade`는 `{"value", "unit"}`이다.
- 자원량에는 대체로 매장량이 포함돼 있다(`basis`에 표기). 둘을 더하면 안 된다. `proven_probable`과 `measured_indicated_inferred`는 합계 줄이라 하위 분류와 더하면 안 된다.
- Barrick 값은 대부분 회사 지분 몫이고, 같은 시설의 생산량은 100% 기준이다. Northparkes는 80% 몫이다.
- 한 시설에 광석 종류별 줄이 여러 개일 수 있다(Cerro Verde, El Abra, Antamina, Olympic Dam). `basis`로 구분한다.
- 못 넣은 곳: Codelco, Anglo American, Antofagasta, Teck, Fresnillo, First Quantum, Ivanhoe, Gold Fields, Valterra, Vale, CMOC, Rio Tinto, Wodgina, Mt Marion, Nova. 읽은 문서에 광산별 표가 없거나 매장량 보고서를 열지 못했다. BHP는 자원량 표만 읽었다. Polyus는 기준일과 보고 기준이 없어 뺐다.

## 붙일 때 주의

- 생산값의 기준이 섞여 있다. 회사 몫(지분)인지 100%인지, 함유량인지 총중량인지, 회계연도인지 `basis`와 `reporting_period`를 함께 보여야 한다. 회계연도 값의 `year`는 끝나는 해다.
- 리튬은 스포듀민 정광 총중량이고, Worsley는 보크사이트가 아니라 알루미나다. Kiya-Shaltyr는 네펠린이다.
- 이름과 실제가 다른 기존 시설: `ICMM08191`(Caletones smelter)은 El Teniente 광산 생산, `ICMM13597`(Knuff)은 Alba 제련소, `ICMM07979`(Barro Alto)는 광종 목록에 니켈이 빠져 있다. 기존 파일은 고치지 않았다.
- 바레인 Alba와 오만 Sohar는 2025년 말 기준이다. Alba는 2026년에 생산라인 1~3을 멈췄다.

## 위치 표시가 있던 발전소 4곳

네 곳 모두 좌표 오류로 볼 근거를 찾지 못했다. 좌표와 지명만 대조했고 위성 사진은 보지 않았다.

- UAE Zirku, 레위니옹 Le Port Est: 작은 섬이라 사용한 지도 경계에 없는 것으로 보인다.
- 오만 Musandam: UAE와 맞닿은 오만 영토다.
- 서사하라 Laayoune: 지도 경계가 모로코로 그려져 있다.

## 못 한 것

- 브라질: EPE BEN 2026에 발전용 연료 투입량이 있으나 상업적 복제를 금지한다. 이용 조건을 정하기 전에는 싣지 않았다.
- 호주 발전용 소비: energy.gov.au가 연결을 끊는다. 멕시코·칠레·사우디·UAE·이집트·이라크·러시아도 발전용 값을 확인하지 못했다.
- 남아공 밖 발전소의 가동 상태는 확인하지 않았다.
- Nornickel, Newmont, Ma'aden, Ok Tedi, EGA, Qatalum, AngloGold: 원문 파일이 허용 목록 밖에 있거나 찾지 못했다. Polyus는 가동만 확인했다.
- Vale 구리·니켈 광산, SQM·Albemarle, CMOC 광산별 값은 읽은 문서에 없었다. 시설별 이유는 각 파일의 `not_confirmed`에 있다.

## 검사

`scripts/resource_monitor/tests/test_region_south_updates.py`가 형식, 시설 ID와 국가, 중복, 한 값이 두 시설에 붙는지, 연료 범위 표기를 확인한다. 매장량 합계가 하위 분류의 합과 맞는지도 본다. 원문 숫자와의 대조는 테스트에 없다. 이번에 한 번 별도로 대조해 생산·매장량 값 566개 중 564개가 원문 텍스트에 있음을 확인했고, 나머지 2개(Alba)는 발표문에서 직접 읽었다. 이 대조는 숫자가 있는지만 보며 어느 광산의 값인지는 판정하지 않는다.
