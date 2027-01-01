import json
import unittest

from shipping_capacity import bulk_trade_mix as bulk
from shipping_capacity import korea_customs_monthly as k

GOOD = """<response><header><resultCode>00</resultCode></header><body><items>
<item><year>총계</year><hsCd>-</hsCd><impWgt>9</impWgt></item>
<item><year>2026.11</year><hsCd>2701121000</hsCd><statKor>유연탄</statKor><impWgt>1,500</impWgt><impDlr>300</impDlr><expWgt>0</expWgt><expDlr>0</expDlr></item>
</items></body></response>""".encode()
BAD = b"<OpenAPI_ServiceResponse><cmmMsgHeader><errMsg>SERVICE ERROR</errMsg><returnAuthMsg>SERVICE_KEY_IS_NOT_REGISTERED_ERROR</returnAuthMsg><returnReasonCode>30</returnReasonCode></cmmMsgHeader></OpenAPI_ServiceResponse>"


class KoreaCustomsTests(unittest.TestCase):
    def test_rows_skip_the_total_line(self):
        self.assertEqual(k.parse(GOOD), [{"period": "202611", "hsk": "2701121000", "name": "유연탄", "flow": "M", "net_wgt_kg": 1500, "value_usd": 300}])

    def test_refusal_is_named_and_stops_the_run(self):
        calls = []
        def ask(*job):
            calls.append(job)
            return BAD
        rows, _, errors = k.fetch([("AUS", "2701", "202501", "202512")] * 60, ask, lambda s: None)
        self.assertFalse(rows)
        self.assertIn("SERVICE_KEY_IS_NOT_REGISTERED_ERROR", errors[0])
        self.assertLess(len(calls), 30)

    def test_jobs_cover_the_window_a_year_at_a_time(self):
        config = json.loads(bulk.CONFIG_PATH.read_text(encoding="utf-8"))
        annual = {"pairs": [{"segment": "lpg", "origin": "USA", "destination": "KOR", "mix": [{}]}, {"segment": "coal", "origin": "AUS", "destination": "JPN", "mix": [{}]}]}
        periods = [f"2025{m:02d}" for m in range(1, 13)] + ["202601"]
        self.assertEqual(k.jobs_for(config, annual, periods), [("USA", hs, a, b) for hs in ("271112", "271113") for a, b in (("202501", "202512"), ("202601", "202601"))])

    def test_every_partner_on_the_map_has_a_code(self):
        annual = json.loads(bulk.OUTPUT_PATH.read_text(encoding="utf-8"))
        partners = {p[s] for p in annual["pairs"] if "KOR" in (p["origin"], p["destination"]) and p.get("mix") for s in ("origin", "destination")} - {"KOR"}
        self.assertEqual(partners - set(k.ISO2), set())


if __name__ == "__main__":
    unittest.main()
