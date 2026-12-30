import copy
import json
import unittest
from datetime import date
from pathlib import Path

from election_watch.israel_outlook import election_after, validate_outlook

DATA = json.loads((Path(__file__).resolve().parents[1] / 'config/israel/2026/government_outlook.json').read_text())


class OutlookTests(unittest.TestCase):
    def test_reviewed_outlook_is_valid(self):
        validate_outlook(DATA)

    def test_election_is_last_tuesday_within_ninety_days(self):
        self.assertEqual(election_after(date(2027, 5, 10)), date(2027, 8, 3))
        # The 2020 budget failure: dissolved 23 December, voted 23 March.
        self.assertEqual(election_after(date(2020, 12, 23)), date(2021, 3, 23))

    def test_inconsistent_dates_and_evidence_fail(self):
        for change in (
            lambda d: d['deadline'].update(election_on='2027-08-10'),
            lambda d: d['deadline'].update(dissolution_on='2027-05-12'),
            lambda d: d.update(collapse_probability=0.4),
            lambda d: d['timeline'].reverse(),
            lambda d: d['routes'][0].update(source_ids=['missing']),
            lambda d: d['timeline'][0].update(date_basis='guess'),
        ):
            data = copy.deepcopy(DATA)
            change(data)
            with self.assertRaises(ValueError):
                validate_outlook(data)


if __name__ == '__main__':
    unittest.main()
