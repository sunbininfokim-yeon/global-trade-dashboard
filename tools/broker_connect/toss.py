"""토스증권 Open API: 보유 주식 조회. 명세 https://openapi.tossinvest.com/openapi-docs/latest/openapi.json"""
import urllib.parse

from core import BrokerError, Holding, ReadOnlyClient, broker_block, number
from tokens import cached

ID, LABEL = "toss", "토스증권"
BASE = "https://openapi.tossinvest.com"
ALLOWED = {("POST", "/oauth2/token"), ("GET", "/api/v1/accounts"), ("GET", "/api/v1/holdings")}
FIELDS = [("client_id", "client_id"), ("client_secret", "client_secret")]


def _fail(status, data, what):
    err = data.get("error")
    code = err.get("code", "") if isinstance(err, dict) else str(err or "")
    if status == 403:
        raise BrokerError(f"{what}: 접근이 거부됐습니다 ({code or 403}). 토스증권 WTS 설정 > Open API > 허용 IP 에 지금 IP 가 있는지 확인하세요")
    if status == 401:
        raise BrokerError(f"{what}: 인증 실패 ({code or 401}). client_id 와 client_secret 을 다시 등록하세요")
    raise BrokerError(f"{what}: 오류 {status} {code}".rstrip())


def fetch(store, paper=False, client=None, **_):
    if paper:
        raise BrokerError("토스증권 API 에는 모의투자가 없습니다")
    client = client or ReadOnlyClient(BASE, ALLOWED)
    cid, secret = store.get("toss.client_id"), store.get("toss.client_secret")
    if not cid or not secret:
        raise BrokerError("키가 없습니다. 먼저 setup toss 를 실행하세요")

    def issue():
        body = urllib.parse.urlencode({"grant_type": "client_credentials", "client_id": cid, "client_secret": secret}).encode()
        status, _h, data = client.call("POST", "/oauth2/token", {"Content-Type": "application/x-www-form-urlencoded"}, body=body)
        if status != 200 or not data.get("access_token"):
            _fail(status, data, "토큰 발급")
        return data["access_token"], int(data.get("expires_in") or 0)

    state = {"token": cached(store, "toss.token", issue), "fresh": False}

    def get(path, what, headers=None):
        while True:
            status, _h, data = client.call("GET", path, {"Authorization": f"Bearer {state['token']}", **(headers or {})})
            if status == 401 and not state["fresh"]:
                state.update(token=cached(store, "toss.token", issue, fresh=True), fresh=True)
                continue
            if status != 200 or "result" not in data:
                _fail(status, data, what)
            return data["result"]

    holdings = []
    for account in get("/api/v1/accounts", "계좌 목록"):
        if account.get("accountType") != "BROKERAGE":      # 명세상 종합매매 계좌만 지원
            continue
        result = get("/api/v1/holdings", "보유 주식", {"X-Tossinvest-Account": str(account["accountSeq"])})
        for it in result["items"]:
            holdings.append(Holding(
                it["marketCountry"], it["symbol"], it["name"], it["currency"],
                number(it["quantity"], "수량", True), number(it.get("averagePurchasePrice"), "평단가"),
                number(it.get("lastPrice"), "현재가")))
    return broker_block(ID, LABEL, holdings, scope="국내·미국 주식")
