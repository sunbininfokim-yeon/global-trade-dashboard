# 증권사 잔고 연결 (조회 전용)

내 Mac에서 토스증권·한국투자증권의 보유종목을 받아 파일로 만들고, 그 파일을 사이트의
**포트폴리오 계산기 > 직접 입력 > 증권사 잔고 파일 가져오기**에 넣는다. Python 3.9 이상이면 되고 따로 설치할 것은 없다.

본인 계좌를 본인 Mac에서 쓰는 용도다. 다른 사람의 키를 받아 대신 돌리지 말 것.

## 쓰는 법

레포 폴더에서 실행한다.

```bash
python3 tools/broker_connect/run.py fetch --demo        # 키 없이 예시 파일로 화면부터 확인
python3 tools/broker_connect/run.py setup toss          # client_id, client_secret
python3 tools/broker_connect/run.py setup kis           # 앱키, 앱시크릿, 계좌번호 10자리
python3 tools/broker_connect/run.py fetch               # 등록한 곳 모두 -> ~/Downloads/broker-holdings.json
python3 tools/broker_connect/run.py remove toss         # 키 삭제
```

- 토스증권: WTS 설정 > Open API 에서 키를 발급하고 **허용 IP** 에 지금 쓰는 공인 IP를 등록한다.
- 한국투자증권: [KIS Developers](https://apiportal.koreainvestment.com) 에서 앱키를 발급한다.
  해외는 기본이 미국만이다. 다른 시장은 `--markets US,HK,JP,SH,SZ`.
- 모의투자: `setup kis-paper` 후 `fetch --paper`. 모의 잔고도 화면에서는 실제 잔고와 합쳐지므로 확인 뒤 지운다.

## 안전장치

- 부를 수 있는 경로는 토큰 발급과 잔고 조회뿐이다 (`toss.py`, `kis.py` 의 `ALLOWED`). 주문 경로는 막힌다.
  **키 자체는 주문도 할 수 있는 키**이므로 유출되지 않게 다룬다.
- 앱키·계좌번호·토큰은 macOS 키체인에만 저장한다. 출력 파일에는 계좌번호가 없고 권한은 본인만 읽기(0600)다.
- 이 레포는 공개라서 git 폴더 안에는 결과 파일을 쓰지 않는다.
- 한 증권사가 실패하면 파일의 `failed` 에 적고, 화면은 그 증권사의 이전 수량을 그대로 둔다.
- 토스는 유효 토큰이 1개뿐이다. 같은 키를 다른 프로그램에서도 쓰면 서로 토큰을 무효로 만든다.

## 증권사 추가

`ID`, `LABEL`, `ALLOWED`, `FIELDS`, `fetch(store, paper, ...)` 를 가진 모듈을 만들어 `run.py` 의 `BROKERS`·`SETUP` 에 넣는다.
`fetch` 는 `Holding` 목록을 `broker_block()` 으로 감싸 돌려준다. 화면 쪽은 고칠 것이 없다.

테스트: `python3 -m unittest discover -s tests/broker-connect` · `node --test tests/broker-connect/*.test.mjs`
