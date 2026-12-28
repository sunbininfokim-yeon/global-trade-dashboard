# 항만 수심·선박 크기 제한 · 2026-12-23 · Claude

`public/data/port_limits_v1.json`. 수집기 `shipping_capacity/port_limits.py`, 공식 문서 값 `config/port_limits_official.json`, 테스트 `tests/test_port_limits.py`.

## 결과

- PortWatch 1,661곳 중 1,327곳을 NGA World Port Index(2026-11-06판)와 연결(79.9%, 입출항 추정 톤 기준 78%).
- 값이 있는 항만과 부두 수심·최대 흘수별 수는 `summary`. 값이 없는 나라: AZE, KAZ, MDA, TKM. 국가별 수는 `summary.by_country`.
- 항만 당국·운영사 문서 값이 있는 항만 13곳: Dampier, Port Walcott, Hay Point, Abbot Point, Gladstone, Weipa, Tubarao, Itaqui(Ponta da Madeira), Richards Bay, Ras Tanura, Juaymah, Yanbu(King Fahd), Novorossiysk.
- 선형 제원 8개: capesize, panamax, supramax, handysize, vlcc, suezmax, aframax, mr.

## 화면에서 읽는 법

- **WPI 값만으로 "못 들어간다"고 쓰지 않는다.** WPI 안에서도 어긋난다. Port Hedland는 최대 흘수 11.8m인데 부두 수심은 17.1m다. 이런 항만은 `review`의 `wpi_contradiction`이다.
- `official`이 있으면 그것을 먼저 쓴다. `tidal: true`는 만조를 이용한 값이다. `waterway: true`는 부두가 아니라 수로 수심이다.
- `coded`에 든 수심은 옛 5피트 구간의 하한이다. 23.2는 "23.2m 이상"이다. 값의 분포로 추정한 것이고, NGA가 IHO에 낸 자료에는 예전 수심이 문자 코드였다고 나온다.
- `max_vessel_offshore`는 해상 계류 시설의 한계다. `match.locode: null`은 한쪽에 코드가 없다는 뜻이다.
- CPC 해상 계류 부이는 항만장 명령에 흘수 "제한 없음"이라 수심만 넣고 원문을 `raw`에 남겼다.

## 병합 전 확인

- **WPI 이용 조건과 필드 설명서를 읽지 못했다.** msi.nga.mil이 점검 중(503)이라 `license: unconfirmed`로 뒀다. CSV는 점검 안내 페이지가 직접 거는 NGA 링크에서 받았다. 0을 "미보고"로 본 것도 설명서로 확인하지 못했다.
- Baltic Exchange는 자동 접속을 막아, 그쪽 선형 제원 7개는 원문 PDF가 아니라 공식 도메인으로 한정한 검색 결과에서 읽었다(`read_via: search_index`).

## 남은 것

- 공식 값을 못 넣은 10곳과 이유는 `review`의 `no_official_value`: Port Hedland, Newcastle, Saldanha Bay, Ras Laffan, Basrah Oil Terminal, Primorsk, Ust-Luga, Kamsar, Samarinda, Bunati.
- 출처를 못 찾은 선형: lr2, lr1, lng, lng_steam, qflex, qmax 등. LNG 17.4만㎥는 전장·선폭만 있고 흘수가 없어 뺐다.
- 연결하지 않은 큰 항만: Singapore, Ningbo, Yangshan, New York, Dalian, Jubail, Tanjung Priok 등.
- 사용자 지시(2026-12-23): 주요 항로 중심으로 한다. 더 필요한 항만은 요청이 오면 `config/port_limits_official.json`에 추가한다.
- 자동 실행은 없다. 필요하면 `python -m shipping_capacity.port_limits`를 돌린다. 받지 못하면 이전 파일을 그대로 둔다.

## 병합 후 수정 (PR #1440 리뷰, 2026-12-23)

- 흘수가 모든 부두보다 4m 이상 깊은 항만도 `wpi_contradiction`으로 표시. 전에는 반대 방향만 봐서 Prince Rupert, Mongstad 같은 항만이 빠졌다.
- 항만 안과 해상 터미널의 흘수 한도가 다른 항만(Mundra 등)은 그 이유를 적어 표시(아래 화면 연결 참고).
- 길이·폭·흘수 비율이 배로서 불가능한 값은 뺌(Salvador 길이 33.3m, Pohang 70.7m, Busan 139.7m 등).
- 연결 규칙: 이름이 맞는 더 가까운 항만이 있으면 먼 쪽에 붙이지 않는다(Fukui, Progreso, Nhava Sheva 수정). 괄호의 구역명이 맞지 않으면 5km 안에서만 연결(Guangzhou (Nansha) 해제). 이름·코드는 같지만 먼 항만은 `too_far`.
- Port Walcott 출항 수로 15.6m 추가. Juaymah 원유 계류시설에 진입 수로 21.30m 조건 추가. 둘 다 `official_condition`.
- 모르는 국가 이름이 나오면 수집을 멈춘다. `--wpi-file`에는 `--wpi-url`이 필요하고, 날짜가 없는 CSV는 `--wpi-release`도 필요하다.
- 주간 항만 갱신으로 작은 항만이 빠져도 일일 해운 테스트가 멈추지 않게 함.

## 화면 연결 (2026-12-23)

- 항만 안과 해상 터미널의 한도 차이는 `wpi_offshore_limit`으로 따로 표시한다. 모순이 아니므로 화면 판정을 막지 않는다.
- 유조선은 항만 안과 해상 터미널(`max_vessel_offshore`) 중 하나라도 맞으면 기준 안으로 본다. 다른 모순이 있는 항만(Sikka 등)은 계속 보류한다.
- `official_condition`은 `reason_ko`가 있으면 판정 아래에 조건으로 나온다. 새로 넣을 때 `reason_ko`를 같이 적는다.
- 수로 행은 `item`에 따라 수심 또는 흘수로 표시한다.

## 손으로 확인한 연결 (2026-12-24)

- `config/port_limits_official.json`의 `wpi_links`: 표기나 코드가 달라 자동으로 안 붙던 항만을 번호와 이름으로 지정한다(다롄, 주바일, 탄중프리옥 등 12곳). 번호의 이름이 바뀌면 수집이 멈춘다.
- 목록이 한 항만을 여러 구역으로 나눈 경우(싱가포르, 뉴욕, 됭케르크 등 7곳)는 `wpi_parts`에 구역별로 넣고 선박 판정은 하지 않는다.
- 목록에 아예 없는 큰 항만(양산, 징탕, 황화, 아수, 응쿠라, 데케일라 등)은 항만 당국 문서가 필요하다.

## 주요 항만 공식 값 추가 (2026-12-24)

- Porto do Açu(운영사 2023-06), Itaguaí(항만청 명령 2023-04-10), Ningbo·Yangshan(운영사 누리집). 공식 문서 값이 있는 항만 17곳.
- Ningbo는 수로 수심만, Yangshan은 4기 부두 평균 수심과 수로만 있다. 선박 판정은 하지 않는다.
- 문서를 열지 못한 곳: 징탕, 황화, 둥자커우, 응쿠라. 문서를 못 찾은 곳: 만사니요(파나마), 광저우 난사, 주하이. 이유는 `review`의 `no_official_value`.
