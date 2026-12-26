import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import fetch_dividends as fd  # noqa: E402


class Dividends(unittest.TestCase):
    def test_symbols_cover_common_preferred_us_and_listed_funds_once(self):
        quotes = {'005930': {'code': '005930', 'exchange': 'KOSPI', 'preferred': {'code': '005935', 'exchange': 'KOSPI'}},
                  '247540': {'code': '247540', 'exchange': 'KOSDAQ'}, 'AAPL.O': {'code': 'AAPL.O', 'currency': 'USD', 'corp_code': 'us_AAPL'}}
        listed = [{'yahoo': 'SPY', 'asset_class': 'etf'}, {'symbol': 'AAPL'}, {'yahoo': 'GC=F', 'asset_class': 'commodity'}, {'yahoo': '^GSPC'}]
        self.assertEqual(fd.yahoo_symbols(quotes, listed), ['005930.KS', '005935.KS', '247540.KQ', 'AAPL', 'SPY'])

    def test_dates_are_the_exchange_local_day_in_order(self):
        # 2026-09-29 00:00 / 2026-06-29 00:00 UTC = 한국 09:00
        body = {'chart': {'result': [{'meta': {'currency': 'KRW', 'gmtoffset': 32400}, 'events': {'dividends': {
            'b': {'date': 1790640000, 'amount': 4601}, 'a': {'date': 1782691200, 'amount': 374}}}}]}}
        self.assertEqual(fd.parse(body), {'currency': 'KRW', 'payments': [['2026-06-29', 374], ['2026-09-29', 4601]]})
        self.assertEqual(fd.parse({'chart': {'result': [{'meta': {'currency': 'USD'}}]}})['payments'], [])


if __name__ == '__main__':
    unittest.main()
