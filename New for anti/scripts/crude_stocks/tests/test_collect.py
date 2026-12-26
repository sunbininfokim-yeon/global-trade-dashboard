import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import collect


def payload(*rows, units='MBBL'):
    return {'response': {'data': [{'series': 'S', 'units': units, 'period': p, 'value': v} for p, v in rows]}}


class ParseTest(unittest.TestCase):
    def test_keeps_order_and_drops_gaps(self):
        got = collect.parse('S', payload(('2026-12-18', '10'), ('2026-12-11', None), ('2026-12-04', '8')))
        self.assertEqual(got, [{'period': '2026-12-18', 'value': 10}, {'period': '2026-12-04', 'value': 8}])

    def test_rejects_unit_change_and_wrong_order(self):
        with self.assertRaises(ValueError):
            collect.parse('S', payload(('2026-12-18', '1'), ('2026-12-11', '2'), units='BBL'))
        with self.assertRaises(ValueError):
            collect.parse('S', payload(('2026-12-11', '1'), ('2026-12-18', '2')))


if __name__ == '__main__':
    unittest.main()
