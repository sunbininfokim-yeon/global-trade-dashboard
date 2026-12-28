"""한국투자증권 Open API: 국내·해외 주식 잔고 조회.
경로·TR ID·필드는 공식 예제(koreainvestment/open-trading-api, examples_llm)를 따른다."""
import json

from core import BrokerError, Holding, ReadOnlyClient, broker_block, number
from tokens import cached

ID, LABEL = "kis", "한국투자증권"
REAL = "https://openapi.koreainvestment.com:9443"
PAPER = "https://openapivts.koreainvestment.com:29443"
DOMESTIC = "/uapi/domestic-stock/v1/trading/inquire-balance"
OVERSEAS = "/uapi/overseas-stock/v1/trading/inquire-balance"
ALLOWED = {("POST", "/oauth2/tokenP"), ("GET", DOMESTIC), ("GET", OVERSEAS)}
FIELDS = [("app_key", "앱키"), ("app_secret", "앱시크릿"), ("account", "계좌번호 10자리 (하이픈 없이)")]
# 시장 -> (통화, 실전 거래소 코드, 모의 거래소 코드). 실전의 NASD 는 미국 전체다.
EXCHANGES = {
    "US": ("USD", ["NASD"], ["NASD", "NYSE", "AMEX"]),
    "HK": ("HKD", ["SEHK"], ["SEHK"]),
    "JP": ("JPY", ["TKSE"], ["TKSE"]),
    "SH": ("CNY", ["SHAA"], ["SHAA"]),
    "SZ": ("CNY", ["SZAA"], ["SZAA"]),
}
MARKET_KO = {"US": "미국", "HK": "홍콩", "JP": "일본", "SH": "상하이", "SZ": "선전"}
MAX_PAGES = 30


def fetch(store, paper=False, markets=("US",), client=None):
    prefix = "kis-paper" if paper else "kis"
    client = client or ReadOnlyClient(PAPER if paper else REAL, ALLOWED)
    key, secret, account = (store.get(f"{prefix}.{f}") for f, _ in FIELDS)
    if not key or not secret or not account:
        raise BrokerError(f"키가 없습니다. 먼저 setup {prefix} 를 실행하세요")
    if not (len(account) == 10 and account.isdigit()):
        raise BrokerError("계좌번호는 숫자 10자리(앞 8자리 + 뒤 2자리)여야 합니다")

    def issue():
        body = json.dumps({"grant_type": "client_credentials", "appkey": key, "appsecret": secret}).encode()
        status, _h, data = client.call("POST", "/oauth2/tokenP", {"Content-Type": "application/json"}, body=body)
        if status != 200 or not data.get("access_token"):
            raise BrokerError(f"토큰 발급 실패 ({data.get('error_code') or status}). 앱키를 확인하고, 방금 발급했다면 1분 뒤 다시 하세요")
        return data["access_token"], int(data.get("expires_in") or 0)

    state = {"token": cached(store, f"{prefix}.token", issue), "fresh": False}

    def pages(path, tr_id, params, area, what):
        rows, cont, fk, nk = [], "", "", ""
        for _ in range(MAX_PAGES):
            while True:
                status, head, data = client.call("GET", path, {
                    "Content-Type": "application/json", "Authorization": f"Bearer {state['token']}",
                    "appkey": key, "appsecret": secret, "tr_id": tr_id, "custtype": "P", "tr_cont": cont,
                }, {**params, f"CTX_AREA_FK{area}": fk, f"CTX_AREA_NK{area}": nk})
                if data.get("msg_cd") == "EGW00123" and not state["fresh"]:      # 만료된 토큰
                    state.update(token=cached(store, f"{prefix}.token", issue, fresh=True), fresh=True)
                    continue
                break
            if status != 200 or data.get("rt_cd") != "0":
                raise BrokerError(f"{what}: {data.get('msg_cd') or status} {str(data.get('msg1') or '').strip()}".rstrip())
            part = data.get("output1") or []
            rows += part if isinstance(part, list) else [part]
            if head.get("tr_cont", "").strip() not in ("M", "F"):
                return rows
            fk, nk, cont = data.get(f"ctx_area_fk{area}", ""), data.get(f"ctx_area_nk{area}", ""), "N"
            client.sleep(0.5 if paper else 0.1)
        raise BrokerError(f"{what}: 종목이 너무 많아 끝까지 받지 못했습니다")

    base = {"CANO": account[:8], "ACNT_PRDT_CD": account[8:]}
    holdings = []
    for r in pages(DOMESTIC, "VTTC8434R" if paper else "TTTC8434R", {
            **base, "AFHR_FLPR_YN": "N", "OFL_YN": "", "INQR_DVSN": "02", "UNPR_DVSN": "01",
            "FUND_STTL_ICLD_YN": "N", "FNCG_AMT_AUTO_RDPT_YN": "N", "PRCS_DVSN": "00"}, "100", "국내 잔고"):
        holdings.append(Holding("KR", r["pdno"].strip(), r["prdt_name"].strip(), "KRW", number(r["hldg_qty"], "수량", True),
                                number(r.get("pchs_avg_pric"), "평단가"), number(r.get("prpr"), "현재가")))
    for market in markets:
        currency, real, mock = EXCHANGES[market]
        for exchange in mock if paper else real:
            client.sleep(0.5 if paper else 0.1)
            for r in pages(OVERSEAS, "VTTS3012R" if paper else "TTTS3012R", {
                    **base, "OVRS_EXCG_CD": exchange, "TR_CRCY_CD": currency}, "200", f"{MARKET_KO[market]} 잔고"):
                if not str(r.get("ovrs_pdno") or "").strip():      # 잔고가 없을 때 빈 행이 오는 경우
                    continue
                holdings.append(Holding(market, r["ovrs_pdno"].strip(), str(r.get("ovrs_item_name") or r["ovrs_pdno"]).strip(),
                                        currency, number(r["ovrs_cblc_qty"], "수량", True),
                                        number(r.get("pchs_avg_pric"), "평단가"), number(r.get("now_pric2"), "현재가")))
    scope = "·".join(["국내", *(MARKET_KO[m] for m in markets)]) + " 주식"
    return broker_block(prefix, LABEL + (" 모의투자" if paper else ""), holdings, paper, scope)
