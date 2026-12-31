# 자원 모니터 컨테이너 항만 · 2026-12-30 · Claude

사용자 지시: 항만 메뉴의 보크사이트 옆에 컨테이너를 넣는다. 주요 정기선 항로의 항만 위주로 하고, 인도와 튀르키예는 로컬항까지 넣는다.

## 화면

- 항만 › 컨테이너. 코드는 `resource-monitor-containers.js`(`window.ResourceMonitorContainers`), 상태와 이벤트는 `resource-monitor.js`의 `ui.view === 'container'`.
- 항로 12개(해운 메뉴의 정기항로 11개와 아시아 역내)나 나라를 고르면 지도와 목록이 그 항만만 남는다. 지도에서 나라를 눌러도 된다.
- 지도 점 크기는 1년간 컨테이너선 기항 수. 로컬항은 노란 테두리.

## 항만 목록

`public/data/container_ports_v1.json`, 96곳. 좌표와 실적은 `resource_ports_v1.json`에서 `portid`로 읽으므로 매주 자동으로 바뀐다. 목록 자체는 손으로 고친다.

- 정기선 주요 기항지 59곳(`tier: liner`): `global_lanes_v1.json`의 대표 항만 45곳(`rep: true`)과, `global_trade_mix_v1.json`이 같은 구역으로 묶은 중국·미국 항만 14곳. 뒤의 14곳은 대표 항만의 항로를 보여주고 화면에 그렇게 적는다.
- 로컬항 37곳(`tier: local`, `node: null`): 컨테이너선이 연 12회 이상 들르는 인도 18곳, 튀르키예 19곳. 항로 자료가 없어 항로선을 그리지 않는다.
- 나바셰바와 암바를리는 주요 기항지에 들어 있다. 나라별 합계는 인도 19곳, 튀르키예 20곳.

## 날씨 작업이 이어받을 것

- 대상 항만: 위 파일의 `ports[].portid` 96곳. 좌표는 `resource_ports_v1.json`의 `coordinates`. PortWatch 좌표는 터미널 위치가 아니다. 콜카타처럼 강 안쪽인 항만은 지점을 따로 확인한다.
- 들어갈 자리는 `resource-monitor-containers.js`의 네 곳이다.
  - 상세: `weatherHtml(p)` (`data-rm-cweather`)
  - 목록: `rowHtml`의 항만 행, `listHtml`의 "날씨 자료는 아직 없습니다" 문장
  - 지도 툴팁: `tip`
  - 범례: `legendHtml`
- 지도 점 색: `resource-monitor.js`의 `portLayer`. 지금은 `wxSegment()`가 `'container'`를 돌려주고 `X.wxEnabled('container')`가 거짓이라 색이 없다.
- 날씨가 들어오면 `tests/resource-monitor/container-ports.test.cjs`의 "날씨 자료가 아직 없습니다", `접안`, `port_weather` 검사를 함께 고친다.
- `port_weather_v1.json`은 벌크 터미널 기준이라 컨테이너 항만의 판정으로 쓰지 않는다.

## 지킨 것

- PortWatch 톤을 TEU로 바꾸지 않는다. 항로 굵기는 `global_trade_mix_v1.json`의 교역 추정 톤이고, 해운 메뉴와 같은 순서로 고른다.
- 항로선은 대표 항만 사이의 최단 바닷길이며 선사 노선이 아니다. 통과량이 크게 적은 해협(수에즈, 바브엘만데브, 호르무즈)을 지나면 화면에 경고한다. 아시아 ↔ 유럽에는 `cascade_lanes_v1.json`의 희망봉 우회 2개를 주황으로 그린다.
- 컨테이너선 크기 판정은 하지 않고 수심만 보여준다.

## 빠진 것

- 항로 자료에 없는 큰 항만: 샤먼, 톈진, 콜롬보, 탕헤르메드, 알헤시라스, 피레우스, 브레머하펜, 살랄라 등. 넣으려면 `global_lanes_v1.json`에 항로를 먼저 추가해야 한다.
- 수심 없음 9곳: 비진잠, 콜카타, 딜리스켈레시, 투즐라, 까이멥, 콜론(만사니요), 카우세도, 광저우(난사), Dachan Bay.
- `intra_asia_lanes_v1.json`은 쓰지 않았다. 66개 항로가 모두 `global_lanes_v1.json`에 같은 거리로 있다.
- 선전 구역의 츠완(port242)은 PortWatch 좌표가 하이난 쪽이고 기항이 연 4회라 뺐다.
- 한국어 표기를 확인하지 못해 원문으로 둔 항만 7곳: Dachan Bay, Pipavav Port, Mormugao, Yakacik, Port Akdeniz, Botas, Golcuk.
- 오른쪽 기사 창에는 컨테이너 항만으로 분류된 기사가 없어 비어 있다.
