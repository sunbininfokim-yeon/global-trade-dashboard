"""증권사 공통 틀. 증권사 모듈은 보유종목을 Holding 목록으로 돌려주기만 한다.

조회 전용: ReadOnlyClient 는 증권사 모듈이 미리 적어 둔 (메서드, 경로)만 부른다.
주문 경로는 어디에도 적혀 있지 않으므로 실수로도 주문이 나가지 않는다.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

FORMAT = "chokepoint-broker-holdings"
VERSION = 1
MARKETS = {"KR", "US", "HK", "JP", "SH", "SZ"}


class BrokerError(Exception):
    """사용자에게 그대로 보여 줄 수 있는 오류. 키나 계좌번호를 넣지 말 것."""


@dataclass(frozen=True)
class Holding:
    market: str
    code: str
    name: str
    currency: str
    quantity: Decimal
    avg_price: Decimal | None
    last_price: Decimal | None


def number(raw, field, required=False):
    """빈칸·0 은 None. 숫자가 아니면 조용히 0 으로 두지 않고 멈춘다."""
    text = str(raw if raw is not None else "").strip().replace(",", "")
    if not text:
        if required:
            raise BrokerError(f"응답에 {field} 값이 없습니다")
        return None
    try:
        value = Decimal(text)
    except InvalidOperation:
        raise BrokerError(f"응답의 {field} 값을 숫자로 읽지 못했습니다") from None
    if not value.is_finite():
        raise BrokerError(f"응답의 {field} 값을 숫자로 읽지 못했습니다")
    if required:
        return value
    return value if value > 0 else None


def merge(holdings):
    """같은 종목(여러 계좌·신용 구분)을 합치고 평단가는 수량으로 가중한다."""
    out = {}
    for h in holdings:
        if h.market not in MARKETS:
            raise BrokerError(f"아직 지원하지 않는 시장입니다: {h.market}")
        if h.quantity < 0:
            raise BrokerError(f"{h.name}: 수량이 음수입니다")
        if h.quantity == 0:
            continue
        key = (h.market, h.code)
        old = out.get(key)
        if old is None:
            out[key] = h
            continue
        if old.currency != h.currency:
            raise BrokerError(f"{h.name}: 같은 종목의 통화가 서로 다릅니다")
        qty = old.quantity + h.quantity
        avg = None
        if old.avg_price is not None and h.avg_price is not None:
            avg = (old.avg_price * old.quantity + h.avg_price * h.quantity) / qty
        out[key] = Holding(h.market, h.code, old.name, h.currency, qty, avg, h.last_price or old.last_price)
    return list(out.values())


def _text(value):
    return None if value is None else format(value, "f")


def broker_block(broker_id, label, holdings, paper=False, scope=""):
    return {
        "id": broker_id, "label": label, "paper": paper, "scope": scope,
        "holdings": [{
            "market": h.market, "code": h.code, "name": h.name, "currency": h.currency,
            "quantity": _text(h.quantity), "avg_price": _text(h.avg_price), "last_price": _text(h.last_price),
        } for h in merge(holdings)],
    }


def document(brokers, failed, fetched_at):
    return {"format": FORMAT, "version": VERSION, "fetched_at": fetched_at, "brokers": brokers, "failed": failed}


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    # 인증 헤더가 다른 주소로 따라가지 않게 한다
    def redirect_request(self, *args, **kwargs):
        return None


def _send(method, url, headers, body):
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(request, timeout=20) as res:
            return res.status, dict(res.headers.items()), res.read()
    except urllib.error.HTTPError as err:
        return err.code, dict(err.headers.items()), err.read()
    except (urllib.error.URLError, TimeoutError, OSError) as err:
        raise BrokerError(f"증권사 서버에 연결하지 못했습니다 ({type(err).__name__})") from None


class ReadOnlyClient:
    def __init__(self, base, allowed, send=_send, sleep=time.sleep):
        if not base.startswith("https://"):
            raise ValueError("https only")
        self.base, self.allowed, self.send, self.sleep = base, frozenset(allowed), send, sleep

    def call(self, method, path, headers=None, query=None, body=None):
        if (method, path) not in self.allowed:
            raise PermissionError(f"조회 전용이라 부를 수 없는 경로입니다: {method} {path}")
        url = self.base + path + (f"?{urllib.parse.urlencode(query)}" if query else "")
        for attempt in range(3):
            status, head, raw = self.send(method, url, {"User-Agent": "broker-connect/1", **(headers or {})}, body)
            if status != 429 or attempt == 2:
                break
            retry = {k.lower(): v for k, v in head.items()}.get("retry-after", "")
            self.sleep(min(int(retry), 30) if retry.isdigit() else 2 * (attempt + 1))
        try:
            data = json.loads(raw)
        except ValueError:
            data = None
        return status, {k.lower(): v for k, v in head.items()}, data if isinstance(data, dict) else {}
