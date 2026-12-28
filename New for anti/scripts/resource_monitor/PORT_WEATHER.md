# 석탄·철광석 항만 기상

자원 모니터의 항만 메뉴에서 석탄이나 철광석을 선택한다. 원의 크기는 기존 추정 선적량이고 색은 현재 시각에 해당하는 접안 기상 영향이다. 색과 목록은 **화면에 명시한 개별 항만 한 곳**에만 해당한다. 예를 들어 RUS_PAC의 보스토치니 예보는 나홋카와 코즈미노를 대표하지 않는다. 목록은 기상 영향이 큰 순으로 표시한다.

첫 대상은 기존 선적 경로와 개별 PortWatch ID를 연결한 26곳이다. 석탄 16곳, 철광석 11곳에 보스토치니가 공통으로 들어간다. 자동 순위가 아니며 명단은 `port_weather.py`의 SITES에서 관리한다. 인근 항만으로 자동 대체하지 않는다. 기존 항만 자료는 매주 갱신된다.

## 해석

- 단계 0~3은 영향 낮음, 주의, 어려움, 중단 위험이다. null은 판단 보류다. 공급 차질을 살펴보는 모델 예보이며 항만 실황, 접안 허가, 작업 중단 공지, 선박 운항 지침으로 쓰지 않는다.
- 접안은 진입 해역의 유의파고와 평균 파주기, 10m 풍속과 돌풍, 시정을 쓴다. 하역은 육상 장비에 대한 바람 영향만 평가한다. 시간당 강수량만으로 작업 제한을 판단하지 않는다. 선박 풍압 면적, 풍향과 선석의 각도, 흘수, 조위, 조류, 방파제 차폐, 해빙, 장비별 허용 풍속과 예선 가용성 등은 미반영이다.
- 추정 단계는 각각 풍속 8/11/17.2 m/s, 돌풍 12/17/24 m/s, 유의파고 1.25/2.5/4 m 이상, 시정 5/2/1 km 미만 가운데 가장 높은 단계다. 파주기 10초 이상에서 파고 1 m 이상은 최소 주의, 1.5 m 이상은 최소 어려움으로 본다. 바람과 파랑이 모두 주의 이상이면 최소 어려움으로 본다. [영국 기상청 해상 풍력 계급](https://weather.metoffice.gov.uk/guides/coast-and-sea/beaufort-scale)을 참고했다. 이 수치와 결합 방식은 내부 가정이며 개별 항만의 폐쇄 기준이나 실제 중단 이력으로 검증한 확률이 아니다.
- 보스토치니 일반 수역은 풍속 14 m/s 초과 또는 시정 5 케이블(926 m) 미만이면 접안 중단 위험을, 일반 육상 하역은 풍속 15 m/s 초과면 하역 중단 위험을 추가로 표시한다. 하구·호수·코즈미노와 부유식 크레인의 별도 한도는 적용하지 않는다. [러시아 교통부 제10호 70·107·109조](https://base.garant.ru/12185244/53f89421bbdaf741eb2d1ecc4ddb4c33/) 및 [2027-03-01 발효 제337호 70·111·113조](https://base.garant.ru/414849072/)를 대조했다. 현장 계측과 모델 격자 차이가 있어 예보가 기준을 넘었다는 의미만 가진다.
- 시간별 평가 중 하나라도 결측이면 해당 6시간 블록은 판단 보류다. 다음 차질 구간은 접안 2 이상으로 연속된 첫 구간이며 자료가 끊긴 시각을 정상화로 해석하지 않는다. 파주기 0은 판단 보류로 처리한다.

## 갱신·검증

`country_ports.yml`이 한국시간 매일 07시 17분 기상을 수집한다. 월요일 05시 37분 PortWatch 작업은 독립적이다. 수동 실행 시 weather_only=true가 기상이다. PR에서는 로컬 시험만 한다. 기존 Country ports 배포 연결을 사용한다.

[Open-Meteo 기상](https://open-meteo.com/en/docs) NOAA GFS Global과 [해양](https://open-meteo.com/en/docs/marine-weather-api) DWD GWAM을 UTC 정시 기준으로 결합한다. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 출처·가공 표시를 유지한다. [무료 API는 비상업용](https://open-meteo.com/en/pricing)이다. 상업적으로 운영할 때는 사용권을 확보하고 저장소 Secret OPEN_METEO_API_KEY에 고객 키를 설정해야 한다. 키는 결과 파일에 넣지 않는다.

`New for anti/public/data/port_weather_v1.json`의 ports는 PortWatch ID로 찾는다. point는 [경도, 위도], air_grid와 sea_grid는 [경도, 위도, 거리 km]이며 35 km 넘는 격자는 거른다. start는 첫 UTC 정시의 Unix 초다. hours에는 72시간 동안 매시간 [풍속 m/s, 돌풍 m/s, 시정 m, 유의파고 m, 파주기 초, 접안 단계, 하역 단계, 영향 요인 코드]를 기록한다. collected_at은 수집 시각이다. 수집이 전부 실패하면 기존 파일을 보존한다. 부분 실패 시 같은 좌표의 직전 예보를 원래 시각과 fallback 표시로 유지한다. 시작 후 30시간부터 현재 평가를 숨긴다.

저장소 루트에서 다음 명령을 사용한다.

```sh
python3 -B 'New for anti/scripts/resource_monitor/port_weather.py'
(cd 'New for anti/scripts/resource_monitor' && python3 -B -m unittest discover -s tests -p test_port_weather.py)
node --test tests/resource-monitor/port-weather.test.cjs
```

후속 혼잡도는 정박지 도착·접안 시각이나 대기 선박 수를 별도 수집해야 한다. 기상 점수나 입항 횟수로 대기 시간을 계산하지 않는다. 화종을 확대할 때는 터미널과 장비별 기준을 검토한다.
