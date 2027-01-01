import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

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

    def test_young_listing_is_marked(self):
        body = lambda first: {'chart': {'result': [{'meta': {'currency': 'KRW', 'firstTradeDate': first}}]}}
        self.assertIn('since', fd.parse(body(int(time.time()) - 30 * 86400)))
        older = fd.parse(body(int(time.time()) - 900 * 86400))
        self.assertNotIn('since', older)
        self.assertIn('first', older)
        self.assertNotIn('first', fd.parse(body(int(time.time()) - 4000 * 86400)))

    def test_history_update_leaves_other_symbols_alone(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(fd, 'HISTORY', Path(tmp)):
            fd.save_history({'0001.HK': {'p': [['2020-01-02', 1]]}, 'AAA': {'p': [['2020-01-02', 1]]}, 'AZZ': {'p': [['2021-01-02', 2]]}})
            fd.save_history({'AAA': {'p': [['2020-01-02', 1], ['2021-01-02', 3]], 'f': '2019-01-01'}, 'ANO': {'p': []}})
            rows = json.loads((Path(tmp) / 'A.json').read_text())
            self.assertEqual(sorted(rows), ['AAA', 'AZZ'])
            self.assertEqual(len(rows['AAA']['p']), 2)
            self.assertTrue((Path(tmp) / '0.json').exists())

    def test_korean_list_keeps_funds_and_stocks_but_not_notes(self):
        stocks = [{'itemCode': '1', 'stockName': 'ETF A', 'stockEndType': 'etf'}, {'itemCode': '2', 'stockName': 'B리츠', 'stockEndType': 'stock'},
                  {'itemCode': '3', 'stockName': 'ETN C', 'stockEndType': 'etn'}]
        self.assertEqual(fd.kr_rows(stocks, '.KS'), {'1.KS': 'ETF A', '2.KS': None})

    def test_overseas_lists_become_yahoo_symbols(self):
        row = lambda code, nation, group: {'symbolCode': code, 'nationType': nation, 'stockName': code, 'dividend': '1,234.5' if code == '8951' else 'N/A', 'industryCodeType': {'industryGroupKor': group}}
        self.assertEqual(list(fd.reit_rows([row('O', 'USA', '상업용 REITs'), row('8951', 'JPN', '상업용 REITs'), row('00823', 'HKG', '상업용 REITs'),
                                            row('AAPL', 'USA', '컴퓨터'), row('PSA_PRF', 'USA', '특수 REITs')])), ['O', '8951.T', '0823.HK'])
        self.assertEqual(fd.REIT_REF, {'8951.T': 1234.5})
        text = 'h\nY|SPY|x|P| |Y|100|N||\nY|TST|x|P| |Y|100|Y||\nY|A|x|N| |N|100|N||\n'
        self.assertEqual(list(fd.us_etfs(text)), ['SPY'])
        self.assertEqual(list(fd.jp_funds([('d', 1306, 'n', 'ETF・ETN'), ('d', 7203, 'n', 'プライム')])), ['1306.T'])
        self.assertEqual(list(fd.hk_funds([('Stock Code', 'n', 'Category'), ('02800', 'n', 'Exchange Traded Products'), ('00700', 'n', 'Equity')])), ['2800.HK'])

    def test_naver_dividend_is_a_number_or_nothing(self):
        for text, want in (('1,462원', 1462.0), ('N/A', None), (None, None)):
            body = json.dumps({'totalInfos': [{'code': 'dividend', 'value': text}]}).encode()
            with mock.patch.object(fd, 'get', return_value=body):
                self.assertEqual(fd.naver_ttm('338100'), want)

    def test_last_known_dividend_is_kept_while_naver_is_blank(self):
        day = fd.dt.date(2027, 1, 1)
        def keep(value, prev):
            row = {}
            fd.keep_ttm(row, value, prev, '2026-12-26', day)
            return row
        self.assertEqual(keep(5913.0, {'ttm': 1.0}), {'ttm': 5913.0})
        self.assertEqual(keep(None, {'ttm': 5913.0}), {'ttm': 5913.0, 'ttm_on': '2026-12-26'})
        self.assertEqual(keep(None, {'ttm': 5913.0, 'ttm_on': '2026-08-01'}), {})     # 120일이 지나면 버린다
        self.assertEqual(keep(None, {}), {})

    def test_failed_list_keeps_the_previous_symbols(self):
        def broken():
            raise OSError('down')
        with mock.patch.dict(fd.SOURCES, {'kr': {'a': lambda: {'1.KS': 'A'}, 'b': broken}}):
            self.assertEqual(fd.universe('kr', {'2.KQ': {'name': 'B'}}), ({'1.KS': 'A', '2.KQ': 'B'}, False))


if __name__ == '__main__':
    unittest.main()
