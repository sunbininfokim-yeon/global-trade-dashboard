# 항만 수심·선박 크기 제한 · 2026-12-23 · Claude

`public/data/port_limits_v1.json`. 수집기 `shipping_capacity/port_limits.py`, 공식 문서 값 `config/port_limits_official.json`, 테스트 `tests/test_port_limits.py`.

## 결과

- PortWatch 1,661곳 중 1,324곳을 NGA World Port Index(2026-11-06판)와 연결(79.7%, 입출항 추정 톤 기준 78%).
- 값이 있는 항만 1,325곳: 부두 수심 1,303곳, 최대 흘수 520곳. 값이 없는 나라: AZE, KAZ, MDA, TKM. 국가별 수는 `summary.by_country`.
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
