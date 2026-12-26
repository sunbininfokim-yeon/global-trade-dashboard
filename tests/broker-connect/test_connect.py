# Run: python3 -m unittest discover -s tests/broker-connect
# 실제 증권사에는 접속하지 않는다. 응답은 공개 명세의 예시 형식을 따른 가짜 값이다.
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
import urllib.parse
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2] / "tools" / "broker_connect"))
import kis, run, toss  # noqa: E401,E402
from core import BrokerError, Holding, ReadOnlyClient, merge, number  # noqa: E402
from keychain import Keychain  # noqa: E402

D = Decimal


class Store(dict):
    def set(self, k, v): self[k] = v
    def delete(self, k): self.pop(k, None)


class Fake:
    """(메서드, 경로) -> 응답 목록. 마지막 응답은 계속 돌려준다."""
    def __init__(self, routes): self.routes, self.calls = routes, []

    def __call__(self, method, url, headers, body):
        u = urllib.parse.urlsplit(url)
        q = dict(urllib.parse.parse_qsl(u.query, keep_blank_values=True))
        self.calls.append((method, u.path, headers, q))
        r = self.routes[(method, u.path)]
        r = r(headers, q) if callable(r) else r.pop(0) if len(r) > 1 else r[0]
        status, head, data = r
        return status, head, json.dumps(data).encode()

    def client(self, mod, base=None):
        return ReadOnlyClient(base or "https://x.test", mod.ALLOWED, send=self, sleep=lambda s: None)


def toss_item(symbol, country, cur, qty, avg, last):
    return {"symbol": symbol, "name": symbol, "marketCountry": country, "currency": cur, "quantity": qty,
            "averagePurchasePrice": avg, "lastPrice": last}


TOKEN = (200, {}, {"access_token": "T1", "expires_in": 86400})


class TossTest(unittest.TestCase):
    def store(self): return Store({"toss.client_id": "id", "toss.client_secret": "sec"})

    def routes(self, **over):
        return {("POST", "/oauth2/token"): [TOKEN],
                ("GET", "/api/v1/accounts"): [(200, {}, {"result": [{"accountSeq": 1, "accountType": "BROKERAGE"}, {"accountSeq": 2, "accountType": "BROKERAGE"}]})],
                ("GET", "/api/v1/holdings"): [
                    (200, {}, {"result": {"items": [toss_item("005930", "KR", "KRW", "100", "65000", "72000"), toss_item("AAPL", "US", "USD", "0.5", "155.3", "178.5")]}}),
                    (200, {}, {"result": {"items": [toss_item("005930", "KR", "KRW", "100", "75000", "72000")]}})], **over}

    def test_accounts_are_merged_with_weighted_average(self):
        fake, store = Fake(self.routes()), self.store()
        block = toss.fetch(store, client=fake.client(toss))
        by = {h["code"]: h for h in block["holdings"]}
        self.assertEqual((by["005930"]["quantity"], by["005930"]["avg_price"]), ("200", "70000"))
        self.assertEqual(by["AAPL"]["quantity"], "0.5")
        self.assertEqual([c[2].get("X-Tossinvest-Account") for c in fake.calls if c[1].endswith("holdings")], ["1", "2"])

    def test_token_is_reused_and_reissued_once_when_revoked(self):
        fake, store = Fake(self.routes()), self.store()
        toss.fetch(store, client=fake.client(toss))
        again = Fake(self.routes(**{}))
        again.routes[("GET", "/api/v1/accounts")] = [(401, {}, {"error": {"code": "token-revoked"}}), (200, {}, {"result": []})]
        toss.fetch(store, client=again.client(toss))
        self.assertEqual([c[1] for c in again.calls], ["/api/v1/accounts", "/oauth2/token", "/api/v1/accounts"])

    def test_blocked_ip_is_explained(self):
        r = self.routes()
        r[("POST", "/oauth2/token")] = [(403, {}, {"error": "access_denied"})]
        with self.assertRaisesRegex(BrokerError, "허용 IP"):
            toss.fetch(self.store(), client=Fake(r).client(toss))

    def test_no_paper_account(self):
        with self.assertRaises(BrokerError):
            toss.fetch(self.store(), paper=True)


def kis_kr(code, qty, avg="65000.0000", last="72000"):
    return {"pdno": code, "prdt_name": code, "hldg_qty": qty, "pchs_avg_pric": avg, "prpr": last}


class KisTest(unittest.TestCase):
    def store(self, p="kis"): return Store({f"{p}.app_key": "k", f"{p}.app_secret": "s", f"{p}.account": "1234567801"})

    def routes(self, kr, us):
        return {("POST", "/oauth2/tokenP"): [TOKEN], ("GET", kis.DOMESTIC): kr, ("GET", kis.OVERSEAS): us}

    @staticmethod
    def ok(rows, cont="", **kw): return 200, {"tr_cont": cont}, {"rt_cd": "0", "output1": rows, **kw}

    def test_pages_are_followed_and_sold_out_rows_dropped(self):
        fake = Fake(self.routes([self.ok([kis_kr("005930", "10")], "M", ctx_area_fk100="F", ctx_area_nk100="N"), self.ok([kis_kr("000660", "0"), kis_kr("035420", "3")])],
                                [self.ok([{"ovrs_pdno": "KO", "ovrs_item_name": "COCA-COLA", "ovrs_cblc_qty": "5", "pchs_avg_pric": "60.5", "now_pric2": "0.000"}])]))
        block = kis.fetch(self.store(), client=fake.client(kis))
        self.assertEqual([h["code"] for h in block["holdings"]], ["005930", "035420", "KO"])
        self.assertIsNone(block["holdings"][2]["last_price"])
        second = [c for c in fake.calls if c[1] == kis.DOMESTIC][1]
        self.assertEqual((second[2]["tr_cont"], second[3]["CTX_AREA_FK100"], second[3]["CTX_AREA_NK100"]), ("N", "F", "N"))
        self.assertEqual((second[2]["tr_id"], second[3]["CANO"], second[3]["ACNT_PRDT_CD"]), ("TTTC8434R", "12345678", "01"))

    def test_paper_uses_mock_ids_and_every_us_exchange(self):
        fake = Fake(self.routes([self.ok([])], [self.ok([])]))
        block = kis.fetch(self.store("kis-paper"), paper=True, client=fake.client(kis))
        self.assertEqual((block["id"], block["paper"]), ("kis-paper", True))
        us = [c for c in fake.calls if c[1] == kis.OVERSEAS]
        self.assertEqual([c[3]["OVRS_EXCG_CD"] for c in us], ["NASD", "NYSE", "AMEX"])
        self.assertEqual({c[2]["tr_id"] for c in us}, {"VTTS3012R"})

    def test_error_and_endless_pages_do_not_pass_as_partial_result(self):
        bad = Fake(self.routes([self.ok([kis_kr("005930", "1")])], [(200, {}, {"rt_cd": "1", "msg_cd": "X1", "msg1": "거절"})]))
        with self.assertRaisesRegex(BrokerError, "미국 잔고: X1 거절"):
            kis.fetch(self.store(), client=bad.client(kis))
        endless = Fake(self.routes([self.ok([], "M")], []))
        with self.assertRaisesRegex(BrokerError, "끝까지"):
            kis.fetch(self.store(), client=endless.client(kis))


class SafetyTest(unittest.TestCase):
    def test_order_paths_never_leave_the_machine(self):
        sent = []
        for mod, path in ((toss, "/api/v1/orders"), (toss, "/api/v1/conditional-orders"), (kis, "/uapi/domestic-stock/v1/trading/order-cash")):
            c = ReadOnlyClient("https://x.test", mod.ALLOWED, send=lambda *a: sent.append(a))
            with self.assertRaises(PermissionError):
                c.call("POST", path)
        self.assertEqual(sent, [])
        self.assertTrue(all("order" not in p for m in (toss, kis) for _, p in m.ALLOWED))

    def test_bad_numbers_stop_instead_of_becoming_zero(self):
        for bad in ("abc", "NaN"):
            with self.assertRaises(BrokerError):
                number(bad, "수량", True)
        self.assertIsNone(number("0.00", "평단가"))
        self.assertIsNone(merge([Holding("KR", "1", "a", "KRW", D(1), D(5), None), Holding("KR", "1", "a", "KRW", D(1), None, None)])[0].avg_price)

    def test_output_is_private_and_refused_inside_git(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "h.json"
            self.assertEqual(run.main(["fetch", "--demo", "--out", str(out)], Store()), 0)
            self.assertEqual(stat.S_IMODE(os.stat(out).st_mode), 0o600)
            (Path(d) / ".git").mkdir()
            self.assertEqual(run.main(["fetch", "--demo", "--out", str(out)], Store()), 1)

    def test_failure_keeps_previous_file(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "h.json"
            out.write_text("old")
            self.assertEqual(run.main(["fetch", "toss", "--out", str(out)], Store()), 1)
            self.assertEqual(out.read_text(), "old")

    @unittest.skipUnless(sys.platform == "darwin", "macOS 키체인")
    def test_keychain_round_trip_keeps_long_secrets(self):
        with tempfile.TemporaryDirectory() as d:
            path = str(Path(d) / "t.keychain-db")
            subprocess.run(["/usr/bin/security", "create-keychain", "-p", "t", path], check=True)
            try:
                k = Keychain(path)
                self.assertIsNone(k.get("a"))
                for size in (180, 3000):
                    secret = ("Ab1+/=$`" * 400)[:size]
                    k.set("a", secret)
                    self.assertEqual(k.get("a"), secret)
                k.delete("a")
                self.assertIsNone(k.get("a"))
            finally:
                subprocess.run(["/usr/bin/security", "delete-keychain", path], check=False)


if __name__ == "__main__":
    unittest.main()
