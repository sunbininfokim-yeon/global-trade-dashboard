# 인수인계 2026-12-26 — claude (증권사 잔고 연결)

- `tools/broker_connect/`: 사용자의 Mac에서 도는 조회 전용 프로그램. 토스증권·한국투자증권 잔고를 `broker-holdings.json`으로 만든다. 키는 macOS 키체인에만 둔다. 사이트·워커에는 키도 잔고도 오지 않는다.
- `New for anti/broker-holdings.js`: 그 파일을 읽어 포트폴리오 계산기(직접 입력, 배당 계산기)에 넣는다. 증권사별 수량(`lots`)을 따로 저장해 다시 가져오면 그 증권사 것만 바뀐다.
- 주문 기능은 없다. `ALLOWED`에 주문 경로를 넣지 말 것. 다음 단계(조회용 MCP, 손절 모의 실행)는 사용자 확정 뒤에 한다.
- 화면의 지원 증권사 표는 `BRK_SUPPORTED`. 증권사 모듈을 추가하면 같이 고친다.
- 미확인: 실제 계좌 응답. 공개 명세와 공식 예제 형식의 가짜 응답으로만 테스트했다. 한투 해외 종목명 필드(`ovrs_item_name`)는 예제에 설명이 없어, 없으면 종목 코드로 표시한다.
- 테스트: `python3 -m unittest discover -s tests/broker-connect`, `node --test tests/broker-connect/*.test.mjs`
