# Antigravity 요청 — 금투협 FreeSIS 예탁금·신용공여 일별 수집 (2026-12-04)

## 왜

시장 미시구조 › 가격대별 체결의 「예탁금 · 신용공여」 겹침선과 표는 금투협 FreeSIS에서 옵니다.
금투협 서버가 **2026-11-27부터 GitHub Actions 러너의 접속을 막고 있습니다**(매번 40초 접속 타임아웃).
그래서 대시보드 값이 2026-11-24에서 멈췄습니다. 네이버 증시자금동향 페이지는 빈 응답이라 대체 출처로 쓸 수 없습니다.
**한국 IP에서 돌아가는 Antigravity 쪽 수집**이 필요합니다. 결과는 krx-month-paste에 올리고, 대시보드는 거기서 읽습니다.

## 링크 (사람이 확인할 화면)

- FreeSIS 첫 화면: http://freesis.kofia.or.kr/ (https로 안 열리면 http로)
- 증시자금/신용공여 메뉴: https://freesis.kofia.or.kr/stat/FreeSIS.do?parentDivId=MSIS10000000000000
- 증시자금추이 (투자자예탁금·미수금·반대매매): https://freesis.kofia.or.kr/stat/FreeSIS.do?parentDivId=MSIS10000000000000&serviceId=STATSCU0100000060
- 신용공여 잔고 추이 (신용거래융자 등): https://freesis.kofia.or.kr/stat/FreeSIS.do?parentDivId=MSIS10000000000000&serviceId=STATSCU0100000070
- 금투협 안내 경로: 자본시장통계(FreeSIS) → 주식 → 증시자금추이 / 신용공여현황

화면에서 기간을 「일별」로 두면 아래 API와 같은 표가 나옵니다. 숫자 단위는 **백만원**입니다.
FreeSIS 화면 자체가 열리지 않으면 아래 「대안: 공공데이터포털 오픈API」를 쓰세요.

## 대안: 공공데이터포털 오픈API (키 필요, 무료)

- 금융위원회_금융투자협회종합통계정보: https://www.data.go.kr/data/15094809/openapi.do
- 이 API에 「증시자금 추이 조회」가 있습니다. 활용신청을 하면 무료 서비스키가 나옵니다.
- 서비스키는 코드나 커밋에 넣지 말고 실행 환경의 비밀값으로 둡니다.
- 응답 필드가 FreeSIS와 같은지(예탁금·미수·반대매매·신용융자) 11/24 값으로 대조한 뒤, 같은 저장 형식으로 넣어 주세요.
- 신용공여 잔고가 이 API에 없으면 FreeSIS 쪽만 쓰고, 어느 쪽에서 받았는지 행의 `source`에 적어 주세요.

## 수집 방법 (API 키 없음)

두 표 모두 같은 엔드포인트에 POST 합니다. 지금 대시보드 코드(`fetch_freesis_credit.py`)가 11/24까지 이 방식으로 받았습니다.

```
POST https://freesis.kofia.or.kr/meta/getMetaDataList.do
Content-Type: application/json; charset=UTF-8
X-Requested-With: XMLHttpRequest
Referer: https://freesis.kofia.or.kr/stat/FreeSIS.do?serviceId=<serviceId>

{"dmSearch": {"tmpV40": "1000000", "tmpV41": "1", "tmpV1": "D",
              "tmpV45": "<시작 YYYYMMDD>", "tmpV46": "<끝 YYYYMMDD>",
              "OBJ_NM": "<serviceId>BO"}}
```

| 표 | serviceId | OBJ_NM |
|---|---|---|
| 증시자금추이 | STATSCU0100000060 | STATSCU0100000060BO |
| 신용공여 잔고 추이 | STATSCU0100000070 | STATSCU0100000070BO |

응답 JSON의 `ds1` 배열이 행입니다. 각 행의 `TMPV1`이 날짜(YYYYMMDD)이고 나머지는 아래와 같습니다.

**증시자금추이 (STATSCU0100000060)**

| 응답 필드 | 의미 | 저장 필드 (원) |
|---|---|---|
| TMPV2 | 투자자예탁금 | `investor_deposit_krw` |
| TMPV3 | 장내파생상품 거래 예수금 | `derivatives_margin_krw` |
| TMPV4 | 대고객 환매조건부채권(RP) 매도잔고 | `customer_rp_krw` |
| TMPV5 | 위탁매매 미수금 | `uncollected_krw` |
| TMPV6 | 미수금 대비 실제 반대매매금액 | `forced_sale_krw` |
| TMPV7 | 미수금 대비 반대매매 비중(%) | `forced_sale_over_uncollected_pct` (% 그대로) |

**신용공여 잔고 추이 (STATSCU0100000070)**

| 응답 필드 | 의미 | 저장 필드 (원) |
|---|---|---|
| TMPV2 | 신용거래융자 전체 | `credit_loan_krw` |
| TMPV3 | 신용거래융자 유가증권(코스피) | `credit_loan_kospi_krw` |
| TMPV4 | 신용거래융자 코스닥 | `credit_loan_kosdaq_krw` |
| TMPV5 | 신용거래대주 | `short_loan_krw` |
| TMPV8 | 청약자금대출 | `subscription_loan_krw` |
| TMPV9 | 예탁증권담보융자 | `collateral_loan_krw` |

필드 의미는 위 FreeSIS 화면의 열 순서와 대조해 한 번 확인해 주세요. 다르면 화면 기준으로 바로잡고 이 문서에 적어 주세요.

## 저장

krx-month-paste의 다른 데이터셋과 같은 규칙입니다.

- 경로: `data/normalized/kofia_deposit_credit/year=YYYY/month=MM/part.jsonl.gz`
- **한 날짜 = 한 행.** 두 표를 날짜로 합쳐 한 행에 넣습니다.
- 금액은 **원(KRW)** 으로 저장합니다(백만원 × 1,000,000). 비율은 % 그대로 둡니다.
- 값이 없으면 `null` 입니다. **0으로 채우지 않습니다.**
- 휴장일에는 행을 넣지 않습니다. FreeSIS에 그 날짜가 없으면 행도 없습니다.
- 다시 받으면 같은 날짜의 행 중 `collected_at`이 가장 최신인 것을 씁니다. 과거 값이 정정되면 이렇게 반영됩니다.

행 예시:

```json
{"date": "2026-11-24", "collected_at": "2026-11-25T09:10:00Z", "quality": "observed",
 "source": "kofia_freesis", "unit": "KRW",
 "investor_deposit_krw": 82049700000000, "derivatives_margin_krw": 29934350000000,
 "customer_rp_krw": 107390259000000, "uncollected_krw": 966031000000,
 "forced_sale_krw": 13675000000, "forced_sale_over_uncollected_pct": 1.6,
 "credit_loan_krw": 25877746000000, "credit_loan_kospi_krw": 20020227000000,
 "credit_loan_kosdaq_krw": 5857519000000, "short_loan_krw": 24341000000,
 "subscription_loan_krw": 0, "collateral_loan_krw": 25064614000000}
```

위 숫자는 대시보드에 마지막으로 들어온 11/24 값입니다. 첫 수집 뒤 같은 날짜 값이 이와 일치하는지 대조해 주세요.

- 매니페스트: `data/manifests/kofia_deposit_credit.json` 에 다음을 기록합니다.
  - 마지막 날짜와 행 수
  - 수집 시각
  - 실패했다면 그 사유

## 언제·얼마나

- **백필:** 2025-01-02부터 오늘까지 한 번 받습니다. API는 기간 지정으로 1년 이상도 한 번에 줍니다. 너무 길면 3개월씩 나눠 받아 주세요.
- **일별:** 평일 **18:00 KST 이후** 한 번 받습니다. 최근 10영업일을 다시 받아 정정분을 반영합니다.
  - FreeSIS는 보통 **1~2영업일 늦게** 공개합니다. 예: 11/24 값이 11/26에 들어왔습니다.
  - 오늘 날짜가 아직 없는 것은 정상입니다.
- 요청은 하루 두 번(두 표)이면 충분합니다. 반복 조회는 피해 주세요.

## 완료 조건

1. `kofia_deposit_credit` hive에 2025-01-02 이후 영업일이 빠짐없이 들어 있습니다(휴장일 제외).
2. 11/24 행이 위 예시 값과 같습니다.
3. 평일마다 새 날짜가 붙습니다. 공개가 1~2영업일 늦는 것은 정상입니다.
4. 매니페스트가 갱신됩니다.

## 대시보드 쪽 (Claude)

- `market_microstructure_daily.yml`의 krx-month-paste 체크아웃 경로에 `data/normalized/kofia_deposit_credit`과 매니페스트를 추가합니다.
- `publish_deposit_credit.py`는 이 순서로 시도합니다:
  1. FreeSIS 직접 수집 (러너에서 다시 열리면)
  2. krx-month-paste hive
  3. 이전 파일 유지
- 화면 형식(`deposit_credit_v1.json`)은 바꾸지 않습니다. 원 → 억원 변환은 대시보드 쪽에서 합니다.
- **전제:** krx-month-paste 체크아웃은 지금 토큰 만료로 실패 중입니다(`KRX_MONTH_PASTE_TOKEN`). 토큰을 교체해야 이 경로도 열립니다.
