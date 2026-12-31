# 호주 석탄항 3곳 혼잡도 · 2026-12-31 · Claude

사용자 지시: "호주 3곳 구현하고 초안 PR 올려줘". 헤이포인트·글래드스톤·애벗포인트의 정박 벌크선 수로 기존 혼잡도 등급을 낸다.

- 출처: 퀸즐랜드 해사안전청 [QSHIPS](https://qships.tmr.qld.gov.au/webx/) 공개 화면. 수집기 `port_queensland.py`, 규칙은 `PORT_WEATHER.md`의 「퀸즐랜드 정박선」.
- 등급 기준·예측·채점은 기존 `port_queue.py` 그대로다. `SCOPES`에 세 항만만 추가했다.
- 과거 95일은 이동 목록으로 되살려 `port_queue_seed.json`에 넣었다. 그래서 첫 수집부터 등급이 나온다.
- `port_weather_v1.json`은 매일 봇이 바꾸는 파일이라 PR에 넣지 않았다. 병합 뒤 다음 수집(07:17 KST) 또는 `country_ports.yml`의 `weather_only` 수동 실행 때 화면에 나온다.

남은 것
- QSHIPS 이용 조건은 확인하지 못했다. 선명·선박 번호는 저장하지 않는다.
- 헤이포인트는 2026-12-31에 32척으로 '주의' 시작값과 같다. 1척 차이로 단계가 바뀔 수 있다.
- 과거 재검증에서 3·5·7일 전망은 직전 값 유지보다 뚜렷하게 낫지 않다(헤이포인트만 조금 낫다). 미래 등급은 기존 공개 조건을 채울 때까지 보류된다.

다른 항만 조사 결과
- 포트헤들랜드: `www.pilbaraports.com.au/Shipping_Schedule/Current_Shipping_Schedule.pdf`에 며칠 치 입출항 예정이 있다. 전체 정박 척수는 없다.
- 이타과이: `silog.portosrio.gov.br` 일정에 이틀 치 입출항만 있다.
- 인도네시아 Inaportnet: 출항한 배만 나오고 `ais_ata`가 비어 있어 현재 정박을 셀 수 없다.
- 뉴캐슬: 항만청 일정과 PWCS 공개 페이지에 정박 척수가 없다. 투바랑·이타키: 무료 공식 자료를 찾지 못했다.
