"""Offline checks for carbon allowance prices."""
import datetime as dt
from io import BytesIO
import unittest
from unittest.mock import Mock

import openpyxl

import carbon_data


def report(*records):
    book = openpyxl.Workbook()
    sheet = book.active
    sheet.title = 'EU ETS1'
    sheet.append({'B': 'Date', 'D': 'Auction Name', 'E': 'Contract', 'F': 'Status',
                  'G': 'Auction Price €/tCO2', 'L': 'Auction Volume tCO2'})
    sheet.insert_rows(1, 5)
    for day, auction, contract, status, price, volume in records:
        sheet.append({'B': dt.date(2026, 1, day), 'D': auction, 'E': contract,
                      'F': status, 'G': price, 'L': volume})
    stream = BytesIO()
    book.save(stream)
    stream.seek(0)
    return stream


class CarbonChecks(unittest.TestCase):
    def test_successful_auctions_only_and_preserve_same_day(self):
        get = Mock(return_value=report(
            (9, 'DE', 'T3PA', 'successful', 87, 1093000),
            (8, 'EU', 'T3PA', 'cancelled', None, 2712500),
            (8, 'other', 'other', 'successful', 71, 100),
            (7, 'PL', 'T3PA', 'successful', 86.27, 1524500),
            (7, 'EU', 'T3PA', 'successful', 86.5, 1200000),
        ))
        data = carbon_data.build(get)
        get.assert_called_once_with(carbon_data.EEX, 'eua.xlsx')
        self.assertEqual(data['eua']['rows'], [
            {'date': '2026-01-07', 'price': 86.27, 'volume': 1524500, 'auction': 'PL'},
            {'date': '2026-01-07', 'price': 86.5, 'volume': 1200000, 'auction': 'EU'},
            {'date': '2026-01-09', 'price': 87, 'volume': 1093000, 'auction': 'DE'},
        ])
        self.assertTrue(data['kau']['manual'] and data['kau']['historical'])

    def test_invalid_auctions(self):
        for status, price, volume in [('cancelled', None, 100), ('successful', None, 100),
                                      ('successful', 80, 0), ('successful', 80, 10.5)]:
            with self.subTest(status=status, price=price, volume=volume), self.assertRaises(ValueError):
                carbon_data.auctions(report((7, 'EU', 'T3PA', status, price, volume)))

    def test_krx_historical_closes(self):
        rows = carbon_data.closes(carbon_data.KAU_FILE)
        self.assertEqual([(r['date'], r['price'], r['volume']) for r in rows], [
            ('2026-10-07', 29550, 222002),
            ('2026-10-08', 30450, 206777),
            ('2026-10-12', 30350, 89491),
            ('2026-10-13', 30350, 49662),
            ('2026-10-14', 30350, 62000),
        ])
        self.assertTrue(all(r['auction'] == 'KAU26' for r in rows))


if __name__ == '__main__':
    unittest.main()
